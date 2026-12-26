#!/usr/bin/env python3
"""Checks for the Paycheck Planner / Family of Four call to action box on the seasonal pages.

The box is _includes/planner-cta.html, included once on /holiday/, /planner/2027/, /journal/2027/ and
/screen-free/. It links only to /paycheck-planner/sample/ (free Mini Sheet), /paycheck-planner/ and
/family-of-four-weekly-budget/. No Stripe or other external hrefs, no prices, no UTM params.

Run: python3 tests/check_planner_cta_seasonal.py [--site BUILD_DIR]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = ROOT / "_includes" / "planner-cta.html"
CSS = ROOT / "holiday" / "assets" / "holiday.css"
PAGES = {
    "/holiday/": ROOT / "holiday" / "index.html",
    "/planner/2027/": ROOT / "planner" / "2027" / "index.html",
    "/journal/2027/": ROOT / "journal" / "2027" / "index.html",
    "/screen-free/": ROOT / "screen-free" / "index.html",
}
INLINE_PAGES = {"/journal/2027/"}
INCLUDE_TAG = "{% include planner-cta.html %}"
EXPECTED_HREFS = ["/paycheck-planner/sample/", "/paycheck-planner/", "/family-of-four-weekly-budget/"]
HEADING = "Planning the money side too?"
BODY = "Start with a free one-month Mini Sheet that lines up your bills with each paycheck."
LABELS = ["Get the free Mini Sheet", "See the Paycheck Planner", "Family of Four Weekly Budget"]
BANNED = {
    "em or en dash": r"[\u2014\u2013]",
    "guarantee": r"\bguarantee",
    "Shield Kit": r"shield[\s-]*kit",
    "$47": r"\$\s*47\b",
    "$67": r"\$\s*67\b",
    "any dollar price": r"\$\s*\d",
    "age or child detail": r"\b(?:\d+[\s-]*(?:years?|yrs?)[\s-]*old|toddler|my (?:son|daughter|kids?)|\d+ kids)\b",
    "income claim": r"\b(?:earn|income|make money|save \$)\b",
    "SOC Analyst": r"soc analyst",
}
SITE = Path(sys.argv[sys.argv.index("--site") + 1]) if "--site" in sys.argv else None

failed: list[str] = []


def check(ok: bool, message: str) -> None:
    print(("ok   " if ok else "FAIL ") + message)
    if not ok:
        failed.append(message)


def hrefs(html: str) -> list[str]:
    return re.findall(r"""\bhref=["']([^"']+)["']""", html, flags=re.I)


def box(html: str) -> str:
    m = re.search(r'<section\b[^>]*\bid="planner-cta".*?</section>', html, flags=re.S)
    return m.group(0) if m else ""


def check_box(label: str, html: str) -> None:
    check(html.count('id="planner-cta"') == 1, f"{label}: exactly one planner box")
    b = box(html)
    check(bool(b), f"{label}: box markup found")
    found = hrefs(b)
    check(found == EXPECTED_HREFS, f"{label}: box hrefs are exactly the three internal links ({found})")
    check(all(h.startswith("/") and not h.startswith("//") and "?" not in h and "#" not in h for h in found), f"{label}: box hrefs are on-site paths with no UTM params")
    low = b.lower()
    check("stripe" not in low and "buy." not in low and "checkout" not in low, f"{label}: box has no Stripe or checkout reference")
    check("http://" not in low and "https://" not in low and "<script" not in low and "<form" not in low and "<img" not in low, f"{label}: box has no external URL, script, form or image")
    check(HEADING in b and BODY in b, f"{label}: box heading and body copy")
    check(all(l in b for l in LABELS), f"{label}: box button labels")
    check(b.index(LABELS[0]) < b.index(LABELS[1]) < b.index(LABELS[2]), f"{label}: free Mini Sheet is the first and primary link")
    check(b.count("cd-planner-cta-btn") == 3 and b.count("cd-planner-cta-alt") == 2, f"{label}: first button primary, two secondary")


def main() -> int:
    inc = INCLUDE.read_text(encoding="utf-8")
    check_box("include", inc)
    for name, pat in BANNED.items():
        check(re.search(pat, inc, flags=re.I) is None, f"include has no {name}")
    css = CSS.read_text(encoding="utf-8")
    check(".cd-planner-cta" in css and "@media (max-width: 480px)" in css.split(".cd-planner-cta", 1)[1], "holiday.css styles the box and stacks buttons on small screens")
    check(re.search(r"min-height:\s*44px", css.split(".cd-planner-cta-btn", 1)[1]) is not None, "box buttons keep a 44px touch target")
    for url, path in PAGES.items():
        src = path.read_text(encoding="utf-8")
        if url in INLINE_PAGES:
            # No front matter on this page, so Liquid includes are not processed. The markup is written out and must match the include.
            check(INCLUDE_TAG not in src, f"{url} does not rely on a Liquid include (no front matter)")
            check(src.count('id="planner-cta"') == 1 and " ".join(box(src).split()) == " ".join(box(inc).split()), f"{url} inline box is identical to the include markup")
            marker = box(src)
        else:
            check(src.count(INCLUDE_TAG) == 1, f"{url} source includes the planner box once")
            marker = INCLUDE_TAG
        check(src.index(marker) < src.index('id="support"') if 'id="support"' in src else src.index(marker) < src.index('class="hk-info"'), f"{url} box sits before the support or good to know section")
        check(src.count("holiday.css") >= 1, f"{url} loads holiday.css")
    for target in (ROOT / "paycheck-planner" / "sample" / "index.html", ROOT / "paycheck-planner" / "index.html", ROOT / "family-of-four-weekly-budget" / "index.html"):
        check(target.exists(), f"link target exists: {target.relative_to(ROOT)}")
    if SITE:
        for url in PAGES:
            built = SITE / url.strip("/") / "index.html"
            if not built.exists():
                check(False, f"built page exists: {url}")
                continue
            html = built.read_text(encoding="utf-8")
            check_box(f"built {url}", html)
            check("{%" not in box(html) and "{{" not in box(html), f"built {url}: no Liquid left in the box")
        check((SITE / "holiday" / "assets" / "holiday.css").read_text(encoding="utf-8").count(".cd-planner-cta-btn") >= 1, "built holiday.css carries the box styles")
    else:
        print("note  pass --site DIR after a jekyll build to assert the built pages")
    if failed:
        print(f"FAILED {len(failed)} check(s)")
        return 1
    print("ALL PLANNER CTA CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
