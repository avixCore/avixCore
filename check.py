#!/usr/bin/env python3
"""Layout check: renders every card with STATIC=1, opens each SVG in headless Chromium and reports
text that leaves its card or overlaps other text. Needs: pip install playwright && playwright install chromium"""
import os, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = Path(tempfile.mkdtemp(prefix="profile-static-"))
subprocess.run([sys.executable, str(ROOT / "render.py")], env=dict(os.environ, STATIC="1", PROFILE_OUT=str(OUT)), check=True, capture_output=True)
JS = """() => { const svg = document.documentElement, vb = svg.viewBox.baseVal, out = {w: vb.width, h: vb.height, t: []};
  for (const t of svg.querySelectorAll('text')) { const r = t.getBoundingClientRect(); if (!t.textContent.trim() || r.width === 0) continue;
    out.t.push({s: t.textContent.trim().slice(0, 28), x: r.x, y: r.y, w: r.width, h: r.height}); } return out; }"""
bad = 0
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1400, "height": 900})
    for f in sorted(OUT.glob("*.svg")):
        pg.goto(f"file://{f}"); d = pg.evaluate(JS); issues = []
        for t in d["t"]:
            if t["x"] < -0.5 or t["y"] < -0.5 or t["x"] + t["w"] > d["w"] + 0.5 or t["y"] + t["h"] > d["h"] + 0.5: issues.append(f'outside card: "{t["s"]}"')
        for i, a in enumerate(d["t"]):
            for c in d["t"][i + 1:]:
                ox = min(a["x"] + a["w"], c["x"] + c["w"]) - max(a["x"], c["x"]); oy = min(a["y"] + a["h"] * .8, c["y"] + c["h"] * .8) - max(a["y"] + a["h"] * .2, c["y"] + c["h"] * .2)
                if a["s"] == c["s"] or len(a["s"]) == 1 or len(c["s"]) == 1: continue   # engraved double-draws, monogram fallbacks
                if ox > 2 and oy > 2: issues.append(f'overlap: "{a["s"]}" x "{c["s"]}"')
        print(("OK   " if not issues else "FIX  ") + f.name, *[("\n       " + i) for i in issues]); bad += bool(issues)
    b.close()
print("\nall cards clean" if not bad else f"\n{bad} card(s) need attention"); sys.exit(1 if bad else 0)
