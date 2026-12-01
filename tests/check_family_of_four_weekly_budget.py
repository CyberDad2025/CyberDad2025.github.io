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
PLACEHOLDERS = ["STRIPE_LINK_PENDING_RUEL", "STRIPE_BUNDLE_LINK_PENDING_RUEL", "BUNDLE_PRICE_PENDING_RUEL",
                'id="mailerlite-form-placeholder"', "[PLACEHOLDER: embed the existing MailerLite sign-up form here."]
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
    check(re.search(r'id="fq-buy" href="STRIPE_LINK_PENDING_RUEL"', src) is not None, "Buy href is the placeholder")
    check(re.search(r'id="fq-buy-bundle" href="STRIPE_BUNDLE_LINK_PENDING_RUEL"', src) is not None, "bundle href is the placeholder")
    check(re.search(r'<input id="fq-email" type="email" disabled', src) is not None, "MailerLite sample box input is disabled")
    check("buy.stripe.com" not in src and "checkout.stripe.com" not in src, "no real Stripe link yet")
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
        sm = SITE / "sitemap.xml"
        check(sm.is_file() and "family-of-four-weekly-budget" not in sm.read_text(encoding="utf-8"), "built sitemap.xml has no family-of-four-weekly-budget URL")
        linked = [str(f.relative_to(SITE)) for f in SITE.rglob("*.html") if f != built and "/family-of-four-weekly-budget/" in f.read_text(encoding="utf-8", errors="ignore")]
        check(not linked, "no built page links to /family-of-four-weekly-budget/ " + (str(linked[:5]) if linked else ""))
    else:
        print("note built page not found at", built, "(source checks only)")
    print("\n%d failed" % len(failed) if failed else "\nall passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
