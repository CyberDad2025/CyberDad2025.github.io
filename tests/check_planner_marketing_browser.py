#!/usr/bin/env python3
"""Browser checks for the planner marketing pass, against a BUILT site. Run: python3 tests/check_planner_marketing_browser.py SITE_DIR [SHOTS_DIR]
Clicks are observed by a test listener registered AFTER the page's own listeners (window bubble phase) that records the anchor's
computed href at activation time and calls preventDefault, so no navigation is attempted. Uses system Chrome via Playwright with --host-resolver-rules mapping GA, Tag Manager and Stripe hosts to 127.0.0.1. The site is served
by request interception on https://getcyberdadkit.com (nothing live is contacted). Any request to buy.stripe.com or checkout.stripe.com is
RECORDED AND ABORTED, never fulfilled and never sent (the host maps to 127.0.0.1 anyway). Checks per page at 375 and 1280 wide:
exactly one clear Buy button above the fold (rect inside the viewport) whose href equals the yml value; click attribution (client_reference_id,
utm pass-through, qa_ prefix, plain href at load, GA event fields, including the sendBeacon collect fallback when gtag.js is not loaded); reduced layout shift risks are not measured here."""
import json, re, sys, pathlib
from urllib.parse import unquote
from playwright.sync_api import sync_playwright

SITE = pathlib.Path(sys.argv[1]); SHOTS = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
ROOT = pathlib.Path(__file__).resolve().parents[1]
yml = (ROOT / "_data/paycheck_planner.yml").read_text()
URL = {"planner": re.search(r'^stripe_url_planner:\s*"([^"]+)"', yml, re.M).group(1), "bundle": re.search(r'^stripe_url_bundle:\s*"([^"]+)"', yml, re.M).group(1)}
BASE = "https://getcyberdadkit.com"
TYPES = {".html": "text/html", ".css": "text/css", ".js": "application/javascript", ".png": "image/png", ".webp": "image/webp", ".xml": "application/xml", ".mp4": "video/mp4"}
fails, results, stripe_seen, other, collect_seen = [], {}, [], [], []
def check(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: fails.append(m)

def is_collect(u):
    return "/g/collect" in u and ("google-analytics.com" in u or "analytics.google.com" in u)

def collect_events(entries):
    names = []
    for e in entries:
        u, body = e.get("url") or "", e.get("body") or ""
        qs = []
        if "en=" in u:
            qs += re.findall(r"(?:^|[?&])en=([^&]*)", u)
        if body:
            for line in body.splitlines() or [body]:
                qs += re.findall(r"(?:^|[?&])en=([^&]*)", line if line.startswith("en=") or "&en=" in line or line.startswith("?") else ("?" + line))
        for n in qs:
            n = re.sub(r"%20", " ", n)
            if n and n not in names:
                names.append(n)
    return names

def collect_cid(h):
    blob = (h.get("url") or "") + "&" + (h.get("body") or "")
    m = re.search(r"(?:^|[?&])cid=([^&]*)", blob)
    return unquote(m.group(1)) if m else None

def req_host(u):
    try:
        return u.split("/")[2].lower()
    except Exception:
        return ""
GA_HOSTS = {"www.googletagmanager.com", "googletagmanager.com", "www.google-analytics.com", "google-analytics.com", "analytics.google.com"}
STRIPE_HOSTS = {"buy.stripe.com", "checkout.stripe.com"}
def handler(route):
    req = route.request
    u = req.url
    h = req_host(u)
    if h in STRIPE_HOSTS or u.startswith("https://buy.stripe.com/") or u.startswith("https://checkout.stripe.com/"):
        stripe_seen.append(u); return route.abort()
    if h in GA_HOSTS:
        if is_collect(u):
            collect_seen.append({"url": u, "method": req.method, "body": req.post_data or ""})
        return route.abort()
    if is_collect(u):
        collect_seen.append({"url": u, "method": req.method, "body": req.post_data or ""})
        return route.abort()
    if u.startswith(BASE):
        path = u[len(BASE):].split("?")[0].split("#")[0]
        f = SITE / path.lstrip("/")
        if path.endswith("/"): f = f / "index.html"
        if f.is_file(): return route.fulfill(status=200, content_type=TYPES.get(f.suffix, "application/octet-stream"), body=f.read_bytes())
        return route.fulfill(status=404, body="nf")
    other.append(u); return route.abort()

HOOK = '''() => { window.__clicks = []; window.__prevented = []; window.addEventListener('click', function (e) { var a = e.target.closest && e.target.closest('a[href^="https://buy.stripe.com/"]'); if (a) { window.__clicks.push(a.href); window.__prevented.push(e.defaultPrevented); e.preventDefault(); } }, false); }'''
SRC = {"sales": "sales", "bundle": "bundle", "sample": "sample"}
PAGES = [("sales", "/paycheck-planner/", ["#pp-buy-planner"], "planner"), ("bundle", "/paycheck-planner/bundle/", ["#pp-buy-bundle"], "bundle"),
         ("sample", "/paycheck-planner/sample/", ["#pp-buy-planner"], "planner"), ("refund", "/paycheck-planner/refund/", [], None),
         ("delivered", "/paycheck-planner/delivered/", [], None)]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--host-resolver-rules=MAP www.googletagmanager.com 127.0.0.1, MAP googletagmanager.com 127.0.0.1, MAP www.google-analytics.com 127.0.0.1, MAP google-analytics.com 127.0.0.1, MAP analytics.google.com 127.0.0.1, MAP buy.stripe.com 127.0.0.1, MAP checkout.stripe.com 127.0.0.1"])
    for w, h in ((375, 812), (1280, 800)):
        ctx = b.new_context(viewport={"width": w, "height": h}); ctx.route("**/*", handler)
        for name, path, btns, key in PAGES:
            pg = ctx.new_page(); pg.goto(BASE + path, wait_until="load")
            allbuy = pg.query_selector_all('a[href^="https://buy.stripe.com/"]')
            above = [a for a in allbuy if a.is_visible() and (a.bounding_box() or {}).get("y", 9e9) + (a.bounding_box() or {}).get("height", 0) <= h]
            if key:
                hrefs = [a.get_attribute("href") for a in above]
                if name == "sample":
                    # Page fixes 1208 S-1: the sample hero paid button became the free #signup anchor.
                    free = [a for a in pg.query_selector_all('.pp-hero a.pp-btn[href="#signup"]') if a.is_visible() and (a.bounding_box() or {}).get("y", 9e9) + (a.bounding_box() or {}).get("height", 0) <= h]
                    check(len(allbuy) == 0 and len(free) == 1, f"[sample {w}px] no Buy above the fold; the hero button is the free #signup anchor (Stripe links {len(allbuy)}, free anchors {len(free)})")
                else:
                    check(len(above) == 1 and hrefs == [URL[key]], f"[{name} {w}px] exactly one Buy above the fold, href equals yml ({len(above)} found)")
            else:
                check(len(allbuy) == 0, f"[{name} {w}px] no Buy button (not appropriate on this page)")
            if SHOTS: pg.screenshot(path=str(SHOTS / f"{name}-{w}.png"))
            pg.close()
        ctx.close()
    # click attribution (1280 only). gtag.js is mapped to 127.0.0.1 so the library is not ready;
    # the fallback must sendBeacon both events and must not also push them to dataLayer.
    for qa in (False, True):
        ctx = b.new_context(viewport={"width": 1280, "height": 800}); ctx.route("**/*", handler)
        for name, path, btns, key in PAGES[:2]:  # sample has no Stripe Buy button since page fixes 1208 S-1; its anchor is checked below
            q = "?utm_source=pinterest&utm_medium=social&utm_campaign=pp-test&utm_content=pin1&utm_term=budget&other=x" + ("&cdk_qa=1" if qa else "")
            pg = ctx.new_page(); pg.goto(BASE + path + q, wait_until="load")
            sel = btns[0]; plain = pg.get_attribute(sel, "href")
            check(plain == URL[key], f"[{name} qa={qa}] href is the plain yml URL at load")
            pg.evaluate(HOOK)
            pg.context.clear_cookies()
            collect_seen.clear()
            pg.click(sel); pg.wait_for_timeout(200)
            new = pg.evaluate("() => window.__clicks")
            check(len(new) == 1, f"[{name} qa={qa}] one click recorded; navigation prevented by the test hook (Stripe never contacted)")
            u = new[0] if new else ""
            m = re.match(re.escape(URL[key]) + r"\?client_reference_id=((?:qa|pp)_(?:home|sales|bundle|sample|other)_(?:ax_)?[0-9a-f]{24})&utm_source=pinterest&utm_medium=social&utm_campaign=pp-test&utm_content=pin1&utm_term=budget$", u)
            check(bool(m) and m.group(1).startswith("qa_" if qa else "pp_") and "other=" not in u, f"[{name} qa={qa}] URL has client_reference_id ({'qa_' if qa else 'pp_'} prefix) and the five utm_* only: {re.sub(r'[0-9a-f]{24}', 'X'*24, u).replace(URL[key], '<yml>')}")
            check(bool(m) and m.group(1).startswith(("qa_" if qa else "pp_") + SRC[name] + "_") and re.fullmatch(r"[A-Za-z0-9_-]{1,200}", m.group(1)) is not None,
                  f"[{name} qa={qa}] client_reference_id names the source page ({SRC[name]}) and fits Stripe's limit (<=200, alphanumeric, dash, underscore)")
            prevented = pg.evaluate("() => window.__prevented")
            note = pg.evaluate("() => { var n = document.querySelector('[data-pp-qa-note]'); return n ? {role: n.getAttribute('role'), text: n.textContent, vis: !!(n.offsetWidth || n.offsetHeight)} : null; }")
            if qa:
                check(prevented == [True], f"[{name} qa={qa}] QA mode: the page itself cancels the Buy navigation (defaultPrevented before the test hook: {prevented})")
                check(bool(note) and note["role"] == "status" and note["vis"] and "QA mode" in note["text"] and "not opened" in note["text"] and (m.group(1) if m else "@@") in note["text"],
                      f"[{name} qa={qa}] QA-only notice shown next to Buy with the qa_ id ({note and re.sub(r'[0-9a-f]{24}', 'X'*24, note['text'])})")
            else:
                check(prevented == [False], f"[{name} qa={qa}] real visitor: the page does not cancel the Buy navigation (only the test hook does) ({prevented})")
                check(note is None, f"[{name} qa={qa}] real visitor: no QA notice")
            dl = pg.evaluate("() => (window.dataLayer||[]).map(a => Array.prototype.slice.call(a))")
            sets = [i for i, e in enumerate(dl) if e[0] == "set" and isinstance(e[1], dict) and "client_reference_id" in e[1]]
            evi = [i for i, e in enumerate(dl) if e[0] == "event" and e[1] in ("buy_click", "begin_checkout")]
            ref = dl[sets[0]][1]["client_reference_id"] if sets else None
            check(len(sets) == 1 and ref == (m.group(1) if m else None), f"[{name} qa={qa}] gtag set client_reference_id fires once, with the same id")
            check(len(evi) == 0, f"[{name} qa={qa}] fallback does not also push buy_click or begin_checkout to dataLayer")
            evnames = collect_events(list(collect_seen))
            check(evnames.count("buy_click") == 1 and evnames.count("begin_checkout") == 1, f"[{name} qa={qa}] sendBeacon collect fires exactly one buy_click and one begin_checkout ({evnames})")
            hits = list(collect_seen)
            def blob(h):
                return unquote(h["url"] + "&" + (h["body"] or ""))
            bcl = [h for h in hits if "en=buy_click" in blob(h)]
            bc = [h for h in hits if "en=begin_checkout" in blob(h)]
            check(bool(bcl) and (URL[key] in blob(bcl[0])), f"[{name} qa={qa}] fallback buy_click link_url is the plain URL")
            check(bool(bc) and (URL[key].rsplit("/", 1)[1] in blob(bc[0])), f"[{name} qa={qa}] fallback begin_checkout item_id is the plain link id")
            if qa:
                check(all("tt=internal" in h["url"] for h in hits), f"[{name} qa={qa}] collect requests carry tt=internal")
            else:
                check(all("tt=internal" not in h["url"] for h in hits), f"[{name} qa={qa}] collect requests are not marked internal")
            check(all("utm_source=pinterest" in h["url"] or "utm_source%3Dpinterest" in h["url"] for h in hits), f"[{name} qa={qa}] collect dl carries page UTMs")
            has_ga = any(c.get("name") == "_ga" for c in pg.context.cookies())
            check(not has_ga, f"[{name} qa={qa}] no _ga cookie exists at click time")
            cid_buy = collect_cid(bcl[0]) if bcl else None
            cid_co = collect_cid(bc[0]) if bc else None
            check(bool(cid_buy) and cid_buy == cid_co, f"[{name} qa={qa}] both fallback collect hits share one cid ({cid_buy!r} vs {cid_co!r})")
            pg.close()
        ctx.close()
    # Page fixes 1208 S-1: the sample hero button is the free path anchor to #signup, not a Stripe Buy button.
    ctx = b.new_context(viewport={"width": 1280, "height": 800}); ctx.route("**/*", handler)
    pg = ctx.new_page(); pg.goto(BASE + "/paycheck-planner/sample/", wait_until="load")
    hero_btns = pg.evaluate("() => Array.from(document.querySelectorAll('.pp-hero a.pp-btn')).map(a => [a.getAttribute('href'), a.textContent.trim(), a.id])")
    check(hero_btns == [["#signup", "Send me the free sheet", ""]], f"[sample] hero has exactly one button, the free #signup anchor ({hero_btns})")
    check(pg.evaluate("() => document.querySelectorAll('a[href^=\"https://buy.stripe.com/\"], a[href^=\"https://checkout.stripe.com/\"]').length") == 0, "[sample] no Stripe links anywhere on the sample page")
    pg.click('.pp-hero a.pp-btn[href="#signup"]'); pg.wait_for_timeout(400)
    landed = pg.evaluate("() => { var s = document.getElementById('signup'); var r = s ? s.getBoundingClientRect() : null; return {hash: location.hash, top: r ? Math.round(r.top) : null, title: s ? (s.querySelector('h2') || {}).textContent : null}; }")
    check(landed["hash"] == "#signup" and landed["top"] is not None and 0 <= landed["top"] < 200 and (landed["title"] or "").strip() == "Send me the free sheet",
          f"[sample] clicking the hero button lands on the Send me the free sheet signup section ({landed})")
    lower = pg.evaluate("() => Array.from(document.querySelectorAll('a.pp-btn-alt')).map(a => [a.getAttribute('href'), a.textContent.trim()])")
    check(["/paycheck-planner/", "See the Paycheck Planner"] in lower, f"[sample] lower Want the full year link to the product page is kept ({lower})")
    pg.close(); ctx.close()
    # When the gtag library is already present, use the original gtag path only (no collect sendBeacon, no duplicates).
    ctx = b.new_context(viewport={"width": 1280, "height": 800}); ctx.route("**/*", handler)
    q = "?utm_source=pinterest&utm_medium=social&utm_campaign=pp-test&cdk_qa=1"
    pg = ctx.new_page(); pg.goto(BASE + "/paycheck-planner/" + q, wait_until="load")
    pg.evaluate("() => { window.google_tag_data = window.google_tag_data || {}; }")
    pg.evaluate(HOOK)
    collect_seen.clear()
    pg.click("#pp-buy-planner"); pg.wait_for_timeout(200)
    dl = pg.evaluate("() => (window.dataLayer||[]).map(a => Array.prototype.slice.call(a))")
    evi = [e for e in dl if e and e[0] == "event" and e[1] in ("buy_click", "begin_checkout")]
    evnames = collect_events(list(collect_seen))
    check(sum(1 for e in evi if e[1] == "buy_click") == 1 and sum(1 for e in evi if e[1] == "begin_checkout") == 1, "ready path pushes exactly one buy_click and one begin_checkout to gtag/dataLayer")
    check("buy_click" not in evnames and "begin_checkout" not in evnames, "ready path does not also sendBeacon collect for those events")
    bcl = [e for e in evi if e[1] == "buy_click"]
    bc = [e for e in evi if e[1] == "begin_checkout"]
    check(bool(bcl) and bcl[0][2].get("link_url") == URL["planner"], "ready path buy_click link_url is the plain URL")
    check(bool(bc) and bc[0][2].get("items", [{}])[0].get("item_id") == URL["planner"].rsplit("/", 1)[1], "ready path begin_checkout item_id is the plain link id")
    pg.close(); ctx.close()
    # second click on same page view reuses the id; internal links never rewritten
    ctx = b.new_context(viewport={"width": 1280, "height": 800}); ctx.route("**/*", handler)
    pg = ctx.new_page(); pg.goto(BASE + "/paycheck-planner/?utm_source=x", wait_until="load")
    internal = pg.evaluate("() => Array.from(document.querySelectorAll('a[href^=\"/\"]')).map(a => a.getAttribute('href'))")
    check(all("utm_" not in h and "client_reference_id" not in h for h in internal), "internal links carry no UTM or client_reference_id after load")
    pg.evaluate(HOOK); pg.click("#pp-buy-planner"); pg.wait_for_timeout(200); pg.click("#pp-buy-bundle"); pg.wait_for_timeout(200)
    ids = [re.search(r"client_reference_id=([^&]+)", u).group(1) for u in pg.evaluate("() => window.__clicks")]
    check(len(ids) == 2 and ids[0] == ids[1], "one opaque id per page view across both Buy buttons")
    # Page demo loop on /paycheck-planner/: attributes, below the hero, Buy above the fold, lazy attach, reduced motion.
    DEMO_SRC = "/paycheck-planner/assets/page-paycheck-planner-demo.mp4"
    DEMO_POSTER = "/paycheck-planner/assets/page-paycheck-planner-demo-poster-light.webp"
    DEMO_ARIA = (
        "Silent loop of the Paycheck Planner with sample numbers. "
        "Settings shows usual take-home pay entered. "
        "The Paycheck Plan then shows what is left. "
        "A phone bill is added, and what is left on the second paycheck updates from $1,406.60 to $1,321.60. "
        "The second paycheck includes a $200 one-time column."
    )
    STATE = """() => {
      const v = document.getElementById('pp-page-demo-video');
      const hero = document.querySelector('.pp-hero img');
      // Phone first-screen fix 1216: on phones the Buy above the fold is the new first-screen button; fall back to the hero button when it is hidden (desktop) or absent.
      let buy = document.getElementById('pp-buy-planner-admatch');
      if (!buy || !buy.getClientRects().length) buy = document.getElementById('pp-buy-planner');
      const nfa = Array.from(document.querySelectorAll('p, dd')).some(el => /not financial, tax or legal advice/i.test(el.textContent || ''));
      const foot = Array.from(document.querySelectorAll('p')).some(el => /budgeting tool, not financial advice/i.test(el.textContent || ''));
      if (!v || !hero || !buy) return {missing: true};
      const vr = v.getBoundingClientRect(), hr = hero.getBoundingClientRect(), br = buy.getBoundingClientRect();
      const near = vr.top < (window.innerHeight + 200) && vr.bottom > -200;
      return {
        autoplay: v.autoplay, muted: v.muted, loop: v.loop, playsInline: v.playsInline,
        preload: v.preload, poster: v.getAttribute('poster'),
        src: v.getAttribute('src'), dataSrc: v.getAttribute('data-src'),
        paused: v.paused, currentTime: v.currentTime,
        videoTop: vr.top, heroBottom: hr.bottom, buyBottom: br.bottom, buyTop: br.top,
        near: near, aria: v.getAttribute('aria-label'), nfa: nfa, foot: foot,
        pe: window.getComputedStyle(v).pointerEvents
      };
    }"""
    ctx = b.new_context(viewport={"width": 375, "height": 812}); ctx.route("**/*", handler)
    pg = ctx.new_page(); pg.goto(BASE + "/paycheck-planner/", wait_until="load"); pg.wait_for_timeout(600)
    st = pg.evaluate(STATE)
    check(not st.get("missing"), "[sales 375] demo video, hero image and Buy button are present")
    check(st.get("muted") and st.get("playsInline") and st.get("preload") == "none" and st.get("poster") == DEMO_POSTER,
          f"[sales 375] video is muted, playsinline, preload=none, webp poster ({st})")
    check(st.get("aria") == DEMO_ARIA, "[sales 375] aria-label is the exact sheet description")
    check(st.get("buyTop") >= 0 and st.get("buyBottom") <= 812, f"[sales 375] Buy stays above the fold ({st.get('buyTop')}, {st.get('buyBottom')})")
    check(st.get("videoTop") > st.get("heroBottom"), f"[sales 375] video sits below the hero image ({st.get('heroBottom')} then {st.get('videoTop')})")
    check(st.get("nfa") and st.get("foot"), "[sales 375] NFA FAQ and footnote are present")
    if st.get("near"):
        check(st.get("src") == DEMO_SRC and st.get("autoplay") and st.get("loop"), f"[sales 375] near viewport so MP4 is attached and stays autoplay loop ({st})")
    else:
        check(st.get("src") is None and st.get("dataSrc") == DEMO_SRC, f"[sales 375] MP4 stays in data-src until near the viewport ({st})")
    if SHOTS: pg.screenshot(path=str(SHOTS / "sales-375-top.png"), full_page=False)
    pg.locator("#pp-page-demo-video").scroll_into_view_if_needed(); pg.wait_for_timeout(800)
    st2 = pg.evaluate(STATE)
    check(st2.get("src") == DEMO_SRC, f"[sales 375] after scrolling to the demo, MP4 is attached ({st2})")
    check(st2.get("muted") and st2.get("autoplay") and st2.get("loop") and st2.get("playsInline"),
          f"[sales 375] after scroll: autoplay muted loop playsinline ({st2})")
    check(st2.get("paused") is False, f"[sales 375] video is playing after it is near the viewport ({st2})")
    if SHOTS: pg.screenshot(path=str(SHOTS / "sales-375-video.png"), full_page=False)
    pg.close(); ctx.close()
    ctx = b.new_context(viewport={"width": 1280, "height": 800}); ctx.route("**/*", handler)
    pg = ctx.new_page(); pg.goto(BASE + "/paycheck-planner/", wait_until="load"); pg.wait_for_timeout(600)
    st = pg.evaluate(STATE)
    check(st.get("buyTop") >= 0 and st.get("buyBottom") <= 800, f"[sales 1280] Buy stays above the fold ({st.get('buyTop')}, {st.get('buyBottom')})")
    check(st.get("videoTop") > st.get("heroBottom"), f"[sales 1280] video sits below the hero image ({st.get('heroBottom')} then {st.get('videoTop')})")
    check(st.get("muted") and st.get("playsInline") and st.get("poster") == DEMO_POSTER, f"[sales 1280] muted playsinline poster ({st})")
    check(st.get("nfa") and st.get("foot"), "[sales 1280] NFA lines are present")
    if SHOTS: pg.screenshot(path=str(SHOTS / "sales-1280-desktop.png"), full_page=False)
    if st.get("near") or st.get("src"):
        check(st.get("src") == DEMO_SRC, f"[sales 1280] MP4 attached when near or in view ({st})")
    pg.locator("#pp-page-demo-video").scroll_into_view_if_needed(); pg.wait_for_timeout(800)
    st2 = pg.evaluate(STATE)
    check(st2.get("src") == DEMO_SRC and st2.get("paused") is False, f"[sales 1280] video plays after it is in view ({st2})")
    pg.close(); ctx.close()
    ctx = b.new_context(viewport={"width": 375, "height": 812}, reduced_motion="reduce"); ctx.route("**/*", handler)
    pg = ctx.new_page(); pg.goto(BASE + "/paycheck-planner/", wait_until="load"); pg.wait_for_timeout(600)
    pg.locator("#pp-page-demo-video").scroll_into_view_if_needed(); pg.wait_for_timeout(800)
    st = pg.evaluate(STATE)
    check((not st.get("autoplay")) and (not st.get("loop")) and st.get("paused") and st.get("currentTime") == 0,
          f"[sales 375 reduced-motion] no autoplay, no loop, paused at 0 ({st})")
    check(st.get("src") is None, f"[sales 375 reduced-motion] MP4 is never attached; poster only ({st})")
    check(st.get("pe") == "none", f"[sales 375 reduced-motion] CSS pointer-events is none ({st})")
    if SHOTS: pg.screenshot(path=str(SHOTS / "sales-375-reduced-motion.png"), full_page=False)
    pg.close(); ctx.close()
    b.close()
check(len(stripe_seen) == 0, "no request to buy.stripe.com or checkout.stripe.com was attempted at all")
check(not any("stripe" in u for u in other), "no other Stripe request")
print(f"Stripe request attempts: {len(stripe_seen)}; other aborted external requests: {len(other)}")
print("ALL BROWSER CHECKS PASSED" if not fails else f"FAILED {len(fails)}")
sys.exit(1 if fails else 0)
