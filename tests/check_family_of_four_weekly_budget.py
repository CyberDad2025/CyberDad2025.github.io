#!/usr/bin/env python3
"""Pins for the DRAFT Family of Four Weekly Budget sales page (/family-of-four-weekly-budget/).

The page is a draft for Ruel's review: noindex, left out of sitemap.xml and the nav, every placeholder
still in place, and no price in any meta tag. Before it goes live, this test is updated together with the page.

Run: python3 tests/check_family_of_four_weekly_budget.py
If a built site is available (COPY_FIX_SITE, default /tmp/cdk-copy-site) the built files are checked too.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "family-of-four-weekly-budget" / "index.html"
CSS = ROOT / "family-of-four-weekly-budget" / "assets" / "family-of-four-weekly-budget.css"
ASSETS = ROOT / "family-of-four-weekly-budget" / "assets"
SITE = Path(os.environ.get("COPY_FIX_SITE", "/tmp/cdk-copy-site"))
BUY_HREF = "https://buy.stripe.com/8x2fZg262biw36l4nZds40m"
BUNDLE_HREF = "https://buy.stripe.com/28E6oGeSO0DScGV8Efds40n"
# Still placeholders on purpose (Ruel's refund wording, the existing MailerLite form). Not touched by the link and price fill.
PLACEHOLDERS = ['id="mailerlite-form-placeholder"', "[PLACEHOLDER: embed the existing MailerLite sign-up form here.",
                "[PENDING RUEL: refund wording.", "[PENDING RUEL: confirm refund wording before publishing.]",
                "[PENDING RUEL: the Paycheck Planner is limited to customers in the United States and Canada."]
GONE_TOKENS = ["STRIPE_LINK_PENDING", "STRIPE_BUNDLE_LINK_PENDING", "BUNDLE_PRICE_PENDING"]
failed: list[str] = []


def check(ok: bool, msg: str) -> None:
    print(("ok  " if ok else "FAIL") + " " + msg)
    if not ok:
        failed.append(msg)


def front_matter(text: str) -> dict[str, str]:
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    fm: dict[str, str] = {}
    for line in (m.group(1) if m else "").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    return fm


def check_widths(built: Path) -> None:
    """Phone and desktop width checks in headless Chromium against the built site (skipped if Playwright is missing).
    GA, AdSense and every other external host are aborted; any Stripe or Netlify function request is recorded and fails the check."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("note playwright not available, width checks skipped")
        return
    types = {".html": "text/html", ".css": "text/css", ".png": "image/png", ".js": "application/javascript", ".xml": "application/xml"}
    bad: list[str] = []

    def handler(route) -> None:
        url = route.request.url
        if "stripe.com" in url or "/.netlify/functions" in url:
            bad.append(url)
            return route.abort()
        if not url.startswith("https://getcyberdadkit.com/"):
            return route.abort()
        rel = url.split("https://getcyberdadkit.com/", 1)[1].split("?")[0].split("#")[0]
        f = SITE / rel
        if f.is_dir():
            f = f / "index.html"
        if f.is_file():
            return route.fulfill(status=200, content_type=types.get(f.suffix, "application/octet-stream"), body=f.read_bytes())
        return route.fulfill(status=404, body="nf")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (375, 390, 1280):
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.route("**/*", handler)
            page.goto("https://getcyberdadkit.com/family-of-four-weekly-budget/")
            page.wait_for_timeout(300)
            sw = page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
            check(sw <= width, f"no horizontal scroll at {width}px (scrollWidth {sw})")
            for bid in ("fq-buy", "fq-buy-bundle"):
                box = page.evaluate("(id)=>{const e=document.getElementById(id);const r=e.getBoundingClientRect();return [r.left,r.right,e.scrollWidth>e.clientWidth+1]}", bid)
                check(box[0] >= 0 and box[1] <= width and not box[2], f"{bid} sits inside the viewport and is not clipped at {width}px")
            form = page.evaluate("(()=>{const e=document.getElementById('fq-email');const b=document.querySelector('#free-sample button');return [e.getBoundingClientRect().right,b.getBoundingClientRect().right,e.disabled,b.disabled]})()")
            check(form[0] <= width and form[1] <= width and form[2] and form[3], f"sample box intact (disabled input and button inside the viewport) at {width}px")
            imgs = page.evaluate("[...document.querySelectorAll('.fwb img')].map(i=>i.getBoundingClientRect().right)")
            check(len(imgs) == 3 and all(r <= width for r in imgs), f"3 preview images fit inside {width}px")
            page.close()
        browser.close()
    check(not bad, "no Stripe or Netlify function request during the width checks")


def main() -> int:
    src = PAGE.read_text(encoding="utf-8") if PAGE.is_file() else ""
    fm = front_matter(src)
    check(PAGE.is_file(), "family-of-four-weekly-budget/index.html exists")
    check(fm.get("layout") == "default", "page uses the site layout (GA4 include, site footer)")
    check(fm.get("noindex") == "true", "front matter noindex: true")
    check(fm.get("sitemap") == "false", "front matter sitemap: false")
    check(fm.get("no_ads") == "true", "front matter no_ads: true (no AdSense on a draft)")
    check('<div class="draft">DRAFT FOR REVIEW ONLY.' in src, "red DRAFT bar present")
    for p in PLACEHOLDERS:
        check(p in src, f"placeholder kept: {p}")
    check(f'id="fq-buy" href="{BUY_HREF}"' in src, "Buy href is the exact $4.99 Payment Link")
    check(f'id="fq-buy-bundle" href="{BUNDLE_HREF}"' in src, "bundle href is the exact bundle Payment Link")
    check(sorted(re.findall(r"https://buy\.stripe\.com/[A-Za-z0-9]+", src)) == sorted([BUY_HREF, BUNDLE_HREF]), "the page has exactly those two Stripe links and no other")
    check(re.search(r'<a class="btn" id="fq-buy"[^>]*>Get the Family of Four Weekly Budget, \$4\.99</a>', src) is not None, "Buy button label shows $4.99")
    check('<p class="price"><strong>$4.99</strong> one payment.' in src and 'data-price="4.99"' in src, "price line and data-price are $4.99")
    check('<p class="price"><strong>$17.99</strong> for both, one payment.' in src, "bundle price line shows $17.99")
    check(re.search(r'<a class="btn" id="fq-buy-bundle"[^>]*>Get both for \$17\.99</a>', src) is not None, "bundle button label is 'Get both for $17.99'")
    for t in GONE_TOKENS:
        check(t not in src, f"no remaining {t} token in the page")
    check(re.search(r'<input id="fq-email" type="email" disabled', src) is not None, "MailerLite sample box input is disabled")
    check("checkout.stripe.com" not in src, "no checkout.stripe.com URL in the page (hrefs are read from the file only, never requested)")
    css_src = CSS.read_text(encoding="utf-8")
    comments = re.findall(r"<!--.*?-->|\{%-?\s*comment\s*-?%\}.*?\{%-?\s*endcomment\s*-?%\}|/\*.*?\*/", src + css_src, re.S)
    check(not [c for c in comments if re.search(r"ruel", c, re.I)], "no HTML, Liquid or CSS comment in the page or its CSS mentions Ruel")
    check(not comments, "no draft-note comments left in the page or its CSS")
    check("<script" not in src and "googletagmanager" not in src, "no own scripts or GA tag (comes from the layout include)")
    check(not re.search(r"[\u2014\u2013]", src + CSS.read_text(encoding="utf-8")), "no em or en dash in the page or its CSS")
    for name in ("preview-budget-page.png", "preview-week1-dinners.png", "preview-week1-grocery-list.png"):
        check((ASSETS / name).is_file() and f"/family-of-four-weekly-budget/assets/{name}" in src, f"asset present and linked: {name}")

    nav_files = [ROOT / "_includes" / n for n in ("home-header.html", "site-footer.html")] + [ROOT / "_layouts" / "default.html"]
    nav_text = "".join(f.read_text(encoding="utf-8") for f in nav_files if f.is_file())
    check("family-of-four-weekly-budget" not in nav_text, "not linked from the site header, footer or layout")
    sitemap_src = (ROOT / "sitemap.xml").read_text(encoding="utf-8") if (ROOT / "sitemap.xml").is_file() else ""
    check("family-of-four-weekly-budget" not in sitemap_src, "sitemap.xml source does not mention it")

    built = SITE / "family-of-four-weekly-budget" / "index.html"
    if built.is_file():
        html = built.read_text(encoding="utf-8")
        head = html.split("</head>")[0]
        check(re.search(r'<meta name="robots" content="noindex"', head) is not None, "built page has a noindex robots meta in the head")
        check("G-5B1LNCPB56" in head, "built page head has the site GA4 include")
        check("adsbygoogle" not in html, "built page loads no AdSense")
        metas = "\n".join(re.findall(r"<meta [^>]*>", head))
        check(not re.search(r"price|\$\d|4\.99", metas, re.I), "no price in any meta tag")
        check(re.search(r'<link rel="canonical" href="https://getcyberdadkit.com/family-of-four-weekly-budget/"', head) is not None, "canonical is the new path")
        for p in PLACEHOLDERS:
            check(p in html, f"built page keeps placeholder: {p}")
        check(BUY_HREF in html and BUNDLE_HREF in html, "built page carries both Payment Link hrefs")
        for t in GONE_TOKENS:
            check(t not in html, f"built page has no {t} token")
        check(not [c for c in re.findall(r"<!--.*?-->", html, re.S) if re.search(r"ruel", c, re.I)], "built page has no comment that mentions Ruel")
        sm = SITE / "sitemap.xml"
        check(sm.is_file() and "family-of-four-weekly-budget" not in sm.read_text(encoding="utf-8"), "built sitemap.xml has no family-of-four-weekly-budget URL")
        linked = [str(f.relative_to(SITE)) for f in SITE.rglob("*.html") if f != built and "/family-of-four-weekly-budget/" in f.read_text(encoding="utf-8", errors="ignore")]
        check(not linked, "no built page links to /family-of-four-weekly-budget/ " + (str(linked[:5]) if linked else ""))
    else:
        print("note built page not found at", built, "(source checks only)")
    if built.is_file():
        check_widths(built)
    print("\n%d failed" % len(failed) if failed else "\nall passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
