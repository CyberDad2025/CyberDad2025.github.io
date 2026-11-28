#!/usr/bin/env python3
"""Offline tests for the staged buyer delivery poller.

No live calls are made. urllib.request.urlopen is mocked. Captured stdout
and stderr must never contain an email or a secret.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "buyer_delivery_poller.py"
WORKFLOW = ROOT / ".github" / "workflows" / "buyer-delivery-poller.yml"

PLANNER_LINK = "plink_1UfUvJCY2w1YvHLkgfmeLvUo"
BUNDLE_LINK = "plink_1UfUvMCY2w1YvHLkvBhNB776"
FAKE_STRIPE = "rk_test_FAKESECRET_not_real_aaaa"
FAKE_ML = "mltok_FAKESECRET_not_real_bbbb"
FAKE_GROUP = "4243829086487936"
EMAIL_PLANNER = "buyer.planner@example.com"
EMAIL_BUNDLE = "buyer.bundle@example.com"
EMAIL_QA = "qa.buyer@example.com"
EMAIL_OTHER = "other.person@example.net"
NOW = 1_735_000_000

LEAK_PATTERNS = (
    FAKE_STRIPE,
    FAKE_ML,
    FAKE_GROUP,
    EMAIL_PLANNER,
    EMAIL_BUNDLE,
    EMAIL_QA,
    EMAIL_OTHER,
    "buyer.planner",
    "buyer.bundle",
    "qa.buyer",
    "other.person",
    "@example.com",
    "@example.net",
    "cs_test_",
    "cs_live_",
)


def load_poller():
    spec = importlib.util.spec_from_file_location("buyer_delivery_poller", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


poller = load_poller()


def base_env(**overrides):
    env = {
        "STRIPE_RK": FAKE_STRIPE,
        "MAILERLITE_TOKEN": FAKE_ML,
        "MAILERLITE_GROUP_ID": FAKE_GROUP,
    }
    env.update(overrides)
    return env


def session(
    *,
    sid: str,
    payment_link: str | None,
    payment_status: str = "paid",
    status: str = "complete",
    email: str | None = EMAIL_PLANNER,
    livemode: bool = True,
    metadata: dict | None = None,
):
    details = {"email": email} if email is not None else None
    return {
        "id": sid,
        "object": "checkout.session",
        "status": status,
        "payment_status": payment_status,
        "payment_link": payment_link,
        "customer_details": details,
        "livemode": livemode,
        "metadata": {} if metadata is None else metadata,
    }


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = json.dumps(payload).encode("utf-8") if not isinstance(payload, bytes) else payload
        self.status = status

    def read(self):
        return self._payload

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class HttpRecorder:
    def __init__(self, stripe_pages):
        self.stripe_pages = list(stripe_pages)
        self.stripe_calls = []
        self.ml_calls = []
        self.ml_status = 200

    def __call__(self, req, timeout=None):
        if not isinstance(req, Request):
            raise AssertionError("urlopen expected a urllib Request")
        url = req.full_url
        method = req.get_method()
        if url.startswith(poller.STRIPE_SESSIONS_URL):
            self.stripe_calls.append((method, url, req))
            if not self.stripe_pages:
                raise AssertionError("unexpected extra Stripe request")
            return FakeResponse(self.stripe_pages.pop(0), 200)
        if url == poller.MAILERLITE_SUBSCRIBERS_URL:
            body = b""
            if req.data:
                body = req.data if isinstance(req.data, bytes) else req.data.read()
            self.ml_calls.append((method, url, body, req))
            if self.ml_status >= 400:
                raise HTTPError(url, self.ml_status, "error", hdrs=None, fp=io.BytesIO(b'{"email":"leaked@example.com"}'))
            return FakeResponse({"data": {"id": "ignored"}}, self.ml_status)
        raise AssertionError(f"unexpected URL {url}")


@contextlib.contextmanager
def capture_stdio():
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        yield out, err


def assert_no_leaks(testcase: unittest.TestCase, out: str, err: str) -> None:
    blob = out + "\n" + err
    for needle in LEAK_PATTERNS:
        testcase.assertNotIn(needle, blob, f"output leaked {needle!r}")
    # Any email-shaped token or common secret prefixes.
    testcase.assertIsNone(re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", blob))
    testcase.assertNotRegex(blob, r"rk_(?:live|test)_")
    testcase.assertNotRegex(blob, r"sk_(?:live|test)_")
    testcase.assertNotRegex(blob, r"mltok_")
    testcase.assertNotIn(FAKE_GROUP, blob)


def list_payload(items, has_more=False):
    return {"object": "list", "data": items, "has_more": has_more, "url": "/v1/checkout/sessions"}


class PollerTests(unittest.TestCase):
    def run_poller(self, env, pages, now=NOW, ml_status=200):
        recorder = HttpRecorder(pages)
        recorder.ml_status = ml_status
        with patch.object(poller, "urlopen", recorder):
            with capture_stdio() as (out, err):
                code = poller.run(env, now=now)
        assert_no_leaks(self, out.getvalue(), err.getvalue())
        return code, out.getvalue(), err.getvalue(), recorder

    def test_dry_run_default_makes_no_post(self):
        pages = [
            list_payload(
                [
                    session(sid="cs_live_planner1", payment_link=PLANNER_LINK, email=EMAIL_PLANNER),
                    session(sid="cs_live_bundle1", payment_link=BUNDLE_LINK, email=EMAIL_BUNDLE),
                ]
            )
        ]
        code, out, err, rec = self.run_poller(base_env(), pages)
        self.assertEqual(code, 0)
        self.assertEqual(rec.ml_calls, [])
        self.assertIn("dry_run=true", out)
        self.assertIn("upserted=0", out)
        self.assertIn("matched_planner=1", out)
        self.assertIn("matched_bundle=1", out)
        self.assertIn("sessions_seen=2", out)
        self.assertIn("failed=0", out)
        self.assertEqual(len(rec.stripe_calls), 1)
        method, url, req = rec.stripe_calls[0]
        self.assertEqual(method, "GET")
        self.assertTrue(url.startswith("https://"))
        query = parse_qs(urlparse(url).query)
        self.assertEqual(query["status"], ["complete"])
        self.assertEqual(query["created[gte]"], [str(NOW - poller.LOOKBACK_SECONDS)])
        self.assertEqual(query["limit"], ["100"])
        self.assertNotIn("starting_after", query)
        auth = req.get_header("Authorization")
        self.assertTrue(auth.startswith("Basic "))
        self.assertNotIn(FAKE_STRIPE, out + err)

    def test_poller_live_falsey_values_stay_dry(self):
        for value in ("TRUE", "True", "true ", " yes", "1", "false", ""):
            with self.subTest(value=value):
                pages = [list_payload([session(sid="cs_live_planner1", payment_link=PLANNER_LINK)])]
                env = base_env(POLLER_LIVE=value)
                code, out, _err, rec = self.run_poller(env, pages)
                self.assertEqual(code, 0)
                self.assertEqual(rec.ml_calls, [])
                self.assertIn("dry_run=true", out)

    def test_filter_payment_link_and_paid(self):
        pages = [
            list_payload(
                [
                    session(sid="cs_live_unpaid", payment_link=PLANNER_LINK, payment_status="unpaid"),
                    session(sid="cs_live_no_payment", payment_link=PLANNER_LINK, payment_status="no_payment_required"),
                    session(sid="cs_live_other", payment_link="plink_OtherLink00000000000000", email=EMAIL_OTHER),
                    session(sid="cs_live_none", payment_link=None, email=EMAIL_OTHER),
                    session(
                        sid="cs_live_expanded",
                        payment_link={"id": PLANNER_LINK, "object": "payment_link"},
                        email=EMAIL_PLANNER,
                    ),
                    session(sid="cs_live_bundle", payment_link=BUNDLE_LINK, email=EMAIL_BUNDLE),
                ]
            )
        ]
        code, out, _err, rec = self.run_poller(base_env(), pages)
        self.assertEqual(code, 0)
        self.assertEqual(rec.ml_calls, [])
        self.assertIn("sessions_seen=6", out)
        self.assertIn("matched_planner=1", out)
        self.assertIn("matched_bundle=1", out)
        self.assertIn("upserted=0", out)

    def test_qa_included_by_default(self):
        pages = [
            list_payload(
                [
                    session(sid="cs_test_qa", payment_link=PLANNER_LINK, email=EMAIL_QA, livemode=False),
                    session(
                        sid="cs_live_meta",
                        payment_link=BUNDLE_LINK,
                        email=EMAIL_BUNDLE,
                        metadata={"qa": "true"},
                    ),
                ]
            )
        ]
        code, out, _err, rec = self.run_poller(base_env(), pages)
        self.assertEqual(code, 0)
        self.assertEqual(rec.ml_calls, [])
        self.assertIn("matched_planner=1", out)
        self.assertIn("matched_bundle=1", out)

    def test_exclude_qa_flag_skips_test_mode_and_metadata(self):
        pages = [
            list_payload(
                [
                    session(sid="cs_test_qa", payment_link=PLANNER_LINK, email=EMAIL_QA, livemode=False),
                    session(
                        sid="cs_live_meta",
                        payment_link=BUNDLE_LINK,
                        email=EMAIL_BUNDLE,
                        metadata={"qa": "yes"},
                    ),
                    session(sid="cs_live_real", payment_link=PLANNER_LINK, email=EMAIL_PLANNER, livemode=True),
                ]
            )
        ]
        code, out, _err, rec = self.run_poller(base_env(EXCLUDE_QA="true"), pages)
        self.assertEqual(code, 0)
        self.assertEqual(rec.ml_calls, [])
        self.assertIn("sessions_seen=3", out)
        self.assertIn("matched_planner=1", out)
        self.assertIn("matched_bundle=0", out)

    def test_live_posts_correct_body_only(self):
        pages = [
            list_payload(
                [
                    session(sid="cs_live_planner1", payment_link=PLANNER_LINK, email=EMAIL_PLANNER),
                    session(sid="cs_live_bundle1", payment_link=BUNDLE_LINK, email=EMAIL_BUNDLE),
                ]
            )
        ]
        code, out, _err, rec = self.run_poller(base_env(POLLER_LIVE="true"), pages)
        self.assertEqual(code, 0)
        self.assertIn("dry_run=false", out)
        self.assertIn("upserted=2", out)
        self.assertIn("failed=0", out)
        self.assertEqual(len(rec.ml_calls), 2)
        bodies = []
        for method, url, body, req in rec.ml_calls:
            self.assertEqual(method, "POST")
            self.assertEqual(url, "https://connect.mailerlite.com/api/subscribers")
            self.assertTrue(url.startswith("https://"))
            headers = {k.lower(): v for k, v in req.header_items()}
            self.assertEqual(headers.get("content-type"), "application/json")
            self.assertEqual(headers.get("authorization"), f"Bearer {FAKE_ML}")
            payload = json.loads(body.decode("utf-8"))
            bodies.append(payload)
            self.assertEqual(set(payload.keys()), {"email", "groups"})
            self.assertEqual(payload["groups"], [FAKE_GROUP])
        emails = {item["email"] for item in bodies}
        self.assertEqual(emails, {EMAIL_PLANNER, EMAIL_BUNDLE})

    def test_missing_secret_fails_closed_no_http(self):
        for missing in ("STRIPE_RK", "MAILERLITE_TOKEN", "MAILERLITE_GROUP_ID"):
            with self.subTest(missing=missing):
                env = base_env(POLLER_LIVE="true")
                env[missing] = ""
                recorder = HttpRecorder([])
                with patch.object(poller, "urlopen", recorder):
                    with capture_stdio() as (out, err):
                        code = poller.run(env, now=NOW)
                assert_no_leaks(self, out.getvalue(), err.getvalue())
                self.assertEqual(code, 1)
                self.assertEqual(recorder.stripe_calls, [])
                self.assertEqual(recorder.ml_calls, [])
                self.assertIn("missing required config:", err.getvalue())
                self.assertIn(missing, err.getvalue())
                self.assertNotIn(FAKE_STRIPE, out.getvalue() + err.getvalue())
                self.assertNotIn(FAKE_ML, out.getvalue() + err.getvalue())

    def test_all_secrets_missing_lists_names_only(self):
        env = {"POLLER_LIVE": "true"}
        recorder = HttpRecorder([])
        with patch.object(poller, "urlopen", recorder):
            with capture_stdio() as (out, err):
                code = poller.run(env, now=NOW)
        self.assertEqual(code, 1)
        text = err.getvalue()
        self.assertIn("STRIPE_RK", text)
        self.assertIn("MAILERLITE_TOKEN", text)
        self.assertIn("MAILERLITE_GROUP_ID", text)
        self.assertEqual(recorder.stripe_calls, [])
        self.assertEqual(out.getvalue().strip(), "")

    def test_http_error_prints_only_status(self):
        def boom(req, timeout=None):
            fp = io.BytesIO(b'{"error":{"message":"leak ' + EMAIL_OTHER.encode() + b' "}}')
            raise HTTPError(
                "https://api.stripe.com/v1/checkout/sessions",
                401,
                "Unauthorized",
                hdrs=None,
                fp=fp,
            )

        with patch.object(poller, "urlopen", boom):
            with capture_stdio() as (out, err):
                code = poller.run(base_env(), now=NOW)
        assert_no_leaks(self, out.getvalue(), err.getvalue())
        self.assertEqual(code, 1)
        self.assertIn("error: HTTP 401", err.getvalue())
        self.assertNotIn("Unauthorized", err.getvalue())
        self.assertIn("failed=1", out.getvalue())

    def test_live_upsert_http_error_exits_nonzero(self):
        pages = [list_payload([session(sid="cs_live_planner1", payment_link=PLANNER_LINK)])]
        code, out, err, rec = self.run_poller(base_env(POLLER_LIVE="true"), pages, ml_status=422)
        self.assertEqual(code, 1)
        self.assertEqual(len(rec.ml_calls), 1)
        self.assertIn("error: HTTP 422", err)
        self.assertIn("failed=1", out)
        self.assertIn("upserted=0", out)

    def test_missing_email_counts_as_failed(self):
        pages = [
            list_payload(
                [session(sid="cs_live_noemail", payment_link=PLANNER_LINK, email=None, payment_status="paid")]
            )
        ]
        code, out, _err, rec = self.run_poller(base_env(POLLER_LIVE="true"), pages)
        self.assertEqual(code, 1)
        self.assertEqual(rec.ml_calls, [])
        self.assertIn("matched_planner=1", out)
        self.assertIn("failed=1", out)
        self.assertIn("upserted=0", out)

    def test_pagination_uses_starting_after_without_logging_ids(self):
        page1 = list_payload(
            [session(sid="cs_live_page1", payment_link=PLANNER_LINK, email=EMAIL_PLANNER)],
            has_more=True,
        )
        page2 = list_payload(
            [session(sid="cs_live_page2", payment_link=BUNDLE_LINK, email=EMAIL_BUNDLE)],
            has_more=False,
        )
        code, out, err, rec = self.run_poller(base_env(), [page1, page2])
        self.assertEqual(code, 0)
        self.assertEqual(len(rec.stripe_calls), 2)
        query2 = parse_qs(urlparse(rec.stripe_calls[1][1]).query)
        self.assertEqual(query2["starting_after"], ["cs_live_page1"])
        self.assertIn("sessions_seen=2", out)
        self.assertIn("matched_planner=1", out)
        self.assertIn("matched_bundle=1", out)
        self.assertNotIn("cs_live_page1", out + err)
        self.assertNotIn("cs_live_page2", out + err)


class WorkflowTests(unittest.TestCase):
    def test_workflow_dispatch_only_no_active_schedule(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertTrue(WORKFLOW.is_file())
        active_lines = []
        for raw in text.splitlines():
            stripped = raw.split("#", 1)[0].rstrip()
            if stripped.strip():
                active_lines.append(stripped)
        active = "\n".join(active_lines)
        self.assertIn("workflow_dispatch:", active)
        self.assertFalse(
            re.search(r"(?m)^\s*schedule\s*:", active),
            "workflow must not have an active schedule key",
        )
        self.assertIn("# schedule:", text)
        self.assertIn("#   - cron: '*/15 * * * *'", text)
        self.assertIn("Enabling the schedule needs Ruel's yes.", text)
        self.assertIn("workflow_dispatch:", text)
        # Trigger keys under on: after comment strip should not include push/pull_request/schedule.
        on_match = re.search(r"(?ms)^on:\n(?P<body>.*?)(^\S)", text)
        self.assertIsNotNone(on_match)
        on_body = on_match.group("body")
        on_active = "\n".join(
            line.split("#", 1)[0].rstrip()
            for line in on_body.splitlines()
            if line.split("#", 1)[0].strip()
        )
        # Only workflow_dispatch (and its input keys) should remain.
        top_keys = re.findall(r"(?m)^  [A-Za-z0-9_]+:", on_active)
        self.assertEqual(top_keys, ["  workflow_dispatch:"])
        self.assertIn("permissions:", text)
        self.assertIn("contents: read", text)
        self.assertIn("cancel-in-progress: false", text)
        self.assertIn("actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1", text)
        self.assertNotIn("pip install", text)
        self.assertNotIn("actions/setup-python", text)
        self.assertIn("secrets.STRIPE_RK", text)
        self.assertIn("secrets.MAILERLITE_TOKEN", text)
        self.assertIn("vars.MAILERLITE_GROUP_ID", text)
        self.assertIn("vars.POLLER_LIVE", text)


def main() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful():
        print(
            f"check_buyer_delivery_poller: PASS "
            f"({result.testsRun} tests, 0 failures, 0 errors)"
        )
        return 0
    print(
        f"check_buyer_delivery_poller: FAIL "
        f"({len(result.failures)} failures, {len(result.errors)} errors)"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
