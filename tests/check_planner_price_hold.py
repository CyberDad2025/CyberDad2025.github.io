#!/usr/bin/env python3
"""Guard for the Paycheck Planner price hold (Dec 30, 2026).

Ruel decided to keep the Paycheck Planner at $14.99 after Jan 1, 2027 and canceled
the $19.99 increase. This check fails if the increase copy, the launch-price
wording, the Dec 31 / Jan 1 pricing deadline, priceValidUntil, or a date-based
price switch comes back in site sources (tests/ excluded).

Run: python3 tests/check_planner_price_hold.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_PREFIXES = ("tests/", "_archive/", "_site/", "node_modules/", "vendor/", ".git/")
TEXT_SUFFIXES = {".html", ".htm", ".md", ".yml", ".yaml", ".xml", ".txt", ".js", ".css", ".json", ".liquid"}

PATTERNS = {
    "$19.99": re.compile(r"19\.99"),
    "launch price": re.compile(r"launch[\s-]+price", re.I),
    "priceValidUntil": re.compile(r"priceValidUntil|price_valid_until"),
    "pp-deadline": re.compile(r"pp-deadline"),
    "Is the price going up": re.compile(r"price going up", re.I),
    "pricing deadline": re.compile(r"(through|ends|until|before)\s+(December|Dec\.?)\s+31,?\s+2026|from\s+(January|Jan\.?)\s+1,?\s+2027,?\s+it is", re.I),
}

failed: list[str] = []


def check(ok: bool, msg: str) -> None:
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        failed.append(msg)


names = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
hits: list[str] = []
scanned = 0
for rel in names:
    if rel.startswith(SKIP_PREFIXES) or Path(rel).suffix.lower() not in TEXT_SUFFIXES:
        continue
    path = ROOT / rel
    if not path.is_file():
        continue
    scanned += 1
    text = path.read_text(encoding="utf-8", errors="ignore")
    for label, rx in PATTERNS.items():
        for m in rx.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            hits.append(f"{rel}:{line}: {label}")

check(scanned > 0, f"scanned {scanned} site source files")
check(not hits, "no canceled $19.99 increase, launch-price, deadline or priceValidUntil copy" + ("" if not hits else f": {hits[:10]}"))

yml = (ROOT / "_data" / "paycheck_planner.yml").read_text(encoding="utf-8")
check(re.search(r'^price_planner:\s*"14\.99"\s*$', yml, re.M) is not None, "yml price_planner stays 14.99")

print(f"\nFAILED {len(failed)} check(s)" if failed else "\nALL PLANNER PRICE HOLD CHECKS PASSED")
sys.exit(1 if failed else 0)
