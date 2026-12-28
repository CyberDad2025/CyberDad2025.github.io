#!/usr/bin/env python3
"""Pins for the live Family of Four Weekly Budget sales page (/family-of-four-weekly-budget/).

The page is indexable and in sitemap.xml, with no DRAFT bar, both Payment Link hrefs, the
refund / US-and-Canada / delivery lines, a #free-sample section with the official JFGPpm
MailerLite embed, the Week 1 sample PDF, a GA4 sign_up hook, and no price in any meta tag.

Run: python3 tests/check_family_of_four_weekly_budget.py
If a built site is available (COPY_FIX_SITE, default /tmp/cdk-copy-site) the built files are checked too.
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "family-of-four-weekly-budget" / "index.html"
CSS = ROOT / "family-of-four-weekly-budget" / "assets" / "family-of-four-weekly-budget.css"
JS = ROOT / "family-of-four-weekly-budget" / "assets" / "family-of-four-weekly-budget.js"
EMBED = ROOT / "_includes" / "family-of-four-ml-embed.html"
PDF = ROOT / "assets" / "samples" / "family-of-four-week1-sample.pdf"
ASSETS = ROOT / "family-of-four-weekly-budget" / "assets"
SITE = Path(os.environ.get("COPY_FIX_SITE", "/tmp/cdk-copy-site"))
BUY_HREF = "https://buy.stripe.com/8x2fZg262biw36l4nZds40m"
BUNDLE_HREF = "https://buy.stripe.com/28E6oGeSO0DScGV8Efds40n"
PDF_SHA = "752ebadeb0234f0913848eb4c40c237fd0df72a476b6bdd98608586477bef79c"
FORM_SLUG = "JFGPpm"
FORM_ID = "205748408329176553"
GONE_TOKENS = ["STRIPE_LINK_PENDING", "STRIPE_BUNDLE_LINK_PENDING", "BUNDLE_PRICE_PENDING",
                "[PENDING", "PENDING RUEL", "PLACEHOLDER", "mailerlite-form-placeholder", "id=\"fq-email\"",
                "DRAFT FOR REVIEW", "delivery method to be confirmed"]
REFUND_POLICY_LINK = ' <a href="/paycheck-planner/refund/">See the refund policy</a>.'
REFUND_A = ("Family of Four Weekly Budget is a digital product. You may request a full refund for any reason "
            "within 7 days of your purchase date. Email "
            '<a href="mailto:ruel@getcyberdadkit.com">ruel@getcyberdadkit.com</a> '
            "with the email address used for purchase and your order reference. Never send card details. "
            "Refunds are returned to the original payment method. No physical return is required. "
            "This policy applies only to Family of Four Weekly Budget and does not limit your statutory rights.")
REFUND_B = ("Paycheck Planner + Family of Four Weekly Budget Bundle is a digital product. You may request a full "
            "refund for any reason within 7 days of your purchase date. Email "
            '<a href="mailto:ruel@getcyberdadkit.com">ruel@getcyberdadkit.com</a> '
            "with the email address used for purchase and your order reference. Never send card details. "
            "Refunds are returned to the original payment method. No physical return is required. "
            "This policy applies only to Paycheck Planner + Family of Four Weekly Budget Bundle and does not limit "
            "your statutory rights.")
REFUND_C = "Requests made more than 7 days after purchase are reviewed case by case."
OLD_REFUND_LINE = ("Full refund within 7 days of purchase. Email "
                   '<a href="mailto:ruel@getcyberdadkit.com">ruel@getcyberdadkit.com</a> '
                   "with the email you used at checkout.")
# Paragraph A with the refund policy link, used in the hero and the FAQ "Refunds?" (M-S70 draft).
REFUND_LINE = REFUND_A + REFUND_POLICY_LINK
FOOTER_REFUND_PLANNER = '<a href="/paycheck-planner/refund/">Refund</a>'
DELIVERY_LINE = "Instant access after payment: your download links appear on the confirmation page."
OLD_DELIVERY_LINE = "After payment, your files are emailed to the address you used at checkout."
WHO_CAN_BUY = "It is available to customers located in the United States and Canada."
BANNER_LINE = '<div class="banner"><p><strong>Available to customers located in the United States and Canada.</strong> Digital download only; nothing is shipped. PDF for US Letter paper.</p></div>'
HERO_US_CANADA = '<p class="price"><strong>$4.99</strong> one payment. No subscription.</p>\n<p class="small">US and Canada customers only.</p>'
META_US_CANADA = "Digital download, US and Canada customers only."
EMAIL = "ruel@getcyberdadkit.com"
SIGN_UP = "send('sign_up', { method: 'mailerlite_embed', content_id: 'fof-week1-sample', transport_type: 'beacon' })"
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
    GA, Stripe and Netlify functions are aborted. MailerLite asset loads are allowed. The form is never submitted."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("note playwright not available, width checks skipped")
        return
    types = {".html": "text/html", ".css": "text/css", ".png": "image/png", ".js": "application/javascript",
             ".xml": "application/xml", ".pdf": "application/pdf", ".webp": "image/webp", ".svg": "image/svg+xml"}
    bad: list[str] = []

    def handler(route) -> None:
        url = route.request.url
        if "stripe.com" in url or "/.netlify/functions" in url:
            bad.append(url)
            return route.abort()
        if any(h in url for h in ("googletagmanager.com", "google-analytics.com", "analytics.google.com")):
            return route.abort()
        if url.startswith("https://getcyberdadkit.com/"):
            rel = url.split("https://getcyberdadkit.com/", 1)[1].split("?")[0].split("#")[0]
            f = SITE / rel
            if f.is_dir():
                f = f / "index.html"
            if f.is_file():
                return route.fulfill(status=200, content_type=types.get(f.suffix, "application/octet-stream"), body=f.read_bytes())
            return route.fulfill(status=404, body="nf")
        host = ""
        try:
            host = url.split("/")[2].lower()
        except Exception:
            pass
        if host.endswith("mailerlite.com") or host.endswith("mlcdn.com") or "recaptcha" in url:
            return route.continue_()
        return route.abort()

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (375, 390, 1280):
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.route("**/*", handler)
            page.goto("https://getcyberdadkit.com/family-of-four-weekly-budget/")
            page.wait_for_timeout(300)
            page.evaluate("var e=document.getElementById('free-sample'); if(e) e.scrollIntoView();")
            # Let the lazy loader fetch MailerLite assets. Never fill or submit the form.
            page.wait_for_timeout(2500)
            sw = page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
            check(sw <= width, f"no horizontal scroll at {width}px (scrollWidth {sw})")
            for bid in ("fq-buy", "fq-buy-bundle"):
                box = page.evaluate("(id)=>{const e=document.getElementById(id);const r=e.getBoundingClientRect();return [r.left,r.right,e.scrollWidth>e.clientWidth+1]}", bid)
                check(box[0] >= 0 and box[1] <= width and not box[2], f"{bid} sits inside the viewport and is not clipped at {width}px")
            state = page.evaluate("""() => {
              const sec = document.getElementById('free-sample');
              const box = sec && sec.querySelector('.ml-embedded');
              const r = box ? box.getBoundingClientRect() : null;
              return {
                hasSec: !!sec,
                slug: box ? box.getAttribute('data-form') : null,
                boxRight: r ? r.right : 0,
                noDraft: !document.querySelector('.draft'),
                noPlaceholder: !document.getElementById('fq-email') && !document.getElementById('mailerlite-form-placeholder')
              };
            }""")
            check(state["hasSec"] and state["slug"] == FORM_SLUG and state["noDraft"] and state["noPlaceholder"],
                  f"sample section with JFGPpm box is rendered, no draft or placeholder, at {width}px")
            check(state["boxRight"] <= width, f"MailerLite box fits inside {width}px (right {state['boxRight']})")
            imgs = page.evaluate("[...document.querySelectorAll('.fwb img')].map(i=>i.getBoundingClientRect().right)")
            check(len(imgs) == 3 and all(r <= width for r in imgs), f"3 preview images fit inside {width}px")
            page.close()
        browser.close()
    check(not bad, "no Stripe or Netlify function request during the width checks")


def main() -> int:
    src = PAGE.read_text(encoding="utf-8") if PAGE.is_file() else ""
    fm = front_matter(src)
    embed = EMBED.read_text(encoding="utf-8") if EMBED.is_file() else ""
    js = JS.read_text(encoding="utf-8") if JS.is_file() else ""
    check(PAGE.is_file(), "family-of-four-weekly-budget/index.html exists")
    check(fm.get("layout") == "default", "page uses the site layout (GA4 include, site footer)")
    check("noindex" not in fm or fm.get("noindex") in ("false", ""), "front matter does not set noindex")
    check(fm.get("sitemap") == "true", "front matter sitemap: true")
    check(fm.get("no_ads") == "true", "front matter no_ads: true")
    check('<div class="draft">' not in src and "DRAFT FOR REVIEW" not in src, "no red DRAFT bar")
    check('id="free-sample"' in src and 'href="/family-of-four-weekly-budget/#free-sample">Free sample</a>' in src
          and 'href="#free-sample">Try the free Week 1 sample</a>' in src,
          "free-sample section, nav link and trust-bar link are present")
    check('{% include family-of-four-ml-embed.html lazy=true %}' in src
          and src.count("family-of-four-ml-embed.html") == 1,
          "page includes the JFGPpm embed once, lazy-loaded")
    check(f'data-fwb-form-id="{FORM_ID}"' in src, "section carries the MailerLite form id for the success hook")
    check(EMBED.is_file() and f'data-form="{FORM_SLUG}"' in embed and embed.count('class="ml-embedded"') == 1,
          "shared embed is one ml-embedded box with data-form=JFGPpm")
    check("assets.mailerlite.com/js/universal.js" in embed and "window.cdkLoadMl" in embed
          and "ml('account','1632878')" in embed and "IntersectionObserver" in embed
          and "rootMargin:'200px 0px'" in embed,
          "embed uses the official universal.js loader, cdkLoadMl, account 1632878 and the planner lazy pattern")
    box_at = embed.find('class="ml-embedded"')
    lazy_at = embed.find("document.querySelector('#free-sample .ml-embedded')")
    check(box_at != -1 and lazy_at != -1 and box_at < lazy_at,
          "lazy loader looks up .ml-embedded only after the box is in the markup")
    check(JS.is_file() and SIGN_UP in js, "page JS fires sign_up with method mailerlite_embed and content_id fof-week1-sample")
    check("ml_webform_success_" in js and ".ml-form-successBody, .row-success" in js and "MutationObserver" in js
          and "cdk_qa" in js,
          "page JS uses the planner success hook, success-body observer, and honors cdk_qa")
    check('<script src="/family-of-four-weekly-budget/assets/family-of-four-weekly-budget.js" defer></script>' in src
          and "googletagmanager" not in src,
          "page loads its own sign_up script only; GA tag still comes from the layout include")
    check(PDF.is_file() and hashlib.sha256(PDF.read_bytes()).hexdigest() == PDF_SHA,
          "Week 1 sample PDF is at /assets/samples/family-of-four-week1-sample.pdf with the expected sha256")
    check(f'<p class="refund">{REFUND_LINE}</p>' in src, "hero carries refund paragraph A with the /paycheck-planner/refund/ link")
    check(f'<details><summary>Refunds?</summary><p>{REFUND_LINE}</p><p>{REFUND_B}</p><p>{REFUND_C}</p></details>' in src,
          "FAQ Refunds? carries A (with link), then B, then C")
    check(f'<p class="small">{REFUND_B}</p>' in src, "$17.99 bundle section carries refund paragraph B")
    check(OLD_REFUND_LINE not in src, "old short refund line is gone")
    check(front_matter(src).get("cd_footer") == "true"
          and front_matter(src).get("cd_footer_include") == "paycheck-planner-footer.html",
          "page uses the layout's page-level footer override with the planner footer")
    check(DELIVERY_LINE in src, "delivery line says download links appear on the confirmation page")
    check(OLD_DELIVERY_LINE not in src, "emailed-files delivery line is gone")
    check("/refund-policy/" not in src, "page source does not link to /refund-policy/")
    check(f"<p>{WHO_CAN_BUY}</p>" in src, "Who can buy it FAQ is US and Canada")
    check(BANNER_LINE in src, "top banner says available to customers located in the United States and Canada")
    check(HERO_US_CANADA in src, "US and Canada customers only sits directly under the $4.99 price line")
    check(META_US_CANADA in front_matter(src).get("description", ""), "meta description says US and Canada customers only")
    other_ruel = [m.group(0) for m in re.finditer(r".{0,40}ruel.{0,40}", src, re.I) if EMAIL not in m.group(0).lower()]
    check(not other_ruel, "no Ruel or RUEL text except the support email " + (str(other_ruel[:3]) if other_ruel else ""))
    check(f'id="fq-buy" href="{BUY_HREF}"' in src, "Buy href is the exact $4.99 Payment Link")
    check(f'id="fq-buy-bundle" href="{BUNDLE_HREF}"' in src, "bundle href is the exact bundle Payment Link")
    check(sorted(re.findall(r"https://buy\.stripe\.com/[A-Za-z0-9]+", src)) == sorted([BUY_HREF, BUNDLE_HREF]), "the page has exactly those two Stripe links and no other")
    check(re.search(r'<a class="btn" id="fq-buy"[^>]*>Get the Family of Four Weekly Budget, \$4\.99</a>', src) is not None, "Buy button label shows $4.99")
    check('<p class="price"><strong>$4.99</strong> one payment.' in src and 'data-price="4.99"' in src, "price line and data-price are $4.99")
    check('<p class="price"><strong>$17.99</strong> for both, one payment.' in src, "bundle price line shows $17.99")
    check('<p class="price"><strong>$17.99</strong> for both, one payment. <span class="small">Buying them separately is $4.99 plus the current Paycheck Planner price.</span></p>\n<p class="small">US and Canada customers only.</p>' in src, "US and Canada customers only sits directly under the bundle price line")
    check(re.search(r'<a class="btn" id="fq-buy-bundle"[^>]*>Get both for \$17\.99</a>', src) is not None, "bundle button label is 'Get both for $17.99'")
    sample = src.split('id="free-sample"', 1)[-1].split("</section>", 1)[0] if 'id="free-sample"' in src else ""
    check('<h2 id="free-sample-title">Try Week 1 free.</h2>' in src, "section heading is Try Week 1 free.")
    check('href="#free-sample">Try the free Week 1 sample</a>' in src, "trust bar says Try the free Week 1 sample.")
    check("Get a free Week 1 sample:" not in src and "See how it works before you buy." not in src,
          "duplicated offer blurb above the MailerLite form is gone")
    check("The sample includes a sources page." in sample and 'href="/privacy/"' in sample,
          "sample section keeps the sources page line and the privacy policy link")
    check(not re.search(r"\$\d|4\.99|17\.99|price", sample, re.I), "sample section has no prices")
    for t in GONE_TOKENS:
        check(t not in src, f"no remaining {t} token in the page")
    check("checkout.stripe.com" not in src, "no checkout.stripe.com URL in the page (hrefs are read from the file only, never requested)")
    check(not re.search(r"\bguarantee\b", src + js + embed, re.I), "no 'guarantee' in the page, its JS or the embed")
    css_src = CSS.read_text(encoding="utf-8")
    comments = re.findall(r"<!--.*?-->|\{%-?\s*comment\s*-?%\}.*?\{%-?\s*endcomment\s*-?%\}|/\*.*?\*/", src + css_src, re.S)
    check(not [c for c in comments if re.search(r"ruel", c, re.I)], "no HTML, Liquid or CSS comment in the page or its CSS mentions Ruel")
    check(not comments, "no draft-note comments left in the page or its CSS")
    check(not re.search(r"[\u2014\u2013]", src + css_src + js + embed), "no em or en dash in the page, CSS, JS or embed")
    for name in ("preview-budget-page.png", "preview-week1-dinners.png", "preview-week1-grocery-list.png"):
        check((ASSETS / name).is_file() and f"/family-of-four-weekly-budget/assets/{name}" in src, f"asset present and linked: {name}")

    nav_files = [ROOT / "_includes" / n for n in ("home-header.html", "site-footer.html")] + [ROOT / "_layouts" / "default.html"]
    nav_text = "".join(f.read_text(encoding="utf-8") for f in nav_files if f.is_file())
    check("family-of-four-weekly-budget" not in nav_text, "not linked from the site header, footer or layout")
    sitemap_src = (ROOT / "sitemap.xml").read_text(encoding="utf-8") if (ROOT / "sitemap.xml").is_file() else ""
    check("{% for page in site.pages %}" in sitemap_src, "sitemap.xml source is still a Liquid template over site.pages")

    built = SITE / "family-of-four-weekly-budget" / "index.html"
    if built.is_file():
        html = built.read_text(encoding="utf-8")
        head = html.split("</head>")[0]
        check(re.search(r'<meta name="robots" content="noindex"', head) is None, "built page has no noindex robots meta")
        check("G-5B1LNCPB56" in head, "built page head has the site GA4 include")
        check("adsbygoogle" not in html, "built page loads no AdSense")
        metas = "\n".join(re.findall(r"<meta [^>]*>", head))
        og = "\n".join(re.findall(r'<meta[^>]+(?:property|name)="og:[^"]+"[^>]*>', head, re.I))
        check(not re.search(r"price|\$\d|4\.99", metas, re.I), "no price in any meta tag")
        check(not re.search(r"price|\$\d|4\.99", og, re.I), "no price in any og tag")
        check(re.search(r'<link rel="canonical" href="https://getcyberdadkit.com/family-of-four-weekly-budget/"', head) is not None, "canonical is the new path")
        check(BUY_HREF in html and BUNDLE_HREF in html, "built page carries both Payment Link hrefs")
        for t in GONE_TOKENS:
            check(t not in html, f"built page has no {t} token")
        check(html.count(REFUND_LINE) == 2, "built page has refund paragraph A with its link twice (hero and FAQ)")
        check(DELIVERY_LINE in html and WHO_CAN_BUY in html, "built page has the delivery line and US-and-Canada FAQ")
        check('<p class="small">US and Canada customers only.</p>' in html, "built page has US and Canada customers only under the bundle price")
        # The site footer (sitewide, unchanged) still has a Refund link to /refund-policy/. The page body must not.
        body = html.split("<div class=\"fwb\">", 1)[-1].split('<footer', 1)[0]
        check("/refund-policy/" not in body, "page body has no /refund-policy/ link")
        footers = re.findall(r'<footer class="cd-site-footer".*?</footer>', html, re.S)
        check(len(footers) == 1, f"built page has exactly one site footer ({len(footers)})")
        foot = footers[0] if footers else ""
        check(FOOTER_REFUND_PLANNER in foot and "/refund-policy/" not in foot,
              "footer Refund link on this page points at /paycheck-planner/refund/, not /refund-policy/")
        check(OLD_DELIVERY_LINE not in html, "built page no longer has the emailed-files delivery line")
        check(html.count(f'data-form="{FORM_SLUG}"') == 1 and html.count('class="ml-embedded"') == 1,
              "built page has exactly one JFGPpm MailerLite box")
        check("assets.mailerlite.com/js/universal.js" in html and "window.cdkLoadMl" in html
              and "IntersectionObserver" in html, "built page has the official lazy MailerLite loader")
        check(f'data-fwb-form-id="{FORM_ID}"' in html
              and "/family-of-four-weekly-budget/assets/family-of-four-weekly-budget.js" in html,
              "built page has the form id and the sign_up script")
        built_pdf = SITE / "assets" / "samples" / "family-of-four-week1-sample.pdf"
        check(built_pdf.is_file() and hashlib.sha256(built_pdf.read_bytes()).hexdigest() == PDF_SHA,
              "built site serves the Week 1 sample PDF with the expected sha256")
        check(not [c for c in re.findall(r"<!--.*?-->", html, re.S) if re.search(r"ruel", c, re.I)], "built page has no comment that mentions Ruel")
        check(not re.search(r"[\u2014\u2013]", html), "built page has no em or en dash")
        check(not re.search(r"\bguarantee\b", html, re.I), "built page has no 'guarantee'")
        sm = SITE / "sitemap.xml"
        sm_text = sm.read_text(encoding="utf-8") if sm.is_file() else ""
        check(sm.is_file() and "https://getcyberdadkit.com/family-of-four-weekly-budget/" in sm_text, "built sitemap.xml lists the page")
        # Only the planner call to action box (_includes/planner-cta.html) on four seasonal pages may link here.
        # tests/check_planner_cta_seasonal.py asserts that link is inside that box on those pages.
        cta_pages = {"holiday/index.html", "planner/2027/index.html", "journal/2027/index.html", "screen-free/index.html"}
        # The payday budget selector (/which-budget/) routes visitors to the Family of Four page, so it may link here too.
        # The /paycheck-budget-template/ SEO page lists the Family of Four Weekly Budget under Related guides.
        link_pages = cta_pages | {"which-budget/index.html", "paycheck-budget-template/index.html"}
        linked = [str(f.relative_to(SITE)) for f in SITE.rglob("*.html") if f != built and str(f.relative_to(SITE)) not in link_pages and "/family-of-four-weekly-budget/" in f.read_text(encoding="utf-8", errors="ignore")]
        check(not linked, "no built page links to /family-of-four-weekly-budget/ except the planner box pages " + (str(linked[:5]) if linked else ""))
        for rel in sorted(cta_pages):
            page_html = (SITE / rel).read_text(encoding="utf-8", errors="ignore")
            outside = re.sub(r'<section\b[^>]*\bid="planner-cta".*?</section>', "", page_html, flags=re.S)
            check("/family-of-four-weekly-budget/" not in outside, f"{rel} links to the Family of Four page only inside the planner box")
    else:
        print("note built page not found at", built, "(source checks only)")
    if built.is_file():
        check_widths(built)
    print("\n%d failed" % len(failed) if failed else "\nall passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
