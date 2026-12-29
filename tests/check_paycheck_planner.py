#!/usr/bin/env python3
"""Checks for the Paycheck Planner pages: /paycheck-planner/ (sales), /sample/ (free mini sheet), /bundle/ (upgrade), /refund/.
There are no thank-you pages and no purchase event: the Stripe Payment Links use hosted confirmation (like Gather & Play), which
never returns to this site. Download links appear only in Stripe's confirmation message, never in the repo or on a page.

Placeholders: every value in _data/paycheck_planner.yml that ends in _TODO is a placeholder (today only the two Stripe
Payment Links). That file is the ONLY place a placeholder may live. No paid download link or file exists anywhere in the
repo or on any page.
By default this test PRINTS each one as a FLAG and still passes, so CI stays green while the pages are in review.
Run with --launch before merging: any leftover placeholder then FAILS, and the real values are format-checked.

Run: python3 tests/check_paycheck_planner.py [--launch]
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAUNCH = "--launch" in sys.argv
DATA = ROOT / "_data" / "paycheck_planner.yml"
DIR = ROOT / "paycheck-planner"
PAGES = {
    "sales": DIR / "index.html",
    "sample": DIR / "sample" / "index.html",
    "bundle": DIR / "bundle" / "index.html",
    "refund": DIR / "refund" / "index.html",
}
CSS = DIR / "assets" / "paycheck-planner.css"
JS = DIR / "assets" / "paycheck-planner.js"
GA4 = ROOT / "_includes" / "ga4.html"
FOOTER = ROOT / "_includes" / "paycheck-planner-footer.html"
SITE_FOOTER = ROOT / "_includes" / "site-footer.html"
ADDRESS = "CyberDad Kit LLC, PO Box 940061, Maitland, FL 32794"
US_ONLY = "Available to customers located in the United States and Canada."
REFUND_PLANNER = ('Paycheck Planner is a digital product. You may request a full refund for any reason within 7 days of your purchase date. Email ruel@getcyberdadkit.com with the email address used for purchase and your order reference. Never send card details. Refunds are returned to the original payment method. No physical return is required. This policy applies only to Paycheck Planner and does not limit your statutory rights.')
REFUND_BUNDLE = ('Paycheck Planner Plus Bundle is a digital product. You may request a full refund for any reason within 7 days of your purchase date. Email ruel@getcyberdadkit.com with the email address used for purchase and your order reference. Never send card details. Refunds are returned to the original payment method. No physical return is required. This policy applies only to Paycheck Planner Plus Bundle and does not limit your statutory rights.')
REFUND_TEXT = REFUND_PLANNER + " " + REFUND_BUNDLE
HEADLINE = "Know which bills your next paycheck covers."
PLANNER_PRICE_NOTE = "The price is $19.99, one-time, in USD"
EXCEL_FAQ = "No. It works in Google Sheets with a free Google account, and in Excel. Both versions are included."
HOW_GET = ("Right after you pay, Stripe's hosted confirmation screen shows real links to your Google Sheets copy and the Excel (.xlsx) file. "
           "Plus Bundle purchases also include The January Money Reset PDF. Save those files now. If you need the links again, email ruel@getcyberdadkit.com with the email address you used at checkout.")
STRIPE_PLANNER = "https://buy.stripe.com/bJe28qaCyfyMeP33jVds40j"
STRIPE_BUNDLE = "https://buy.stripe.com/aFacN42620DS5et8Efds40k"
FORBIDDEN_PHRASES = ("exactly", "spending money", "debt-free", "receipt email", "/thanks/", "drive.google.com")

EXPECTED_KEYS = [
    "stripe_url_planner",
    "stripe_url_bundle",
    "mailerlite_form_slug",
    "mailerlite_form_id",
    "price_planner",
    "price_bundle",
    "price_currency",
]
BANNED = {
    "em or en dash": r"[\u2014\u2013]",
    "guarantee": r"guarantee",
    "bare CDK": r"\bCDK\b",
    "age": r"\bages?\b|years?[ -]old|\btoddlers?\b|\bteens?\b|\bgrade\s*\d|\bkindergarten",
    "family or child details": r"\bfamil(?:y|ies)\b|\b(?:kids?|child(?:ren)?|mom|dad|mother|father|wife|husband|son|daughter|siblings?)\b",
    "employer": r"\bemployers?\b|\bmy job\b|\bwhere I work\b",
    "income claim": r"\b(?:earn (?:up to|\$|more)|make money|extra cash|get out of debt|save \$|save up to|get rich|passive income|side hustle)\b",
    "testimonial or review": r"\b(?:testimonials?|reviews?|rated|stars?|customers say|loved by)\b|\u2605",
    "fake urgency or counter": r"\b(?:limited time|hurry|last chance|today only|act now|only \d+ left|selling fast|countdown|ends (?:soon|tonight|today|sunday|monday)|sold \d+|\d+ (?:sold|bought|people))\b",
    "non-US offer": r"\bworldwide\b|\binternational shipping\b|\bships? to\b",
    "shield kit": r"shield kit",
    "other tracker": r"\b(?:fbq|facebook pixel|hotjar|clarity\.ms|tiktok pixel|ttq|pinterest tag|linkedin insight|segment\.com|mixpanel|plausible)\b",
}

# PR #1149 Family of Four refund wording, Dec 10 2026: these exact product names may contain "Family".
# They are removed before the "family or child details" scan; any other family or child wording still fails.
ALLOWED_FAMILY_PRODUCT_NAMES = (
    "Paycheck Planner + Family of Four Weekly Budget Bundle",
    "Family of Four Weekly Budget",
    # Watchdog and Proofreader fix on PR #1149: refund page h1, <title> and og:title.
    "Paycheck Planner and Family of Four refund policy",
)


def strip_allowed_family_product_names(text: str) -> str:
    for phrase in ALLOWED_FAMILY_PRODUCT_NAMES:
        text = text.replace(phrase, " ")
    return text
# Text and background pairs used by paycheck-planner.css (WCAG AA needs 4.5 for normal text).
CONTRAST_PAIRS = [
    ("#1d2939", "#fffdf8"), ("#475467", "#fffdf8"), ("#475467", "#f8f2e4"), ("#14304f", "#fffdf8"), ("#14304f", "#f8f2e4"),
    ("#1f4469", "#fffdf8"), ("#1f4469", "#f8f2e4"), ("#1f4469", "#e7f6ee"), ("#ffffff", "#14304f"), ("#14304f", "#f2c14e"),
    ("#14304f", "#e8ae25"), ("#0b7a4b", "#fffdf8"), ("#0b7a4b", "#e7f6ee"), ("#1d2939", "#e7f6ee"), ("#475467", "#e7f6ee"),
    ("#7a271a", "#fee4e2"),
]
failed: list[str] = []
flags: list[str] = []


def check(ok: bool, msg: str) -> None:
    print(("ok  " if ok else "FAIL") + " " + msg)
    if not ok:
        failed.append(msg)


def lum(h: str) -> float:
    h = h.lstrip("#")
    ch = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    ch = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in ch]
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def contrast(a: str, b: str) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def visible_text(html: str) -> str:
    s = re.sub(r"\{%-?\s*comment.*?endcomment\s*-?%\}", " ", html, flags=re.S)
    s = re.sub(r"<!--.*?-->", " ", s, flags=re.S)
    s = re.sub(r"<script\b.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<style\b.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s)


# ---------- data file and placeholders ----------
data_text = DATA.read_text(encoding="utf-8")
values = dict(re.findall(r'^([a-z_]+):\s*"([^"]*)"\s*$', data_text, re.M))
check(list(values) == EXPECTED_KEYS, f"_data/paycheck_planner.yml has exactly the expected keys ({list(values)})")
placeholders = {k: v for k, v in values.items() if v.endswith("_TODO")}
for k, v in placeholders.items():
    flags.append(f"{k} = {v}")
    print(f"FLAG placeholder: {k} = {v}")
check(not re.search(r"(?:drive|docs)\.(?:google|usercontent)|drive_?link|\.xlsx|\.pdf|/downloads/", data_text, re.I), "data file has no Google Drive URL and no download link")
check(not any(f.is_file() and f.suffix.lower() in (".xlsx", ".pdf", ".zip") for d in (DIR,) for f in d.rglob("*")), "no paid .xlsx, .pdf or .zip file is committed under paycheck-planner/")
for k in ("stripe_url_planner", "stripe_url_bundle"):
    v = values.get(k, "")
    check(v == f"#{k.upper()}_TODO" or re.fullmatch(r"https://buy\.stripe\.com/[A-Za-z0-9]+", v) is not None,
          f"{k} is the placeholder or one https://buy.stripe.com/ Payment Link")
check(values.get("stripe_url_planner") != values.get("stripe_url_bundle"), "planner and bundle Stripe values differ")
check(values.get("stripe_url_planner") == STRIPE_PLANNER, "stripe_url_planner matches the CoS Payment Link")
check(values.get("stripe_url_bundle") == STRIPE_BUNDLE, "stripe_url_bundle matches the CoS Payment Link")
check(values.get("price_planner") == "19.99", "planner offer price is 19.99")
check(values.get("price_bundle") == "39.00" and values.get("price_currency") == "USD", "bundle offer price is 39.00 USD")
check("price_valid_until" not in values and "priceValidUntil" not in "".join(p.read_text(encoding="utf-8") for p in (ROOT / "index.html", DIR / "index.html", DIR / "bundle" / "index.html")), "no expiring offer: no price_valid_until in yml and no priceValidUntil in the home, sales or bundle JSON-LD")
check("receipt email" not in data_text.lower() and "receipt" not in data_text.lower(), "yml comments do not say buyers get links in a receipt email")
if LAUNCH:
    check(not placeholders, f"LAUNCH: no placeholder left ({sorted(placeholders)})")
    check(values.get("stripe_url_planner") == STRIPE_PLANNER and values.get("stripe_url_bundle") == STRIPE_BUNDLE, "LAUNCH: Payment Links are the exact CoS URLs")
    check(re.fullmatch(r"\d+", values.get("mailerlite_form_id", "")) is not None, "LAUNCH: mailerlite_form_id is numeric")
    check(values.get("mailerlite_form_slug") == "IW0v9B" and values.get("mailerlite_form_id") == "205066869153990151", "LAUNCH: MailerLite form is still IW0v9B")
elif placeholders:
    print(f"NOTE: {len(placeholders)} placeholder(s) flagged; run with --launch before merge (they must be 0 then).")
else:
    print("NOTE: no placeholders remain; --launch is the merge gate and should also pass.")

# ---------- pages ----------
html: dict[str, str] = {}
for name, path in PAGES.items():
    check(path.is_file(), f"{path.relative_to(ROOT)} exists")
    html[name] = path.read_text(encoding="utf-8") if path.is_file() else ""
css = CSS.read_text(encoding="utf-8") if CSS.is_file() else ""
js = JS.read_text(encoding="utf-8") if JS.is_file() else ""
check(bool(css) and bool(js), "planner CSS and JS exist")
footer = FOOTER.read_text(encoding="utf-8")
check(ADDRESS in footer, "site footer include carries the exact publisher line")

for name, text in html.items():
    label = f"[{name}]"
    seen = visible_text(text)
    for what, rx in BANNED.items():
        target = text if what in ("em or en dash", "guarantee", "other tracker") else seen
        if what == "family or child details":
            target = strip_allowed_family_product_names(target)
        hit = re.search(rx, target, re.I)
        check(hit is None, f"{label} no {what}" + (f" (found {hit.group(0)!r})" if hit else ""))
    check("DRAFT" not in text, f"{label} has no DRAFT copy marker")
    for phrase in FORBIDDEN_PHRASES:
        hit = phrase.lower() in (text.lower() if phrase != "exactly" else seen.lower())
        # 'exactly' is checked in visible text so test comments and markup ids cannot trip it.
        if phrase == "exactly":
            hit = "exactly" in seen.lower()
        elif phrase == "/thanks/":
            hit = "/thanks/" in text.lower()
        else:
            hit = phrase.lower() in text.lower()
        check(not hit, f"{label} has no forbidden phrase {phrase!r}")
    check(US_ONLY in text, f"{label} has the US and Canada declaration")
    check("/refund-policy/" not in text, f"{label} does not link the sitewide /refund-policy/")
    check("{% include paycheck-planner-footer.html %}" in text and ADDRESS in footer, f"{label} uses the planner footer with the publisher line")
    check("{% include site-footer.html %}" not in text, f"{label} does not use the sitewide footer include")
    check("CyberDadKit" in text.split("<main")[0], f"{label} shows the CyberDadKit name in the header")
    check(text.count("{% include ga4.html %}") == 1, f"{label} includes the existing GA4 tag once")
    check("G-5B1LNCPB56" not in text and "gtag(" not in text, f"{label} adds no second GA config or inline gtag")
    check(not re.search(r"(?:drive|docs)\.(?:google|usercontent)|\.xlsx\"|\.pdf\"|/downloads/", text, re.I), f"{label} has no Google Drive link and no download file link")
    check("buy.stripe.com" not in text and "checkout.stripe.com" not in text, f"{label} hardcodes no Stripe URL (reads _data)")
    check(f'<body class="pp" data-pp-page="' in text, f"{label} body carries the pp class and data-pp-page")
    check('href="/paycheck-planner/assets/paycheck-planner.css"' in text and "holiday.css" not in text and "festive" not in text,
          f"{label} uses only the planner stylesheet (no holiday or festive CSS)")
    srcs = re.findall(r"<script[^>]+src=\"([^\"]+)\"", text)
    allowed = {"/paycheck-planner/assets/paycheck-planner.js"}
    check(set(srcs) <= allowed, f"{label} loads no extra script src ({srcs})")
    if name in ("sales", "bundle"):
        check('{% include paycheck-planner-signup.html %}' in text and "mailerlite.com" not in text, f"{label} adds the optional signup include; the page source itself has no MailerLite URL")
    elif name == "sample":
        check('{% include paycheck-planner-signup.html %}' not in text and '{% include paycheck-planner-ml-embed.html %}' in text and text.count('{% include paycheck-planner-ml-embed.html %}') == 1, "[sample] keeps exactly one MailerLite embed include and has no signup include")
    else:
        check("mailerlite.com" not in text and '{% include paycheck-planner-signup.html %}' not in text, f"{label} loads no MailerLite and has no signup include")
    check(text.count("<h1") == 1, f"{label} has one h1")
    check('lang="en"' in text and 'name="viewport"' in text, f"{label} has lang and viewport")
    # internal links resolve
    for href in re.findall(r'href="(/[^"#?{]*)', text):
        p = ROOT / href.lstrip("/")
        ok = (href == "/") or p.is_file() or (p / "index.html").is_file() or (p / "index.md").is_file() or p.with_suffix(".md").is_file() or p.with_suffix(".html").is_file()
        if href.endswith("/") and href != "/":
            ok = (p / "index.html").is_file() or (p / "index.md").is_file() or p.with_suffix(".md").is_file()
        check(ok, f"{label} internal link {href} resolves")

# ---------- prices ----------
def prices(t: str) -> set[str]:
    return set(re.findall(r"\$\d[\d,]*(?:\.\d{2})?", visible_text(t)))

sales_vis = visible_text(html["sales"])
# Post-Promote phone fixes 1217: the phone-only Sample numbers block carries the approved Dashboard figures
# ("Check amount: $2,150.00" and "Bills total: $1,479.99"), the delivery line and the free mini sheet link (#sample).
# Only that exact approved block is left out of the published-price scan; every other price is checked as before.
PP_PHONE_SAMPLE = '<p class="pp-admatch-example">Check amount: $2,150.00<br>Bills total: $1,479.99</p>'
PP_PHONE_DELIVERY = '<p class="pp-admatch-delivery">After paying: Google Sheets copy link and Excel file. Open on a phone in the free Google Sheets app.</p>'
PP_PHONE_MINI = '<p class="pp-admatch-mini"><a href="#sample">Get the free one-month mini sheet</a></p>'
check(html["sales"].count(PP_PHONE_SAMPLE) == 1, "[sales] phone first screen shows the approved sample line: Check amount: $2,150.00 / Bills total: $1,479.99")
check(html["sales"].count(PP_PHONE_DELIVERY) == 1, "[sales] phone first screen has the approved delivery line")
check(html["sales"].count(PP_PHONE_MINI) == 1 and 'id="sample"' in html["sales"], "[sales] phone first screen links the free one-month mini sheet (#sample)")
check("$2,250.39" not in html["sales"], "[sales] old phone sample figure $2,250.39 is gone")
sales_price_src = html["sales"]
for _approved in (PP_PHONE_SAMPLE, PP_PHONE_DELIVERY, PP_PHONE_MINI):
    if sales_price_src.count(_approved) == 1:
        sales_price_src = sales_price_src.replace(_approved, "", 1)
check(prices(sales_price_src) == {"$19.99", "$39"}, f"[sales] published prices are $19.99 and $39: {sorted(prices(sales_price_src))}")
check("$79" not in sales_vis, "[sales] published visible text has no $79 (kit section is a hidden draft)")
kit_m = re.search(r'(?s)<section class="pp-section" id="money-reset-kit".*?</section>', html["sales"])
check(bool(kit_m), "[sales] Money Reset Kit section is present")
kit_draft = re.search(r'(?s)\{%-?\s*comment\s*-?%\}.*?id="money-reset-kit".*?\{%-?\s*endcomment\s*-?%\}', html["sales"])
check(bool(kit_draft), "[sales] Money Reset Kit section is a hidden draft (Liquid comment, not published)")
if kit_m:
    kit_html = kit_m.group(0)
    open_tag = re.search(r'<section\b[^>]*id="money-reset-kit"[^>]*>', html["sales"])
    check(bool(open_tag) and re.search(r"\bhidden\b", open_tag.group(0)), "[sales] Money Reset Kit section has the hidden attribute")
    check(prices(kit_html) == {"$79"}, f"[sales] kit draft prices are only $79: {sorted(prices(kit_html))}")
    outside_draft = html["sales"].replace(kit_draft.group(0), "") if kit_draft else html["sales"]
    check("$79" not in outside_draft, "[sales] $79 appears only in the hidden Money Reset Kit draft")
    check('id="pp-buy-kit" href="#pp-buy-kit-payment-link-pending"' in kit_html, "[sales] kit Buy href is the marked placeholder (no Payment Link URL was in the kit folder)")
    check("Get the Money Reset Kit, $79" in kit_html, "[sales] kit Buy label is exact")
    check("$79 one-time. Google Sheets and Excel, PDFs and video links. Instant download. US and Canada customers only." in visible_text(kit_html), "[sales] kit price line is exact")
    check("The Money Reset Kit: 30 days to map every paycheck" in kit_html, "[sales] kit headline is exact")
    check("This policy applies only to Money Reset Kit and does not limit your statutory rights." in visible_text(kit_html), "[sales] kit refund wording is present")
    check("US and Canada customers only." in visible_text(kit_html), "[sales] kit section has US and Canada customers only")
    check(not re.search(r"[—–]", kit_html) and "guarantee" not in kit_html.lower(), "[sales] kit section has no em or en dashes and no guarantee")
check(prices(html["bundle"]) == {"$39"}, f"[bundle] only price is $39: {sorted(prices(html['bundle']))}")
check(prices(html["sample"]) == {"$19.99"}, f"[sample] the only price is $19.99: {sorted(prices(html['sample']))}")
check(prices(html["refund"]) == set(), "[refund] shows no prices")
check(PLANNER_PRICE_NOTE + ". Google Sheets and Excel. Instant download. US and Canada customers only. Nothing is shipped." in sales_vis, "[sales] hero states the unified $19.99 price line")
check("<h3>Paycheck Planner, $19.99</h3>" in html["sales"], "[sales] What's inside heading states the current price")
check(not re.search(r"launch price|Launch price|December 31, 2026|going up|pp-deadline", html["sales"] + html["sample"]), "[sales, sample] no launch-price, deadline or price-rise line")
check("Get the Paycheck Planner, $19.99" in html["sales"] and "Get the Plus Bundle, $39" in html["sales"], "[sales] both Buy labels carry their price")
FAQ_PRICE = "The Paycheck Planner is $19.99, one-time, in USD. It works in Google Sheets and Excel. US and Canada customers only."
check(html["sales"].count(FAQ_PRICE) == 2 and FAQ_PRICE in visible_text(html["sales"]), "[sales] price FAQ answer is identical in JSON-LD and visible copy")
check("not financial, tax or legal advice" in sales_vis.lower() and "planning tool" in sales_vis, "[sales] says planning tool, not financial advice")
check(HEADLINE in html["sales"] and html["sales"].count("Know exactly") == 0 and "whether you can afford the next thing on your list" in html["sales"], "[sales] headline is the relief line with no 'exactly'")
check("Living money" in sales_vis and "spending money" not in sales_vis.lower(), "[sales] uses Living money, not spending money")
check("NOT IN THIS PLAN" in sales_vis, "[sales] Can I Afford It answers include NOT IN THIS PLAN")
check("months to pay off" in sales_vis and "debt-free" not in sales_vis.lower(), "[sales] debt line is months to pay off, never debt-free")
check(EXCEL_FAQ in sales_vis, "[sales] Excel FAQ matches PRODUCT-PAGE wording")
check(HOW_GET in sales_vis, "[sales] How do I get it FAQ matches PRODUCT-PAGE wording")
check(REFUND_PLANNER in sales_vis and REFUND_BUNDLE in sales_vis, "[sales] Refunds FAQ matches the refund-page wording")
check("Published by CyberDad Kit LLC, PO Box 940061, Maitland, FL 32794. Author: CyberDadKit." in sales_vis, "[sales] publisher and author line")
check("Google Sheets is a trademark of Google LLC. Excel is a trademark of Microsoft Corporation. Not affiliated with either." in sales_vis, "[sales] trademark disclaimer")
check(REFUND_PLANNER in visible_text(html["refund"]) and REFUND_BUNDLE in visible_text(html["refund"]), "[refund] has the exact PRODUCT-PAGE refund wording for both products")
check("7 days" in html["sales"] and "/paycheck-planner/refund/" in html["sales"], "[sales] links the refund policy")
check("US and Canada customers only." in visible_text(html["sample"]) and "Unsubscribe anytime. US and Canada customers only." in visible_text(html["sample"]), "[sample] mini-sheet fine print is US and Canada customers only.")
check("months to pay off" in visible_text(html["bundle"]) and "debt-free" not in visible_text(html["bundle"]).lower(), "[bundle] debt line is months to pay off")
check(HOW_GET in visible_text(html["bundle"]), "[bundle] uses the How do I get it delivery wording")
check("For personal use only. Please do not resell, rehost or share the file." in sales_vis, "[sales] use-terms line is the Proofreader wording")
check('<p id="sales-refund-planner">' in html["sales"] and '<p id="sales-refund-bundle">' in html["sales"], "[sales] planner and bundle refund paragraphs are separate p tags")
check('id="us-eligibility"' not in html["sales"] and US_ONLY in html["sales"], "[sales] drops the repeated eligibility hero line; banner, FAQ and footnote keep it")
check("The price is $19.99, one-time, in USD. US and Canada customers only." in visible_text(html["sample"]), "[sample] price line is the unified wording")
check("Add debt payoff, savings goals, sinking funds and a 2027 year view." in visible_text(html["bundle"]), "[bundle] lede adds debt, savings, sinking funds and a 2027 year view")
check("Includes everything in the Paycheck Planner" in visible_text(html["bundle"]), "[bundle] includes-everything heading is the Proofreader wording")
check("Plus everything in the Paycheck Planner" not in html["bundle"], "[bundle] no longer says Plus everything")
site_refund = (ROOT / "refund-policy" / "index.html").read_text(encoding="utf-8")
check("Paycheck Planner and Plus Bundle:" in site_refund and 'href="/paycheck-planner/refund/"' in site_refund and ">See the Paycheck Planner refund policy</a>" in site_refund and ">/paycheck-planner/refund/</a>" not in site_refund,
      "site refund-policy page links to /paycheck-planner/refund/ as See the Paycheck Planner refund policy")
check('<p class="pp-price"><span>USD</span> <strong>$39</strong> <span>one-time. US and Canada customers only.</span></p>' in html["bundle"],
      "[bundle] price note is one-time. US and Canada customers only.")
check('<span>USD</span>' in html["bundle"] and "USD" in visible_text(html["bundle"]), "[bundle] visible text includes the USD label")
footer = FOOTER.read_text(encoding="utf-8")
check("paycheck-planner/refund/" in footer and ">Refund</a>" in footer and "/refund-policy/" not in footer,
      "planner footer Refund link points at /paycheck-planner/refund/")
check("'/refund-policy/' | relative_url" in SITE_FOOTER.read_text(encoding="utf-8") and ">Refund</a>" in SITE_FOOTER.read_text(encoding="utf-8"),
      "sitewide footer include is unchanged and still points Refund at /refund-policy/")
check("{{ pp.stripe_url_planner }}" in html["sales"] and "{{ pp.stripe_url_bundle }}" in html["sales"], "[sales] Buy hrefs read _data")
check('href="/paycheck-planner/sample/"' in html["sales"], "[sales] links the free mini sheet page")
check("/paycheck-planner/assets/paycheck-planner-dashboard-600.webp" in html["sales"] and (DIR / "assets" / "paycheck-planner-dashboard-600.webp").is_file() and (DIR / "assets" / "paycheck-planner-dashboard-1000.webp").is_file(), "[sales] dashboard image exists and is used")

# ---------- page demo loop ----------
import hashlib
DEMO_ARIA = (
    "Silent loop of the Paycheck Planner with sample numbers. "
    "Settings shows usual take-home pay entered. "
    "The Paycheck Plan then shows what is left. "
    "A phone bill is added, and what is left on the second paycheck updates from $1,406.60 to $1,321.60. "
    "The second paycheck includes a $200 one-time column."
)
POSTER_ALT = "The Bills sheet: each bill with its amount, due day of the month, autopay and active settings, with made-up sample numbers."
demo_mp4 = DIR / "assets" / "page-paycheck-planner-demo.mp4"
demo_webp = DIR / "assets" / "page-paycheck-planner-demo-poster.webp"
demo_png = DIR / "assets" / "page-paycheck-planner-demo-poster.png"
check(demo_mp4.is_file() and hashlib.sha256(demo_mp4.read_bytes()).hexdigest() == "61dff740424feec1f841cb99309c7a7386ddb79163b7fc7045a6ffe7207bf644",
      "[sales] demo MP4 matches the Video Producer sha256")
check(demo_webp.is_file() and hashlib.sha256(demo_webp.read_bytes()).hexdigest() == "27c2702a227028f2c44bdac36906670d6f0d842391d21b2780ff0dbb90ae201d",
      "[sales] demo poster webp matches the Video Producer sha256")
check(demo_png.is_file() and hashlib.sha256(demo_png.read_bytes()).hexdigest() == "a2fb0f138dfa2d98b26060fb16a8eef86c24ece8f9474a428fa21bd28b90c42f",
      "[sales] demo poster PNG matches the Video Producer sha256")
# GA-5 phone proof 1218: the sales page also carries the vertical phone proof loop (#pp-phone-proof-video).
check(html["sales"].count("<video") == 2 and html["sales"].count('id="pp-phone-proof-video"') == 1, "[sales] two video elements: the demo loop and the phone proof loop")
check(all("<video" not in html[n] for n in ("sample", "bundle", "refund")), "sample, bundle and refund pages have no video")
vm = re.search(r"(?s)<video\b([^>]*)>(.*?)</video>", html["sales"])
va, vi = (vm.group(1), vm.group(2)) if vm else ("", "")
check(bool(vm) and 'id="pp-page-demo-video"' in va and "data-pp-video" in va, "[sales] demo video id and data-pp-video hook")
check("autoplay" in va.split() and "muted" in va.split() and "loop" in va.split() and "playsinline" in va.split() and 'preload="none"' in va,
      "[sales] video attrs: autoplay muted loop playsinline preload=none")
check('poster="/paycheck-planner/assets/page-paycheck-planner-demo-poster-light.webp"' in va, "[sales] poster is the light webp poster")
check('data-src="/paycheck-planner/assets/page-paycheck-planner-demo.mp4"' in va and re.search(r"\ssrc=", va) is None, "[sales] MP4 is lazy (data-src, no src)")
check('width="1920"' in va and 'height="1080"' in va, "[sales] video width and height are 1920x1080")
check(f'aria-label="{DEMO_ARIA}"' in va, "[sales] aria-label describes the exact sheet and sample leftover change")
check(f'alt="{POSTER_ALT}"' in vi and 'src="/paycheck-planner/assets/page-paycheck-planner-demo-poster-light.webp"' in vi, "[sales] poster img fallback is the light poster and its alt describes the Bills sheet")
check(html["sales"].index('id="pp-buy-planner"') < html["sales"].index("paycheck-planner-dashboard-600.webp") < html["sales"].index('id="pp-page-demo-video"') < html["sales"].index('id="previews"'),
      "[sales] demo video sits below the hero image and above the preview stills")
check("IntersectionObserver" in js and "prefers-reduced-motion: reduce" in js, "planner JS lazy-loads video and honors reduced motion")
check("prefers-reduced-motion: reduce" in css and "aspect-ratio: 16 / 9" in css, "planner CSS reserves 16:9 and has a reduced-motion rule")
check("No. It is a planning tool for your own numbers. It is not financial, tax or legal advice." in visible_text(html["sales"]),
      "[sales] NFA FAQ line is unchanged")
check("Paycheck Planner is a budgeting tool, not financial advice." in visible_text(html["sales"]),
      "[sales] NFA footnote is unchanged")

# ---------- Buy buttons ----------
def without_comments(t: str) -> str:
    t = re.sub(r"\{%-?\s*comment.*?endcomment\s*-?%\}", " ", t, flags=re.S)
    t = re.sub(r"<!--.*?-->", " ", t, flags=re.S)
    return t

for name, expect in (("sales", {"planner": 5, "bundle": 1}), ("bundle", {"planner": 0, "bundle": 1}), ("sample", {"planner": 0}), ("refund", {})):  # page fixes 1208 S-1: the sample hero paid button became the free #signup anchor
    buttons = re.findall(r"<a [^>]*data-price=[^>]*>", without_comments(html[name]))
    planner = [b for b in buttons if "pp.stripe_url_planner" in b]
    bundle = [b for b in buttons if "pp.stripe_url_bundle" in b]
    check(len(planner) == expect.get("planner", 0) and len(bundle) == expect.get("bundle", 0) and len(buttons) == len(planner) + len(bundle),
          f"[{name}] Buy buttons: {len(planner)} planner, {len(bundle)} bundle")
    for b in buttons:
        check(all(a in b for a in ("data-list-id=", "data-product=", "data-price=")), f"[{name}] Buy button has data-list-id, data-product, data-price")
        want = 'data-price="{{ pp.price_planner }}"' if "stripe_url_planner" in b else 'data-price="{{ pp.price_bundle }}"'
        check(want in b, f"[{name}] Buy button data-price reads the yml price")

# ---------- GA4 ----------
ga = GA4.read_text(encoding="utf-8")
check("a[href^=\"https://buy.stripe.com/\"]" in ga and "'buy_click'" in ga and "'begin_checkout'" in ga, "ga4.html still sends buy_click and begin_checkout on buy.stripe.com links")
check(ga.count("G-5B1LNCPB56") >= 3, "ga4.html keeps the one G-5B1LNCPB56 tag")
check("navigator.sendBeacon" in ga and "https://www.google-analytics.com/g/collect" in ga, "ga4.html sendBeacon fallback to the GA4 collect endpoint is present")
check("preventDefault" not in ga and "setTimeout" not in ga, "planner GA listener still does not delay or cancel the Stripe click")
for ev in ("view_item", "sign_up", "generate_lead"):
    check(f"'{ev}'" in js, f"planner JS sends {ev}")
# Marketing pass 1125: the click-time attribution reads ONLY the existing cdk_qa flag from localStorage to prefix qa_ (no writes).
check("'purchase'" not in js and "session_id" not in js and "localStorage.setItem" not in js and "localStorage.removeItem" not in js, "planner JS has no purchase event (hosted Stripe confirmation never returns to the site)")
check((ROOT / "thanks" / "index.html").is_file() and (ROOT / "thanks" / "thanks.js").is_file() and not (DIR / "thank-you").exists(), "post-purchase page is /thanks/; /paycheck-planner/thank-you/ does not exist")
check("sessionStorage" not in js and "document.cookie" not in js and 'a[data-pp-ref][href^="https://buy.stripe.com/"]' in js,
      "planner JS touches only Stripe Buy links (a[data-pp-ref]) at click time, no cookies or sessionStorage; internal links are never rewritten (tests/check_planner_marketing.py pins the behavior)")
check(not re.search(r"fetch\(|XMLHttpRequest|sendBeacon|document\.cookie|createElement\(.script", js), "planner JS makes no network calls of its own and sets no cookies")
check(not re.search(r"G-5B1LNCPB56|gtag\('config'|gtag\('js'", js), "planner JS adds no GA config (uses the existing tag)")
check('data-pp-page="sales"' in html["sales"] and 'data-pp-page="bundle"' in html["bundle"] and 'data-pp-page="sample"' in html["sample"], "page types wire view_item, sign_up")
check("form_id: 'planner_leads'" in js and "generate_lead" in js, "sales and bundle signup fires generate_lead with form_id planner_leads")
embed_inc = (ROOT / "_includes" / "paycheck-planner-ml-embed.html").read_text(encoding="utf-8") if (ROOT / "_includes" / "paycheck-planner-ml-embed.html").is_file() else ""
check("data-pp-form-id" in html["sample"] and '{% include paycheck-planner-ml-embed.html %}' in html["sample"],
      "[sample] has the form-id hook and the shared official MailerLite embed include")
check('class="ml-embedded"' in embed_inc and 'contains "_TODO"' in embed_inc and "pp-sample-placeholder" in embed_inc,
      "shared embed include renders the MailerLite embed, or a clearly marked placeholder while the form is unset")
check(values.get("mailerlite_form_slug") == "IW0v9B" and values.get("mailerlite_form_id") == "205066869153990151", "MailerLite form is Support's planner-sample form (slug IW0v9B, id 205066869153990151)")
check("(double opt-in)" not in html["sample"] and "confirm your address to get the sheet." in visible_text(html["sample"]) and 'id="pp-sample-fallback"' in html["sample"],
      "[sample] tells visitors to confirm their address to get the sheet, without saying double opt-in")
check(embed_inc.count("assets.mailerlite.com/js/universal.js") == 1 and "ml('account','1632878'" in embed_inc, "shared embed include reuses the site's MailerLite account loader once")
# ---------- delivery wording, homepage link, and indexing ----------
for n in ("sales", "bundle"):
    t = visible_text(html[n])
    check("hosted confirmation screen" in t and "ruel@getcyberdadkit.com" in t, f"[{n}] describes hosted confirmation and the re-send email")
for n, h in html.items():
    _t = visible_text(h).replace("Lost your files? Email ruel@getcyberdadkit.com with your receipt and we'll resend them.", "")
    check("receipt" not in _t.lower() and "receipt email" not in h.lower().replace("with your receipt and we'll resend them", ""), f"[{n}] never says a receipt or receipt email carries the links (the one Lost your files line is allowed)")
HOME = ROOT / "index.html"
home = HOME.read_text(encoding="utf-8") if HOME.is_file() else ""
# Marketing pass 1125 (CoS ruling): the old lower Friday callout (#pp-home-friday) is gone. The one planner promo on the home page is the
# self-contained include _includes/home-planner-hero.html near the top (pinned in detail by tests/check_planner_home_hero.py).
hero_inc_path = ROOT / "_includes" / "home-planner-hero.html"
hero_inc = hero_inc_path.read_text(encoding="utf-8") if hero_inc_path.is_file() else ""
check("pp-home-friday" not in home and "Paycheck Planner Friday callout" not in home and "pp-home-cta" not in home, "homepage no longer has the old lower planner callout (id=pp-home-friday)")
check(home.count("{% include home-planner-hero.html %}") == 1, "homepage has exactly one planner promo include")
# Footer may link to /paycheck-planner/; the include remains the only planner promo block.
check(home.count('id="pp-home-hero"') == 0, "planner hero markup lives in the include, not inlined in index.html")
check(HEADLINE in hero_inc and "Google Sheets and Excel" in hero_inc and "US and Canada customers only" in hero_inc and "US customers only." not in hero_inc, "homepage planner block uses the relief headline and is US and Canada customers only")
check("Find it Friday" not in home, "homepage no longer says Find it Friday")
check("holiday.css" not in hero_inc and "festive" not in hero_inc, "homepage planner block does not use holiday or festive styles")
check("#14304f" in hero_inc and "#0b7a4b" in hero_inc and "#fffdf8" in hero_inc and "#f2c14e" in hero_inc, "homepage planner block uses navy, green, warm white and gold")
check("\u2014" not in hero_inc and "\u2013" not in hero_inc and "guarantee" not in hero_inc.lower() and "receipt" not in hero_inc.lower(), "homepage planner block has no dashes, guarantee or receipt wording")
check('id="holiday-picks"' in home and 'id="year-round"' in home, "home keeps the year-round and Holiday picks sections")
check(contrast("#0b7a4b", "#fffdf8") >= 4.5 and contrast("#14304f", "#f2c14e") >= 4.5 and contrast("#1d2939", "#fffdf8") >= 4.5, "homepage planner block text and button colors meet WCAG AA")
for name in ("sales", "sample", "bundle", "refund"):
    check("noindex" not in html[name] and "sitemap: true" in html[name], f"[{name}] is indexable and in the sitemap")
check('rel="canonical"' in html["sales"] and 'href="https://getcyberdadkit.com/paycheck-planner/"' in html["sales"], "[sales] canonical is the live URL")

# ---------- design: calm palette, scoped to planner pages ----------
selectors = [s.strip() for blk in re.findall(r"([^{}]+)\{", re.sub(r"/\*.*?\*/", "", css, flags=re.S)) for s in blk.split(",") if s.strip() and not s.strip().startswith("@media")]
unscoped = [s for s in selectors if not re.match(r"^(?:body\.pp|\.pp)", s)]
check(not unscoped, f"every CSS selector is scoped to body.pp or .pp ({unscoped[:3]})")
check(not re.search(r"@import|url\(", css), "planner CSS imports nothing and loads no images or fonts")
for fg, bg in CONTRAST_PAIRS:
    check(contrast(fg, bg) >= 4.5, f"contrast {fg} on {bg} is {contrast(fg, bg):.2f} (AA needs 4.5)")
check(contrast("#14304f", "#f2c14e") >= 4.5 and "--pp-gold: #f2c14e" in css and "--pp-navy: #14304f" in css, "gold Buy button uses navy text on soft gold")

# ---------- scope: only planner files changed ----------
# Enforce the allowlist only when a Paycheck Planner file is in the diff, so
# later PRs that do not touch paycheck-planner/ still pass this test.
try:
    base = subprocess.run(["git", "merge-base", "HEAD", "origin/main"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    changed = subprocess.run(["git", "diff", "--name-only", base], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    pay_names = {
        "index.html",
        # jan1-price-1128: the /thanks/ GA purchase value follows the planner price.
        "thanks/thanks.js",
        "tests/check_thanks_page.py",
        "faq/index.html",
        "start/index.html",
        "_includes/home-planner-hero.html",
        "refund-policy/index.html",
        "_data/paycheck_planner.yml",
        "_includes/paycheck-planner-footer.html",
        "_includes/paycheck-planner-signup.html",
        "_includes/paycheck-planner-ml-embed.html",
        "tests/check_paycheck_planner.py",
        "tests/check_planner_guides.py",
        "tests/check_planner_signup.py",
        "tests/check_planner_marketing.py",
        "tests/check_planner_marketing_browser.py",
        "_includes/ga4.html",
        "tests/check_copy_fixes.py",
        "tests/check_home_sections.py",
        "_includes/home-planner-hero.html",
        "tests/check_planner_home_hero.py",
        "tests/check_holiday_storefront.py",
        "tests/check_planner_seo.py",
        "tests/check_no_dashes.py",
        "tests/check_hero_outcome.py",
        "sitemap.xml",
        "_config.yml",
        "start/index.html",
        "_includes/what-buyers-say.html",
        "_data/what_buyers_say.yml",
        "tests/check_what_buyers_say.py",
        "tests/render_what_buyers_say.rb",
        "tests/check_start_page.py",
        "_layouts/noindex-plain.html",
        # M-S65 sign-off pack publishes refund/FAQ pages in the same commit as the planner refund sentence.
        "faq/index.html",
        "support/index.html",
        "contact.md",
        "sites/refund/index.html",
        "sites/index.html",
        "screen-free/refund/index.html",
        # planner-conv-1128: footer social links, About copy fix and UTM alias/script fix ship in the same patch series.
        "_includes/site-footer.html",
        "_layouts/default.html",
        "about.md",
        "holiday/index.html",
        "shop/index.html",
        "scripts/pinterest_traffic_blitz.py",
        # PR #1149 Family of Four refund wording, Dec 10 2026
        "family-of-four-weekly-budget/index.html",
        "tests/check_family_of_four_weekly_budget.py",
    }
    # Product files only. A later PR that edits this test, or the shared
    # homepage, must not retrigger the paycheck-only allowlist.
    pay_touched = any(
        f.startswith("paycheck-planner/")
        or f.startswith("_includes/paycheck-planner-")
        or f == "_data/paycheck_planner.yml"
        for f in changed + untracked
    )
    if pay_touched:
        # Checkout audit 1127: planner/index.html is the /planner/ short path that redirects to /paycheck-planner/.
        # PR #1070 also edits tests/check_home_sections.py (holiday cards). Allow it so a combined merge does not fail this scope check.
        stray = [f for f in changed + untracked if not (f.startswith("paycheck-planner/") or f.startswith("assets/paycheck-planner/") or f.startswith("guides/") or f in pay_names or f == "planner/index.html" or f == "sample/index.html" or f.startswith("tests/__pycache__/") or f.startswith("tests/fixtures/what_buyers_say/"))]
        check(not stray, f"change touches only planner files ({stray[:5]})")
    else:
        print("skip scope check (no paycheck-planner files in the diff)")
except Exception as exc:  # shallow clone or no origin/main
    print(f"skip scope check ({exc.__class__.__name__})")

# ---------- Money Reset Kit hosted files (not under paycheck-planner/, not linked from the page)
KIT_ASSETS = ROOT / "assets" / "paycheck-planner" / "money-reset-kit"
KIT_FILES = {
    "CyberDadKit-Paycheck-Planner-Setup-Walkthrough.mp4": "f60fb26696110020c8865c79bc345c49f3a36ba5400cfb93c8b6d6bbc57e6f1c",
    "MRK-01-start-and-setup.mp4": "6ff2a1f30a913936686e8f6406ac6e9d6e3252317dd9a94d15c28cc3edf8d01f",
    "MRK-01-start-and-setup.srt": "fa0ff82e09c93e67b9270f752fbafe0bfff4f25d009136d692c82a090c118812",
    "MRK-02-reading-your-paycheck-plan.mp4": "5980047cf8cfb2d646e8610e92a5cd75fd9af1a417c25afedb53e214f394bdef",
    "MRK-02-reading-your-paycheck-plan.srt": "b261a24cf19b2747eb06309cf96d4375bc0e463a4b5c4178318fbd89f522b06e",
    "MRK-03-fixing-a-short-check.mp4": "e01b8f194a5172429b984d3bfa8ecab8bfe28f261961cb39f53d4b99acaec000",
    "MRK-03-fixing-a-short-check.srt": "baea9c6ee3c637306dc74845a9a07300cb67c26087b89a25b0d9c623260257f3",
    "MRK-04-debt-payoff.mp4": "6d64d7444652d733ad7f0eb98a4712286b5e14412e0c86c27045bddbe5c92049",
    "MRK-04-debt-payoff.srt": "0279e538ed367aad76ea42af2f6bf20837aa36246ac5533f7b27bb4d458c7eed",
    "MRK-05-sinking-funds-and-savings-goals.mp4": "22c4d6b0f0489983bd037c20c678dd92625aef7d57a8d2666e175b7ae1487e36",
    "MRK-05-sinking-funds-and-savings-goals.srt": "a24ab7f0c02cc0978a901ae88607df730a6775317259d5e82bfc4a1bcc73c238",
}
KIT_HELD = (
    "CyberDadKit-Money-Reset-Kit-Planner.xlsx",
)
import hashlib
for name, exp in KIT_FILES.items():
    fp = KIT_ASSETS / name
    got = hashlib.sha256(fp.read_bytes()).hexdigest() if fp.is_file() else ""
    check(fp.is_file() and got == exp, f"kit asset {name} sha256 matches {exp[:8]}...")
for name in KIT_HELD:
    check(not (KIT_ASSETS / name).is_file(), f"held kit file {name} is not hosted")
present = sorted(p.name for p in KIT_ASSETS.iterdir() if p.is_file()) if KIT_ASSETS.is_dir() else []
check(present == sorted(KIT_FILES), f"kit assets are only the released files: {present}")
check(not any(KIT_ASSETS.glob("*.xlsx")), "kit xlsx is not hosted in the repo assets")
check("/assets/paycheck-planner/money-reset-kit/" not in html["sales"], "[sales] page does not link the hosted kit files")
check(not any(KIT_ASSETS.glob("*.pdf")) and not any(KIT_ASSETS.glob("*.md")), "kit PDFs and markdown are not hosted")
check(not (ROOT / "_layouts" / "noindex-plain.html").is_file(), "noindex-plain layout is gone (it served only the removed markdown page)")

sitemap_src = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
check("/assets/paycheck-planner/money-reset-kit/" not in sitemap_src, "sitemap template has no Money Reset Kit path (paid files are not hosted)")
cfg = (ROOT / "_config.yml").read_text(encoding="utf-8")
check("money-reset-kit" not in cfg and "noindex-plain" not in cfg, "config has no kit noindex-plain defaults")

# ---------- CSS fix 1208: bundle button label and sample hero intro on phones ----------
bright_css = (DIR / "assets" / "paycheck-planner-bright.css").read_text(encoding="utf-8")
base_css = (DIR / "assets" / "paycheck-planner.css").read_text(encoding="utf-8")
check("html.pp-bright body.pp #pp-buy-bundle { color: var(--pp-navy) !important; }" in bright_css,
      "bright CSS gives the white #pp-buy-bundle button the plum text color (no white on white)")
check(contrast("#2d1048", "#ffffff") >= 4.5 and "--pp-navy: #2d1048;" in bright_css,
      f"bundle button text #2d1048 on white is {contrast('#2d1048', '#ffffff'):.2f} (AA needs 4.5)")
phone_block = re.search(r"@media \(max-width: 759px\) \{(.*?)\n\}", base_css, re.S)
phone_css = phone_block.group(1) if phone_block else ""
hide = phone_css.find("body.pp .pp-lede { display: none; }")
show = phone_css.find('body.pp[data-pp-page="sample"] .pp-hero .pp-lede { display: block; margin-top: .5rem; }')
check(hide != -1 and show > hide, "phone CSS shows the sample page hero intro again after the shared lede hide rule")
check('data-pp-page="sample"' in (DIR / "sample" / "index.html").read_text(encoding="utf-8"),
      "[sample] body carries data-pp-page=\"sample\" so the phone lede rule applies")

# ---------- CSS fix 1208b: phone nav wraps, sticky buy bar scroll clearance ----------
check(".pp-nav ul { flex-wrap: wrap; white-space: normal; font-size: .85rem; }" in phone_css
      and "white-space: nowrap; font-size: .85rem" not in phone_css,
      "phone CSS lets the planner nav wrap onto a second row (no nowrap horizontal scroll row)")
check("overflow-x: auto" not in phone_css.split(".pp-nav {", 1)[1].split("}", 1)[0] if ".pp-nav {" in phone_css else False,
      "phone CSS no longer clips the nav row with overflow-x auto")
check("body.pp.pp-has-sticky { padding-bottom: 5.5rem; }" in phone_css,
      "phone CSS reserves 5.5rem below the page while the sticky buy bar is shown (bar is about 74px)")
check("body.pp.pp-has-sticky { scroll-padding-bottom: 5.5rem; }" in phone_css
      and "body.pp.pp-has-sticky [tabindex] { scroll-margin-bottom: 5.5rem; }" in phone_css,
      "phone CSS keeps anchor jumps and keyboard focus clear of the sticky buy bar")

# ---------- CSS fix 1208c: sticky bar hides over the price note, light /start/ poster, bundle price wrap ----------
_js1208c = JS.read_text(encoding="utf-8")
_css1208c = CSS.read_text(encoding="utf-8")
check("data-pp-price-note" in html["sales"] and html["sales"].count("data-pp-price-note") == 1
      and 'data-pp-price-note>One-time USD price, US and Canada customers only.' in html["sales"],
      "[sales] the One-time USD price note carries the data-pp-price-note hook (text unchanged)")
check("[data-pp-price-note]" in _js1208c and "pp-sticky-hidden" in _js1208c and "classList.toggle('pp-sticky-hidden'" in _js1208c
      and "setAttribute('aria-hidden', 'true')" in _js1208c and "removeAttribute('aria-hidden')" in _js1208c
      and "'IntersectionObserver' in window" in _js1208c.split("// 1d.", 1)[1].split("// 1b.", 1)[0],
      "JS toggles pp-sticky-hidden and aria-hidden on the sticky bar while the price note intersects (IntersectionObserver only)")
_hid = _css1208c.split("pp-sticky-hidden:not([hidden]) {", 1)[1].split("}", 1)[0] if "pp-sticky-hidden:not([hidden]) {" in _css1208c else ""
check(all(t in _hid for t in ("opacity: 0", "transform: translateY(100%)", "visibility: hidden", "pointer-events: none", "transition:")),
      "CSS hides the sticky bar with opacity, transform, visibility and pointer-events none plus a short transition")
check(_css1208c.index("pp-sticky-hidden:not([hidden]) {") > _css1208c.index("@media (max-width: 759px) {")
      and "(prefers-reduced-motion: reduce)" in _css1208c.split("pp-sticky-hidden:not([hidden]) {", 1)[1]
      and "transition: none" in _css1208c.split("pp-sticky-hidden:not([hidden]) {", 1)[1],
      "sticky hide CSS is phone only and has a prefers-reduced-motion rule with no transition")
check("pp-sticky-hidden" not in html["sales"], "[sales] HTML never ships the bar pre-hidden (no JS keeps the current behavior)")
_start = (ROOT / "start" / "index.html").read_text(encoding="utf-8")
_vm = re.search(r"(?s)<video\b([^>]*)>", _start)
check(bool(_vm) and 'poster="/paycheck-planner/assets/page-paycheck-planner-demo-poster-light.webp"' in _vm.group(1)
      and 'preload="none"' in _vm.group(1) and 'data-src="/paycheck-planner/assets/page-paycheck-planner-demo.mp4"' in _vm.group(1)
      and re.search(r"\ssrc=", _vm.group(1)) is None,
      "[start] demo video uses the light poster and keeps preload=none with a lazy data-src")
_lp = DIR / "assets" / "page-paycheck-planner-demo-poster-light.webp"
check(_lp.is_file() and _lp.stat().st_size < 120 * 1024, f"[start] light poster WebP exists and is under 120 KB ({_lp.stat().st_size if _lp.is_file() else 0} bytes)")
check(re.search(r"\.pp-price \{[^}]*text-wrap: balance;", _css1208c) is not None
      and "customers only." in html["bundle"],
      "[bundle] .pp-price balances its lines (text-wrap: balance) and the words are unchanged")

# ---------- poster follow-ups 1208: /start/ fallback img, sample numbers badge on the light poster, sales page poster ----------
LIGHT_POSTER = "/paycheck-planner/assets/page-paycheck-planner-demo-poster-light.webp"
for _label, _src in (("[start]", _start), ("[sales]", html["sales"])):
    _vmf = re.search(r"(?s)<video\b([^>]*)>(.*?)</video>", _src)
    _va, _vi = (_vmf.group(1), _vmf.group(2)) if _vmf else ("", "")
    check(bool(_vmf) and f'poster="{LIGHT_POSTER}"' in _va and 'preload="none"' in _va
          and 'data-src="/paycheck-planner/assets/page-paycheck-planner-demo.mp4"' in _va and re.search(r"\ssrc=", _va) is None,
          f"{_label} demo video poster is the light poster, preload=none and lazy data-src kept")
    check(f'<img src="{LIGHT_POSTER}"' in _vi and "page-paycheck-planner-demo-poster.webp" not in _vi,
          f"{_label} video img fallback is the light poster (no dark poster left)")
    check(f'alt="{POSTER_ALT}"' in _vi, f"{_label} video img fallback alt describes the Bills sheet poster")
    check(f'aria-label="{DEMO_ARIA}"' in _va, f"{_label} video aria-label still describes the video loop (Settings, Paycheck Plan, phone bill)")
try:
    from PIL import Image as _Image
    _light = _Image.open(_lp).convert("RGB")
    _still2 = _Image.open(DIR / "assets" / "paycheck-planner-still-2-bills.webp").convert("RGB")
    _lpix = list(_light.crop((1476, 24, 1828, 116)).get_flattened_data())
    _badge_px = sum(1 for r, g, b in _lpix if g > 110 and b > 100 and r < 150 and g > r + 50)
    # the still's badge is a teal pill reading "sample numbers" in the top right of its navy header band
    _spix = list(_still2.crop((1344, 14, 1561, 63)).get_flattened_data())
    _still_badge_px = sum(1 for r, g, b in _spix if g > 110 and b > 100 and r < 150 and g > r + 50)
    check(_badge_px > 0.5 * _still_badge_px, f"light poster carries the teal sample numbers badge in its top right ({_badge_px} teal px vs {_still_badge_px} in still 2)")
except ImportError:
    print("skip light poster badge pixel check (PIL not installed)")

if failed:
    print(f"FAILED {len(failed)} check(s); {len(flags)} placeholder flag(s)")
    sys.exit(1)
print(f"ALL PAYCHECK PLANNER CHECKS PASSED ({len(flags)} placeholder flag(s)" + ("; --launch gate passed)" if not flags else "; run with --launch before merge)"))
