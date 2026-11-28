#!/usr/bin/env python3
"""Checks for the Gather & Play storefront.

Confirms the public pages use the real preview files, keep the live checkout
link, and do not publish the paid ZIP, a site download page, or the Ops archive.
"""

from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import struct
import subprocess
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from holiday_one_page_retired import retired_reason  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
HOLIDAY = ROOT / "holiday"
STORE = HOLIDAY / "index.html"
MANIFEST = HOLIDAY / "product.json"

PREVIEW_HASHES = {
    "holiday/assets/previews/CyberDadKit-preview-page-01.png":
        "89fcf00322203cfe543ce7f32cc16adc1aab9d620acdb780eec72d12b9b50e09",
    "holiday/assets/previews/CyberDadKit-preview-page-09.png":
        "b2dc84e54a3d6692421176659fe3e51da9c915fcc50fa8c44bffe8143ae4ce70",
}
PAYMENT_URL = "https://buy.stripe.com/9B67sK4ea4U8dKZ07Jds405"
TRIVIA_PAYMENT_URL = "https://buy.stripe.com/bJecN4aCyfyM4apbQrds406"
BUNDLE_PAYMENT_URL = "https://buy.stripe.com/14A5kC7qmdqEfT78Efds407"
PLANNER_PAYMENT_URL = "https://buy.stripe.com/9B69ASdOK1HWayNdYzds40b"
PLANNER_2027_HREF = "{{ site.data.planner_2027.stripe_link }}"  # feat/planner-2027 (value lives in _data/planner_2027.yml)
KIDS_PAYMENT_URL = "https://buy.stripe.com/6oU7sK7qm2M05et3jVds40c"
KIDS_BUNDLE_PAYMENT_URL = "https://buy.stripe.com/4gM9ASeSO72g9uJbQrds40d"
HOST_KIT_PAYMENT_URL = "https://buy.stripe.com/28EbJ07qmaes36l7Abds40f"
TABLE_SET_PAYMENT_URL = "https://buy.stripe.com/dRm28q9yu2M08qFaMnds40e"
TRAVEL_PAYMENT_URL = "https://buy.stripe.com/00waEW4ea3Q4eP3f2Dds40g"
# Plain product-name link. Not a buy button.
TA_PRODUCT_LINK = '<a href="/holiday/travel-adventure/">The Great Thanksgiving Travel Adventure</a>'
BUY_HREF_RE = re.compile(r'href="(https://buy\.stripe\.com/[^"]+)"')
SOCIAL_URLS = {"https://www.pinterest.com/cyberdadkit", "https://www.tiktok.com/@thecyberdadkit", "https://www.youtube.com/@CyberDadKit"}
# buy.stripe.com href counts on /holiday/ and /holiday/sample/ at e8d9b220.
UNCHANGED_BUY_HREFS = Counter({
    "https://buy.stripe.com/00waEW4ea3Q4eP3f2Dds40g": 1,
    "https://buy.stripe.com/14A5kC7qmdqEfT78Efds407": 1,
    "https://buy.stripe.com/28EbJ07qmaes36l7Abds40f": 1,
    "https://buy.stripe.com/4gM9ASeSO72g9uJbQrds40d": 1,
    "https://buy.stripe.com/6oU7sK7qm2M05et3jVds40c": 1,
    "https://buy.stripe.com/9B67sK4ea4U8dKZ07Jds405": 1,
    "https://buy.stripe.com/9B69ASdOK1HWayNdYzds40b": 1,
    "https://buy.stripe.com/bJecN4aCyfyM4apbQrds406": 1,
    "https://buy.stripe.com/dRm28q9yu2M08qFaMnds40e": 1,
})
BUY_HREF_BASE = "e8d9b220ddd4f2755ab8d15a7111e6e8399b70ab"
HOST_KIT_ZIP_REL = "holiday/host-kit/files/CyberDadKit-Holiday-Host-Kit.zip"
HOST_KIT_ZIP_SHA = "50eae1e19b360e4ccf112f7ceba60e09a01d99a43d5de9395a897de1df9dfddb"  # Nov 18 fix/trivia-penguin-q-1118: Trivia R8 Q2 reworded in the 4 trivia PDFs (was 0a43e176); Proofreader FIX on #1059: Northern Hemisphere wording and cover label (was ab23df6d)
HOST_KIT_ZIP_URL = "https://getcyberdadkit.com/holiday/host-kit/files/CyberDadKit-Holiday-Host-Kit.zip"
TRAVEL_ZIP_REL = "holiday/travel-adventure/files/CyberDadKit-Thanksgiving-Travel-Adventure.zip"
TRAVEL_ZIP_SHA = "102a12d34d2c339818c713591d773ada0e89f65dff3743c0e80796120e1ee2c0"  # Nov 19 fix/travel-bingo-road-trip-1119: page 3 Travel Bingo squares swapped to road-trip items (was 3715c03c)
TRAVEL_ZIP_URL = "https://getcyberdadkit.com/holiday/travel-adventure/files/CyberDadKit-Thanksgiving-Travel-Adventure.zip"
TRAVEL_COVER = "/assets/img/festive/thanksgiving-travel-adventure-cover.jpg"
EXTRA_HOLIDAY_PAYMENT_URLS = {
    TRIVIA_PAYMENT_URL,
    BUNDLE_PAYMENT_URL,
    PLANNER_PAYMENT_URL,
    KIDS_PAYMENT_URL,
    KIDS_BUNDLE_PAYMENT_URL,
    HOST_KIT_PAYMENT_URL,
    TABLE_SET_PAYMENT_URL,
    TRAVEL_PAYMENT_URL,
}
US_ELIGIBILITY = "Available only to customers located in the United States."
PIN_SHA = "37b3532e8229d97840f277a9fa9db0e6ccbe12764be40f6c81180f762c17ae46"
PIN_REL = "holiday/assets/pins/01-thanksgiving-host.png"
PIN_FILES = {
    "holiday/pins/02-christmas-gathering.png": "030b08c8184a507ea3d2306555c0583d050f8e54c91c3e90edae1df0548a9761",
    "holiday/pins/03-office-holiday.png": "41c319da9ff35ac5a3197f449fc00d845b09acea8c7d17eb83afe4f1c7f48301",
    "holiday/pins/04-low-ink-last-minute.png": "c4d19f730d54c671ba3ac1c1be3f2e477023017559b8ab1ba1751c88e38483b2",
    "holiday/pins/pin-free-sample.png": "e08417c56df6305927e939b86417efd660b71dd354a9d8706d192c9841b2de9a",
    "holiday/pins/pin-gathering-games.png": "e9242464864383a55d8dadaef7d227c6cb1c09d8b04ba76c60d7847437fc8c5c",
    "holiday/pins/pin-low-ink.png": "f511846e350e7b6c33dc2d91da55fbd1678ad25f836c6f5e54a4f7ad5c74aa69",
}
# Travel Adventure inside-page previews under holiday/pins/. Existence only:
# PR #1028 did not pin sha256 for the t017d pins in this folder.
# Word search and maze stay off the site so those paid pages cannot be solved on screen.
TA_PREVIEW_PINS = [
    "holiday/pins/t017-preview-bingo.png",
    "holiday/pins/t017-preview-challenge.png",
]
TA_DROPPED_PREVIEW_PINS = [
    "holiday/pins/t017-preview-word-search.png",
    "holiday/pins/t017-preview-maze.png",
]
HOLIDAY_TITLE = "Gather & Play: Printable Thanksgiving and Christmas Games"
HOLIDAY_DESC = (
    "Printable Thanksgiving and Christmas family gathering games. "
    "Twelve games in four PDFs for $7.99 USD, one-time, for customers located in the United States."
)
SAMPLE_TITLE = "Free Thanksgiving Table Talk Trails Printable Sample"
SAMPLE_DESC = (
    "Print the free Table Talk Trails sample in US Letter or A4. "
    "The 12-game bundle is $7.99 USD, one-time, for customers located in the United States."
)
HOSTED_OPTIN = "https://preview.mailerlite.io/forms/1632878/203754930937268147/share"
PRODUCT_IMAGE = "https://getcyberdadkit.com/assets/share/holiday-gather-and-play.png"
SAMPLE_IMAGE = "https://getcyberdadkit.com/assets/share/holiday-table-talk-trails-sample.png"
HOLIDAY_OG_TITLE = "Gather & Play · CyberDadKit"
SAMPLE_OG_TITLE = "Table Talk Trails Free Sample · CyberDadKit"
SERVED_ADSENSE_FILES = {
    "_layouts/default.html",
    "_layouts/post.html",
}
UNUSED_ADSENSE_FILES = {
    "_layouts/home.html",
}
ADSENSE_NEEDLES = ("adsbygoogle", "pagead2", "googlesyndication", "ca-pub-")
SAMPLE_PDFS = {
    "holiday/sample/Free-Sample-Table-Talk-Trails-US-Letter.pdf": "20e1cb2b96b03f147efa5a267a796dc2dbb1b5a1b8b64196747fe31c5d2f6c64",
    "holiday/sample/Free-Sample-Table-Talk-Trails-A4.pdf": "3f9bb5ac9f5c9d83b64df2bc06c82f5bcf80540daf538c2e593feabac7954c3a",
}
# Digests are the Trivia v1.0.1 handoff. Pin 03 is the replacement file.
TRIVIA_FILES = {
    "holiday/trivia/index.html":
        # Footer identity is four lines. Prices and checkout hrefs stay pinned elsewhere.
        # Sprint 1113: re-pinned after the buy_click listener script was added (was 41d13f3c).
        # Nov 15: re-pinned after begin_checkout was added to the listener and data-product to the bundle button (was c6a68908).
        # Nov 16: re-pinned after Free sample links became plain Travel Adventure hrefs (was 571ac152).
        # Nov 17: re-pinned as the one-page shop redirect stub to /holiday/#trivia (was 847f4963).
        "b2cb5124f497af0aba569c6337d27dd896643a270a46f84f396abcd34a25381f",
    "holiday/trivia/sample/index.html":
        # Footer identity is four lines. The free-sample PDFs keep their own pins.
        # Nov 16: re-pinned as the noindex Travel Adventure redirect stub with GA4 (was 526fd37c).
        # Nov 17: re-pinned as the redirect stub to /holiday/#travel-adventure (query string kept) (was a5036f50).
        # Nov 17 (qa-flag-samples-1117): re-pinned as the redirect stub to /holiday/#trivia (query string kept) (was 533cae0c).
        # Nov 18 (fix/trivia-sample-og-badge-1118): re-pinned after description, og and twitter tags were added (was 4a123c34).
        # Nov 18 (Watchdog FIX on #1058): re-pinned after og/twitter titles became "Free Christmas Trivia Sample" (was 27538331).
        "3e1311b736b2340517885afb6713fe313cd8f955b12fee83afcfd564a7d2ae1e",
    "holiday/trivia/refund/index.html":
        # Footer identity is four lines.
        # Nov 16: re-pinned after Free sample links became plain Travel Adventure hrefs (was abba1e5c).
        # Nov 17: re-pinned after product links became /holiday/#trivia and /holiday/#travel-adventure (hrefs only; refund text unchanged) (was 74dbc305).
        # Nov 17 (qa-flag-samples-1117): re-pinned after the cdk_qa internal-traffic flag was added to the inline GA4 config (was 146b0a0e).
        "d6b921afbfb5722ca5b4ac71d8183a76755bb52316c8c6c0e2f978af3db8bb23",
    "holiday/trivia/sample/CyberDadKit-Christmas-Trivia-Night-FREE-SAMPLE-A4.pdf":
        # Nov 18 (CoS ruling): cover label "Answers checked against public sources" (was 3e5ac375).
        "4662797fdb8f2e7238d761f2a55216bdd8a852015f976e43b4b7bbdd427664d0",
    "holiday/trivia/sample/CyberDadKit-Christmas-Trivia-Night-FREE-SAMPLE-US-Letter.pdf":
        # Nov 18 (CoS ruling): cover label "Answers checked against public sources" (was bfb39dcb).
        "5e9e47dce98d9c069fd7c19f1d3e3b18a710c60d292a6dfc9580a61f89718931",
    "holiday/assets/trivia/pins/01-christmas-trivia-family.png":
        "449f64977e319fc7872e7f84b4a4aa63c9041407a71a64844c19b3282c099f0b",
    "holiday/assets/trivia/pins/02-christmas-trivia-80-questions.png":
        "cafdd684ae845ca85caec18025136d70880d504aab4d2306254c186e296833c8",
    "holiday/assets/trivia/pins/03-trivia-gather-play-bundle.png":
        "ea3147c2f8a08131f6aa2270e5e1ae327577b004b159f9063aa2372ede0b289c",
    "holiday/assets/trivia/previews/CyberDadKit-Christmas-Trivia-preview-page-01.png":
        "6426e93479ed34804b67001f20f9bda35541ab56e1a11e7795233ee3878c67ab",
    "holiday/assets/trivia/previews/CyberDadKit-Christmas-Trivia-preview-page-05.png":
        "7b2ba870b4ce50401caa2ed513c115121a9fd3c8b6177929e133ffd2f94c37d2",
    "holiday/assets/trivia/previews/CyberDadKit-Christmas-Trivia-preview-page-12.png":
        "8acd6928392bad7155a24956eac8e7b4f84e428bd84d4b34174b37e903ac70f4",
}
TRIVIA_SAMPLE_PDFS = {
    rel: digest for rel, digest in TRIVIA_FILES.items() if rel.endswith(".pdf")
}
TRIVIA_PAGES = [
    HOLIDAY / "trivia" / "index.html",
    HOLIDAY / "trivia" / "sample" / "index.html",
    HOLIDAY / "trivia" / "refund" / "index.html",
]
POLICY_URLS = {
    "https://cyberdad2025.github.io/holiday/refund/",
    "https://getcyberdadkit.com/holiday/refund/",
}

GAMES = [
    "Table Talk Trails",
    "Harvest Category Sprint",
    "Thanksgiving Mix-Up",
    "Pass-the-Plate Sketch",
    "Gathering Forecast",
    "Thankful Alphabet Relay",
    "Winter Word Hunt",
    "Parcel Clues",
    "Snowfall Story Switch",
    "Ribbon Route",
    "Seasonal Priority Shuffle",
    "Holiday Table Logic",
]

ROUTES = {
    "/": ROOT / "index.html",
    "/contact/": ROOT / "contact.md",
    "/refund-policy/": ROOT / "refund-policy" / "index.html",
    "/faq/": ROOT / "faq" / "index.html",
    "/support/": ROOT / "support" / "index.html",
    "/terms-of-sale/": ROOT / "terms-of-sale.md",
    "/about/": ROOT / "about.md",
    "/cyberdadkit-privacy-policy.html": ROOT / "cyberdadkit-privacy-policy.html",
    "/privacy/": ROOT / "privacy" / "index.html",
    "/cookie-policy.html": ROOT / "cookie-policy.html",
    "/sites/": ROOT / "sites" / "index.html",
    "/sites/refund/": ROOT / "sites" / "refund" / "index.html",
    "/shield-kit/": ROOT / "shield-kit" / "index.html",
    "/shop/": ROOT / "shop" / "index.html",
    "/journal/2027/": ROOT / "journal" / "2027" / "index.html",
    "/holiday/": STORE,
    # feat/planner-2027: the 2027 Family Planner page and its refund page.
    "/screen-free/": ROOT / "screen-free/index.html",
    "/screen-free/refund/": ROOT / "screen-free/refund/index.html",
    "/planner/2027/": ROOT / "planner" / "2027" / "index.html",
    "/planner/2027/refund/": ROOT / "planner" / "2027" / "refund" / "index.html",
    "/holiday/refund/": HOLIDAY / "refund" / "index.html",
    "/holiday/sample/": HOLIDAY / "sample" / "index.html",
    "/holiday/sample/Free-Sample-Table-Talk-Trails-US-Letter.pdf": HOLIDAY / "sample" / "Free-Sample-Table-Talk-Trails-US-Letter.pdf",
    "/holiday/sample/Free-Sample-Table-Talk-Trails-A4.pdf": HOLIDAY / "sample" / "Free-Sample-Table-Talk-Trails-A4.pdf",
    "/holiday/product.json": MANIFEST,
    "/holiday/assets/holiday.css": HOLIDAY / "assets" / "holiday.css",
    "/assets/festive/festive.css": ROOT / "assets" / "festive" / "festive.css",
    "/holiday/trivia/": HOLIDAY / "trivia" / "index.html",
    "/holiday/trivia/sample/": HOLIDAY / "trivia" / "sample" / "index.html",
    "/holiday/trivia/refund/": HOLIDAY / "trivia" / "refund" / "index.html",
    "/holiday/trivia/sample/CyberDadKit-Christmas-Trivia-Night-FREE-SAMPLE-US-Letter.pdf": HOLIDAY / "trivia" / "sample" / "CyberDadKit-Christmas-Trivia-Night-FREE-SAMPLE-US-Letter.pdf",
    "/holiday/trivia/sample/CyberDadKit-Christmas-Trivia-Night-FREE-SAMPLE-A4.pdf": HOLIDAY / "trivia" / "sample" / "CyberDadKit-Christmas-Trivia-Night-FREE-SAMPLE-A4.pdf",
    "/holiday/assets/trivia/pins/01-christmas-trivia-family.png": HOLIDAY / "assets" / "trivia" / "pins" / "01-christmas-trivia-family.png",
    "/holiday/assets/trivia/pins/02-christmas-trivia-80-questions.png": HOLIDAY / "assets" / "trivia" / "pins" / "02-christmas-trivia-80-questions.png",
    "/holiday/assets/trivia/pins/03-trivia-gather-play-bundle.png": HOLIDAY / "assets" / "trivia" / "pins" / "03-trivia-gather-play-bundle.png",
    "/holiday/assets/trivia/previews/CyberDadKit-Christmas-Trivia-preview-page-01.png": HOLIDAY / "assets" / "trivia" / "previews" / "CyberDadKit-Christmas-Trivia-preview-page-01.png",
    "/holiday/assets/trivia/previews/CyberDadKit-Christmas-Trivia-preview-page-05.png": HOLIDAY / "assets" / "trivia" / "previews" / "CyberDadKit-Christmas-Trivia-preview-page-05.png",
    "/holiday/assets/trivia/previews/CyberDadKit-Christmas-Trivia-preview-page-12.png": HOLIDAY / "assets" / "trivia" / "previews" / "CyberDadKit-Christmas-Trivia-preview-page-12.png",
    "/holiday/host-planner/": HOLIDAY / "host-planner" / "index.html",
    "/holiday/table-set/": HOLIDAY / "table-set" / "index.html",
    "/holiday/host-planner/refund/": HOLIDAY / "host-planner" / "refund" / "index.html",
    "/holiday/kids-table/": HOLIDAY / "kids-table" / "index.html",
    "/holiday/kids-table/refund/": HOLIDAY / "kids-table" / "refund" / "index.html",
    "/holiday/host-kit/": HOLIDAY / "host-kit" / "index.html",
    "/holiday/host-kit/refund/": HOLIDAY / "host-kit" / "refund" / "index.html",
    "/holiday/host-kit/img/CyberDadKit-Holiday-Host-Kit-cover.png": HOLIDAY / "host-kit" / "img" / "CyberDadKit-Holiday-Host-Kit-cover.png",
    "/holiday/assets/host-planner/previews/CyberDadKit-Host-Planner-preview-page-01.png": HOLIDAY / "assets" / "host-planner" / "previews" / "CyberDadKit-Host-Planner-preview-page-01.png",
    "/holiday/assets/host-planner/previews/CyberDadKit-Host-Planner-preview-page-03.png": HOLIDAY / "assets" / "host-planner" / "previews" / "CyberDadKit-Host-Planner-preview-page-03.png",
    "/holiday/assets/kids-table/previews/CyberDadKit-Kids-Table-preview-page-01.png": HOLIDAY / "assets" / "kids-table" / "previews" / "CyberDadKit-Kids-Table-preview-page-01.png",
    "/holiday/assets/kids-table/previews/CyberDadKit-Kids-Table-preview-page-06.png": HOLIDAY / "assets" / "kids-table" / "previews" / "CyberDadKit-Kids-Table-preview-page-06.png",
    "/assets/share/holiday-christmas-trivia-sample.png": ROOT / "assets" / "share" / "holiday-christmas-trivia-sample.png",
    "/assets/share/holiday-christmas-trivia.png": ROOT / "assets" / "share" / "holiday-christmas-trivia.png",
    "/assets/share/holiday-gather-and-play.png": ROOT / "assets" / "share" / "holiday-gather-and-play.png",
    "/assets/share/holiday-host-kit.png": ROOT / "assets" / "share" / "holiday-host-kit.png",
    "/assets/share/holiday-host-planner.png": ROOT / "assets" / "share" / "holiday-host-planner.png",
    "/assets/share/holiday-kids-table.png": ROOT / "assets" / "share" / "holiday-kids-table.png",
    "/assets/share/holiday-table-set.png": ROOT / "assets" / "share" / "holiday-table-set.png",
    "/assets/share/holiday-table-talk-trails-sample.png": ROOT / "assets" / "share" / "holiday-table-talk-trails-sample.png",
    "/assets/share/holiday-travel-adventure.png": ROOT / "assets" / "share" / "holiday-travel-adventure.png",
    "/holiday/travel-adventure/": HOLIDAY / "travel-adventure" / "index.html",
    "/holiday/travel-adventure/refund/": HOLIDAY / "travel-adventure" / "refund" / "index.html",
    "/holiday/gather-and-play/": HOLIDAY / "gather-and-play" / "index.html",
}
for _festive_name in (
    "gather-and-play-cover",
    "christmas-trivia-night-cover",
    "trivia-gp-bundle-cover",
    "thanksgiving-host-planner-cover",
    "kids-table-pack-cover",
    "kids-table-bundle-cover",
    "bible-verse-journal-2027-cover",
):
    for _ext in ("webp", "jpg"):
        _rel = f"assets/img/festive/{_festive_name}.{_ext}"
        ROUTES["/" + _rel] = ROOT / _rel

ROUTES[TRAVEL_COVER] = ROOT / TRAVEL_COVER.lstrip("/")
# One-page shop: /holiday/ shows downscaled WebP copies of existing images. Each one
# is allowed only while its recorded source file still exists with the same sha256.
ONE_PAGE_IMAGES = json.loads((ROOT / "tests" / "holiday_one_page_images.json").read_text(encoding="utf-8"))
ONE_PAGE_DERIVATIVES = {
    "/" + rel
    for rel, meta in ONE_PAGE_IMAGES.items()
    if (ROOT / rel).is_file()
    and (ROOT / meta["source"]).is_file()
    and hashlib.sha256((ROOT / meta["source"]).read_bytes()).hexdigest() == meta["source_sha256"]
}
for _src in ONE_PAGE_DERIVATIVES:
    ROUTES[_src] = ROOT / _src.lstrip("/")
# Travel Short on /holiday/ (feat/holiday-travel-short-1117): a local click-to-load poster,
# allowed only while it keeps this sha256, and one plain noscript link to the Short.
TRAVEL_SHORT_POSTER = "/assets/shorts/travel-adventure-short-poster-360.webp"
TRAVEL_SHORT_POSTER_SHA256 = "e6642a0a628b6c8f2115440f95d45c4154ba300034d1b2626e208cd2f6181106"
TRAVEL_SHORT_URL = "https://www.youtube.com/shorts/8_M3BpW3kxo"
if (ROOT / TRAVEL_SHORT_POSTER.lstrip("/")).is_file() and hashlib.sha256((ROOT / TRAVEL_SHORT_POSTER.lstrip("/")).read_bytes()).hexdigest() == TRAVEL_SHORT_POSTER_SHA256:
    ROUTES[TRAVEL_SHORT_POSTER] = ROOT / TRAVEL_SHORT_POSTER.lstrip("/")
# The single 7-day refund line on /holiday/ links every product refund page.
for _slug in ("host-kit", "trivia", "table-set", "host-planner", "kids-table", "travel-adventure"):
    ROUTES.setdefault(f"/holiday/{_slug}/refund/", HOLIDAY / _slug / "refund" / "index.html")

# Thanksgiving Host Planner and Kids' Table Activity Pack.
# Preview digests match previews/ in each product's final release folder.
# Buy buttons hold these placeholders until the Chief of Staff supplies the live
# Stripe links. Run with --require-live-links before merging: it fails while any
# placeholder remains.
STRIPE_PLACEHOLDERS = ("STRIPE_LINK_HOST", "STRIPE_LINK_KIDS", "STRIPE_LINK_KIDS_BUNDLE")
LIVE_LINK = re.compile(r"^https://buy\.stripe\.com/[A-Za-z0-9]+$")
THANKSGIVING_FILES = {
    "holiday/assets/host-planner/previews/CyberDadKit-Host-Planner-preview-page-01.png":
        "e1d47ae876940a44da567468919841403be9e856e5722239b4b41771c4b5c5b3",
    "holiday/assets/host-planner/previews/CyberDadKit-Host-Planner-preview-page-03.png":
        "3a304463ef3e43c65d54c5d513dc3f8d628ed8675ba441e5843247c6c49951e9",
    "holiday/assets/kids-table/previews/CyberDadKit-Kids-Table-preview-page-01.png":
        "55e22a71f712b07fb7a94d9be7d3959716d052aeca2d63305f96b7802caa218d",
    "holiday/assets/kids-table/previews/CyberDadKit-Kids-Table-preview-page-06.png":
        "dd28d5412ba55632b28c976ca1e73833267e76168bf6b1baa2f5fc606519ad66",
}
HOST_REFUND = (
    "Thanksgiving Host Planner is a digital product. You may request a full refund for any reason "
    "within 7 days of your purchase date. Email ruel@getcyberdadkit.com with the email address used for "
    "purchase and your order reference. Never send card details. Refunds are returned to the original "
    "payment method. No physical return is required. This policy applies only to Thanksgiving Host "
    "Planner and does not limit your statutory rights."
)
KIDS_REFUND = (
    "Kids' Table Activity Pack is a digital product. You may request a full refund for any reason "
    "within 7 days of your purchase date. Email ruel@getcyberdadkit.com with the email address used for "
    "purchase and your order reference. Never send card details. Refunds are returned to the original "
    "payment method. No physical return is required. This policy applies only to Kids' Table Activity "
    "Pack and does not limit your statutory rights."
)
KIDS_BUNDLE_REFUND = (
    "If you bought the Kids' Table Activity Pack together with Gather & Play, "
    "this 7-day policy covers that whole purchase."
)
THANKSGIVING_PRODUCTS = {
    # page dir: (price, buy id, placeholder, refund wording id, refund wording)
    "host-planner": ("$4.99", "host-checkout", "STRIPE_LINK_HOST", "host-refund-wording", HOST_REFUND),
    "kids-table": ("$5.99", "kids-checkout", "STRIPE_LINK_KIDS", "kids-refund-wording", KIDS_REFUND),
}


class Doc(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.anchors = []
        self.images = []
        self.buttons = []
        self.metas = []
        self.in_button = None
        self.stack = []
        self.download_attrs = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.stack.append(tag)
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "a":
            self.anchors.append(a)
        elif tag == "img":
            self.images.append(a)
        elif tag == "button":
            self.in_button = a
            self.buttons.append(a)
        elif tag == "meta":
            self.metas.append(a)
        if a.get("download") is not None:
            self.download_attrs.append(tag)

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        elif tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass
        if tag == "button":
            self.in_button = None


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def png_ihdr_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError(f"{path} is not a PNG with a leading IHDR")
    return struct.unpack(">II", data[16:24])


EXACT_REFUND = (
    "Gather & Play is a digital product. You may request a full refund for any reason "
    "within 7 days of your purchase date. Email ruel@getcyberdadkit.com with the email "
    "address used for purchase and your order reference. Never send card details. "
    "Refunds are returned to the original payment method. No physical return is required. "
    "This policy applies only to Gather & Play and does not limit your statutory rights."
)


class TextGrab(HTMLParser):
    def __init__(self, target_id: str):
        super().__init__(convert_charrefs=True)
        self.target_id = target_id
        self.depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.depth:
            self.depth += 1
        elif a.get("id") == self.target_id:
            self.depth = 1

    def handle_endtag(self, tag):
        if self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if self.depth:
            self.parts.append(data)


def title_text(html: str) -> str:
    match = re.search(r"<title>(.*?)</title>", html, re.S)
    return html_lib.unescape(match.group(1).strip()) if match else ""


def meta_content(html: str, attr: str, value: str) -> str:
    pattern = rf'<meta\s+{attr}="{re.escape(value)}"\s+content="([^"]*)"'
    match = re.search(pattern, html)
    return html_lib.unescape(match.group(1)) if match else ""


def json_ld_blocks(html: str) -> list:
    blocks = []
    for match in re.finditer(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', html, re.S):
        blocks.append(json.loads(match.group(1)))
    return blocks


TA_PAGE_URL = "https://getcyberdadkit.com/holiday/travel-adventure/"
# Title, meta and og:description are the Growth handoff (SEO-HANDOFF.md v2).
# Pinterest rich-pin structure (og:type product, og:price, image, JSON-LD Offer) is unchanged.
TA_OG_DESCRIPTION = 'Heading out for Thanksgiving? Travel Adventure is a printable road-trip activity pack. Instant digital download for US customers. Print it before you leave.'


def travel_rich_pin_checks(html: str, label: str) -> list[tuple[bool, str]]:
    """Product rich-pin tags for the Travel Adventure page only."""
    results: list[tuple[bool, str]] = []

    def add(ok: bool, message: str) -> None:
        results.append((ok, message))

    add(meta_content(html, "property", "og:type") == "product", f"{label} og:type is product")
    add(meta_content(html, "property", "og:site_name") == "CyberDadKit", f"{label} og:site_name is CyberDadKit")
    add(meta_content(html, "property", "og:price:amount") == "4.99", f"{label} og:price:amount is 4.99")
    add(meta_content(html, "property", "og:price:currency") == "USD", f"{label} og:price:currency is USD")
    add(meta_content(html, "property", "og:description") == TA_OG_DESCRIPTION, f"{label} og:description is unchanged")
    raw_blocks = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', html, re.S)
    add(len(raw_blocks) == 1, f"{label} has exactly one JSON-LD block")
    product = None
    if len(raw_blocks) == 1:
        try:
            product = json.loads(raw_blocks[0])
            add(isinstance(product, dict), f"{label} JSON-LD parses as JSON")
        except json.JSONDecodeError:
            add(False, f"{label} JSON-LD parses as JSON")
    else:
        add(False, f"{label} JSON-LD parses as JSON")
    offer = product.get("offers") if isinstance(product, dict) and isinstance(product.get("offers"), dict) else {}
    add(isinstance(product, dict) and product.get("@type") == "Product", f"{label} JSON-LD @type is Product")
    add(offer.get("price") == "4.99", f"{label} JSON-LD offers.price is 4.99")
    add(offer.get("priceCurrency") == "USD", f"{label} JSON-LD priceCurrency is USD")
    add(offer.get("availability") == "https://schema.org/InStock", f"{label} JSON-LD availability is InStock")
    offer_url = offer.get("url") or ""
    add(offer_url == TA_PAGE_URL, f"{label} JSON-LD offers.url is the Travel Adventure page")
    add("stripe" not in offer_url, f"{label} JSON-LD offers.url does not contain stripe")
    description = product.get("description") if isinstance(product, dict) else None
    add(
        description == meta_content(html, "property", "og:description") == TA_OG_DESCRIPTION,
        f"{label} JSON-LD description matches og:description",
    )
    return results


def has_key(obj, key: str) -> bool:
    if isinstance(obj, dict):
        return key in obj or any(has_key(value, key) for value in obj.values())
    if isinstance(obj, list):
        return any(has_key(value, key) for value in obj)
    return False


def repo_adsense_hits():
    # tests/ is excluded from the Jekyll build, so it is not a served file.
    skip_dirs = {".git", "_site", "vendor", ".jekyll-cache", "docs", ".bundle", "tests"}
    skip_suffixes = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".zip"}
    hits = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or skip_dirs.intersection(path.parts) or path.suffix.lower() in skip_suffixes:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        rel = path.relative_to(ROOT).as_posix()
        for lineno, line in enumerate(lines, 1):
            lowered = line.lower()
            if any(needle in lowered for needle in ADSENSE_NEEDLES):
                hits.append((rel, lineno, line.strip()))
    return hits


def active_config_value(text: str, key: str):
    prefix = key + ":"
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith(prefix):
            value = stripped.split(":", 1)[1].strip()
            if not value or value.startswith("#"):
                return ""
            return value.strip("'\"")
    return None


def element_text(html: str, element_id: str) -> str:
    grab = TextGrab(element_id)
    grab.feed(html)
    return " ".join("".join(grab.parts).split())


def body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    start = text.lower().find("<!doctype")
    return text[start:] if start >= 0 else text


def parse(path: Path) -> Doc:
    doc = Doc()
    doc.feed(body(path))
    return doc


def main() -> int:
    failed = []

    def check(ok: bool, message: str) -> None:
        reason = retired_reason("check_holiday_storefront", message)
        if reason is not None:
            print(f"skip {message} [retired: {reason}]")
            return
        print(("ok  " if ok else "FAIL") + " " + message)
        if not ok:
            failed.append(message)

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    store_html = body(STORE)
    store = parse(STORE)

    check(manifest["public_name"].startswith("Gather & Play"), "product name")
    check(manifest["counts"]["games"] == 12, "12 games")
    check(manifest["counts"]["pdf_formats"] == 4, "4 formats")
    check(manifest["counts"]["pages_per_pdf"] == 16, "16 pages each")
    check(manifest["counts"]["unique_pages"] == 16, "unique page count stays 16")
    check(manifest["counts"]["same_games_in_every_pdf"] is True, "same games in every PDF")
    check(manifest["checkout"]["enabled"] is True, "checkout enabled in manifest")
    check(manifest["checkout"]["payment_link"] == PAYMENT_URL, "manifest payment link is the live URL")
    check(manifest["checkout"]["livemode"] is True, "manifest records live mode")
    check(manifest["marketing_pin"]["sha256"] == PIN_SHA, "manifest pin hash")
    check(manifest["marketing_pin"]["canonical_url"] == "https://getcyberdadkit.com/holiday/assets/pins/01-thanksgiving-host.png", "canonical pin URL")
    check(manifest["marketing_pin"]["caption_link"] == "https://getcyberdadkit.com/holiday/sample/", "pin caption link is the sample page")
    check(manifest["delivery"]["site_page"] is False, "manifest does not publish a delivery page")
    check(manifest["final_customer_file"]["published_on_site"] is False, "customer file is not published on the site")
    check("public_url" not in manifest["final_customer_file"], "manifest has no public file URL")
    check(manifest["price"]["currency"] == "USD", "public price currency is USD")
    check(manifest["price"]["status"] == "final_public_price", "public price is final")
    check(len(manifest["previews"]) == 2, "cover and winter-game previews")
    check(manifest["price"]["type"] == "one_time" and manifest["price"]["recurring"] is False, "one-time price")
    check(manifest["price"]["amount"] == "7.99", "proposed 7.99")
    check(len(manifest["previews"]) == 2, "two final previews recorded")

    for rel, digest in PREVIEW_HASHES.items():
        path = ROOT / rel
        check(path.is_file() and sha256(path) == digest, f"preview hash {path.name}")

    for page_name, html, doc in (("storefront", store_html, store),):
        check("Review draft" not in html, f"{page_name} does not call the files a review draft")
        check(not re.search(r"proposed", html, re.I), f"{page_name} does not say the price is proposed")
        check("CyberDadKit" in html, f"{page_name} uses CyberDadKit")
        check(not re.search(r"\bCDK\b", html), f"{page_name} has no CDK abbreviation")
        check("64 unique" not in html.lower(), f"{page_name} makes no 64-unique-page claim")
        check("PO Box 940061, Maitland, FL 32794" in html, f"{page_name} uses the PO Box")
        check("ruel@getcyberdadkit.com" in html, f"{page_name} uses the existing contact")
        # fix/trivia-sample-og-badge-1118: the #trivia card links the free US Letter trivia sample PDF; nothing else.
        store_links = re.sub(r'href="/holiday/trivia/sample/CyberDadKit-Christmas-Trivia-Night-FREE-SAMPLE-US-Letter\.pdf"', "", html)
        check(not re.search(r'href="[^"]+\.(?:pdf|zip)"', store_links, re.I), "storefront does not link the paid ZIP or a PDF (free US Letter trivia sample excepted)")
        check("download=" not in html, f"{page_name} has no download attribute")
        check(html.count('href="' + PAYMENT_URL + '"') == 1, "storefront has one live payment link")
        check(not re.search(r'href=["\']#["\']', html), f"{page_name} has no empty hash href")
        for img in doc.images:
            src = img.get("src", "")
            allowed = {p["src"] for p in manifest["previews"]} | {
                "/assets/img/festive/gather-and-play-cover.jpg",
                TRAVEL_COVER,
            } | ONE_PAGE_DERIVATIVES | ({TRAVEL_SHORT_POSTER} if TRAVEL_SHORT_POSTER in ROUTES else set())
            check(src in allowed, f"{page_name} image is a preview or the festive cover: {src}")
        for anchor in doc.anchors:
            href = anchor.get("href", "")
            if href.startswith("mailto:"):
                check(href.startswith("mailto:ruel@getcyberdadkit.com"), f"mailto {href}")
                continue
            if href.startswith("#"):
                check(href[1:] in doc.ids, f"{page_name} anchor {href}")
                continue
            if href == PAYMENT_URL:
                check(page_name == "storefront", "live payment link stays on the product page")
                continue
            if href == BUNDLE_PAYMENT_URL:
                check(page_name == "storefront", "bundle payment link is the live bundle URL")
                continue
            if href in EXTRA_HOLIDAY_PAYMENT_URLS:
                check(page_name == "storefront", f"extra holiday payment link stays on the product page: {href}")
                continue
            if href in SOCIAL_URLS:
                # Footer social links (planner-conv-1128): the only external links allowed on the storefront.
                check(page_name == "storefront", f"social link stays in the storefront footer: {href}")
                continue
            if href == "{{ site.data.screen_free.stripe_link }}":
                # Screen-Free card Buy href reads _data/screen_free.yml stripe_link.
                check(page_name == "storefront", "Screen-Free Buy href stays on the storefront card")
                continue
            if href == PLANNER_2027_HREF:
                # feat/planner-2027: the /holiday/ card's Buy href reads _data/planner_2027.yml stripe_link.
                check(page_name == "storefront", "2027 Family Planner Buy href stays on the storefront card")
                continue
            if href == TRAVEL_SHORT_URL:
                check(page_name == "storefront" and html.count(href) == 1, "Travel Short noscript link appears once on /holiday/")
                continue
            if href == HOSTED_OPTIN:
                check("noopener" in (anchor.get("rel") or ""), "hosted signup link uses rel=noopener")
                continue
            path = href.split("#", 1)[0].split("?", 1)[0]
            check(path in ROUTES and ROUTES[path].is_file(), f"{page_name} link {href}")

    check(store.images[0]["src"] == "/assets/img/festive/gather-and-play-cover.jpg", "hero image is the Gather and Play cover")
    check(any("gather-and-play-page-09" in img["src"] for img in store.images) and (ROOT / "holiday/assets/previews/CyberDadKit-preview-page-09.png").is_file(), "storefront still shows the winter-game preview (downscaled copy of page 9)")
    for game in GAMES:
        check(game in store_html, f"lists {game}")

    pay = [a for a in store.anchors if a.get("id") == "holiday-checkout"]
    check(len(pay) == 1 and pay[0].get("href") == PAYMENT_URL, "product checkout is the live payment anchor")
    check("disabled" not in pay[0], "product checkout anchor is not disabled")
    check("$7.99" in element_text(store_html, "holiday-checkout") and "USD" in element_text(store_html, "holiday-checkout"), "product button names $7.99 USD")
    check(US_ELIGIBILITY in store_html, "product page states US eligibility")
    check("Stripe checkout displays CyberDad Kit." in store_html, "product page names the checkout display name")
    # One-page shop: legal text appears once, so the merchant notice is checked for
    # presence and count on /holiday/ instead of its position before one pay link.
    check(store_html.count("Stripe checkout displays CyberDad Kit.") == 1, "merchant notice appears once on /holiday/")
    check("CyberDad Kit LLC" in store_html and 'href="/holiday/refund/"' in store_html, "seller and refund stay on the product page")
    robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
    check("User-agent: *" in robots and "Allow: /" in robots, "robots.txt still allows the site")
    check("Sitemap: https://getcyberdadkit.com/sitemap.xml" in robots, "robots.txt sitemap line unchanged")
    check(("Disallow: /holiday/" + "delivery/") not in robots, "robots.txt does not disallow the removed delivery path")
    check("Disallow: /holiday/host-kit/" + "files/" in robots, "robots.txt disallows the unlisted Host Kit ZIP path")
    check("Disallow: /holiday/host-kit/\n" not in robots and "Disallow: /holiday/host-kit/ " not in robots, "robots.txt does not block the Host Kit product page")
    check("Disallow: /holiday/travel-adventure/" + "files/" in robots, "robots.txt disallows the unlisted Travel Adventure ZIP path")
    check("Disallow: /holiday/travel-adventure/\n" not in robots and "Disallow: /holiday/travel-adventure/ " not in robots, "robots.txt does not block a Travel Adventure product page path")

    banned = re.compile(r"best seller|bestseller|testimonial|limited time|customers love|selling fast", re.I)
    check(not banned.search(store_html), "no demand or testimonial claims")

    sites = (ROOT / "sites" / "index.html").read_text(encoding="utf-8")
    shield = (ROOT / "_archive" / "shield-kit" / "index.html").read_text(encoding="utf-8")
    public_kit = (ROOT / "shield-kit" / "index.html").read_text(encoding="utf-8")
    check("checkout.mailerlite.com/checkout/4435" in shield, "archived kit page keeps the old checkout link")
    check("checkout.mailerlite.com" not in public_kit and "4435" not in public_kit, "public /shield-kit/ does not link to checkout")
    check("holiday-checkout" not in sites, "Sites page has no holiday checkout")
    check("secure card link (Stripe)" in sites, "Sites Stripe wording preserved")
    order = (ROOT / "sites" / "assets" / "order-config.js").read_text(encoding="utf-8")
    check("203101607592724479" in order, "Sites order form action preserved")

    check(manifest["refund_wording"] == EXACT_REFUND, "manifest refund wording is exact")
    check(manifest["launch_pass"] is False, "no launch pass")
    check(manifest["policy_routes"]["deployed"] is False, "policy route not marked deployed")
    check("florida_document_number" not in manifest, "manifest omits the retired filing identifier")
    check(manifest["mailing_address"] == "CyberDad Kit LLC, PO Box 940061, Maitland, FL 32794", "manifest keeps the mailing address")
    refund_path = HOLIDAY / "refund" / "index.html"
    refund_html = body(refund_path)
    refund = parse(refund_path)
    for label, html in (("storefront", store_html), ("refund", refund_html)):
        check(element_text(html, "gather-play-refund-wording") == EXACT_REFUND, f"{label} shows the exact refund wording")
        footer_match = re.search(r"<footer\b.*?</footer>", html, re.S)
        footer_html = footer_match.group(0) if footer_match else ""
        for line in (
            "<p>CyberDadKit © 2026</p>",
            "<p>CyberDad Kit LLC</p>",
            "<p>PO Box 940061, Maitland, FL 32794</p>",
            '<p><a href="mailto:ruel@getcyberdadkit.com">ruel@getcyberdadkit.com</a></p>',
        ):
            check(footer_html.count(line) == 1, f"{label} footer has one identity line: {line}")
        check(footer_html.count("CyberDad Kit LLC") == 1, f"{label} footer names the LLC once")
        check("does not promise automatic processing" in html or label == "refund", f"{label} avoids a processing-time promise")
    check("does not promise automatic processing" in refund_html, "refund page states there is no processing-time promise")
    check("personal, noncommercial gatherings" in refund_html, "printing license is personal and noncommercial")
    check("internal office use" in refund_html, "printing license includes internal office use")
    check("commercial event service" in refund_html, "printing license excludes a commercial event service")
    check('href="/holiday/refund/"' in store_html, "storefront links to the refund route")
    for anchor in refund.anchors:
        href = anchor.get("href", "")
        if href.startswith("mailto:"):
            check(href.startswith("mailto:ruel@getcyberdadkit.com"), f"refund mailto {href}")
        elif href.startswith("#"):
            check(href[1:] in refund.ids, f"refund anchor {href}")
        elif href in POLICY_URLS:
            check(True, f"refund policy URL {href}")
        else:
            path = href.split("#", 1)[0]
            check(path in ROUTES and ROUTES[path].is_file(), f"refund link {href}")
    site_refund = (ROOT / "refund-policy" / "index.html").read_text(encoding="utf-8")
    faq_page = (ROOT / "faq" / "index.html").read_text(encoding="utf-8")
    support_page = (ROOT / "support" / "index.html").read_text(encoding="utf-8")
    contact_page = (ROOT / "contact.md").read_text(encoding="utf-8")
    shield_terms = (ROOT / "terms-of-sale.md").read_text(encoding="utf-8")
    sites_refund = (ROOT / "sites" / "refund" / "index.html").read_text(encoding="utf-8")
    for label, html in (("refund policy", site_refund), ("faq", faq_page), ("support", support_page)):
        check("DECISION" not in html and "OPERATOR" not in html, f"{label} has no operator notes")
        check("buy.stripe.com" not in html, f"{label} has no Stripe payment link")
        check(not re.search(r"shield", html, re.I), f"{label} does not name Shield")
        check("Ruel Miller" not in html, f"{label} does not name Ruel Miller")
        check("ruel@getcyberdadkit.com" in html, f"{label} keeps the support email")
        check(html.lower().count("<h1") == 1, f"{label} has one h1")
        check('name="viewport"' in html and "<title>" in html and 'name="description"' in html, f"{label} has title, description, and viewport")
    check("within 7 days of your purchase date" in site_refund, "holiday printables keep the 7-day refund")
    check("case by case" in site_refund, "late refund requests stay case by case")
    check("30-day" in site_refund, "earlier purchases keep the 30-day refund")
    check("Earlier purchases of our digital security guide keep their original 30-day full refund policy." in site_refund, "earlier purchases keep the generic 30-day sentence")
    check("Gather &amp; Play" in site_refund, "refund policy covers the holiday printables")
    check("Thanksgiving Table Set" in site_refund and "Holiday Host Kit" in site_refund, "refund policy lists the Table Set and Holiday Host Kit")
    check("<li>The Great Thanksgiving Travel Adventure</li>" in site_refund, "refund policy lists The Great Thanksgiving Travel Adventure")
    check("Thanksgiving Table Set" in faq_page and "Holiday Host Kit" in faq_page, "FAQ lists the Table Set and Holiday Host Kit")
    check("Thanksgiving Table Set" in support_page and "Holiday Host Kit" in support_page, "support lists the Table Set and Holiday Host Kit")
    check('href="/refund-policy/"' in faq_page and 'href="/support/"' in faq_page, "FAQ links the refund policy and support")
    check('href="/refund-policy/"' in support_page and 'href="/faq/"' in support_page, "support links the refund policy and FAQ")
    check("aim to reply within one business day" in faq_page and "a target, not a promise" in faq_page, "FAQ reply time is a target, not a promise")
    check("aim to reply within one business day" in support_page and "a target, not a promise" in support_page, "support reply time is a target, not a promise")
    check(not re.search(r"shield", contact_page, re.I), "contact page does not name Shield")
    check("Email us at" in contact_page and "Ruel Miller" not in contact_page, "contact says Email us at")
    check("](/privacy/)" in contact_page, "contact privacy link is /privacy/")
    check("/support/" in contact_page and "/faq/" in contact_page and "/refund-policy/" in contact_page, "contact links support, FAQ, and the refund policy")
    check("ruel@getcyberdadkit.com" in contact_page and "PO Box 940061, Maitland, FL 32794" in contact_page, "contact keeps the email and mailing address")
    check("Gather & Play ($7.99), Christmas Trivia Night ($5.99), the Thanksgiving Host Planner ($4.99), and the Kids' Table Activity Pack ($5.99) are instant digital downloads for personal/household use, available only to customers located in the United States." in shield_terms, "terms name each holiday printable, its price, and US availability")
    check("CyberDadKit terms of sale for our digital products, including holiday digital printables (7-day refunds; US customers)." in shield_terms, "terms meta description")
    check("Gather & Play" in shield_terms, "terms of sale include Gather & Play holiday downloads")
    check("Christmas Trivia Night" in shield_terms, "terms of sale name Christmas Trivia Night")
    check("/holiday/refund/" in shield_terms, "terms of sale use the holiday refund page")
    check("$47" not in shield_terms and "Shield Kit" not in shield_terms and "CyberDad Shield" not in shield_terms, "terms of sale no longer name or price the archived kit")
    check("Thanksgiving Host Planner" in shield_terms and "$4.99" in shield_terms, "terms name the Host Planner at $4.99")
    check("Kids' Table Activity Pack" in shield_terms and "$5.99" in shield_terms, "terms name the Kids' Table pack at $5.99")
    # Follow-up SMALL 1117: the retired bundles are no longer priced, but past combined purchases stay covered.
    check("$12.99" not in shield_terms and "$11.99" not in shield_terms and "bundle" not in shield_terms, "terms no longer name or price the retired bundles")
    check("including a purchase of Christmas Trivia Night together with Gather & Play" in shield_terms and "If you bought the Kids' Table Activity Pack together with Gather & Play" in shield_terms, "terms still cover past combined purchases")
    check("/holiday/host-planner/refund/" in shield_terms and "/holiday/kids-table/refund/" in shield_terms, "terms link the Host Planner and Kids' Table refund pages")
    check("/holiday/table-set/refund/" in shield_terms and "Thanksgiving Table Set" in shield_terms, "terms link the Thanksgiving Table Set refund page")
    check("/holiday/travel-adventure/refund/" in shield_terms and "The Great Thanksgiving Travel Adventure" in shield_terms, "terms link the Travel Adventure refund page")
    check("Gather & Play" not in sites_refund, "Sites refund page does not absorb Gather & Play")
    promise = re.compile(r"instant refund|refunds are automatic|within 24 hours|reply within", re.I)
    check(not promise.search(store_html + refund_html), "no automated or timed refund promise")

    sample_path = HOLIDAY / "sample" / "index.html"
    sample_html = body(sample_path)
    sample = parse(sample_path)
    check('name="robots" content="noindex, follow"' in sample_html, "sample redirect is noindex, follow")
    check('rel="canonical" href="https://getcyberdadkit.com/holiday/travel-adventure/"' in sample_html, "sample redirect canonical is the Travel Adventure page")
    check("{% include ga4.html %}" in sample_html, "sample redirect includes the site GA4 tag")
    check("window.location.replace" in sample_html, "sample redirect uses location.replace")
    check('content="0; url=https://getcyberdadkit.com/holiday/travel-adventure/"' in sample_html, "sample meta refresh is the plain Travel Adventure URL")
    check('<a href="/holiday/travel-adventure/">Go to The Great Thanksgiving Travel Adventure</a>' in sample_html, "sample redirect has a visible no-JS fallback")
    check("buy.stripe.com" not in sample_html, "sample redirect has no Stripe href")
    check("data-form=" not in sample_html and "ml-embedded" not in sample_html, "sample redirect has no MailerLite embed")
    check("utm_source=pinterest" not in sample_html, "sample redirect has no pinterest/paid default")
    check(US_ELIGIBILITY in refund_html, "refund states US eligibility")
    check("not limited by country" not in sample_html, "free sample is not described as unlimited by country")
    check(sha256(ROOT / PIN_REL) == PIN_SHA, "pin bytes match the attached file")
    for anchor in sample.anchors:
        href = anchor.get("href", "")
        if href.startswith("mailto:"):
            check(href.startswith("mailto:ruel@getcyberdadkit.com"), f"sample mailto {href}")
        elif href.startswith("#"):
            check(href[1:] in sample.ids, f"sample anchor {href}")
        else:
            path = href.split("?", 1)[0].split("#", 1)[0]
            if path.startswith("https://getcyberdadkit.com"):
                path = path[len("https://getcyberdadkit.com"):] or "/"
            check(path in ROUTES and ROUTES[path].is_file(), f"sample link {href}")
    public_html = store_html + refund_html + sample_html
    internal = re.compile(r"\bdraft\b|launch pass|not deployed|\bproposed\b|\bOps\b", re.I)
    check(not internal.search(public_html), "public pages omit internal status wording")
    check("plink_" not in public_html and "acct_" not in public_html, "public pages omit internal Stripe ids")
    check("Checkout unavailable" not in public_html and "not open yet" not in public_html, "checkout is no longer described as closed")

    pdfs = sorted(p.relative_to(ROOT).as_posix() for p in HOLIDAY.rglob("*.pdf"))
    expected_pdfs = sorted([*SAMPLE_PDFS, *TRIVIA_SAMPLE_PDFS])
    check(pdfs == expected_pdfs, "loose PDFs are the Gather & Play samples and the trivia samples")
    for rel, digest in SAMPLE_PDFS.items():
        check(sha256(ROOT / rel) == digest, f"{rel} matches the final sample hash")
        info = subprocess.run(["pdfinfo", str(ROOT / rel)], capture_output=True, check=True, text=True).stdout
        text = subprocess.run(["pdftotext", str(ROOT / rel), "-"], capture_output=True, check=True, text=True).stdout
        pages = [ln for ln in info.splitlines() if ln.startswith("Pages:")]
        check(pages and pages[0].split()[-1] == "1", f"{rel} is one page")
        check("Table Talk Trails" in text, f"{rel} is Table Talk Trails")
        check("Winter Word Hunt" not in text and "Pass-the-Plate" not in text, f"{rel} is not the whole bundle")
        if "US-Letter" in rel:
            check("612 x 792 pts (letter)" in info, f"{rel} is US Letter")
        if rel.endswith("A4.pdf"):
            check("A4" in info, f"{rel} is A4")

    published_zips = [p for p in HOLIDAY.rglob("*") if p.is_file() and p.suffix.lower() == ".zip"]
    allowed_zips = sorted([ROOT / HOST_KIT_ZIP_REL, ROOT / TRAVEL_ZIP_REL])
    check(sorted(published_zips) == allowed_zips, "only the unlisted Host Kit and Travel Adventure ZIPs are under holiday/")
    check((ROOT / HOST_KIT_ZIP_REL).is_file() and sha256(ROOT / HOST_KIT_ZIP_REL) == HOST_KIT_ZIP_SHA, "Host Kit ZIP sha256 is the cleared AP-004 file")
    check((ROOT / TRAVEL_ZIP_REL).is_file() and sha256(ROOT / TRAVEL_ZIP_REL) == TRAVEL_ZIP_SHA, "Travel Adventure ZIP sha256 is the cleared v2.1 file")
    check(not (HOLIDAY / "delivery").exists(), "delivery directory removed")
    stripe_confirmation = "After a successful payment, Stripe's confirmation screen shows the download link."
    resend = "with your checkout email address"
    for label, html in (("storefront", store_html), ("refund", refund_html)):
        check(stripe_confirmation in html, f"{label} says Stripe's confirmation screen shows the download link")
        check(resend in html, f"{label} keeps the checkout-email re-send instruction")
        check("file page" not in html.lower(), f"{label} does not describe a site file page")
    check("file page" not in sample_html.lower(), "sample redirect does not describe a site file page")
    removed = ("/holiday/" + "delivery", "CyberDadKit-Gather-and-Play" + ".zip")
    hits = []
    skip_parts = {".git", "vendor", "_site", ".jekyll-cache"}
    skip_suffixes = {".png", ".jpg", ".jpeg", ".webp", ".pdf", ".zip", ".gif"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or skip_parts.intersection(path.parts) or path.suffix.lower() in skip_suffixes:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for needle in removed:
            if needle in text:
                hits.append(f"{path.relative_to(ROOT)} contains {needle}")
    check(hits == [], "no remaining delivery path or customer ZIP filename" + ("" if not hits else ": " + "; ".join(hits)))
    zip_href_hits = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or skip_parts.intersection(path.parts) or path.suffix.lower() in skip_suffixes:
            continue
        if path.parent.name == "tests":
            continue
        try:
            file_text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if path.name == "robots.txt":
            continue
        if 'href="' in file_text and ("/holiday/host-kit/" + "files/" in file_text or "CyberDadKit-Holiday-Host-Kit.zip" in file_text):
            zip_href_hits.append(path.relative_to(ROOT).as_posix())
        if 'href="' in file_text and ("/holiday/travel-adventure/" + "files/" in file_text or "CyberDadKit-Thanksgiving-Travel-Adventure.zip" in file_text):
            zip_href_hits.append(path.relative_to(ROOT).as_posix())
    check(zip_href_hits == [], "no public page links an unlisted holiday ZIP path" + ("" if not zip_href_hits else ": " + ", ".join(zip_href_hits)))
    built_sitemap = ROOT / "_site" / "sitemap.xml"
    if built_sitemap.is_file():
        sitemap_text = built_sitemap.read_text(encoding="utf-8")
        check("/holiday/host-kit/files/" not in sitemap_text and "CyberDadKit-Holiday-Host-Kit.zip" not in sitemap_text, "built sitemap omits the Host Kit ZIP")
        check("/holiday/travel-adventure/files/" not in sitemap_text and "CyberDadKit-Thanksgiving-Travel-Adventure.zip" not in sitemap_text, "built sitemap omits the Travel Adventure ZIP")
    built_zip = ROOT / "_site" / "holiday" / "host-kit" / "files" / "CyberDadKit-Holiday-Host-Kit.zip"
    if built_zip.is_file():
        check(sha256(built_zip) == HOST_KIT_ZIP_SHA, "built _site Host Kit ZIP sha256 matches")
    built_travel_zip = ROOT / "_site" / "holiday" / "travel-adventure" / "files" / "CyberDadKit-Thanksgiving-Travel-Adventure.zip"
    if built_travel_zip.is_file():
        check(sha256(built_travel_zip) == TRAVEL_ZIP_SHA, "built _site Travel Adventure ZIP sha256 matches")

    # Sprint 1113: GA4 buy_click listener. One delegated click handler, shipped in _includes/ga4.html.
    buy_click_marker = "gtag('event', 'buy_click', { product_name: name, link_url: a.href, transport_type: 'beacon' })"
    ga_include = (ROOT / "_includes" / "ga4.html").read_text(encoding="utf-8")
    check(ga_include.count(buy_click_marker) == 1, "_includes/ga4.html has the buy_click listener once")
    begin_checkout_marker = "gtag('event', 'begin_checkout', { currency: 'USD', value: value, items: [item], transport_type: 'beacon' })"
    check(ga_include.count(begin_checkout_marker) == 1, "_includes/ga4.html sends begin_checkout once per buy click")
    check("utm_" not in ga_include, "GA include adds no internal UTM parameters")
    check("preventDefault" not in ga_include, "buy_click listener never calls preventDefault")
    check("G-5B1LNCPB56" in ga_include and ga_include.count("googletagmanager.com/gtag/js") == 1, "GA include keeps the one existing property and loader")
    check(not ga_include.endswith("\n"), "_includes/ga4.html keeps no trailing newline")
    check("navigator.sendBeacon" in ga_include and "https://www.google-analytics.com/g/collect" in ga_include, "ga4.html has a sendBeacon fallback to the GA4 web collect endpoint")
    check("api_secret" not in ga_include, "fallback does not use a Measurement Protocol secret")
    check("setTimeout" not in ga_include and "await " not in ga_include, "buy_click listener adds no delay before navigation")
    check("google_tag_data" in ga_include and "google_tag_manager" in ga_include, "fallback runs only when the gtag library is not ready")
    check("tt=internal" in ga_include, "fallback marks cdk_qa traffic as traffic_type internal")
    check("sendCollect('buy_click'" in ga_include and "sendCollect('begin_checkout'" in ga_include, "fallback sends buy_click and begin_checkout")
    check(ga_include.count("window.gtag('event', 'buy_click'") == 1 and ga_include.count("sendCollect('buy_click'") == 1, "ready path and fallback each send buy_click once")
    check("var clientId = cid();" in ga_include and ga_include.count("sendCollect('buy_click', { product_name: name, link_url: a.href, transport_type: 'beacon' }, clientId)") == 1 and ga_include.count("sendCollect('begin_checkout', { currency: 'USD', value: value, items: [item], transport_type: 'beacon' }, clientId)") == 1, "fallback computes one client id per click and passes it to both collect calls")
    check("skips quietly if gtag is missing" not in ga_include, "ga4.html comment no longer says the listener skips when gtag is missing")
    built_site = ROOT / "_site"
    if (built_site / "holiday" / "index.html").is_file():
        for rel in ("holiday/index.html", "holiday/sample/index.html", "index.html"):
            built = (built_site / rel).read_text(encoding="utf-8")
            check(built.count(buy_click_marker) == 1, f"built _site/{rel} has the buy_click listener once")
        for built_page in sorted(built_site.rglob("*.html")):
            built = built_page.read_text(encoding="utf-8", errors="replace")
            if 'href="https://buy.stripe.com/' in built:
                check(built.count(buy_click_marker) == 1, f"built {built_page.relative_to(built_site)} has a buy link and the buy_click listener once")
                check(built.count(begin_checkout_marker) == 1, f"built {built_page.relative_to(built_site)} has a buy link and the begin_checkout event once")
    ops_names = list(ROOT.glob("CyberDadKit-Gather-and-Play-Ops-Review*")) + list(ROOT.glob("**/source/build.py"))
    check(ops_names == [], "Ops archive and source builder are not in the repo")

    delivery_path = removed[0]
    check(store_html.count(PAYMENT_URL) == 2, "Gather & Play payment URL still appears twice on /holiday/")
    check("buy.stripe.com" not in sample_html, "sample redirect stub has no Stripe href")
    check(">Buy Gather &amp; Play for $7.99 USD</a>" in store_html, "Gather & Play buy button text is unchanged")
    check(store_html.find('id="holiday-checkout"') < store_html.find('id="bundle-checkout-holiday"'), "bundle callout is below the Gather & Play buy button")
    check(store_html.find('class="hday-facts"') < store_html.find('id="trivia-bundle"') < store_html.find('id="listing-title"'), "bundle callout sits after the facts list and before the product listing")
    check(store_html.count('href="' + BUNDLE_PAYMENT_URL + '"') == 1, "/holiday/ has one bundle href")
    holiday_extra = {
        "trivia-checkout-holiday": TRIVIA_PAYMENT_URL,
        "host-planner-checkout-holiday": PLANNER_PAYMENT_URL,
        "table-set-checkout-holiday": TABLE_SET_PAYMENT_URL,
        "travel-adventure-checkout-holiday": TRAVEL_PAYMENT_URL,
        "kids-checkout-holiday": KIDS_PAYMENT_URL,
        # one-page shop: the Kids' Table bundle card was removed from /holiday/
        "host-kit-checkout-holiday": HOST_KIT_PAYMENT_URL,
    }
    for button_id, url in holiday_extra.items():
        check(re.search(rf'id="{button_id}"[^>]*href="{re.escape(url)}"', store_html) is not None, f"/holiday/ has buy button {button_id}")
    # Sprint 1113: Travel Adventure is reachable near the top of /holiday/ on mobile (nav item plus one text line
    # before the free sample round), with no extra Stripe href.
    check('<li><a href="/holiday/travel-adventure/">Travel Adventure</a></li>' in store_html, "/holiday/ nav links the Travel Adventure page")
    ta_top_at = store_html.find('id="travel-adventure-top"')
    check(0 < ta_top_at < store_html.find('id="updates"'), "/holiday/ Travel Adventure text line sits before the signup block")
    check("buy.stripe.com" not in element_text(store_html, "travel-adventure-top") and 'href="https://buy.stripe.com' not in store_html[ta_top_at:store_html.find('id="updates"')], "/holiday/ Travel Adventure top line has no Stripe href")
    check("The Great Thanksgiving Travel Adventure" in store_html, "/holiday/ names The Great Thanksgiving Travel Adventure")
    check("USD $4.99 one-time, US customers only." in store_html, "/holiday/ uses the exact Travel Adventure price phrase")
    check(store_html.count(TA_PRODUCT_LINK) >= 2, "/holiday/ has plain text links to the Travel Adventure page")
    check("utm_campaign=ap006_travel" not in store_html and "utm_medium=internal" not in store_html, "/holiday/ in-site Travel Adventure links have no UTMs")
    check("data-placeholder" not in store_html, "/holiday/ has no checkout placeholder attribute")
    check("/holiday/assets/shop/travel-adventure-cover-240.webp" in store_html and (ROOT / "holiday/assets/shop/travel-adventure-cover-240.webp").is_file() and (ROOT / TRAVEL_COVER.lstrip("/")).is_file(), "/holiday/ includes the Travel Adventure cover image (downscaled copy of the festive cover)")
    buy_counts = Counter(BUY_HREF_RE.findall(store_html))
    base_html = subprocess.check_output(
        ["git", "show", f"{BUY_HREF_BASE}:holiday/index.html"],
        cwd=ROOT,
        text=True,
    )
    base_counts = Counter(BUY_HREF_RE.findall(base_html))
    check(
        buy_counts == base_counts == UNCHANGED_BUY_HREFS,
        "/holiday/ buy.stripe.com href counts are unchanged",
    )
    check('href="/holiday/trivia/">Christmas Trivia</a>' in store_html, "holiday nav links to Christmas Trivia")
    check(not (HOLIDAY / "BUNDLE-CALLOUT-SNIPPET.html").exists(), "bundle snippet file is not a page")
    config = (ROOT / "_config.yml").read_text(encoding="utf-8")
    check("holiday/trivia" not in config and "assets/trivia" not in config, "Jekyll config does not exclude trivia")
    check("Disallow: /holiday/trivia" not in robots, "robots.txt does not block trivia")

    for rel, digest in TRIVIA_FILES.items():
        path = ROOT / rel
        check(path.is_file() and sha256(path) == digest, f"trivia hash {rel}")
        if "/previews/" in rel:
            width, height = struct.unpack(">II", path.read_bytes()[16:24])
            check((width, height) == (1391, 1800), f"{rel} is 1391x1800")

    trivia_html = body(TRIVIA_PAGES[0])
    trivia = parse(TRIVIA_PAGES[0])
    trivia_pay = [a for a in trivia.anchors if a.get("id") == "trivia-checkout"]
    check(len(trivia_pay) == 1 and trivia_pay[0].get("href") == TRIVIA_PAYMENT_URL, "trivia buy href is exact")
    check(f'data-payment-link="{TRIVIA_PAYMENT_URL}"' in trivia_html, "trivia checkout attribute matches the buy href")
    check(trivia_html.count(TRIVIA_PAYMENT_URL) == 2, "trivia page carries the buy URL on the attribute and the href")
    check(trivia_html.count('href="' + BUNDLE_PAYMENT_URL + '"') == 1, "trivia page has one bundle href")
    check(PAYMENT_URL not in trivia_html, "trivia page does not use the Gather & Play payment URL")
    for page in TRIVIA_PAGES:
        html = page.read_text(encoding="utf-8")
        label = page.relative_to(ROOT).as_posix()
        check(delivery_path not in html, f"{label} has no delivery path")
        check("G-5B1LNCPB56" in html or "{% include ga4.html %}" in html, f"{label} includes the site GA4 id")
        if label == "holiday/trivia/sample/index.html":
            check(
                html.count("layout: null") == 1
                and "sitemap: false" in html
                and "{% include ga4.html %}" in html
                and "window.location.replace" in html,
                f"{label} is a layout-null noindex redirect stub that includes GA4",
            )
            check("G-5B1LNCPB56" in html or "{% include ga4.html %}" in html, f"{label} includes the site GA4 id")
        else:
            check("{%" not in html and "layout:" not in html, f"{label} is static HTML, copied as-is by Jekyll")
        doc = parse(page)
        urls = re.findall(r'(?:href|src)="([^"]*)"', html)
        urls += re.findall(r'content="(https://[^"]+)"', html)
        for url in urls:
            if url.startswith("mailto:"):
                check(url.startswith("mailto:ruel@getcyberdadkit.com"), f"{label} mailto {url}")
                continue
            if url.startswith("#"):
                check(url[1:] in doc.ids, f"{label} anchor {url}")
                continue
            if url in {TRIVIA_PAYMENT_URL, BUNDLE_PAYMENT_URL, "https://www.googletagmanager.com/gtag/js?id=G-5B1LNCPB56"}:
                continue
            if url.startswith("https://getcyberdadkit.com"):
                path = url[len("https://getcyberdadkit.com"):] or "/"
            elif url.startswith("/"):
                path = url
            else:
                check(False, f"{label} unrecognized reference {url}")
                continue
            path = path.split("#", 1)[0]
            check(path in ROUTES and ROUTES[path].is_file(), f"{label} link {url}")
    check('href="/holiday/trivia/refund/"' in trivia_html, "trivia page links to the refund route")
    check('href="/holiday/travel-adventure/"' in TRIVIA_PAGES[1].read_text(encoding="utf-8"), "trivia sample redirect points at the Travel Adventure page")
    check("buy.stripe.com" not in TRIVIA_PAGES[1].read_text(encoding="utf-8"), "sample page does not sell")
    check("buy.stripe.com" not in TRIVIA_PAGES[2].read_text(encoding="utf-8"), "refund page does not sell")

    for rel in TRIVIA_SAMPLE_PDFS:
        info = subprocess.run(["pdfinfo", str(ROOT / rel)], capture_output=True, check=True, text=True).stdout
        text = subprocess.run(["pdftotext", str(ROOT / rel), "-"], capture_output=True, check=True, text=True).stdout
        pages = [ln for ln in info.splitlines() if ln.startswith("Pages:")]
        check(pages and pages[0].split()[-1] == "3", f"{rel} is the 3-page sample")
        check("getcyberdadkit.com/holiday/trivia/" in text, f"{rel} prints the trivia page URL")
        check("Round 1" in text, f"{rel} is Round 1")

    gp_files = []
    bundle_files = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or skip_parts.intersection(path.parts) or path.suffix.lower() in skip_suffixes:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        rel = path.relative_to(ROOT).as_posix()
        if PAYMENT_URL in text:
            gp_files.append(rel)
        if BUNDLE_PAYMENT_URL in text:
            bundle_files.append(rel)
    check(sorted(gp_files) == [
        "holiday/gather-and-play/index.html",
        "holiday/index.html",
        "holiday/product.json",
        "tests/check_holiday_one_page.py",
        "tests/check_holiday_storefront.py",
    ], "Gather & Play payment URL is unchanged everywhere it appears" + ("" if not gp_files else ": " + ", ".join(sorted(gp_files))))
    check(sorted(bundle_files) == [
        "tests/check_holiday_funnel.py",
        "tests/check_holiday_one_page.py",
        "tests/check_holiday_storefront.py",
    ], "bundle payment URL is on no page (bundle cards removed) and only in tests" + ("" if not bundle_files else ": " + ", ".join(sorted(bundle_files))))
    for rel, digest in PIN_FILES.items():
        path = ROOT / rel
        check(path.is_file() and sha256(path) == digest, f"pin hash {rel}")
    for rel in TA_PREVIEW_PINS:
        path = ROOT / rel
        check(path.is_file(), f"Travel Adventure preview pin exists: {rel}")
        width, height = png_ihdr_size(path)
        check(width <= 600, f"Travel Adventure preview pin {rel} is at most 600px wide (got {width}x{height})")
    for rel in TA_DROPPED_PREVIEW_PINS:
        check(not (ROOT / rel).exists(), f"Travel Adventure preview pin is not hosted: {rel}")
    config_text = (ROOT / "_config.yml").read_text(encoding="utf-8")
    exclude_block = config_text.split("exclude:", 1)[-1].split("\n# Include", 1)[0]
    check("holiday/pins" not in exclude_block and not re.search(r"(?m)^  - holiday/?\s*$", exclude_block), "pin directory is not excluded from the Jekyll build")
    for rel in ("holiday/index.html", "holiday/refund/index.html"):
        front = (ROOT / rel).read_text(encoding="utf-8").split("---", 2)[1]
        check("sitemap: false" not in front, f"{rel} does not set sitemap: false")
        check("layout: null" in front, f"{rel} keeps layout null")
    sample_front = (ROOT / "holiday" / "sample" / "index.html").read_text(encoding="utf-8").split("---", 2)[1]
    check("sitemap: false" in sample_front and "layout: null" in sample_front, "holiday/sample/index.html is layout null and sitemap: false")
    trivia_sample_front = (ROOT / "holiday" / "trivia" / "sample" / "index.html").read_text(encoding="utf-8").split("---", 2)[1]
    check("sitemap: false" in trivia_sample_front and "layout: null" in trivia_sample_front, "holiday/trivia/sample/index.html is layout null and sitemap: false")

    check(store_html.count(PAYMENT_URL) == 2, "storefront payment URL still appears twice, unchanged")
    check("buy.stripe.com" not in sample_html, "sample redirect stub has no Stripe href (storefront block)")
    check(title_text(store_html) == HOLIDAY_TITLE, "holiday title")
    check(meta_content(store_html, "name", "description") == HOLIDAY_DESC, "holiday description")
    check(meta_content(store_html, "property", "og:title") == HOLIDAY_OG_TITLE, "holiday og:title")
    check(meta_content(store_html, "property", "og:description") == HOLIDAY_DESC, "holiday og:description matches description")
    check(meta_content(store_html, "property", "og:image") == PRODUCT_IMAGE, "holiday og:image is the landscape share card")
    check('rel="canonical" href="https://getcyberdadkit.com/holiday/"' in store_html, "holiday canonical")
    check("Gather" in title_text(sample_html), "sample redirect title names Gather & Play")
    check('rel="canonical" href="https://getcyberdadkit.com/holiday/travel-adventure/"' in sample_html, "sample canonical points at the Travel Adventure page")
    check('name="robots" content="noindex, follow"' in sample_html, "sample redirect is noindex, follow")
    check("sitemap: false" in sample_path.read_text(encoding="utf-8") and "layout: null" in sample_path.read_text(encoding="utf-8"), "sample redirect stays out of the sitemap")
    check("{% include ga4.html %}" in sample_html, "sample redirect includes the site GA4 tag")
    check("window.location.replace" in sample_html, "sample redirect uses location.replace")
    check('content="0; url=https://getcyberdadkit.com/holiday/travel-adventure/"' in sample_html, "sample meta refresh is the plain Travel Adventure URL")
    check('<a href="/holiday/travel-adventure/">Go to The Great Thanksgiving Travel Adventure</a>' in sample_html, "sample has a visible no-JS fallback link")
    for label, text in (("holiday title", HOLIDAY_TITLE), ("holiday description", HOLIDAY_DESC)):
        check(50 <= len(text) <= 60 if "title" in label else 140 <= len(text) <= 160, f"{label} length {len(text)}")
        check(not re.search(r"\bCDK\b", text), f"{label} has no CDK")
    blocks = json_ld_blocks(store_html)
    check(len(blocks) == 1, "holiday page has one JSON-LD block")
    product = blocks[0] if blocks else {}
    offer = product.get("offers", {}) if isinstance(product, dict) else {}
    brand = product.get("brand", {}) if isinstance(product, dict) else {}
    brand_name = brand.get("name") if isinstance(brand, dict) else brand
    check(product.get("@context") == "https://schema.org" and product.get("@type") == "Product", "JSON-LD is a schema.org Product")
    check(product.get("name") == manifest["public_name"], "JSON-LD name matches product.json")
    check(product.get("description") == HOLIDAY_DESC, "JSON-LD description matches the meta description")
    check(product.get("image") == PRODUCT_IMAGE, "JSON-LD image is the landscape share card")
    check(brand_name == "CyberDadKit", "JSON-LD brand is CyberDadKit")
    check(product.get("sku") == "gather_and_play_v1", "JSON-LD sku")
    check(offer.get("@type") == "Offer", "JSON-LD offer type")
    check(offer.get("price") == manifest["price"]["amount"] == "7.99", "JSON-LD price matches product.json 7.99")
    check(offer.get("priceCurrency") == manifest["price"]["currency"] == "USD", "JSON-LD currency matches product.json USD")
    check(offer.get("availability") == "https://schema.org/InStock", "JSON-LD availability InStock")
    check(offer.get("url") == "https://getcyberdadkit.com/holiday/", "JSON-LD offer url")
    check(offer.get("areaServed") == "US", "JSON-LD areaServed US")
    check(not has_key(product, "aggregateRating") and not has_key(product, "review") and not has_key(product, "reviews"), "JSON-LD has no rating or review")
    check(json_ld_blocks(sample_html) == [] and json_ld_blocks(refund_html) == [], "Product JSON-LD is only on /holiday/")

    for key in ("pinterest_domain_verify", "google_site_verification"):
        check(active_config_value(config_text, key) in (None, ""), f"{key} is unset in _config.yml")
    verification = (ROOT / "_includes" / "site-verification.html").read_text(encoding="utf-8")
    layout = (ROOT / "_layouts" / "default.html").read_text(encoding="utf-8")
    check('{% if page.cd_business_home and site.pinterest_domain_verify %}' in verification, "Pinterest meta renders only when the homepage key is set")
    check('{% if page.cd_business_home and site.google_site_verification %}' in verification, "Google meta renders only when the homepage key is set")
    check('name="p:domain_verify"' in verification and 'name="google-site-verification"' in verification, "verification include contains both meta names")
    check(layout.count("site-verification.html") == 1 and "page.cd_business_home" in layout, "verification include is attached from the homepage head branch")
    home_source = (ROOT / "index.html").read_text(encoding="utf-8")
    check("p:domain_verify" not in home_source and "google-site-verification" not in home_source, "homepage content file has no verification meta")

    privacy_redirect = (ROOT / "privacy" / "index.html").read_text(encoding="utf-8")
    privacy_front = privacy_redirect.split("---", 2)[1]
    check('http-equiv="refresh" content="0; url=/cyberdadkit-privacy-policy.html"' in privacy_redirect, "privacy redirect target")
    check('rel="canonical" href="https://getcyberdadkit.com/cyberdadkit-privacy-policy.html"' in privacy_redirect, "privacy redirect canonical")
    check('name="robots" content="noindex"' in privacy_redirect, "privacy redirect is noindex")
    check('href="/cyberdadkit-privacy-policy.html"' in privacy_redirect, "privacy redirect has a visible link fallback")
    check("sitemap: false" in privacy_front and "layout: null" in privacy_front, "privacy redirect stays out of the sitemap")
    policy_html = (ROOT / "cyberdadkit-privacy-policy.html").read_text(encoding="utf-8")
    adsense_hits = repo_adsense_hits()
    print("note  AdSense grep (adsbygoogle, pagead2, googlesyndication, ca-pub-; docs excluded):")
    for rel, lineno, line in adsense_hits:
        role = "served" if rel in SERVED_ADSENSE_FILES else "not referenced by a page"
        print(f"note  {role}: {rel}:{lineno}: {line}")
    hit_files = {rel for rel, _, _ in adsense_hits}
    check(hit_files == SERVED_ADSENSE_FILES | UNUSED_ADSENSE_FILES, "AdSense grep matches only the known layout files")
    if hit_files & SERVED_ADSENSE_FILES:
        check("AdSense" in policy_html, "privacy policy keeps the AdSense claim while served pages load AdSense")
        check("Some pages on this site show ads served by Google AdSense" in policy_html, "AdSense claim sentence unchanged")
        check("Last updated: November 27, 2026" in policy_html, "privacy policy date matches the checkout consent update")
    else:
        check("AdSense" not in policy_html, "privacy policy contains no AdSense")

    site_dir = ROOT / "_site"
    if (site_dir / "index.html").is_file() and (site_dir / "sitemap.xml").is_file():
        home_built = (site_dir / "index.html").read_text(encoding="utf-8")
        home_head = home_built.split("</head>", 1)[0]
        pin_meta = '<meta name="p:domain_verify" content="e605957bd175bdad99f3c795c6338238"/>'
        gate_at = layout.find('{% if page.url == "/" %}')
        gate_end = layout.find("{% endif %}", gate_at) if gate_at != -1 else -1
        check(
            gate_at != -1
            and gate_end > gate_at
            and layout[gate_at:gate_end].count(pin_meta) == 1
            and layout.count(pin_meta) == 1
            and home_built.count(pin_meta) == 1
            and home_built.count('name="p:domain_verify"') == 1,
            "homepage serves one Pinterest domain verify meta from the page.url == \"/\" gate",
        )
        check('name="google-site-verification"' not in home_head, "built homepage has no Google verification meta while unset")
        check('content=""' not in home_head, "built homepage head has no empty meta content")
        pin_elsewhere = []
        for rel in (
            "holiday/index.html",
            "holiday/travel-adventure/index.html",
            "page2/index.html",
        ):
            built = site_dir / rel
            if built.is_file() and 'name="p:domain_verify"' in built.read_text(encoding="utf-8", errors="ignore"):
                pin_elsewhere.append(rel)
        check(
            pin_elsewhere == [],
            "built holiday, Travel Adventure, and page 2 have no p:domain_verify"
            + ("" if not pin_elsewhere else ": " + ", ".join(pin_elsewhere)),
        )
        for rel, digest in PIN_FILES.items():
            built = site_dir / rel
            check(built.is_file() and sha256(built) == digest, f"built pin {rel}")
        for rel in TA_PREVIEW_PINS:
            built = site_dir / rel
            check(built.is_file(), f"built Travel Adventure preview pin exists: {rel}")
            width, height = png_ihdr_size(built)
            check(width <= 600, f"built Travel Adventure preview pin {rel} is at most 600px wide (got {width}x{height})")
        for rel in TA_DROPPED_PREVIEW_PINS:
            check(not (site_dir / rel).exists(), f"built Travel Adventure preview pin is not hosted: {rel}")
        sitemap = (site_dir / "sitemap.xml").read_text(encoding="utf-8")
        for loc in (
            "https://getcyberdadkit.com/holiday/",
            "https://getcyberdadkit.com/holiday/travel-adventure/",
        ):
            check(f"<loc>{loc}</loc>" in sitemap, f"sitemap includes {loc}")
        check("https://getcyberdadkit.com/holiday/refund/" not in sitemap, "sitemap omits the holiday refund page")
        check("https://getcyberdadkit.com/holiday/sample/" not in sitemap, "sitemap omits the noindex sample redirect")
        check("https://getcyberdadkit.com/holiday/trivia/sample/" not in sitemap, "sitemap omits the noindex trivia sample redirect")
        table_set_refund_loc = "https://getcyberdadkit.com/holiday/table-set/refund/"
        travel_refund_loc = "https://getcyberdadkit.com/holiday/travel-adventure/refund/"
        if f"<loc>{table_set_refund_loc}</loc>" in sitemap:
            check(f"<loc>{travel_refund_loc}</loc>" in sitemap, "sitemap includes the Travel Adventure refund page")
        removed_delivery = "/holiday/" + "delivery"
        check(removed_delivery not in sitemap, "sitemap has no removed delivery URL")
        check("https://getcyberdadkit.com/privacy/" not in sitemap and "/privacy/index.html" not in sitemap, "sitemap omits /privacy/")
        built_privacy = (site_dir / "privacy" / "index.html").read_text(encoding="utf-8")
        check('content="0; url=/cyberdadkit-privacy-policy.html"' in built_privacy, "built /privacy/ keeps the redirect target")
        check('href="https://getcyberdadkit.com/cyberdadkit-privacy-policy.html"' in built_privacy, "built /privacy/ keeps the canonical")
        built_holiday = (site_dir / "holiday" / "index.html").read_text(encoding="utf-8")
        check("<title>" in built_holiday and 'name="description"' in built_holiday, "built holiday/index.html has a title and description")
        built_sample = (site_dir / "holiday" / "sample" / "index.html").read_text(encoding="utf-8")
        check("<title>" in built_sample and 'rel="canonical" href="https://getcyberdadkit.com/holiday/travel-adventure/"' in built_sample, "built holiday/sample/index.html is the Travel Adventure redirect")
        check("G-5B1LNCPB56" in built_sample, "built holiday/sample/index.html includes the GA4 property")
        print("note  built _site sitemap and homepage head checked")
    else:
        print("note  _site not present; skipped built sitemap and homepage head checks")

    # Thanksgiving Host Planner and Kids' Table Activity Pack
    require_live = "--require-live-links" in sys.argv[1:]
    for rel, digest in THANKSGIVING_FILES.items():
        path = ROOT / rel
        check(path.is_file() and sha256(path) == digest, f"thanksgiving preview hash {rel}")
        if path.is_file():
            width, height = struct.unpack(">II", path.read_bytes()[16:24])
            check((width, height) == (1391, 1800), f"{rel} is 1391x1800")
    copy_banned = re.compile(r"guarantee|shield|\bCDK\b|california|\b(?:my|our) (?:son|daughter|kids?|child|children|wife|family)\b", re.I)
    pending = []
    for slug, (price, buy_id, placeholder, refund_id, refund_text) in THANKSGIVING_PRODUCTS.items():
        product = HOLIDAY / slug / "index.html"
        refund = HOLIDAY / slug / "refund" / "index.html"
        check(product.is_file() and refund.is_file(), f"{slug} product and refund pages exist")
        if not (product.is_file() and refund.is_file()):
            continue
        html = product.read_text(encoding="utf-8")
        refund_html = refund.read_text(encoding="utf-8")
        doc = parse(product)
        pay = [a for a in doc.anchors if a.get("id") == buy_id]
        href = pay[0].get("href", "") if len(pay) == 1 else ""
        check(href == placeholder or bool(LIVE_LINK.match(href)), f"{slug} buy href is its placeholder or a live Stripe link")
        check(html.count(f'data-payment-link="{href}"') == 1 and html.count(f'"{href}"') == 2, f"{slug} checkout attribute matches the buy href")
        enabled = f'data-checkout-enabled="true" data-payment-link="{href}"' in html
        check(enabled == bool(LIVE_LINK.match(href)), f"{slug} checkout is enabled only with a live link")
        if href == placeholder:
            pending.append(placeholder)
            check("TODO: replace " + placeholder in html, f"{slug} placeholder is marked TODO")
        check(price in element_text(html, buy_id) and "USD" in element_text(html, buy_id), f"{slug} button names {price} USD")
        check(html.find("Stripe checkout displays CyberDad Kit.") < html.find(f'id="{buy_id}"'), f"{slug} merchant notice is before the pay link")
        check(US_ELIGIBILITY in html and US_ELIGIBILITY in refund_html, f"{slug} states US eligibility")
        check("After a successful payment, Stripe's confirmation screen shows the download link." in html, f"{slug} says Stripe's confirmation screen shows the download link")
        check("with your checkout email address" in html, f"{slug} keeps the checkout-email re-send instruction")
        check(" ".join(element_text(html, refund_id).split()) == refund_text, f"{slug} product page refund wording is exact")
        refund_page_text = refund_text
        if slug == "kids-table":
            refund_page_text = refund_text.replace(
                "This policy applies only to Kids' Table Activity Pack and does not limit your statutory rights.",
                "This policy does not limit your statutory rights.",
            )
        check(" ".join(element_text(refund_html, refund_id).split()) == refund_page_text, f"{slug} refund page wording is exact")
        check(f'href="/holiday/{slug}/refund/"' in html, f"{slug} links its refund page")
        check("buy.stripe.com" not in refund_html and not any(p in refund_html for p in STRIPE_PLACEHOLDERS), f"{slug} refund page does not sell")
        for label, page_html in ((slug, html), (slug + " refund", refund_html)):
            visible = re.sub(r"<!--.*?-->", "", page_html, flags=re.S)
            check(not copy_banned.search(visible), f"{label} copy has no banned terms")
            check("PO Box 940061, Maitland, FL 32794" in page_html, f"{label} uses the PO Box")
            check("CyberDadKit" in page_html, f"{label} uses CyberDadKit")
            check("G-5B1LNCPB56" in page_html, f"{label} includes the site GA4 id")
            check("{%" not in page_html and "layout:" not in page_html and "sitemap: false" not in page_html, f"{label} is static HTML that jekyll-sitemap lists")
            check("drive.google.com" not in page_html and "docs.google.com" not in page_html, f"{label} has no Drive delivery URL")
            check(not re.search(r'href="[^"]+\.(?:pdf|zip)"', page_html, re.I) and "download=" not in page_html, f"{label} links no PDF or ZIP")
            check(not re.search(r'href=["\']#["\']', page_html), f"{label} has no empty hash href")
            check(not internal.search(visible), f"{label} omits internal status wording")
            page_doc = parse(product if label == slug else refund)
            urls = re.findall(r'(?:href|src)="([^"]*)"', page_html)
            urls += re.findall(r'content="(https://[^"]+)"', page_html)
            for url in urls:
                if url.startswith("mailto:"):
                    check(url.startswith("mailto:ruel@getcyberdadkit.com"), f"{label} mailto {url}")
                    continue
                if url.startswith("#"):
                    check(url[1:] in page_doc.ids, f"{label} anchor {url}")
                    continue
                if url in STRIPE_PLACEHOLDERS or LIVE_LINK.match(url) or url == "https://www.googletagmanager.com/gtag/js?id=G-5B1LNCPB56":
                    continue
                if url.startswith("https://getcyberdadkit.com"):
                    path = url[len("https://getcyberdadkit.com"):] or "/"
                elif url.startswith("/"):
                    path = url
                else:
                    check(False, f"{label} unrecognized reference {url}")
                    continue
                path = path.split("#", 1)[0]
                check(path in ROUTES and ROUTES[path].is_file(), f"{label} link {url}")
            for img in page_doc.images:
                src = img.get("src", "").lstrip("/")
                festive = src.startswith("assets/img/festive/") and (ROOT / src).is_file()
                check(src in THANKSGIVING_FILES or festive, f"{label} image is a real preview or festive cover: {img.get('src')}")

    kids_html = (HOLIDAY / "kids-table" / "index.html").read_text(encoding="utf-8")
    kids_refund_html = (HOLIDAY / "kids-table" / "refund" / "index.html").read_text(encoding="utf-8")
    kids_doc = parse(HOLIDAY / "kids-table" / "index.html")
    bundle_pay = [a for a in kids_doc.anchors if a.get("id") == "kids-bundle-checkout"]
    bundle_href = bundle_pay[0].get("href", "") if len(bundle_pay) == 1 else ""
    check(bundle_href == "STRIPE_LINK_KIDS_BUNDLE" or bool(LIVE_LINK.match(bundle_href)), "kids bundle buy href is its placeholder or a live Stripe link")
    check(bundle_href not in {PAYMENT_URL, TRIVIA_PAYMENT_URL, BUNDLE_PAYMENT_URL}, "kids bundle does not reuse another product's link")
    if bundle_href == "STRIPE_LINK_KIDS_BUNDLE":
        pending.append(bundle_href)
        check("STRIPE_LINK_KIDS_BUNDLE (1 place)" in kids_html, "kids bundle placeholder is marked TODO")
    check("$11.99" in element_text(kids_html, "kids-bundle-checkout"), "kids bundle button names $11.99")
    check(kids_html.find('id="kids-checkout"') < kids_html.find('id="bundle-title"') < kids_html.find('id="kids-bundle-checkout"'), "kids bundle callout sits below the pack's buy button")
    check(not re.search(r"bought separately|savings|\bsave \$|\bsave up|% off", kids_html, re.I), "kids bundle makes no savings or comparison claim")
    for label, page_html in (("kids-table", kids_html), ("kids-table refund", kids_refund_html)):
        check(" ".join(element_text(page_html, "kids-bundle-refund-wording").split()) == KIDS_BUNDLE_REFUND, f"{label} carries the bundle refund sentence")
    check(
        "does not promise automatic processing" not in kids_refund_html
        and "bought on its own" not in kids_refund_html
        and "applies only to" not in kids_refund_html,
        "kids refund page omits the extra policy sentences",
    )
    host_html = (HOLIDAY / "host-planner" / "index.html").read_text(encoding="utf-8")
    check("bundle" not in host_html.lower(), "host planner has no bundle (single product policy)")
    for p in STRIPE_PLACEHOLDERS:
        hits = []
        for path in HOLIDAY.rglob("*.html"):
            if p in path.read_text(encoding="utf-8"):
                hits.append(path.relative_to(ROOT).as_posix())
        allowed = ["holiday/host-planner/index.html"] if p == "STRIPE_LINK_HOST" else ["holiday/kids-table/index.html"]
        check(hits == [] or hits == allowed, f"{p} appears only on its product page" + ("" if hits in ([], allowed) else ": " + ", ".join(hits)))
    check(not (HOLIDAY / "host-planner" / "sample").exists() and not (HOLIDAY / "kids-table" / "sample").exists(), "no sample page without a small sample file")
    check('href="/holiday/host-planner/">Host Planner</a>' in store_html and 'href="/holiday/kids-table/">Kids\' Table</a>' in store_html, "holiday nav links to Host Planner and Kids' Table")
    check(store_html.find('id="trivia-bundle"') < store_html.find('id="thanksgiving-packs"') < store_html.find('id="listing-title"'), "Thanksgiving cards sit after the trivia callout and before the listing")
    check('href="/holiday/kids-table/#bundle"' in store_html, "/holiday/ card links the Kids' Table bundle")
    check(not any(p in store_html for p in STRIPE_PLACEHOLDERS), "/holiday/ carries no placeholder buy link")
    check("holiday/host-planner" not in config and "holiday/kids-table" not in config, "Jekyll config does not exclude the new pages")
    check("Disallow: /holiday/host-planner" not in robots and "Disallow: /holiday/kids-table" not in robots, "robots.txt does not block the new pages")
    drive_hits = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or skip_parts.intersection(path.parts) or path.suffix.lower() in skip_suffixes:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if re.search(r"drive\.google\.com/(?:file|uc|drive)", text) and path.relative_to(ROOT).as_posix().startswith("holiday/"):
            drive_hits.append(path.relative_to(ROOT).as_posix())
    check(drive_hits == [], "no Drive delivery URL under holiday/" + ("" if not drive_hits else ": " + ", ".join(drive_hits)))
    if pending:
        print("PENDING Stripe link placeholders: " + ", ".join(pending))
    if require_live:
        check(pending == [], "--require-live-links: every Thanksgiving buy button has a live Stripe link")

    # Travel Adventure product page and share card (lightweight /holiday/travel-adventure/).
    travel_page = HOLIDAY / "travel-adventure" / "index.html"
    travel_card = ROOT / "assets" / "share" / "holiday-travel-adventure.png"
    check(travel_page.is_file(), "Travel Adventure product page exists")
    check(travel_card.is_file(), "Travel Adventure share card exists")
    if travel_card.is_file():
        width, height = struct.unpack(">II", travel_card.read_bytes()[16:24])
        check((width, height) == (1200, 630), "Travel Adventure share card is 1200x630")
    if travel_page.is_file():
        travel_html = travel_page.read_text(encoding="utf-8")
        travel_doc = parse(travel_page)
        check("<title>Thanksgiving Road Trip Printables | Travel Adventure</title>" in travel_html, "Travel Adventure title matches the Growth handoff")
        check(meta_content(travel_html, "property", "og:title") == 'Thanksgiving Road Trip Printables | Travel Adventure', "Travel Adventure og:title matches the Growth title")
        check(meta_content(travel_html, "name", "description") == 'Heading out for Thanksgiving? Travel Adventure is a printable road-trip activity pack. Instant digital download for US customers. Print it before you leave.', "Travel Adventure meta description matches the Growth meta")
        check('<h1 id="product-title">Printable Activities for Your Thanksgiving Road Trip</h1>' in travel_html, "Travel Adventure H1 matches the Growth handoff")
        check(meta_content(travel_html, "property", "og:image") == "https://getcyberdadkit.com/assets/share/holiday-travel-adventure.png", "Travel Adventure og:image is the landscape share card")
        check(meta_content(travel_html, "property", "og:image:width") == "1200", "Travel Adventure og:image:width is 1200")
        check(meta_content(travel_html, "property", "og:image:height") == "630", "Travel Adventure og:image:height is 630")
        check(meta_content(travel_html, "name", "twitter:card") == "summary_large_image", "Travel Adventure twitter:card is summary_large_image")
        check(meta_content(travel_html, "name", "twitter:image") == "https://getcyberdadkit.com/assets/share/holiday-travel-adventure.png", "Travel Adventure twitter:image is the landscape share card")
        check(meta_content(travel_html, "name", "twitter:title") == 'Thanksgiving Road Trip Printables | Travel Adventure', "Travel Adventure twitter:title matches the Growth title")
        check(meta_content(travel_html, "name", "twitter:description") == 'Heading out for Thanksgiving? Travel Adventure is a printable road-trip activity pack. Instant digital download for US customers. Print it before you leave.', "Travel Adventure twitter:description matches the Growth meta")
        check('rel="canonical" href="https://getcyberdadkit.com/holiday/travel-adventure/"' in travel_html, "Travel Adventure canonical is exact")
        pay = [a for a in travel_doc.anchors if a.get("id") == "travel-adventure-checkout"]
        check(len(pay) == 1 and pay[0].get("href") == TRAVEL_PAYMENT_URL, "Travel Adventure buy href is the same URL as /holiday/")
        check(travel_html.count('href="' + TRAVEL_PAYMENT_URL + '"') == 1, "Travel Adventure page has one Travel Adventure Stripe href")
        hero_html = travel_html[travel_html.find('<section class="hday-hero'):travel_html.find("</section>", travel_html.find('<section class="hday-hero'))]
        check('id="travel-adventure-checkout" href="' + TRAVEL_PAYMENT_URL + '"' in hero_html, "Travel Adventure buy button sits in the hero, beside the price")
        check(travel_html.count('id="checkout"') == 1, "Travel Adventure page keeps one #checkout anchor for the nav Buy link")
        check('class="hday-hero hday-hero-buy-first"' in travel_html, "Travel Adventure hero puts the buy button before the cover on phones")
        festive_css = (ROOT / "assets" / "festive" / "festive.css").read_text(encoding="utf-8")
        check("body.festive .hday-hero.hday-hero-buy-first > .hday-shot { order: 5; }" in festive_css, "buy-first cover order rule is present and scoped to hday-hero-buy-first")
        buy_first_pages = [q.relative_to(ROOT).as_posix() for q in ROOT.rglob("*.html") if "_site" not in q.parts and "hday-hero-buy-first" in q.read_text(encoding="utf-8", errors="replace")]
        check("holiday/gather-and-play/index.html" in buy_first_pages, "Gather & Play page uses hday-hero-buy-first")
        check(set(buy_first_pages) <= {"holiday/gather-and-play/index.html", "holiday/travel-adventure/index.html", "planner/2027/index.html", "screen-free/index.html"}, "hday-hero-buy-first is only on the approved product pages")
        for page_no in ("02", "04"):
            preview_rel = f"/holiday/assets/previews/CyberDadKit-travel-adventure-page-{page_no}.png"
            check(f'src="{preview_rel}"' in travel_html, f"Travel Adventure page shows inside page {page_no}")
            check((ROOT / preview_rel.lstrip("/")).is_file(), f"Travel Adventure inside page {page_no} preview file exists")
        check("CyberDadKit-travel-adventure-page-03.png" not in travel_html, "Travel Adventure page no longer shows the page 3 bingo preview")
        check("airport" not in travel_html.lower(), "Travel Adventure page has no airport wording")
        check("The cover is above. These are pages 2 and 4, the word search and the Fall Trail Maze. They are pictures of the pages, not the file download. The answer key is on page 6 and is not shown here." in travel_html, "Travel Adventure previews paragraph names pages 2 and 4")
        check("The seller is CyberDad Kit LLC (CyberDadKit)." in travel_html, "Travel Adventure seller line uses the polished LLC (CyberDadKit) wording")
        check("The seller is CyberDad Kit LLC, CyberDadKit." not in travel_html, "Travel Adventure seller line no longer uses the comma form")
        check("does not promise automatic processing" not in travel_html, "Travel Adventure page no longer promises or disclaims a processing time")
        check("travel-adventure-page-06" not in store_html and "answer-key" not in store_html.lower(), "/holiday/ shows no Travel Adventure answer key image")
        check(travel_html.replace("a[href^=\"https://buy.stripe.com/\"]", "").count("buy.stripe.com") == 1, "Travel Adventure page adds only that Stripe href (buy_click selector excluded)")
        check("/holiday/travel-adventure/files/" not in travel_html and "CyberDadKit-Thanksgiving-Travel-Adventure.zip" not in travel_html, "Travel Adventure page does not link the unlisted ZIP")
        check("The Great Thanksgiving Travel Adventure" in travel_html, "Travel Adventure page uses the product name")
        check("USD $4.99 one-time, US customers only." in travel_html, "Travel Adventure page uses the exact price phrase")
        check("word search, Travel Bingo, a maze and a Thankful Travel Challenge" in travel_html, "Travel Adventure page keeps the existing activity list")
        check("Print at home and bring it along with a pencil or crayons." in travel_html, "Travel Adventure page keeps the existing print-and-go wording")
        check(
            '<a href="#travel-adventure-checkout">Ready for the road? Buy The Great Thanksgiving Travel Adventure for $4.99 USD.</a>' in travel_html,
            "Travel Adventure mid-page CTA points at the existing buy button",
        )
        check(US_ELIGIBILITY in travel_html, "Travel Adventure page states US eligibility")
        check("PO Box 940061, Maitland, FL 32794" in travel_html, "Travel Adventure page uses the PO Box")
        check("CyberDadKit" in travel_html, "Travel Adventure page uses CyberDadKit")
        check("G-5B1LNCPB56" in travel_html or "{% include ga4.html %}" in travel_html, "Travel Adventure page includes the site GA4 tag")
        check("sitemap: true" in travel_html and "sitemap: false" not in travel_html and "noindex" not in travel_html, "Travel Adventure page is a Jekyll page with sitemap: true and no noindex")
        check(not re.search(r'href="[^"]+\.(?:pdf|zip)"', travel_html, re.I) and "download=" not in travel_html, "Travel Adventure page links no PDF or ZIP")
        visible = re.sub(r"<!--.*?-->", "", travel_html, flags=re.S)
        check(not copy_banned.search(visible), "Travel Adventure copy has no banned terms")
        check("Tonight" not in travel_html and not re.search(r"\bNow\b", travel_html), "Travel Adventure page has no Tonight or Now urgency wording")
        check("\u2014" not in travel_html and "\u2013" not in travel_html, "Travel Adventure page has no em dashes")
        check("worldwide" not in travel_html.lower() and "guarantee" not in travel_html.lower(), "Travel Adventure page has no worldwide or guarantee")
        refund_href = 'href="/holiday/travel-adventure/refund/"'
        check(travel_html.count(refund_href) == 4, "Travel Adventure page links its refund page from the header, seller note, refund sentence, and footer")
        check('href="#support"' not in travel_html, "Travel Adventure refund links no longer point at #support")
        check(
            'That wording is also on <a href="/holiday/travel-adventure/refund/">The Great Thanksgiving Travel Adventure refund page</a>.' in travel_html,
            "Travel Adventure page uses the table-set refund sentence",
        )
        for ok, message in travel_rich_pin_checks(travel_html, "Travel Adventure source"):
            check(ok, message)
        buy_hrefs = BUY_HREF_RE.findall(travel_html)
        check(buy_hrefs == [TRAVEL_PAYMENT_URL], "Travel Adventure source has exactly one buy.stripe.com href")

    price_hits = []
    for path in ROOT.rglob("*.html"):
        if {".git", "_site", "vendor", ".jekyll-cache"}.intersection(path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if "og:price:amount" in text:
            price_hits.append(path.relative_to(ROOT).as_posix())
    price_hits.sort()
    check(
        price_hits == ["holiday/travel-adventure/index.html"],
        "og:price:amount appears only on the Travel Adventure page"
        + ("" if price_hits == ["holiday/travel-adventure/index.html"] else ": " + ", ".join(price_hits)),
    )
    check("og:price:amount" not in STORE.read_text(encoding="utf-8"), "/holiday/ source has no og:price:amount")
    built_travel = ROOT / "_site" / "holiday" / "travel-adventure" / "index.html"
    built_holiday = ROOT / "_site" / "holiday" / "index.html"
    built_home = ROOT / "_site" / "index.html"
    if built_travel.is_file():
        built_travel_html = built_travel.read_text(encoding="utf-8")
        for ok, message in travel_rich_pin_checks(built_travel_html, "Travel Adventure _site"):
            check(ok, message)
        built_buy_hrefs = BUY_HREF_RE.findall(built_travel_html)
        check(built_buy_hrefs == [TRAVEL_PAYMENT_URL], "built Travel Adventure page has exactly one buy.stripe.com href")
    else:
        print("note  _site Travel Adventure page not present; skipped built rich-pin checks")
    if built_holiday.is_file():
        holiday_built_html = built_holiday.read_text(encoding="utf-8")
        check("og:price:amount" not in holiday_built_html, "/holiday/ _site HTML has no og:price:amount")
        check(meta_content(holiday_built_html, "property", "og:type") != "product", "/holiday/ _site HTML has no og:type product")
    else:
        print("note  _site /holiday/ not present; skipped built holiday og:price check")
    if built_home.is_file():
        home_built_html = built_home.read_text(encoding="utf-8")
        check("og:price:amount" not in home_built_html, "homepage _site HTML has no og:price:amount")
        check(meta_content(home_built_html, "property", "og:type") != "product", "homepage _site HTML has no og:type product")
    else:
        print("note  _site homepage not present; skipped built homepage og:price check")

    travel_refund_page = HOLIDAY / "travel-adventure" / "refund" / "index.html"
    check(travel_refund_page.is_file(), "Travel Adventure refund page exists")
    if travel_refund_page.is_file():
        travel_refund_html = travel_refund_page.read_text(encoding="utf-8")
        # One-page shop: the product page is a redirect stub now, so the refund page is
        # compared with the product page wording as it stands on origin/main.
        if travel_page.is_file():
            check(
                " ".join(element_text(travel_html, "travel-adventure-refund-wording").split())
                == " ".join(element_text(travel_refund_html, "travel-adventure-refund-wording").split())
                and " ".join(element_text(travel_refund_html, "travel-adventure-refund-wording").split()) != "",
                "Travel Adventure refund page keeps the product page 7-day wording",
            )
        check('rel="canonical" href="https://getcyberdadkit.com/holiday/travel-adventure/refund/"' in travel_refund_html, "Travel Adventure refund canonical is exact")
        check(meta_content(travel_refund_html, "property", "og:image") == "https://getcyberdadkit.com/assets/share/holiday-travel-adventure.png", "Travel Adventure refund og:image is the share card")
        check(meta_content(travel_refund_html, "property", "og:image:width") == "1200", "Travel Adventure refund og:image:width is 1200")
        check(meta_content(travel_refund_html, "property", "og:image:height") == "630", "Travel Adventure refund og:image:height is 630")
        check(meta_content(travel_refund_html, "name", "twitter:card") == "summary_large_image", "Travel Adventure refund twitter:card is summary_large_image")
        check(meta_content(travel_refund_html, "name", "twitter:image") == "https://getcyberdadkit.com/assets/share/holiday-travel-adventure.png", "Travel Adventure refund twitter:image is the share card")
        table_set_refund_html = (HOLIDAY / "table-set" / "refund" / "index.html").read_text(encoding="utf-8")
        if "buy.stripe.com" not in table_set_refund_html:
            check("buy.stripe.com" not in travel_refund_html, "Travel Adventure refund page has no buy.stripe.com href")
        else:
            check(travel_refund_html.count('href="' + TRAVEL_PAYMENT_URL + '"') == 1, "Travel Adventure refund page uses the Travel Adventure Stripe href")
        check('href="/holiday/travel-adventure/"' in travel_refund_html, "Travel Adventure refund page links back to the product page")
        check("The Great Thanksgiving Travel Adventure" in travel_refund_html, "Travel Adventure refund page uses the product name")
        check("{%" not in travel_refund_html and "layout:" not in travel_refund_html and "sitemap: false" not in travel_refund_html, "Travel Adventure refund page is static HTML that the sitemap lists")
        check("\u2014" not in travel_refund_html and "\u2013" not in travel_refund_html, "Travel Adventure refund page has no em dashes")
        check("worldwide" not in travel_refund_html.lower() and "guarantee" not in travel_refund_html.lower() and "CDK" not in travel_refund_html, "Travel Adventure refund page has no worldwide, guarantee, or CDK")
        check(not re.search(r"\bA4\b", travel_refund_html), "Travel Adventure refund page has no A4")
        refund_doc = parse(travel_refund_page)
        urls = re.findall(r'(?:href|src)="([^"]*)"', travel_refund_html)
        urls += re.findall(r'content="(https://[^"]+)"', travel_refund_html)
        for url in urls:
            if url.startswith("mailto:"):
                check(url.startswith("mailto:ruel@getcyberdadkit.com"), f"Travel Adventure refund mailto {url}")
                continue
            if url.startswith("#"):
                check(url[1:] in refund_doc.ids, f"Travel Adventure refund anchor {url}")
                continue
            if url in STRIPE_PLACEHOLDERS or LIVE_LINK.match(url) or url == "https://www.googletagmanager.com/gtag/js?id=G-5B1LNCPB56":
                continue
            if url.startswith("https://getcyberdadkit.com"):
                path = url[len("https://getcyberdadkit.com"):] or "/"
            elif url.startswith("/"):
                path = url
            else:
                check(False, f"Travel Adventure refund unrecognized reference {url}")
                continue
            path = path.split("#", 1)[0]
            check(path in ROUTES and ROUTES[path].is_file(), f"Travel Adventure refund link {url}")
        built_refund = ROOT / "_site" / "holiday" / "travel-adventure" / "refund" / "index.html"
        if (ROOT / "_site" / "sitemap.xml").is_file():
            check(built_refund.is_file(), "built Travel Adventure refund page exists")
            if built_refund.is_file():
                import http.server
                import socketserver
                import threading
                import urllib.request

                class _QuietHandler(http.server.SimpleHTTPRequestHandler):
                    def __init__(self, *args, **kwargs):
                        super().__init__(*args, directory=str(ROOT / "_site"), **kwargs)

                    def log_message(self, fmt, *args):
                        return

                with socketserver.TCPServer(("127.0.0.1", 0), _QuietHandler) as httpd:
                    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
                    thread.start()
                    try:
                        with urllib.request.urlopen(
                            f"http://127.0.0.1:{httpd.server_address[1]}/holiday/travel-adventure/refund/",
                            timeout=5,
                        ) as resp:
                            status = resp.status
                    finally:
                        httpd.shutdown()
                check(status == 200, "built Travel Adventure refund page returns 200")


    # Dedicated, indexable Gather & Play page (feat/gather-and-play-page-1119).
    gp_page = HOLIDAY / "gather-and-play" / "index.html"
    gp_html = gp_page.read_text(encoding="utf-8")
    check(gp_page.is_file(), "Gather & Play product page exists")
    check(gp_html.startswith("---\nlayout: null\nsitemap: true\n---\n"), "Gather & Play page is a Jekyll page with sitemap: true")
    check("sitemap: false" not in gp_html and 'name="robots"' not in gp_html and "noindex" not in gp_html, "Gather & Play page is indexable (no noindex, not sitemap: false)")
    check('rel="canonical" href="https://getcyberdadkit.com/holiday/gather-and-play/"' in gp_html, "Gather & Play canonical is self")
    check("<title>Printable Office Party Games | Gather &amp; Play</title>" in gp_html, "Gather & Play title matches the Growth handoff")
    check('name="description" content="Hosting an office holiday party? Gather &amp; Play offers printable group activities. Instant digital download for US customers. Print before guests arrive."' in gp_html, "Gather & Play meta description matches the Growth handoff")
    check('<h1 id="product-title">Turn an awkward office Christmas party into an afternoon of laughter and friendly competition.</h1>' in gp_html, "Gather & Play H1 matches the Growth handoff")
    check(meta_content(gp_html, "property", "og:title") == 'Printable Office Party Games | Gather & Play', "Gather & Play og:title matches the Growth title")
    check(meta_content(gp_html, "property", "og:description") == 'Hosting an office holiday party? Gather & Play offers printable group activities. Instant digital download for US customers. Print before guests arrive.', "Gather & Play og:description matches the Growth meta")
    check(meta_content(gp_html, "name", "twitter:title") == 'Printable Office Party Games | Gather & Play', "Gather & Play twitter:title matches the Growth title")
    check(meta_content(gp_html, "name", "twitter:description") == 'Hosting an office holiday party? Gather & Play offers printable group activities. Instant digital download for US customers. Print before guests arrive.', "Gather & Play twitter:description matches the Growth meta")
    check("{% include ga4.html %}" in gp_html, "Gather & Play page includes the site GA4 tag (buy_click + begin_checkout)")
    check(gp_html.count('href="' + PAYMENT_URL + '"') == 1, "Gather & Play page has one live Gather & Play Stripe href")
    check('id="gather-and-play-checkout"' in gp_html and f'data-list-id="gather-and-play"' in gp_html, "Gather & Play buy button has tracking ids")
    check('data-product="Gather &amp; Play"' in gp_html or 'data-product="Gather & Play"' in gp_html, "Gather & Play buy button has data-product")
    check("https://buy.stripe.com/" in gp_html and gp_html.count("https://buy.stripe.com/") == 2, "Gather & Play page reuses only the existing payment link (attribute + href)")
    check("<p>CyberDad Kit LLC</p>" in gp_html and "<p>PO Box 940061, Maitland, FL 32794</p>" in gp_html, "Gather & Play footer has the LLC mailing lines")
    check('href="/holiday/refund/"' in gp_html and 'href="/terms-of-sale/"' in gp_html, "Gather & Play page links refund and terms")
    check("Available only to customers located in the United States." in gp_html, "Gather & Play page has the US-only sentence")
    check("\u2014" not in gp_html and "\u2013" not in gp_html and "&mdash;" not in gp_html and "&ndash;" not in gp_html, "Gather & Play page has no em or en dashes")
    check("guarantee" not in gp_html.lower() and "worldwide" not in gp_html.lower(), "Gather & Play page has no guarantee or worldwide")
    check(not re.search(r"\bCDK\b", gp_html), "Gather & Play page has no CDK")
    check(not re.search(r"\bA4\b", gp_html), "Gather & Play page has no A4")
    check("<h3>Color and low-ink</h3>" in gp_html, "Gather & Play facts card names color and low-ink")
    check("US Letter color and US Letter low-ink PDFs. Each holds the same 12 games." in gp_html, "Gather & Play facts card names the two US Letter PDFs and 12 games")
    check("4 print formats" not in gp_html and "Four PDF formats" not in gp_html, "Gather & Play page does not mention four PDF formats")
    check("Hosting a work party? You may print copies for internal office use." in gp_html, "Gather & Play lede area states internal office printing")
    check("The seller is CyberDad Kit LLC (CyberDadKit)." in gp_html, "Gather & Play seller line uses the polished LLC (CyberDadKit) wording")
    check("The seller is CyberDad Kit LLC, CyberDadKit." not in gp_html, "Gather & Play seller line no longer uses the comma form")
    check("does not promise automatic processing" not in gp_html, "Gather & Play page no longer promises or disclaims a processing time")
    check("AggregateRating" not in gp_html and '"@type": "Review"' not in gp_html and "ratingValue" not in gp_html, "Gather & Play page has no ratings or review markup")
    check("/holiday/assets/previews/CyberDadKit-preview-page-01.png" in gp_html, "Gather & Play page reuses the page 1 preview")
    check("gather-and-play-page-09-360.webp" in gp_html, "Gather & Play page reuses the page 9 shop preview")
    check('href="/holiday/gather-and-play/"' in store_html, "/holiday/ #gather-and-play card links the product page")
    check('id="gather-and-play"' in store_html and store_html.count('href="/holiday/gather-and-play/"') >= 2, "/holiday/ links the Gather & Play product page at least twice")
    ta_src = (HOLIDAY / "travel-adventure" / "index.html").read_text(encoding="utf-8")
    check("<title>Thanksgiving Road Trip Printables | Travel Adventure</title>" in ta_src, "Travel Adventure title matches the Growth handoff")
    check('name="description" content="Heading out for Thanksgiving? Travel Adventure is a printable road-trip activity pack. Instant digital download for US customers. Print it before you leave."' in ta_src, "Travel Adventure meta description matches the Growth handoff")
    check('<h1 id="product-title">Printable Activities for Your Thanksgiving Road Trip</h1>' in ta_src, "Travel Adventure H1 matches the Growth handoff")
    check('rel="canonical" href="https://getcyberdadkit.com/holiday/travel-adventure/"' in ta_src, "Travel Adventure canonical is self")
    check('href="/holiday/travel-adventure/"' in store_html, "/holiday/ #travel-adventure card links the product page")


    check_ta_crosslinks(check)

    print()
    if failed:
        print(f"{len(failed)} check(s) failed")
        return 1
    print(f"all checks passed ({len(GAMES)} games, 3 preview hashes)")
    return 0


TA_CROSSLINK_HREF = "/holiday/#travel-adventure"
TA_CROSSLINK_PAGES = (
    ("index.html", "home"),
)
# Homepage Open Graph tags from the main build. jekyll-seo-tag prints og:description
# on the same tag as twitter:description, so meta_content's property-then-content
# pattern does not see it. These three values are that build.
HOME_OG = {
    "og:title": "Website rebuilds for small businesses",
    "og:description": (
        "We rebuild outdated business websites into fast, mobile-friendly sites. "
        "Everything happens by email, with a written scope and price before you pay."
    ),
    # CoS ruling 2026-11-25: the home share image is the planner OG card (title and description unchanged).
    "og:image": "https://getcyberdadkit.com/paycheck-planner/assets/paycheck-planner-og-1200x630.png",
}
TA_BANNED_RE = re.compile(
    r"\b(?:CDK|guarantee|worldwide|A4|hurry|limited|last chance|now only)\b",
    re.I,
)


def og_content(html: str, key: str) -> str:
    head = html.split("</head>", 1)[0]
    for tag in re.findall(r"<meta\b[^>]*>", head, re.I):
        if f'property="{key}"' not in tag and f"property='{key}'" not in tag:
            continue
        match = re.search(r'content="([^"]*)"', tag)
        if match:
            return html_lib.unescape(match.group(1))
    return ""


def check_ta_crosslinks(check) -> None:
    include = (ROOT / "_includes" / "ta-crosslink.html").read_text(encoding="utf-8")
    check(
        "\u2014" not in include and "&mdash;" not in include and "&#8212;" not in include,
        "Travel Adventure cross-link include has no em dash",
    )
    banned = TA_BANNED_RE.search(include)
    check(
        banned is None,
        "Travel Adventure cross-link include has no banned word"
        + ("" if banned is None else f": {banned.group(0)}"),
    )
    check("buy.stripe.com" not in include, "Travel Adventure cross-link include has no Stripe href")
    check("utm_" not in include, "Travel Adventure cross-link include has no utm_ parameter")
    for rel, slug in TA_CROSSLINK_PAGES:
        built_path = ROOT / "_site" / rel
        check(built_path.is_file(), f"built {rel} exists for the Travel Adventure cross-link check")
        if not built_path.is_file():
            continue
        built = built_path.read_text(encoding="utf-8")
        blocks = re.findall(r'<aside class="ta-crosslink"[^>]*>.*?</aside>', built, re.S)
        check(len(blocks) == 1, f"built {rel} has exactly 1 Travel Adventure cross-link block")
        hrefs = [href.replace("&amp;", "&") for href in re.findall(r'href="([^"]*)"', blocks[0])] if blocks else []
        check(
            hrefs == [TA_CROSSLINK_HREF],
            f"built {rel} cross-link href is exactly /holiday/#travel-adventure",
        )
        check(
            f'data-crosslink="{slug}"' in (blocks[0] if blocks else ""),
            f"built {rel} cross-link is marked data-crosslink={slug}",
        )
        block = blocks[0] if blocks else ""
        check("buy.stripe.com" not in block, f"built {rel} cross-link block has no Stripe href")
        main_html = subprocess.check_output(["git", "show", f"origin/main:{rel}"], cwd=ROOT, text=True)
        expected_buy = Counter(BUY_HREF_RE.findall(main_html))
        if rel == "index.html":
            # Marketing pass 1125: the new home planner block adds the planner Buy link and the old lower planner callout (no Stripe link) is removed.
            planner_url = re.search(r'^stripe_url_planner:\s*"([^"]+)"', (ROOT / "_data" / "paycheck_planner.yml").read_text(encoding="utf-8"), re.M).group(1)
            expected_buy[planner_url] += 1
        check(
            Counter(BUY_HREF_RE.findall(built)) == expected_buy,
            f"built {rel} buy.stripe.com href count is unchanged from main" + (" plus the one home planner Buy" if rel == "index.html" else ""),
        )
        if rel == "index.html":
            expected_og = HOME_OG
            front_now = (ROOT / rel).read_text(encoding="utf-8").split("---", 2)[1]
            front_main = main_html.split("---", 2)[1]
            strip_image = lambda fm: re.sub(r"(?m)^image:\n(?:[ \t]+.*\n?)+", "", fm)
            check(strip_image(front_now) == strip_image(front_main), "homepage front matter is unchanged except the image block, including title and description")
        else:
            expected_og = {key: meta_content(main_html, "property", key) for key in ("og:title", "og:description", "og:image")}
        for key, value in expected_og.items():
            check(og_content(built, key) == value and value != "", f"built {rel} {key} is unchanged")


if __name__ == "__main__":
    sys.exit(main())
