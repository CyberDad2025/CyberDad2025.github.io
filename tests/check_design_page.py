#!/usr/bin/env python3
"""/design/ (Graphic Design department, Dec 3, 2026): prices and payment-link hrefs.

Checks the static source of design/index.html:
- each package card shows its approved price and links to its own live Stripe payment link
  (Logo Starter $399, Brand Kit $799, Shop Kit $1,297, Social Graphics $249/mo);
- bundle cards show $2,149 (list $2,299) and $4,097 (list $4,297) and go to the #start form, not to a payment link;
- no other buy.stripe.com link, no em or en dash, no "guarantee", no $47 or $67;
- OG and meta description carry no prices; og:image, favicon and the PO Box footer line are present;
- the page links Sites and the planners, and the shared nav/footer includes link /design/.

Run: python3 tests/check_design_page.py
"""

from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "design" / "index.html"

LINKS = {
    "logo_starter": ("$399", "https://buy.stripe.com/cNiaEW262euI5etg6Hds40q"),
    "brand_kit": ("$799", "https://buy.stripe.com/dRmaEWaCybiw36l4nZds40r"),
    "shop_kit": ("$1,297", "https://buy.stripe.com/aFabJ0262dqE7mB07Jds40s"),
    "social_graphics": ("$249/mo", "https://buy.stripe.com/3cIbJ0bGC3Q45et5s3ds40v"),
}
ADDRESS = "CyberDad Kit LLC, PO Box 940061, Maitland, FL 32794"


class Cards(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.cards: list[dict] = []
        self.cur: dict | None = None
        self.depth = 0
        self.metas: list[dict] = []
        self.links: list[dict] = []
        self.hrefs: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            self.metas.append(a)
        if tag == "link":
            self.links.append(a)
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        if tag == "article" and "tier" in (a.get("class") or ""):
            self.cur = {"text": "", "hrefs": [], "plans": []}
            self.depth = 1
            return
        if self.cur is not None:
            if tag == "article":
                self.depth += 1
            if tag == "a":
                self.cur["hrefs"].append(a.get("href", ""))
                if a.get("data-plan"):
                    self.cur["plans"].append(a["data-plan"])

    def handle_endtag(self, tag):
        if self.cur is not None and tag == "article":
            self.depth -= 1
            if self.depth == 0:
                self.cards.append(self.cur)
                self.cur = None

    def handle_data(self, data):
        if self.cur is not None:
            self.cur["text"] += data


def main() -> int:
    errors: list[str] = []
    src = PAGE.read_text(encoding="utf-8")
    p = Cards()
    p.feed(src)

    by_plan = {c["plans"][0]: c for c in p.cards if c["plans"]}
    for plan, (price, url) in LINKS.items():
        c = by_plan.get(plan)
        if not c:
            errors.append(f"no card with data-plan={plan}")
            continue
        if price not in c["text"]:
            errors.append(f"{plan}: price {price} not shown on its card")
        if c["hrefs"] != [url]:
            errors.append(f"{plan}: href {c['hrefs']} != [{url}]")

    buy = sorted({h for h in p.hrefs if "buy.stripe.com" in h})
    if buy != sorted(u for _, u in LINKS.values()):
        errors.append(f"unexpected payment links on the page: {buy}")

    bundles = [c for c in p.cards if not c["plans"]]
    want = [("$2,149", "$2,299"), ("$4,097", "$4,297")]
    if len(bundles) != 2:
        errors.append(f"expected 2 bundle cards, found {len(bundles)}")
    for c, (price, listp) in zip(bundles, want):
        if price not in c["text"] or listp not in c["text"]:
            errors.append(f"bundle card missing {price} or {listp}")
        if "Estimated starting at about" not in c["text"]:
            errors.append(f"bundle card missing estimated-starting wording for {price}")
        if "The final price is set after we agree on the scope in writing." not in c["text"]:
            errors.append(f"bundle card missing final-price sentence for {price}")
        if c["hrefs"] != ["#start"]:
            errors.append(f"bundle card should link to #start, got {c['hrefs']}")
    if 'data-package="Bundle: Refresh + Brand Kit (estimated starting at about $2,149)"' not in src:
        errors.append("Refresh + Brand Kit data-package missing estimated wording")
    if 'data-package="Bundle: Refresh Plus + Shop Kit (estimated starting at about $4,097)"' not in src:
        errors.append("Refresh Plus + Shop Kit data-package missing estimated wording")
    if 'value="Bundle: Refresh + Brand Kit (estimated starting at about $2,149)"' not in src:
        errors.append("Refresh + Brand Kit radio value missing estimated wording")
    if 'value="Bundle: Refresh Plus + Shop Kit (estimated starting at about $4,097)"' not in src:
        errors.append("Refresh Plus + Shop Kit radio value missing estimated wording")
    for bullet in (
        "8 to 12 static graphics a month for one platform",
        "1 round of changes per graphic",
        "Files only: we don't post for you",
        "Unused graphics don't roll over",
        "Cancel by email; it ends at the end of the month you've paid for",
    ):
        if bullet not in src:
            errors.append(f"Social Graphics missing bullet: {bullet}")

    if re.search("[\u2013\u2014]", src):
        errors.append("em or en dash in design/index.html")
    low = src.lower()
    if "guarantee" in low:
        errors.append('"guarantee" in design/index.html')
    if re.search(r"\$(47|67)\b", src):
        errors.append("$47 or $67 in design/index.html")

    for m in p.metas:
        key = m.get("property") or m.get("name") or ""
        if (key.startswith("og:") or key.startswith("twitter:") or key == "description") and "$" in (m.get("content") or ""):
            errors.append(f"price in meta {key}")
    if not any(m.get("property") == "og:image" and m.get("content", "").startswith("https://") for m in p.metas):
        errors.append("og:image missing")
    if not (ROOT / "design" / "assets" / "design-og-1200x630.png").exists():
        errors.append("og image file missing")
    if not any("icon" in (l.get("rel") or "") for l in p.links):
        errors.append("favicon link missing")
    if ADDRESS not in src:
        errors.append("PO Box footer line missing")
    for href in ("/sites/", "/paycheck-planner/", "/design/terms/"):
        if href not in p.hrefs:
            errors.append(f"page does not link {href}")

    for inc in ("_includes/home-header.html", "_includes/site-footer.html", "sites/index.html", "index.html"):
        if "/design/" not in (ROOT / inc).read_text(encoding="utf-8"):
            errors.append(f"{inc} does not link /design/")

    if errors:
        print("FAIL check_design_page")
        for e in errors:
            print(" -", e)
        return 1
    print(f"OK check_design_page: {len(LINKS)} package cards, 2 bundle cards, meta and links")
    return 0


if __name__ == "__main__":
    sys.exit(main())
