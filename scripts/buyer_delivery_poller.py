#!/usr/bin/env python3
"""Add paid Paycheck Planner and Bundle buyers to MailerLite delivery groups.

Dry-run by default. Writes to MailerLite only when POLLER_LIVE is exactly
'true'. Logs counts only. Never prints emails, names, session ids, keys,
or HTTP response bodies.

Planner sessions upsert only to MAILERLITE_GROUP_ID_PLANNER. Bundle
sessions upsert only to MAILERLITE_GROUP_ID_BUNDLE. A Bundle session
never writes to the Planner group. If the Bundle group is unset, Bundle
matches are skipped and counted.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

STRIPE_SESSIONS_URL = "https://api.stripe.com/v1/checkout/sessions"
MAILERLITE_SUBSCRIBERS_URL = "https://connect.mailerlite.com/api/subscribers"

PLANNER_PAYMENT_LINK = "plink_1UfUvJCY2w1YvHLkgfmeLvUo"
BUNDLE_PAYMENT_LINK = "plink_1UfUvMCY2w1YvHLkvBhNB776"
PAYMENT_LINKS = {
    PLANNER_PAYMENT_LINK: "planner",
    BUNDLE_PAYMENT_LINK: "bundle",
}

REQUIRED_CONFIG = ("STRIPE_RK", "MAILERLITE_TOKEN", "MAILERLITE_GROUP_ID_PLANNER")
OPTIONAL_MASKS = ("MAILERLITE_GROUP_ID_BUNDLE",)
LOOKBACK_SECONDS = 6 * 60 * 60
PAGE_LIMIT = 100
HTTP_TIMEOUT = 30
QA_TRUTHY = frozenset({"true", "1", "yes"})

# urlopen is injectable so tests can mock urllib with no network.
urlopen = urllib.request.urlopen


def _is_live(env: dict) -> bool:
    return env.get("POLLER_LIVE") == "true"


def _exclude_qa(env: dict) -> bool:
    return env.get("EXCLUDE_QA") == "true"


def _present(value: object) -> bool:
    return bool(str(value or "").strip())


def missing_config(env: dict) -> list[str]:
    return [name for name in REQUIRED_CONFIG if not _present(env.get(name))]


def group_id(env: dict, name: str) -> str:
    return str(env.get(name) or "").strip()


def emit_masks(env: dict) -> None:
    """Register Actions masks. Only used when GITHUB_ACTIONS is true.

    Repository secrets are already masked by GitHub. This is belt and braces
    for those values and for the group id variables. Emails are never
    written, including on mask lines, because this repo is public and an
    add-mask line could otherwise leak them.
    """
    if env.get("GITHUB_ACTIONS") != "true":
        return
    for name in REQUIRED_CONFIG + OPTIONAL_MASKS:
        value = str(env.get(name) or "").strip()
        if value:
            sys.stdout.write(f"::add-mask::{value}\n")
            sys.stdout.flush()


def payment_link_id(session: dict) -> str:
    value = session.get("payment_link")
    if isinstance(value, dict):
        return str(value.get("id") or "")
    return str(value or "")


def session_email(session: dict) -> str:
    details = session.get("customer_details")
    if not isinstance(details, dict):
        return ""
    return str(details.get("email") or "").strip()


def is_qa_session(session: dict) -> bool:
    """QA is Stripe test mode (livemode false) or metadata.qa truthy.

    Live-mode real-card QA is included unless metadata.qa is set. That is
    intentional: the real-card QA test must reach the group by default.
    """
    if session.get("livemode") is False:
        return True
    metadata = session.get("metadata")
    if not isinstance(metadata, dict):
        return False
    raw = metadata.get("qa")
    if raw is None:
        return False
    return str(raw).strip().lower() in QA_TRUTHY


def matched_product(session: dict, exclude_qa: bool) -> str | None:
    if session.get("payment_status") != "paid":
        return None
    product = PAYMENT_LINKS.get(payment_link_id(session))
    if not product:
        return None
    if exclude_qa and is_qa_session(session):
        return None
    return product


def delivery_group(product: str, planner_group: str, bundle_group: str) -> str | None:
    """Return the group for this product, or None if a Bundle has no group.

    Bundle sessions never resolve to the Planner group.
    """
    if product == "planner":
        return planner_group
    if product == "bundle":
        return bundle_group or None
    return None


def _http_error_status(exc: BaseException) -> int | None:
    if isinstance(exc, urllib.error.HTTPError):
        return int(exc.code)
    return None


def _discard_error_body(exc: BaseException) -> None:
    if isinstance(exc, urllib.error.HTTPError):
        try:
            exc.read()
        except Exception:
            return


def request_json(req: urllib.request.Request) -> tuple[int, dict | None]:
    """Return (status, data). On failure, print only a status or a generic error."""
    try:
        with urlopen(req, timeout=HTTP_TIMEOUT) as resp:
            status = int(getattr(resp, "status", None) or resp.getcode())
            raw = resp.read() or b""
    except Exception as exc:
        _discard_error_body(exc)
        status = _http_error_status(exc)
        if status is None:
            print("error: HTTP request failed", file=sys.stderr)
        else:
            print(f"error: HTTP {status}", file=sys.stderr)
        return (status or 0, None)

    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        print(f"error: HTTP {status}", file=sys.stderr)
        return (status, None)
    if not isinstance(data, dict):
        print(f"error: HTTP {status}", file=sys.stderr)
        return (status, None)
    return (status, data)


def stripe_list_page(secret: str, params: dict) -> tuple[int, dict | None]:
    query = urllib.parse.urlencode(params)
    url = f"{STRIPE_SESSIONS_URL}?{query}"
    token = base64.b64encode(f"{secret}:".encode("ascii")).decode("ascii")
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", f"Basic {token}")
    req.add_header("Accept", "application/json")
    return request_json(req)


def mailerlite_upsert(token: str, email: str, group_id_value: str) -> tuple[int, dict | None]:
    body = json.dumps({"email": email, "groups": [group_id_value]}, separators=(",", ":"))
    req = urllib.request.Request(
        MAILERLITE_SUBSCRIBERS_URL,
        data=body.encode("utf-8"),
        method="POST",
    )
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    return request_json(req)


def list_paid_matches(
    secret: str,
    now: int,
    exclude_qa: bool,
) -> tuple[int | None, list[tuple[str, str]]]:
    """Return (sessions_seen, matches) or (None, []) on API failure.

    Each match is (product, email). Email may be empty when a paid session
    has no customer_details.email.
    """
    params = {
        "created[gte]": int(now) - LOOKBACK_SECONDS,
        "status": "complete",
        "limit": PAGE_LIMIT,
    }
    seen = 0
    matches: list[tuple[str, str]] = []
    starting_after = None
    while True:
        page_params = dict(params)
        if starting_after:
            page_params["starting_after"] = starting_after
        status, data = stripe_list_page(secret, page_params)
        if data is None or status != 200:
            return (None, [])
        items = data.get("data") or []
        if not isinstance(items, list):
            print("error: HTTP 200", file=sys.stderr)
            return (None, [])
        seen += len(items)
        for session in items:
            if not isinstance(session, dict):
                continue
            product = matched_product(session, exclude_qa)
            if not product:
                continue
            matches.append((product, session_email(session)))
        if not data.get("has_more") or not items:
            break
        last = items[-1]
        starting_after = last.get("id") if isinstance(last, dict) else None
        if not starting_after:
            break
    return (seen, matches)


def log_counts(
    sessions_seen: int,
    matched_planner: int,
    matched_bundle: int,
    upserted: int,
    failed: int,
    bundle_skipped_no_group: int,
    dry_run: bool,
) -> None:
    dry = "true" if dry_run else "false"
    print(
        "sessions_seen="
        f"{sessions_seen} matched_planner={matched_planner} "
        f"matched_bundle={matched_bundle} upserted={upserted} "
        f"failed={failed} bundle_skipped_no_group={bundle_skipped_no_group} "
        f"dry_run={dry}"
    )


def run(env: dict | None = None, now: int | None = None) -> int:
    env = dict(os.environ if env is None else env)
    emit_masks(env)
    missing = missing_config(env)
    if missing:
        print(
            "error: missing required config: " + ", ".join(missing),
            file=sys.stderr,
        )
        return 1

    dry_run = not _is_live(env)
    exclude_qa = _exclude_qa(env)
    if now is None:
        now = int(time.time())

    planner_group = group_id(env, "MAILERLITE_GROUP_ID_PLANNER")
    bundle_group = group_id(env, "MAILERLITE_GROUP_ID_BUNDLE")
    token = str(env["MAILERLITE_TOKEN"]).strip()

    seen, matches = list_paid_matches(
        str(env["STRIPE_RK"]).strip(),
        now,
        exclude_qa,
    )
    if seen is None:
        log_counts(0, 0, 0, 0, 1, 0, dry_run)
        return 1

    matched_planner = sum(1 for product, _email in matches if product == "planner")
    matched_bundle = sum(1 for product, _email in matches if product == "bundle")
    upserted = 0
    failed = 0
    bundle_skipped_no_group = 0

    for product, email in matches:
        target = delivery_group(product, planner_group, bundle_group)
        if product == "bundle" and not target:
            bundle_skipped_no_group += 1
            continue
        if not target:
            failed += 1
            continue
        if not email:
            failed += 1
            continue
        if dry_run:
            continue
        # Belt and braces: never POST a Bundle email to the Planner group.
        if product == "bundle" and target == planner_group:
            failed += 1
            continue
        status, data = mailerlite_upsert(token, email, target)
        if data is not None and status in (200, 201):
            upserted += 1
        else:
            failed += 1

    log_counts(
        seen,
        matched_planner,
        matched_bundle,
        upserted,
        failed,
        bundle_skipped_no_group,
        dry_run,
    )
    if failed:
        return 1
    return 0


def main() -> int:
    return run()


if __name__ == "__main__":
    sys.exit(main())
