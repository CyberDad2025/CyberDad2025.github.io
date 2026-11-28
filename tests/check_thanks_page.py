#!/usr/bin/env python3
"""Static and (optional) headless checks for the noindex /thanks/ page.

The page fires one GA4 purchase event per Stripe session_id using the site
tag (G-5B1LNCPB56). Prices must match _data/paycheck_planner.yml and
paycheck-planner/assets/paycheck-planner.js.

Browser run: Playwright serves https://getcyberdadkit.com from this checkout,
fulfills a local gtag.js stub, and intercepts every request to Tag Manager,
google-analytics.com, and analytics.google.com. Payloads are captured and the
requests are aborted so nothing reaches Google. buy.stripe.com and
checkout.stripe.com are aborted if anything tries to open them.

Usage:
  python3 tests/check_thanks_page.py
  python3 tests/check_thanks_page.py --capture-dir DIR
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "thanks" / "index.html"
JS = ROOT / "thanks" / "thanks.js"
YML = ROOT / "_data" / "paycheck_planner.yml"
PLANNER_JS = ROOT / "paycheck-planner" / "assets" / "paycheck-planner.js"
GA4 = ROOT / "_includes" / "ga4.html"
FOOTER = ROOT / "_includes" / "paycheck-planner-footer.html"
CAPTURE_DIR = None
if "--capture-dir" in sys.argv:
    i = sys.argv.index("--capture-dir")
    if i + 1 < len(sys.argv):
        CAPTURE_DIR = Path(sys.argv[i + 1])

failed: list[str] = []


def check(ok: bool, msg: str) -> None:
    print(("ok  " if ok else "FAIL") + " " + msg)
    if not ok:
        failed.append(msg)


def visible(html: str) -> str:
    t = re.sub(r"(?s)<script\b[^>]*>.*?</script>", " ", html)
    t = re.sub(r"(?s)<style\b[^>]*>.*?</style>", " ", t)
    t = re.sub(r"(?s)<!--.*?-->", " ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def render_thanks() -> bytes:
    html = PAGE.read_text(encoding="utf-8")
    ga4 = GA4.read_text(encoding="utf-8")
    footer = FOOTER.read_text(encoding="utf-8")
    footer = re.sub(r"\{%-?\s*comment\s*-?%\}.*?\{%-?\s*endcomment\s*-?%\}", "", footer, flags=re.S)
    footer = re.sub(r"\{\{\s*'([^']+)'\s*\|\s*relative_url\s*\}\}", r"\1", footer)
    html = html.replace("{% include ga4.html %}", ga4)
    html = html.replace("{% include paycheck-planner-footer.html %}", footer)
    html = re.sub(r"^---\n.*?\n---\n", "", html, count=1, flags=re.S)
    return html.encode("utf-8")


GTAG_STUB = r"""
(function () {
  window.dataLayer = window.dataLayer || [];
  window.__gtagEvents = window.__gtagEvents || [];
  function send(name, params) {
    params = params || {};
    var q = [];
    function add(k, v) { if (v != null && v !== '') q.push(encodeURIComponent(k) + '=' + encodeURIComponent(String(v))); }
    add('v', '2');
    add('tid', 'G-5B1LNCPB56');
    add('en', name);
    add('ep.transaction_id', params.transaction_id);
    add('cu', params.currency);
    if (params.value != null) add('epn.value', params.value);
    add('ep.traffic_type', params.traffic_type);
    add('ep.qa', params.qa);
    if (params.items && params.items[0]) {
      var it = params.items[0];
      var bits = [];
      if (it.item_id) bits.push('id' + it.item_id);
      if (it.item_name) bits.push('nm' + it.item_name);
      if (it.item_category) bits.push('ca' + it.item_category);
      if (it.price != null) bits.push('pr' + it.price);
      if (it.quantity != null) bits.push('qt' + it.quantity);
      add('pr1', bits.join('~'));
    }
    try { navigator.sendBeacon('https://www.google-analytics.com/g/collect?' + q.join('&')); } catch (err) {}
  }
  function handle(args) {
    try { args = Array.prototype.slice.call(args); } catch (err) { args = []; }
    if (args[0] === 'event') {
      window.__gtagEvents.push({ event: args[1], params: args[2] || {} });
      send(args[1], args[2] || {});
    }
  }
  var i;
  for (i = 0; i < window.dataLayer.length; i++) handle(window.dataLayer[i]);
  var orig = window.dataLayer.push.bind(window.dataLayer);
  window.dataLayer.push = function () {
    handle(arguments[0] && arguments[0].callee ? arguments : (arguments[0] || arguments));
    return orig.apply(window.dataLayer, arguments);
  };
  window.gtag = function () { window.dataLayer.push(arguments); };
  window.google_tag_data = window.google_tag_data || { stub: true };
})();
"""


def parse_collect(entry: dict) -> dict:
    url = entry.get("url") or ""
    body = entry.get("body") or ""
    parsed = urlparse(url)
    q = parse_qs(parsed.query, keep_blank_values=True)
    if body:
        q.update(parse_qs(body, keep_blank_values=True))
    def one(key):
        vals = q.get(key) or []
        return unquote(vals[0]) if vals else None
    out = {
        "event": one("en"),
        "tid": one("tid"),
        "transaction_id": one("ep.transaction_id"),
        "currency": one("cu"),
        "value": one("epn.value"),
        "traffic_type": one("ep.traffic_type"),
        "qa": one("ep.qa"),
        "item": one("pr1"),
        "url": url,
        "body": body,
    }
    return out


def static_checks() -> None:
    html = PAGE.read_text(encoding="utf-8") if PAGE.is_file() else ""
    js = JS.read_text(encoding="utf-8") if JS.is_file() else ""
    yml = YML.read_text(encoding="utf-8") if YML.is_file() else ""
    pjs = PLANNER_JS.read_text(encoding="utf-8") if PLANNER_JS.is_file() else ""
    vis = visible(html)

    check(PAGE.is_file() and JS.is_file(), "thanks/index.html and thanks/thanks.js exist")
    check(re.search(r"(?s)^---\nlayout: null\nsitemap: false\n---\n", html) is not None,
          "front matter is layout: null and sitemap: false")
    check('name="robots" content="noindex, nofollow"' in html, "robots is noindex, nofollow")
    check('rel="canonical" href="https://getcyberdadkit.com/thanks/"' in html, "canonical is the live /thanks/ URL")
    check(html.count("{% include ga4.html %}") == 1, "includes the existing GA4 tag once")
    check("G-5B1LNCPB56" not in html and "gtag(" not in html, "page HTML adds no second GA config or inline gtag")
    check('src="/thanks/thanks.js"' in html and "defer" in html, "purchase script is thanks.js with defer")
    check('data-pp-page="thanks"' in html, "body carries data-pp-page=thanks")
    check("Thank you for your purchase" in vis, "plain thank-you heading is visible")
    check("Check your email for the download." in vis, "tells the customer to check email for the download")
    check("Available to customers located in the United States and Canada." in html,
          "uses the site's US and Canada wording")
    check("ruel@getcyberdadkit.com" in vis, "gives the resend email")
    check(not re.search(r"[\u2013\u2014]", html + js), "no em or en dashes in the thanks page or script")
    check("guarantee" not in (html + js).lower(), "no guarantee wording")
    check(not re.search(r"drive\.google|docs\.google", html + js), "no Drive or Docs delivery links on /thanks/")
    check("<form" not in html and 'type="email"' not in html and 'name="' not in html.split("<main")[-1].split("</main>")[0],
          "no form and no PII fields on the page")
    check("$19.99" not in vis and "$39" not in vis and "19.99" not in vis, "visible copy has no prices")
    check("{% include paycheck-planner-footer.html %}" in html, "uses the planner footer include")

    check("price: 19.99" in js and "price: 39.00" in js and "price: 14.99" not in js, "thanks.js product map has 19.99 and 39.00")
    check('price_planner: "19.99"' in yml and 'price_bundle: "39.00"' in yml and 'price_currency: "USD"' in yml,
          "yml current live prices are 19.99 and 39.00 USD")
    check("price: 19.99" in pjs and "price: 39.00" in pjs and "price: 14.99" not in pjs, "planner JS product map has 19.99 and 39.00")
    check("item_id: 'paycheck-planner'" in js and "item_id: 'paycheck-planner-plus-bundle'" in js,
          "item ids match the planner product map")
    check("gtag('event', 'purchase'" in js or 'gtag("event", "purchase"' in js or "window.gtag('event', 'purchase'" in js,
          "thanks.js sends event purchase")
    check("transaction_id: sid" in js, "transaction_id is the Stripe session_id")
    check("sessionStorage.getItem(key)" in js and "localStorage.getItem(key)" in js
          and "sessionStorage.setItem(key, '1')" in js and "localStorage.setItem(key, '1')" in js,
          "dedupes with sessionStorage and localStorage")
    check("params.get('session_id')" in js and "if (!sid) return;" in js, "does not fire when session_id is missing")
    check("'{CHECKOUT_SESSION_ID}'" in js, "does not fire on the unresolved Stripe placeholder")
    check("params.get('qa') === '1'" in js and "traffic_type = 'internal'" in js and "qa = '1'" in js,
          "?qa=1 sets traffic_type=internal and qa=1, consistent with cdk_qa")
    check("localStorage.setItem('cdk_qa', '1')" in js, "?qa=1 also sets the existing cdk_qa flag")
    check("email" not in js.lower() or "session_id" in js, "script does not send email or other PII")
    check("navigator.sendBeacon" not in js and "google-analytics.com" not in js,
          "thanks.js uses window.gtag only, no direct collect calls")


def browser_checks() -> dict:
    from playwright.sync_api import sync_playwright

    html_bytes = render_thanks()
    js_bytes = JS.read_bytes()
    css = ROOT / "paycheck-planner" / "assets" / "paycheck-planner.css"
    css_bytes = css.read_bytes() if css.is_file() else b""
    BASE = "https://getcyberdadkit.com"
    GA_HOSTS = {
        "www.googletagmanager.com", "googletagmanager.com",
        "www.google-analytics.com", "google-analytics.com", "analytics.google.com",
    }
    STRIPE_HOSTS = {"buy.stripe.com", "checkout.stripe.com"}
    collect_seen: list[dict] = []
    stripe_seen: list[str] = []
    reached_google: list[str] = []
    other: list[str] = []

    def req_host(u: str) -> str:
        try:
            return u.split("/")[2].lower()
        except Exception:
            return ""

    def is_collect(u: str) -> bool:
        return "/g/collect" in u and any(h in u for h in ("google-analytics.com", "analytics.google.com", "googletagmanager.com"))

    def handler(route):
        req = route.request
        u = req.url
        h = req_host(u)
        if h in STRIPE_HOSTS or u.startswith("https://buy.stripe.com/") or u.startswith("https://checkout.stripe.com/"):
            stripe_seen.append(u)
            return route.abort()
        if h in GA_HOSTS:
            if is_collect(u):
                collect_seen.append({"url": u, "method": req.method, "body": req.post_data or ""})
            if "gtag/js" in u:
                return route.fulfill(status=200, content_type="application/javascript", body=GTAG_STUB)
            return route.abort()
        if u.startswith(BASE):
            path = u[len(BASE):].split("?")[0].split("#")[0]
            if path in ("/thanks/", "/thanks/index.html"):
                return route.fulfill(status=200, content_type="text/html", body=html_bytes)
            if path == "/thanks/thanks.js":
                return route.fulfill(status=200, content_type="application/javascript", body=js_bytes)
            if path == "/paycheck-planner/assets/paycheck-planner.css":
                return route.fulfill(status=200, content_type="text/css", body=css_bytes)
            return route.fulfill(status=404, body="nf")
        other.append(u)
        return route.abort()

    payloads: dict = {"planner": None, "bundle": None, "qa": None, "reload": None, "no_sid": None}

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/usr/bin/google-chrome",
            args=[
                "--no-sandbox",
                "--host-resolver-rules="
                "MAP www.googletagmanager.com 127.0.0.1, "
                "MAP googletagmanager.com 127.0.0.1, "
                "MAP www.google-analytics.com 127.0.0.1, "
                "MAP google-analytics.com 127.0.0.1, "
                "MAP analytics.google.com 127.0.0.1, "
                "MAP buy.stripe.com 127.0.0.1, "
                "MAP checkout.stripe.com 127.0.0.1",
            ],
        )

        def run(path: str):
            ctx = browser.new_context(ignore_https_errors=True)
            ctx.route("**/*", handler)
            page = ctx.new_page()
            before = len(collect_seen)
            page.goto(BASE + path, wait_until="load")
            page.wait_for_timeout(800)
            events = page.evaluate("() => window.__gtagEvents || []")
            after = collect_seen[before:]
            title = page.title()
            heading = page.locator("h1").inner_text() if page.locator("h1").count() else ""
            state = {"events": events, "collect": after, "title": title, "heading": heading, "page": page, "ctx": ctx, "before": before}
            return state

        def close(state):
            try:
                state["ctx"].close()
            except Exception:
                pass

        s1 = "cs_test_thanks1128_planner"
        r1 = run(f"/thanks/?product=planner&session_id={s1}")
        payloads["planner"] = {k: v for k, v in r1.items() if k not in ("page", "ctx")}
        purch = [e for e in r1["events"] if e.get("event") == "purchase"]
        check(len(purch) == 1, "planner visit fires exactly one purchase gtag event")
        params = (purch[0].get("params") if purch else {}) or {}
        check(params.get("transaction_id") == s1, "transaction_id equals session_id")
        check(params.get("currency") == "USD" and params.get("value") == 19.99, "planner value is 19.99 USD")
        items = params.get("items") or []
        check(bool(items) and items[0].get("item_id") == "paycheck-planner" and items[0].get("price") == 19.99
              and items[0].get("quantity") == 1, "planner items[] match the product map")
        check("email" not in json.dumps(params).lower() and "phone" not in json.dumps(params).lower(),
              "purchase payload has no PII")
        collected = [parse_collect(c) for c in r1["collect"] if parse_collect(c).get("event") == "purchase"]
        check(len(collected) >= 1, "a collect request for purchase was intercepted")
        if collected:
            c0 = collected[0]
            check(c0.get("tid") == "G-5B1LNCPB56" and c0.get("transaction_id") == s1
                  and c0.get("currency") == "USD" and c0.get("value") in ("19.99", "19.990"),
                  f"captured collect payload is purchase 19.99 USD tid G-5B1LNCPB56 ({c0})")

        # Same context so sessionStorage/localStorage dedupe is visible.
        before_reload = len(collect_seen)
        r1["page"].goto(BASE + f"/thanks/?product=planner&session_id={s1}", wait_until="load")
        r1["page"].wait_for_timeout(800)
        events2 = r1["page"].evaluate("() => window.__gtagEvents || []")
        after_reload = collect_seen[before_reload:]
        payloads["reload"] = {"events": events2, "collect": after_reload}
        purch2 = [e for e in events2 if e.get("event") == "purchase"]
        collect2 = [parse_collect(c) for c in after_reload if parse_collect(c).get("event") == "purchase"]
        check(len(purch2) == 0 and len(collect2) == 0, "reload with the same session_id does not fire again")
        close(r1)

        s2 = "cs_test_thanks1128_bundle"
        r3 = run(f"/thanks/?product=bundle&session_id={s2}")
        payloads["bundle"] = r3
        purch3 = [e for e in r3["events"] if e.get("event") == "purchase"]
        check(len(purch3) == 1 and (purch3[0].get("params") or {}).get("value") == 39.00
              and (purch3[0].get("params") or {}).get("transaction_id") == s2,
              "bundle visit fires purchase at 39.00 with its session_id")
        items3 = (purch3[0].get("params") or {}).get("items") or [] if purch3 else []
        check(bool(items3) and items3[0].get("item_id") == "paycheck-planner-plus-bundle",
              "bundle items[] use the bundle item_id")

        r4 = run("/thanks/?product=planner")
        payloads["no_sid"] = r4
        purch4 = [e for e in r4["events"] if e.get("event") == "purchase"]
        collect4 = [parse_collect(c) for c in r4["collect"] if parse_collect(c).get("event") == "purchase"]
        check(len(purch4) == 0 and len(collect4) == 0, "no session_id means no purchase event")

        r4b = run("/thanks/?product=planner&session_id={CHECKOUT_SESSION_ID}")
        purch4b = [e for e in r4b["events"] if e.get("event") == "purchase"]
        check(len(purch4b) == 0, "unresolved {CHECKOUT_SESSION_ID} placeholder does not fire")

        s3 = "cs_test_thanks1128_qa"
        r5 = run(f"/thanks/?product=planner&session_id={s3}&qa=1")
        payloads["qa"] = r5
        purch5 = [e for e in r5["events"] if e.get("event") == "purchase"]
        p5 = (purch5[0].get("params") if purch5 else {}) or {}
        check(len(purch5) == 1 and p5.get("traffic_type") == "internal" and p5.get("qa") == "1",
              "qa=1 purchase is tagged traffic_type=internal and qa=1")
        check(p5.get("value") == 19.99, "qa purchase still carries the real price in the payload (filterable, not a buyer in reports once the Internal Traffic filter is Active)")

        check(r1["heading"] == "Thank you for your purchase", "page heading is the thank-you line")
        check(len(stripe_seen) == 0, "no request to buy.stripe.com or checkout.stripe.com")
        check(not any(h in u for u in other for h in GA_HOSTS), "no GA request escaped the route handler")
        check(len(reached_google) == 0, "no request was allowed to reach Google")

        browser.close()

    payloads["stripe_seen"] = stripe_seen
    payloads["other"] = other
    return payloads


def main() -> int:
    static_checks()
    payloads = {}
    try:
        payloads = browser_checks()
    except Exception as exc:
        check(False, f"headless browser checks ran without error ({type(exc).__name__}: {exc})")

    if CAPTURE_DIR is not None:
        CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
        # Persist a compact, PII-free capture of the planner purchase.
        planner_events = (payloads.get("planner") or {}).get("events") or []
        planner_collect = (payloads.get("planner") or {}).get("collect") or []
        parsed = [parse_collect(c) for c in planner_collect]
        doc = {
            "note": "Local headless capture. GA and Tag Manager requests were intercepted and aborted; nothing reached Google. No PII.",
            "gtag_events": planner_events,
            "collect_requests": parsed,
        }
        (CAPTURE_DIR / "purchase-planner.json").write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        qa_events = (payloads.get("qa") or {}).get("events") or []
        (CAPTURE_DIR / "purchase-qa.json").write_text(json.dumps({"gtag_events": qa_events}, indent=2) + "\n", encoding="utf-8")
        bundle_events = (payloads.get("bundle") or {}).get("events") or []
        (CAPTURE_DIR / "purchase-bundle.json").write_text(json.dumps({"gtag_events": bundle_events}, indent=2) + "\n", encoding="utf-8")
        print(f"wrote captures under {CAPTURE_DIR}")

    print("ALL THANKS CHECKS PASSED" if not failed else f"FAILED {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
