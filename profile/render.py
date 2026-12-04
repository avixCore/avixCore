#!/usr/bin/env python3
"""
profile/render.py - animated SVG profile cards for the avixCore/avixCore README.

    python profile/render.py              # live data if GITHUB_TOKEN is set, else labelled sample data
    STATIC=1 python profile/render.py     # final-frame render (no animation)

Every card is a self-contained SVG that works in GitHub's <img> sandbox:
no JavaScript, one inline <style>, CSS keyframes + SMIL, fonts subset with fontTools
to exactly the characters used and embedded as base64 WOFF. Text widths come from the
font's hmtx table. Brand logos come from profile/icons.json (simple-icons path data).
Edit the CONFIG block below; everything else follows from it.
"""
import base64, datetime as dt, io, json, math, os, random, re, subprocess, sys, shutil, tempfile
import urllib.request, urllib.error
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools import subset
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = Path(os.environ.get("PROFILE_OUT") or ROOT / "cards")
STATIC = os.environ.get("STATIC") == "1"
TODAY = dt.date.today()

# ═══════════════════════════ CONFIG - edit me ═══════════════════════════
# Anything marked  # EDIT  is a stand-in. Set  "sample": False  on the platform and
# project entries once you've filled in real values (the small "sample" tag then disappears).
CONFIG = dict(
    name="Aviral Singh",
    username="avixCore",
    email="imaviral7@gmail.com",
    linkedin="iaviralsingh",
    roles=[                                   # EDIT: 4 roles for the typewriter
        "Full-Stack Developer", "Problem Solver",
        "Open-Source Learner", "Competitive Programmer"],
    location="Punjab, India",                 # EDIT
    college="Lovely Professional University",
    years="",                                 # EDIT: e.g. "2023 - 2027" (shown after the college when set)
    learning="System design & cloud",         # EDIT
    status="open to collaborate",             # EDIT: text in the little status bubble
    orbit=["javascript", "typescript", "python", "react", "nodedotjs", "docker", "git", "mongodb"],
    # Tech stack: 3 rings x 12 tools (simple-icons slugs).                # EDIT
    rings=[
        dict(title="frontend", color="#FF8A3D", dir=1,
             items=["javascript", "typescript", "react", "nextdotjs", "html5", "css3",
                    "tailwindcss", "sass", "npm", "jest", "figma", "vercel"]),
        dict(title="backend & data", color="#8FD694", dir=-1,
             items=["nodedotjs", "express", "mongodb", "postgresql", "mysql", "redis",
                    "firebase", "graphql", "docker", "kubernetes", "nginx", "postman"]),
        dict(title="languages & tools", color="#FFD45C", dir=1,
             items=["python", "cplusplus", "c", "openjdk", "git", "github",
                    "linux", "gnubash", "numpy", "pandas", "jupyter", "tensorflow"]),
    ],
    chat=[                                    # EDIT: 8 (question, answer) pairs
        ("hey, who are you?", "Aviral Singh, a developer who likes shipping small things that work."),
        ("where do you study?", "Lovely Professional University."),
        ("what do you build?", "Web apps, APIs and the occasional tool that saves me a few clicks."),
        ("favourite stack right now?", "JavaScript, React and Node, with Python for everything else."),
        ("what are you learning?", "System design and cloud, one side project at a time."),
        ("do you do competitive programming?", "Yes. LeetCode, CodeChef, GeeksforGeeks and HackerRank."),
        ("how do you work?", "Small commits, clear names, tests when it matters."),
        ("want to build something together?", "Always. My inbox is open and I reply in commits."),
    ],
    platforms=[                               # EDIT: counts + handles
        dict(key="leetcode", name="LeetCode", slug="leetcode", color="#FF8A3D", count=250,
             label="problems solved", goal=500, handle="avixCore", url="https://leetcode.com/u/avixCore/", sample=True),
        dict(key="codechef", name="CodeChef", slug="codechef", color="#FF9EB1", count=120,
             label="problems solved", goal=300, handle="avixCore", url="https://www.codechef.com/users/avixCore", sample=True),
        dict(key="gfg", name="GeeksforGeeks", slug="geeksforgeeks", color="#8FD694", count=200,
             label="problems solved", goal=500, handle="avixCore", url="https://www.geeksforgeeks.org/user/avixCore/", sample=True),
        dict(key="hackerrank", name="HackerRank", slug="hackerrank", color="#FFD45C", count=100,
             label="problems solved", goal=300, handle="avixCore", url="https://www.hackerrank.com/profile/avixCore", sample=True),
    ],
    projects=[                                # EDIT: 4 projects
        dict(name="project-one", desc="One-line description of your first project goes here.",
             tech=["react", "nodedotjs", "mongodb"], lang="JavaScript", url="https://github.com/avixCore", sample=True),
        dict(name="project-two", desc="One-line description of your second project goes here.",
             tech=["python", "numpy", "pandas"], lang="Python", url="https://github.com/avixCore", sample=True),
        dict(name="project-three", desc="One-line description of your third project goes here.",
             tech=["typescript", "nextdotjs", "tailwindcss"], lang="TypeScript", url="https://github.com/avixCore", sample=True),
        dict(name="project-four", desc="One-line description of your fourth project goes here.",
             tech=["cplusplus", "linux", "git"], lang="C++", url="https://github.com/avixCore", sample=True),
    ],
)
# ═════════════════════════════════════════════════════════════════════════

C = CONFIG
USER = C["username"]
PROFILE = f"https://github.com/{USER}"
BG, BORDER, TEXT, MUTED = "#0F1012", "#26292E", "#F3EEE6", "#A29C94"
TANG, BUTTER, SAGE, BLUSH = "#FF8A3D", "#FFD45C", "#8FD694", "#FF9EB1"
HEAT = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]
INK = "#17120C"  # text on the solid-colour cards
W_FULL, W_HALF = 1280, 630

# Fallback brand data (title, hex), used only for slugs missing from profile/icons.json
BRAND = {
 "javascript": ("JavaScript", "F7DF1E"), "typescript": ("TypeScript", "3178C6"), "python": ("Python", "3776AB"),
 "react": ("React", "61DAFB"), "nodedotjs": ("Node.js", "5FA04E"), "express": ("Express", "AAAAAA"),
 "nextdotjs": ("Next.js", "EDEDED"), "html5": ("HTML5", "E34F26"), "css3": ("CSS3", "1572B6"),
 "tailwindcss": ("Tailwind CSS", "06B6D4"), "sass": ("Sass", "CC6699"), "npm": ("npm", "CB3837"),
 "jest": ("Jest", "C21325"), "figma": ("Figma", "F24E1E"), "vercel": ("Vercel", "EDEDED"),
 "mongodb": ("MongoDB", "47A248"), "postgresql": ("PostgreSQL", "4169E1"), "mysql": ("MySQL", "4479A1"),
 "redis": ("Redis", "DC382D"), "firebase": ("Firebase", "FFCA28"), "graphql": ("GraphQL", "E10098"),
 "docker": ("Docker", "2496ED"), "kubernetes": ("Kubernetes", "326CE5"), "nginx": ("NGINX", "009639"),
 "postman": ("Postman", "FF6C37"), "cplusplus": ("C++", "00599C"), "c": ("C", "A8B9CC"),
 "openjdk": ("Java", "ED8B00"), "git": ("Git", "F05032"), "github": ("GitHub", "EDEDED"),
 "linux": ("Linux", "FCC624"), "gnubash": ("Bash", "4EAA25"), "numpy": ("NumPy", "4DABCF"),
 "pandas": ("pandas", "A7B4F0"), "jupyter": ("Jupyter", "F37626"), "tensorflow": ("TensorFlow", "FF6F00"),
 "leetcode": ("LeetCode", "FFA116"), "codechef": ("CodeChef", "5B4638"), "geeksforgeeks": ("GeeksforGeeks", "2F8D46"),
 "hackerrank": ("HackerRank", "2EC866"), "gmail": ("Gmail", "EA4335"), "linkedin": ("LinkedIn", "0A66C2"),
}

# ───────────────────────────── helpers ─────────────────────────────
def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

def hex2rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def rgb2hex(c):
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(v)))) for v in c)

def mix(a, b, t):
    A, B = hex2rgb(a), hex2rgb(b); return rgb2hex([A[i] + (B[i] - A[i]) * t for i in range(3)])

def shade(h, f):  # f<0 darkens, f>0 lightens
    return mix(h, "#000000", -f) if f < 0 else mix(h, "#FFFFFF", f)

def lum(h):
    r, g, b = [v / 255 for v in hex2rgb(h)]; return 0.2126 * r + 0.7152 * g + 0.0722 * b

def on_dark(h):   # keep brand colours legible on charcoal
    return mix(h, "#F3EEE6", 0.0 if lum(h) > 0.22 else min(1, (0.22 - lum(h)) * 4.5))

def on_cream(h):  # darken very light brand colours for the cream balls
    return shade(h, -0.45) if lum(h) > 0.62 else h

def n(v, d=1):
    s = f"{v:.{d}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s

def fmt(v):
    v = int(v)
    return f"{v / 1000:.1f}k".replace(".0k", "k") if v >= 10000 else f"{v:,}"

def wrap(text, width, measure, max_lines=None):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if measure(t) <= width or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]; l = lines[-1]
        while l and measure(l + "…") > width: l = l[:-1].rstrip()
        lines[-1] = l + "…"
    return lines

# ───────────────────────────── fonts ─────────────────────────────
class Font:
    def __init__(self, path):
        self.path = Path(path); tt = TTFont(str(path))
        self.upm = tt["head"].unitsPerEm; self.cmap = tt.getBestCmap(); self.hmtx = tt["hmtx"]
        self._adv = {}
    def has(self, ch): return ord(ch) in self.cmap
    def adv(self, ch):
        if ch not in self._adv:
            g = self.cmap.get(ord(ch)) or self.cmap.get(ord("?"))
            self._adv[ch] = self.hmtx[g][0] if g else self.upm * 0.5
        return self._adv[ch]
    def width(self, s, size): return sum(self.adv(c) for c in s) * size / self.upm

SYS = {"b": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "m": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"}
FONT_NAMES = {"b500": "bricolage-500", "b700": "bricolage-700", "b800": "bricolage-800", "m": "mono-400"}
_fonts, FONT_SOURCE = {}, {}

def font(key):
    if key in _fonts: return _fonts[key]
    cands = []
    for d in (ROOT / "fonts", Path(os.environ.get("PROFILE_FONT_DIR", "/nonexistent"))):
        for ext in (".woff", ".ttf", ".otf"): cands.append(d / (FONT_NAMES[key] + ext))
    cands.append(Path(SYS["m" if key == "m" else "b"]))
    for p in cands:
        if p.exists():
            _fonts[key] = Font(p); FONT_SOURCE[key] = "fontsource" if p.parent == ROOT / "fonts" else f"fallback ({p.name})"
            return _fonts[key]
    raise SystemExit("no usable font found")

def tw(s, size, w="500", mono=False): return font("m" if mono else "b" + str(w)).width(s, size)

def subset_b64(key, chars):
    f = font(key)
    chars = {c for c in set(chars) | {" "} if f.has(c)}
    opts = subset.Options(); opts.layout_features = ["kern", "liga"]; opts.name_IDs = []
    opts.hinting = False; opts.notdef_outline = False
    tt = TTFont(str(f.path)); ss = subset.Subsetter(opts); ss.populate(text="".join(chars)); ss.subset(tt)
    tt.flavor = "woff"; buf = io.BytesIO(); tt.save(buf)
    return base64.b64encode(buf.getvalue()).decode()

# ───────────────────────────── icons ─────────────────────────────
try: ICONS = json.loads((ROOT / "icons.json").read_text())
except Exception: ICONS = {}

def brand_hex(slug): return "#" + (ICONS.get(slug, {}).get("hex") or BRAND.get(slug, ("", "A29C94"))[1])
def brand_title(slug): return ICONS.get(slug, {}).get("title") or BRAND.get(slug, (slug, ""))[0]

# ───────────────────────────── card builder ─────────────────────────────
class Card:
    def __init__(self, name, w, h, frame=True, label=""):
        self.name, self.w, self.h, self.frame, self.label = name, w, h, frame, label or name
        self.defs, self.body, self.css, self.anim, self.used, self.uid = [], [], [], [], {}, 0
    def id(self, p="g"): self.uid += 1; return f"{self.name[:2]}{p}{self.uid}"
    def add(self, s): self.body.append(s); return self
    def define(self, s): self.defs.append(s)
    def style(self, s): self.css.append(s)
    def motion(self, s):
        if not STATIC: self.anim.append(s)
    def text(self, x, y, s, size=16, w="500", fill=TEXT, anchor="start", mono=False, extra=""):
        key = "m" if mono else "b" + str(w)
        self.used.setdefault(key, set()).update(s)
        fam, wt = ("FM", 400) if mono else ("BG", w)
        return (f'<text x="{n(x)}" y="{n(y)}" font-family="{fam},sans-serif" font-weight="{wt}" font-size="{n(size)}" '
                f'fill="{fill}"{"" if anchor == "start" else f" text-anchor={chr(34)}{anchor}{chr(34)}"} {extra}>{esc(s)}</text>')
    def t(self, *a, **k): self.add(self.text(*a, **k))
    def dual(self, fn):
        """fn(animated: bool) -> markup. Animated copy hides under reduced motion; a still copy shows instead."""
        if STATIC: self.add(fn(False))
        else: self.add(f'<g class="mo">{fn(True)}</g><g class="st">{fn(False)}</g>')
    def title(self, text, sub="", x=40, y=58):
        self.t(x, y, text, 28, "700"); 
        if sub: self.t(x, y + 24, sub, 13, mono=True, fill=MUTED)
    def sample_tag(self, on):
        if on: self.t(self.w - 28, 30, "sample data", 11, mono=True, fill=MUTED, anchor="end")
    def build(self):
        faces = "".join(
            f'@font-face{{font-family:{"FM" if k == "m" else "BG"};font-weight:{400 if k == "m" else k[1:]};'
            f'src:url(data:font/woff;base64,{subset_b64(k, v)}) format("woff")}}' for k, v in sorted(self.used.items()))
        motion = "".join(self.anim)
        css = (faces + ".mo{display:inline}.st{display:none}" + "".join(self.css)
               + (f"@media (prefers-reduced-motion:no-preference){{{motion}}}" if motion else "")
               + "@media (prefers-reduced-motion:reduce){.mo{display:none}.st{display:inline}}")
        if STATIC: css = faces + "".join(self.css)
        frame = (f'<rect x=".5" y=".5" width="{self.w - 1}" height="{self.h - 1}" rx="18" fill="{BG}" stroke="{BORDER}"/>' if self.frame else "")
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{esc(self.label)}"><title>{esc(self.label)}</title>'
                f'<style>{css}</style><defs>{"".join(self.defs)}</defs>{frame}{"".join(self.body)}</svg>')
    def save(self):
        OUT.mkdir(parents=True, exist_ok=True); svg = self.build()
        (OUT / f"{self.name}.svg").write_text(svg, encoding="utf-8"); return len(svg)

def kf(name, stops):
    """stops: [(pct, 'css decls'), ...] -> @keyframes block"""
    return f"@keyframes {name}{{" + "".join(f"{n(p, 3)}%{{{d}}}" for p, d in stops) + "}"

def logo(c, slug, x, y, size, fill=None, extra=""):
    """Brand logo with top-left (x,y); falls back to a monogram tile if the icon is missing."""
    fill = fill or brand_hex(slug); ic = ICONS.get(slug)
    if ic: return f'<path d="{ic["path"]}" fill="{fill}" transform="translate({n(x)} {n(y)}) scale({n(size / 24, 4)})" {extra}/>'
    letter = (brand_title(slug) or slug)[:1].upper(); r = size / 2
    return (f'<g {extra}><rect x="{n(x + 1)}" y="{n(y + 1)}" width="{n(size - 2)}" height="{n(size - 2)}" rx="{n(size * .28)}" fill="none" stroke="{fill}" stroke-width="{n(max(1.4, size * .09))}"/>'
            + c.text(x + r, y + r + size * .27, letter, size * .72, "800", fill, "middle") + "</g>")

# ───────────────────────────── data ─────────────────────────────
def http(url, data=None, headers=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers=headers or {"User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()

def gql(query, variables, token):
    body = json.dumps({"query": query, "variables": variables}).encode()
    raw = http("https://api.github.com/graphql", body,
               {"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-cards"})
    j = json.loads(raw)
    if j.get("errors") and not j.get("data"): raise RuntimeError(j["errors"][0]["message"])
    return j["data"]

Q_USER = """query($l:String!){user(login:$l){name login avatarUrl createdAt followers{totalCount}
 repositories(ownerAffiliations:OWNER,isFork:false,first:100,orderBy:{field:STARGAZERS,direction:DESC}){totalCount
  nodes{stargazerCount languages(first:8,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
 pullRequests{totalCount} issues{totalCount}
 repositoriesContributedTo(first:1,contributionTypes:[COMMIT,ISSUE,PULL_REQUEST,REPOSITORY]){totalCount}
 pinnedItems(first:6,types:REPOSITORY){nodes{... on Repository{name description url primaryLanguage{name}}}}}}"""
Q_RANGE = """query($l:String!,$f:DateTime!,$t:DateTime!){user(login:$l){contributionsCollection(from:$f,to:$t){
 totalCommitContributions contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

def live_data(token):
    u = gql(Q_USER, {"l": USER}, token)["user"]
    created = dt.date.fromisoformat(u["createdAt"][:10])
    days, commits = {}, 0
    def pull(a, b):
        nonlocal commits
        r = gql(Q_RANGE, {"l": USER, "f": a.isoformat() + "T00:00:00Z", "t": b.isoformat() + "T23:59:59Z"}, token)["user"]["contributionsCollection"]
        commits += r["totalCommitContributions"]
        for w in r["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]: days[d["date"]] = d["contributionCount"]
    for y in range(created.year, TODAY.year + 1):
        pull(max(created, dt.date(y, 1, 1)), min(TODAY, dt.date(y, 12, 31)))
    langs = {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            nm = e["node"]["name"]; col = langs.get(nm, (0, e["node"]["color"] or "#A29C94"))
            langs[nm] = (col[0] + e["size"], col[1])
    pins = [dict(name=p["name"], desc=p["description"] or "", url=p["url"], lang=(p["primaryLanguage"] or {}).get("name", ""))
            for p in u["pinnedItems"]["nodes"] if p]
    return dict(sample=False, name=u["name"] or C["name"], avatar_url=u["avatarUrl"], created=created,
                followers=u["followers"]["totalCount"], stars=sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
                repos=u["repositories"]["totalCount"], prs=u["pullRequests"]["totalCount"], issues=u["issues"]["totalCount"],
                contributed=u["repositoriesContributedTo"]["totalCount"], commits=commits, days=days,
                langs=sorted([(k, v[1], v[0]) for k, v in langs.items()], key=lambda x: -x[2]), pins=pins)

def sample_data():
    rnd = random.Random(7); days = {}
    start = TODAY - dt.timedelta(days=3 * 365)
    d = start; burst = 0
    while d <= TODAY:
        base = 0 if rnd.random() < 0.38 else rnd.choice([1, 1, 2, 2, 3, 4, 6, 9])
        if d.weekday() >= 5: base = int(base * 0.5)
        if rnd.random() < 0.02: burst = rnd.randint(3, 8)
        if burst: base += rnd.randint(4, 12); burst -= 1
        days[d.isoformat()] = base; d += dt.timedelta(days=1)
    return dict(sample=True, name=C["name"], avatar_url=None, created=start, followers=24, stars=31, repos=18, prs=42,
                issues=11, contributed=9, commits=sum(days[(TODAY - dt.timedelta(days=i)).isoformat()] for i in range(365)) * 3 // 4,
                days=days, langs=[("JavaScript", "#F7DF1E", 420000), ("Python", "#3776AB", 310000), ("TypeScript", "#3178C6", 190000),
                                  ("C++", "#00599C", 120000), ("HTML", "#E34F26", 80000), ("CSS", "#1572B6", 40000)], pins=[])

def load_data():
    tok = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if tok:
        try: return live_data(tok)
        except Exception as e: print("! live GitHub data failed:", e, "- using sample data", file=sys.stderr)
    return sample_data()

def streaks(days):
    ds = sorted(days); cur = best = run = 0; best_rng = cur_rng = None; run_start = None; prev = None
    for k in ds:
        d = dt.date.fromisoformat(k)
        if days[k] > 0:
            if prev is not None and (d - prev).days == 1 and run > 0: run += 1
            else: run, run_start = 1, d
            if run > best: best, best_rng = run, (run_start, d)
        else: run = 0
        prev = d
    # current streak: walk back from today (allow today to still be empty)
    d = TODAY if days.get(TODAY.isoformat(), 0) > 0 else TODAY - dt.timedelta(days=1)
    end = d; cur = 0
    while days.get(d.isoformat(), 0) > 0: cur += 1; d -= dt.timedelta(days=1)
    cur_rng = (d + dt.timedelta(days=1), end) if cur else None
    return cur, cur_rng, best, best_rng

def grid_cells(days):
    """53x7 grid (Sunday-first rows). Returns [(col,row,date,count)] ending today."""
    start = TODAY - dt.timedelta(days=TODAY.weekday() + 1 if TODAY.weekday() != 6 else 0) - dt.timedelta(weeks=52)
    cells, d = [], start
    while d <= TODAY:
        i = (d - start).days; cells.append((i // 7, i % 7, d, days.get(d.isoformat(), 0))); d += dt.timedelta(days=1)
    return cells

def level(c, mx):
    if c <= 0: return 0
    r = c / max(mx, 1); return 1 if r <= .2 else 2 if r <= .4 else 3 if r <= .6 else 4 if r <= .8 else 5

def rank_of(D):
    cap = lambda v, t: min(1.0, math.log10(1 + v) / math.log10(1 + t))
    s = 100 * (0.28 * cap(D["commits"], 2500) + 0.2 * cap(D["prs"], 300) + 0.12 * cap(D["issues"], 150)
               + 0.18 * cap(D["stars"], 500) + 0.12 * cap(D["followers"], 300) + 0.10 * cap(D["repos"], 60))
    for lab, th in (("S", 90), ("A+", 75), ("A", 60), ("A-", 45), ("B+", 30)):
        if s >= th: return lab, s
    return "B", s

ACH_NAMES = {"pull-shark": "Pull Shark", "quickdraw": "Quickdraw", "yolo": "YOLO", "galaxy-brain": "Galaxy Brain",
             "starstruck": "Starstruck", "pair-extraordinaire": "Pair Extraordinaire", "arctic-code-vault-contributor": "Arctic Code Vault",
             "highlight": "Highlight", "open-sourcerer": "Open Sourcerer", "public-sponsor": "Public Sponsor",
             "heart-on-your-sleeve": "Heart On Your Sleeve", "mars-2020-contributor": "Mars 2020"}

def scrape_achievements():
    try: html = http(f"{PROFILE}?tab=achievements", headers={"User-Agent": "Mozilla/5.0"}).decode("utf-8", "ignore")
    except Exception as e:
        print("! achievements scrape failed:", e, file=sys.stderr); return None
    out, seen = [], set()
    for m in re.finditer(r'/achievements/([a-z0-9-]+)', html):
        slug = m.group(1)
        if slug in seen or slug not in ACH_NAMES: continue
        seen.add(slug)
        tier = re.search(r'>\s*x(\d+)\s*<', html[m.end():m.end() + 900])
        out.append((slug, int(tier.group(1)) if tier else 1))
    return out or None

def sample_achievements():
    return [("pull-shark", 2), ("quickdraw", 1), ("yolo", 1), ("galaxy-brain", 1), ("starstruck", 1), ("pair-extraordinaire", 1)]

def avatar_image(D):
    if D.get("avatar_url") or not D["sample"]:
        try:
            return Image.open(io.BytesIO(http(D.get("avatar_url") or f"https://avatars.githubusercontent.com/{USER}?s=460"))).convert("RGB")
        except Exception as e: print("! avatar download failed:", e, file=sys.stderr)
    else:
        try:
            return Image.open(io.BytesIO(http(f"https://avatars.githubusercontent.com/{USER}?s=460", timeout=8))).convert("RGB")
        except Exception: pass
    im = Image.new("RGB", (460, 460)); px = im.load()           # placeholder avatar (sample)
    for y in range(460):
        for x in range(460):
            t = (x + y) / 920; px[x, y] = tuple(int(a + (b - a) * t) for a, b in zip(hex2rgb("#FF8A3D"), hex2rgb("#FFD45C")))
    d = ImageDraw.Draw(im); ft = ImageFont.truetype(SYS["b"], 190)
    ini = "".join(w[0] for w in C["name"].split()[:2]).upper()
    d.text((230, 235), ini, font=ft, fill="#17120C", anchor="mm"); return im

def ensure_assets():
    """If fonts/icons are missing and npm is reachable, pull @fontsource + simple-icons (used by the GitHub Action)."""
    need_fonts = not all((ROOT / "fonts" / (v + ".woff")).exists() for v in FONT_NAMES.values())
    slugs = {s for r in C["rings"] for s in r["items"]} | set(C["orbit"]) | {p["slug"] for p in C["platforms"]} \
        | {t for p in C["projects"] for t in p["tech"]} | {"gmail", "linkedin", "github"}
    need_icons = not (ROOT / "icons.json").exists() or not slugs <= set(json.loads((ROOT / "icons.json").read_text()))
    if not (need_fonts or need_icons) or not shutil.which("npm"): return
    tmp = Path(tempfile.mkdtemp())
    try:
        subprocess.run(["npm", "init", "-y"], cwd=tmp, check=True, capture_output=True)
        subprocess.run(["npm", "i", "@fontsource/bricolage-grotesque", "@fontsource/fragment-mono", "simple-icons@13"],
                       cwd=tmp, check=True, capture_output=True, timeout=240)
    except Exception as e:
        print("! npm asset fetch failed:", e, file=sys.stderr); return
    nm = tmp / "node_modules"; (ROOT / "fonts").mkdir(exist_ok=True)
    for src, dst in (("bricolage-grotesque/files/bricolage-grotesque-latin-500-normal.woff", "bricolage-500"),
                     ("bricolage-grotesque/files/bricolage-grotesque-latin-700-normal.woff", "bricolage-700"),
                     ("bricolage-grotesque/files/bricolage-grotesque-latin-800-normal.woff", "bricolage-800"),
                     ("fragment-mono/files/fragment-mono-latin-400-normal.woff", "mono-400")):
        p = nm / "@fontsource" / src
        if p.exists(): shutil.copy(p, ROOT / "fonts" / (dst + ".woff"))
    icons = {}
    for s in sorted(slugs):
        f = nm / "simple-icons" / "icons" / f"{s}.svg"
        if not f.exists(): print(f"! simple-icons has no '{s}'", file=sys.stderr); continue
        d = re.search(r'<path d="([^"]+)"', f.read_text()).group(1)
        meta = {}
        try:
            for e in json.loads((nm / "simple-icons" / "_data" / "simple-icons.json").read_text())["icons"]:
                if e.get("slug", re.sub(r"\W", "", e["title"].lower())) == s: meta = e; break
        except Exception: pass
        icons[s] = dict(path=d, hex=meta.get("hex") or BRAND.get(s, ("", "A29C94"))[1], title=meta.get("title") or BRAND.get(s, (s,))[0])
    if icons: (ROOT / "icons.json").write_text(json.dumps(icons, separators=(",", ":")))
    global ICONS; ICONS = icons or ICONS

# ───────────────────────────── shared pieces ─────────────────────────────
def typewriter(c, items, x, y, size, fill, cycle, cursor=TANG, pre="tw"):
    """Mono typewriter cycling through items inside one loop. Uses clip scaleX with steps() + a block cursor."""
    nI = len(items); out = []
    for i, s in enumerate(items):
        Wd = tw(s, size, mono=True); N = len(s); L = 100 / nI; p0 = i * L
        a, b, cc, d = p0 + .03 * L, p0 + .43 * L, p0 + .80 * L, p0 + .92 * L
        cid = c.id("c"); first = i == 0
        c.define(f'<clipPath id="{cid}"><rect class="{pre}c{i}" x="{n(x)}" y="{n(y - size * 1.05)}" width="{n(Wd)}" height="{n(size * 1.5)}" '
                 f'style="transform-box:fill-box;transform-origin:0 50%;transform:scaleX({1 if first else 0})"/></clipPath>')
        cw = size * .62; ch = size * 1.15
        cur = (f'<g class="{pre}k{i}" style="opacity:{1 if first else 0};transform:translateX({n(Wd if first else 0)}px)">'
               f'<rect class="blink" x="{n(x)}" y="{n(y - size * .92)}" width="{n(cw)}" height="{n(ch)}" rx="1.5" fill="{cursor}"/></g>')
        if STATIC and not first: continue
        out.append(f'<g clip-path="url(#{cid})">{c.text(x, y, s, size, mono=True, fill=fill)}</g>{cur}')
        st = f"animation-timing-function:steps({N},end);"
        c.motion(kf(f"{pre}c{i}", [(0, "transform:scaleX(0)"), (a, "transform:scaleX(0);" + st), (b, "transform:scaleX(1)"),
                                   (cc, "transform:scaleX(1);" + st), (d, "transform:scaleX(0)"), (100, "transform:scaleX(0)")]))
        c.motion(kf(f"{pre}k{i}", [(0, "opacity:0;transform:translateX(0)"), (a - .01, "opacity:0;transform:translateX(0)"), (a, "opacity:1;transform:translateX(0);" + st),
                                   (b, f"opacity:1;transform:translateX({n(Wd)}px)"), (cc, f"opacity:1;transform:translateX({n(Wd)}px);" + st),
                                   (d, "opacity:1;transform:translateX(0)"), (d + .01, "opacity:0;transform:translateX(0)"), (100, "opacity:0;transform:translateX(0)")]))
        c.motion(f".{pre}c{i}{{animation:{pre}c{i} {cycle}s linear infinite}}.{pre}k{i}{{animation:{pre}k{i} {cycle}s linear infinite}}")
    c.style(".blink{animation:none}"); c.motion(kf("blink", [(0, "opacity:1"), (50, "opacity:1"), (50.01, "opacity:0"), (100, "opacity:0")]) + ".blink{animation:blink 1s linear infinite}")
    return "".join(out)

ICON_PATHS = {
    "pin": 'M12 21s-6.5-6.2-6.5-11a6.5 6.5 0 0 1 13 0c0 4.8-6.5 11-6.5 11z M12 7.8a2.3 2.3 0 1 0 .01 0z',
    "cap": 'M2 9l10-5 10 5-10 5z M6 11.5V16c0 1.5 3 3 6 3s6-1.5 6-3v-4.5',
    "book": 'M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z M4 20.5A2.5 2.5 0 0 0 6.5 23H20',
}
def line_icon(name, x, y, color, s=.95):
    return (f'<g transform="translate({n(x)} {n(y)}) scale({s})" fill="none" stroke="{color}" stroke-width="1.9" '
            f'stroke-linecap="round" stroke-linejoin="round"><path d="{ICON_PATHS[name]}"/></g>')

def weekly_totals(days, weeks=52):
    out = []
    end = TODAY
    for i in range(weeks):
        e = end - dt.timedelta(days=7 * (weeks - 1 - i)); out.append(sum(days.get((e - dt.timedelta(days=k)).isoformat(), 0) for k in range(7)))
    return out

def jpeg_b64(im, px=240, q=82):
    w, h = im.size; s = min(w, h); im = im.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2)).resize((px, px), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=q, optimize=True); return im, base64.b64encode(buf.getvalue()).decode()

# ───────────────────────────── 1 · header ─────────────────────────────
def card_header(D, avatar):
    c = Card("01-header", W_FULL, 470, label=f"{C['name']} - GitHub profile header")
    cx, cy, R, NT = 250, 235, 112, 24
    im, b64 = jpeg_b64(avatar)
    c.define(f'<clipPath id="av"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath>')
    c.define(f'<linearGradient id="ring" gradientUnits="userSpaceOnUse" x1="{cx - 130}" y1="{cy}" x2="{cx + 130}" y2="{cy}">'
             f'<stop offset="0" stop-color="{TANG}"/><stop offset=".35" stop-color="{BUTTER}"/><stop offset=".7" stop-color="{SAGE}"/><stop offset="1" stop-color="{TANG}"/></linearGradient>')
    c.define('<linearGradient id="scan" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#FFF3D6" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    c.sample_tag(D["sample"])
    # halo: 52 weekly bars
    wk = weekly_totals(D["days"]); mx = max(max(wk), 1); halo = []
    for i, v in enumerate(wk):
        a = i * 360 / 52; ln = 6 + 36 * (v / mx) ** .7; col = HEAT[max(1, level(v, mx))] if v else HEAT[1]
        halo.append(f'<g transform="rotate({n(a, 2)} {cx} {cy})"><rect class="hb" x="{cx - 2.2}" y="{n(cy - R - 30 - ln)}" width="4.4" height="{n(ln)}" rx="2.2" fill="{col}" style="animation-delay:{n(i * .09, 2)}s"/></g>')
    c.style(".hb{transform-box:fill-box;transform-origin:50% 100%}")
    c.motion(kf("hb", [(0, "transform:scaleY(1)"), (50, "transform:scaleY(1.22)"), (100, "transform:scaleY(1)")]) + ".hb{animation:hb 5s ease-in-out infinite}")
    c.add(f'<g>{"".join(halo)}</g>')
    # orbit
    c.add(f'<circle cx="{cx}" cy="{cy}" r="208" fill="none" stroke="#2A2D33" stroke-width="1.5" stroke-dasharray="3 7"/>')
    orb = []
    for i, slug in enumerate(C["orbit"][:8]):
        a = i * 2 * math.pi / 8; x, y = cx + 208 * math.cos(a), cy + 208 * math.sin(a)
        orb.append(f'<g transform="translate({n(x)} {n(y)})"><g class="cr"><circle r="16" fill="#1C1E22" stroke="{BORDER}"/>{logo(c, slug, -9, -9, 18, on_dark(brand_hex(slug)))}</g></g>')
    c.style(".orb,.spin,.cr{transform-origin:%dpx %dpx}.cr{transform-box:fill-box;transform-origin:50%% 50%%}" % (cx, cy))
    c.motion(kf("rot", [(0, "transform:rotate(0)"), (100, "transform:rotate(360deg)")]) + kf("rotr", [(0, "transform:rotate(0)"), (100, "transform:rotate(-360deg)")])
             + ".orb{animation:rot 44s linear infinite}.cr{animation:rotr 44s linear infinite}.spin{animation:rot 9s linear infinite}")
    c.add(f'<g class="orb">{"".join(orb)}</g>')
    # spinning gradient ring + avatar
    c.add(f'<circle cx="{cx}" cy="{cy}" r="{R + 14}" fill="none" stroke="{BORDER}" stroke-width="1"/>')
    c.add(f'<g class="spin"><circle cx="{cx}" cy="{cy}" r="{R + 14}" fill="none" stroke="url(#ring)" stroke-width="5" stroke-linecap="round" stroke-dasharray="520 190"/></g>')
    c.add(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="#1C1E22"/>')
    # mosaic tiles (~450) sampled from the photo
    small = im.resize((NT, NT), Image.LANCZOS); cell = 2 * R / NT; rnd = random.Random(11); tiles = []
    cand = [(i, j) for j in range(NT) for i in range(NT) if math.hypot(i + .5 - NT / 2, j + .5 - NT / 2) <= NT / 2]
    for k, (i, j) in enumerate(sorted(cand, key=lambda p: rnd.random())):
        col = rgb2hex(small.getpixel((i, j))); ang = rnd.uniform(0, 6.283); dist = rnd.uniform(160, 340)
        dx, dy, rot = dist * math.cos(ang), dist * math.sin(ang), rnd.uniform(-220, 220)
        d1, d2 = rnd.uniform(0, 1.4), rnd.uniform(0, .7)
        tiles.append(f'<g class="ti" style="--dx:{n(dx)}px;--dy:{n(dy)}px;--r:{n(rot)}deg;animation-delay:{n(d1, 2)}s"><rect class="tl" x="{n(cx - R + i * cell - .2, 2)}" y="{n(cy - R + j * cell - .2, 2)}" width="{n(cell + .4, 2)}" height="{n(cell + .4, 2)}" fill="{col}" style="animation-delay:{n(2.4 + d2, 2)}s"/></g>')
    c.style(".ti,.tl{opacity:0;transform-box:fill-box;transform-origin:center}")
    c.motion(kf("ti", [(0, "opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r))"), (14, "opacity:1"), (100, "opacity:1;transform:none")])
             + kf("tl", [(0, "opacity:1;transform:none"), (51.4, "opacity:1;transform:none"),
                         (60.7, "opacity:0;transform:translate(calc(var(--dx) * -1.2),calc(var(--dy) * -1.2)) rotate(calc(var(--r) * -1))"),
                         (61.5, "opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r))"), (67.1, "opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r))"),
                         (70, "opacity:1;transform:translate(var(--dx),var(--dy)) rotate(var(--r))"), (82.9, "opacity:1;transform:none"), (100, "opacity:1;transform:none")])
             + kf("ph", [(0, "opacity:0"), (17.1, "opacity:0"), (22.1, "opacity:1"), (64.3, "opacity:1"), (68.6, "opacity:0"), (100, "opacity:0")])
             + kf("sw", [(0, "opacity:0;transform:translateX(-150px) skewX(-18deg)"), (22.8, "opacity:0;transform:translateX(-150px) skewX(-18deg)"),
                         (23.5, "opacity:1"), (31.4, "opacity:1;transform:translateX(330px) skewX(-18deg)"), (31.6, "opacity:0;transform:translateX(330px) skewX(-18deg)"), (100, "opacity:0")])
             + ".ti{animation:ti 2.4s cubic-bezier(.2,.8,.2,1) both}.tl{animation:tl 14s linear infinite backwards}"
             + ".photo{animation:ph 14s linear infinite}.sweep{animation:sw 14s linear infinite}")
    c.add(f'<g clip-path="url(#av)">{"".join(tiles) if not STATIC else ""}</g>')
    c.add(f'<g clip-path="url(#av)"><image class="photo" href="data:image/jpeg;base64,{b64}" x="{cx - R}" y="{cy - R}" width="{2 * R}" height="{2 * R}" preserveAspectRatio="xMidYMid slice"/>'
          f'<rect class="sweep" x="{cx - 30}" y="{cy - R - 10}" width="60" height="{2 * R + 20}" fill="url(#scan)" style="opacity:0"/></g>')
    # status bubble
    st = C["status"]; sw = tw(st, 12, mono=True) + 38; bx, by = cx + 70, cy + 118
    c.add(f'<g><rect x="{bx}" y="{by}" width="{n(sw)}" height="30" rx="15" fill="#1C1E22" stroke="{BORDER}"/><circle class="pulse" cx="{bx + 16}" cy="{by + 15}" r="4.5" fill="{SAGE}"/>'
          + c.text(bx + 28, by + 19.5, st, 12, mono=True, fill=TEXT) + "</g>")
    c.style(".pulse{transform-box:fill-box;transform-origin:center}")
    c.motion(kf("pulse", [(0, "transform:scale(1);opacity:1"), (50, "transform:scale(1.5);opacity:.55"), (100, "transform:scale(1);opacity:1")]) + ".pulse{animation:pulse 2s ease-in-out infinite}")
    # right column
    X = 540
    t1, t2, t3 = "~/github", "$", "whoami"
    c.t(X, 64, t1, 18, mono=True, fill=SAGE); c.t(X + tw(t1 + " ", 18, mono=True), 64, t2, 18, mono=True, fill=TANG)
    c.t(X + tw(t1 + " " + t2 + " ", 18, mono=True), 64, t3, 18, mono=True, fill=MUTED)
    ns = min(70, 690 / max(tw(D["name"], 70, "800"), 1) * 70)
    c.t(X - 3, 142, D["name"], ns, "800", extra='class="nm"')
    c.style(".nm{transform-box:fill-box}"); c.motion(kf("nm", [(0, "opacity:0;transform:translateY(14px)"), (100, "opacity:1;transform:none")]) + ".nm{animation:nm .9s cubic-bezier(.2,.8,.2,1) .3s both}")
    c.t(X, 196, ">", 26, mono=True, fill=TANG)
    c.add(typewriter(c, C["roles"][:4], X + tw("> ", 26, mono=True), 196, 26, BUTTER, 16))
    college = C["college"] + (f" · {C['years']}" if C["years"] else "")
    for k, (ic, col, s) in enumerate((("pin", TANG, C["location"]), ("cap", BUTTER, college), ("book", SAGE, "Learning: " + C["learning"]))):
        yy = 252 + k * 38
        c.add(line_icon(ic, X, yy - 17, col)); c.t(X + 34, yy, s, 19, "500")
    for i, (val, lab, col) in enumerate(((D["followers"], "followers", TANG), (D["stars"], "stars", BUTTER), (D["repos"], "repos", SAGE),
                                         (sum(D["days"].get((TODAY - dt.timedelta(days=k)).isoformat(), 0) for k in range(365)), "contributions in a year", BLUSH))):
        x = X + [0, 150, 270, 390][i]
        c.add(f'<g class="stat" style="animation-delay:{n(.7 + i * .12, 2)}s">' + c.text(x, 408, fmt(val), 40, "800", col) + c.text(x, 432, lab, 13, mono=True, fill=MUTED) + "</g>")
    c.style(".stat{transform-box:fill-box}"); c.motion(kf("stat", [(0, "opacity:0;transform:translateY(10px)"), (100, "opacity:1;transform:none")]) + ".stat{animation:stat .7s ease-out both}")
    return c


def rpath(x, y, w, h, tl, tr, br, bl):
    return (f"M{n(x + tl)} {n(y)}H{n(x + w - tr)}Q{n(x + w)} {n(y)} {n(x + w)} {n(y + tr)}V{n(y + h - br)}Q{n(x + w)} {n(y + h)} {n(x + w - br)} {n(y + h)}"
            f"H{n(x + bl)}Q{n(x)} {n(y + h)} {n(x)} {n(y + h - bl)}V{n(y + tl)}Q{n(x)} {n(y)} {n(x + tl)} {n(y)}Z")

# ───────────────────────────── 2 · about (chat) ─────────────────────────────
def card_about(D, avatar):
    pairs = C["chat"][:8]; fs, lh, padx, pady, maxw, gap = 18, 26, 18, 14, 620, 20
    items, y = [], 118
    for k, (q, a) in enumerate(pairs):
        for side, text in (("L", q), ("R", a)):
            pass
    seq = []
    for q, a in pairs: seq += [("L", q), ("R", a)]
    seq = seq[:8] if len(pairs) > 4 else seq
    # 8 alternating bubbles: Q, A, Q, A ... (first 4 pairs)
    seq = []
    for q, a in pairs[:4]: seq += [("L", q), ("R", a)]
    for side, text in seq:
        lines = wrap(text, maxw, lambda t: tw(t, fs)); bw = max(tw(l, fs) for l in lines) + 2 * padx; bh = len(lines) * lh + 2 * pady
        items.append((side, lines, bw, bh, y)); y += bh + gap
    H = int(y + 96)
    c = Card("02-about", W_FULL, H, label="About - chat with " + C["name"])
    _, b64 = jpeg_b64(avatar, 96)
    c.define('<clipPath id="ma"><circle cx="64" cy="48" r="25"/></clipPath>')
    c.add(f'<rect x=".5" y=".5" width="{W_FULL - 1}" height="88" rx="18" fill="#141518"/><rect x=".5" y="60" width="{W_FULL - 1}" height="29" fill="#141518"/><line x1="1" y1="88.5" x2="{W_FULL - 1}" y2="88.5" stroke="{BORDER}"/>')
    c.add(f'<circle cx="64" cy="48" r="27" fill="none" stroke="{TANG}" stroke-width="2"/><image href="data:image/jpeg;base64,{b64}" x="39" y="23" width="50" height="50" clip-path="url(#ma)" preserveAspectRatio="xMidYMid slice"/>')
    c.add(f'<circle class="pulse" cx="83" cy="67" r="7.5" fill="{SAGE}" stroke="#141518" stroke-width="3"/>')
    c.t(108, 44, D["name"], 21, "700"); c.t(108, 66, "online · usually replies in a commit", 13, mono=True, fill=SAGE)
    c.sample_tag(D["sample"])
    cyc, t0, step = 22.0, 1.6, 2.45
    c.style(".bub,.typ{transform-box:fill-box}.bl{transform-origin:0 100%}.br{transform-origin:100% 100%}.typ{opacity:0}")
    for k, (side, lines, bw, bh, by) in enumerate(items):
        x = 40 if side == "L" else W_FULL - 40 - bw
        tk = t0 + k * step; P = lambda t: 100 * t / cyc
        fill, tc = ("#1C1E22", TEXT) if side == "L" else (TANG, INK)
        path = rpath(x, by, bw, bh, 20, 20, 20 if side == "L" else 5, 5 if side == "L" else 20)
        body = f'<path d="{path}" fill="{fill}"' + (f' stroke="{BORDER}"' if side == "L" else "") + "/>"
        for i, l in enumerate(lines): body += c.text(x + padx, by + pady + 19 + i * lh, l, fs, "500", tc)
        c.add(f'<g class="bub b{side.lower()} bk{k}">{body}</g>')
        tx = 40 if side == "L" else W_FULL - 40 - 70
        dots = "".join(f'<circle class="dt" cx="{tx + 22 + j * 13}" cy="{by + 20}" r="4" fill="{MUTED if side == "L" else INK}" style="animation-delay:{j * .15}s"/>' for j in range(3))
        c.add(f'<g class="typ tp{k}"><path d="{rpath(tx, by, 70, 40, 20, 20, 20 if side == "L" else 5, 5 if side == "L" else 20)}" fill="{fill}"' + (f' stroke="{BORDER}"' if side == "L" else "") + f"/>{dots}</g>")
        c.motion(kf(f"bk{k}", [(0, "opacity:0;transform:translateY(12px) scale(.9)"), (P(tk), "opacity:0;transform:translateY(12px) scale(.9);animation-timing-function:cubic-bezier(.2,1.2,.3,1)"),
                              (P(tk + .4), "opacity:1;transform:none"), (P(20.9), "opacity:1;transform:none"), (P(21.7), "opacity:0;transform:none"), (100, "opacity:0;transform:none")])
                 + kf(f"tp{k}", [(0, "opacity:0"), (P(max(tk - 1.05, 0.01)) - .01, "opacity:0"), (P(max(tk - 1.05, 0.01)), "opacity:1"), (P(tk - .04), "opacity:1"), (P(tk), "opacity:0"), (100, "opacity:0")])
                 + f".bk{k}{{animation:bk{k} {cyc}s linear infinite}}.tp{k}{{animation:tp{k} {cyc}s linear infinite}}")
    c.style(".dt{transform-box:fill-box;transform-origin:center}")
    c.motion(kf("dt", [(0, "transform:translateY(0);opacity:.5"), (30, "transform:translateY(-6px);opacity:1"), (60, "transform:translateY(0);opacity:.5"), (100, "transform:translateY(0);opacity:.5")]) + ".dt{animation:dt .9s ease-in-out infinite}")
    # composer
    iy = H - 74
    c.add(f'<rect x="40" y="{iy}" width="{W_FULL - 80 - 62}" height="46" rx="23" fill="#141518" stroke="{BORDER}"/>')
    c.t(66, iy + 29, "write a message...", 14, mono=True, fill=MUTED)
    c.add(f'<circle cx="{W_FULL - 63}" cy="{iy + 23}" r="23" fill="{TANG}"/><path d="M{W_FULL - 71} {iy + 23}h13m-5.5-6.5l6.5 6.5-6.5 6.5" fill="none" stroke="{INK}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>')
    return c


# ───────────────────────────── 3 · tech stack ─────────────────────────────
def ball_defs(c):
    R = 25
    c.define('<radialGradient id="bg" cx=".35" cy=".3" r=".85"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".45" stop-color="#EFE8DA"/><stop offset="1" stop-color="#B7AD9E"/></radialGradient>'
             '<radialGradient id="rim" cx=".5" cy=".5" r=".5"><stop offset=".68" stop-color="#3A2A18" stop-opacity="0"/><stop offset="1" stop-color="#3A2A18" stop-opacity=".38"/></radialGradient>'
             '<radialGradient id="shd" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#000" stop-opacity=".55"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>')
    c.define(f'<g id="ball"><ellipse cx="2" cy="{R + 3}" rx="{R * .95}" ry="{R * .3}" fill="url(#shd)"/><circle r="{R}" fill="url(#bg)"/><circle r="{R}" fill="url(#rim)"/>'
             f'<ellipse cx="-8" cy="-11" rx="9" ry="5.2" transform="rotate(-35 -8 -11)" fill="#fff" opacity=".85"/><circle cx="9" cy="10" r="2.2" fill="#fff" opacity=".35"/></g>')

def card_stack(D):
    H = 420; c = Card("03-stack", W_FULL, H, label="Tech stack - 36 tools on three rotating rings"); ball_defs(c)
    rings = C["rings"][:3]; total = sum(len(r["items"][:12]) for r in rings)
    c.title("Tech Stack", f"{total} tools I reach for", 40, 56)
    cys, rx, ry, S, T, R = 268, 178, 64, 48, 30.0, 25
    layers = []   # (ring index, clip ids, static defs)
    for ri, r in enumerate(rings):
        cx = [213, 640, 1067][ri]; tilt = [-9, 7, -9][ri]; items = r["items"][:12]; m = len(items); col = r["color"]; d = r.get("dir", 1)
        c.define(f'<clipPath id="bk{ri}"><rect transform="rotate({tilt} {cx} {cys})" x="{cx - rx - 70}" y="{cys - 160}" width="{2 * rx + 140}" height="160"/></clipPath>'
                 f'<clipPath id="fr{ri}"><rect transform="rotate({tilt} {cx} {cys})" x="{cx - rx - 70}" y="{cys}" width="{2 * rx + 140}" height="160"/></clipPath>')
        c.define(f'<radialGradient id="hub{ri}" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{col}" stop-opacity=".30"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>')
        a_t, a_s = math.radians(tilt), None
        def place(th):
            lx, ly = rx * math.cos(th), ry * math.sin(th)
            return cx + lx * math.cos(a_t) - ly * math.sin(a_t), cys + lx * math.sin(a_t) + ly * math.cos(a_t), math.sin(th)
        for k, slug in enumerate(items):
            c.define(f'<g id="t{ri}_{k}"><use href="#ball"/>{logo(c, slug, -13, -13.5, 26, on_cream(brand_hex(slug)))}</g>')
            th0 = 2 * math.pi * k / m
            P, Sc, Op = [], [], []
            for i in range(S + 1):
                x, y, dep = place(th0 + d * 2 * math.pi * i / S); q = (dep + 1) / 2
                P.append(f"{n(x)},{n(y)}"); Sc.append(n(.66 + .4 * q, 3)); Op.append(n(.38 + .62 * q, 3))
            x0, y0, dep0 = place(th0); q0 = (dep0 + 1) / 2
            c.define(f'<g id="a{ri}_{k}" opacity="{n(.38 + .62 * q0, 3)}"><animate attributeName="opacity" values="{";".join(Op)}" dur="{T}s" repeatCount="indefinite"/>'
                     f'<g transform="translate({n(x0)} {n(y0)})"><animateTransform attributeName="transform" type="translate" values="{";".join(P)}" dur="{T}s" repeatCount="indefinite"/>'
                     f'<g transform="scale({n(.66 + .4 * q0, 3)})"><animateTransform attributeName="transform" type="scale" values="{";".join(Sc)}" dur="{T}s" repeatCount="indefinite"/>'
                     f'<use href="#t{ri}_{k}"/></g></g></g>')
            c.define(f'<g id="s{ri}_{k}" opacity="{n(.38 + .62 * q0, 3)}" transform="translate({n(x0)} {n(y0)}) scale({n(.66 + .4 * q0, 3)})"><use href="#t{ri}_{k}"/></g>')
    def draw(animated):
        out = []
        for ri, r in enumerate(rings):
            cx = [213, 640, 1067][ri]; tilt = [-9, 7, -9][ri]; col = r["color"]; m = len(r["items"][:12]); pre = "a" if animated else "s"
            out.append(f'<g transform="rotate({tilt} {cx} {cys})"><ellipse cx="{cx}" cy="{cys}" rx="{rx}" ry="{ry}" fill="none" stroke="{BORDER}" stroke-width="1.5" stroke-dasharray="2 6"/></g>')
            out.append(f'<g clip-path="url(#bk{ri})">' + "".join(f'<use href="#{pre}{ri}_{k}"/>' for k in range(m)) + "</g>")
            out.append(f'<g transform="rotate({tilt} {cx} {cys})"><ellipse cx="{cx}" cy="{cys}" rx="62" ry="22" fill="url(#hub{ri})"/></g>'
                       + c.text(cx, cys + 5, f"{m} tools", 13, mono=True, fill=col, anchor="middle"))
            out.append(f'<g clip-path="url(#fr{ri})">' + "".join(f'<use href="#{pre}{ri}_{k}"/>' for k in range(m)) + "</g>")
        return "".join(out)
    c.dual(draw)
    for ri, r in enumerate(rings):
        cx = [213, 640, 1067][ri]; c.t(cx, 138, "[ " + r["title"] + " ]", 15, mono=True, fill=r["color"], anchor="middle")
    return c


# ───────────────────────────── 4a · GitHub stats (iso bars + rank coin) ─────────────────────────────
K3 = math.sqrt(3) / 2
def pts(l): return " ".join(f"{n(x)},{n(y)}" for x, y in l)

def card_gstats(D):
    H = 470; c = Card("04a-github-stats", W_HALF, H, label="GitHub stats - isometric bars and rank coin")
    c.title("GitHub Stats", "all-time · bar height is log-scaled", 36, 56); c.sample_tag(D["sample"])
    rows = [("commits", D["commits"], TANG), ("PRs", D["prs"], BUTTER), ("issues", D["issues"], SAGE),
            ("stars", D["stars"], BLUSH), ("followers", D["followers"], TANG), ("repos", D["repos"], BUTTER)]
    mxv = max(v for _, v, _ in rows) or 1; ox, oy, step, bw, bd, HMAX = 96, 232, 54, 32, 32, 118
    iso = lambda u, v, z=0: (ox + (u - v) * K3, oy + (u + v) * .5 - z)
    # floor slab with grid
    u0, u1, v0, v1 = -26, step * 6 - 6, -22, bd + 22
    c.add(f'<polygon points="{pts([iso(u0, v0), iso(u1, v0), iso(u1, v1), iso(u0, v1)])}" fill="#14161A" stroke="{BORDER}"/>')
    for i in range(1, 6):
        a, b = iso(u0 + (u1 - u0) * i / 6, v0), iso(u0 + (u1 - u0) * i / 6, v1); c.add(f'<line x1="{n(a[0])}" y1="{n(a[1])}" x2="{n(b[0])}" y2="{n(b[1])}" stroke="#1E2126"/>')
    a, b = iso(u0, (v0 + v1) / 2), iso(u1, (v0 + v1) / 2); c.add(f'<line x1="{n(a[0])}" y1="{n(a[1])}" x2="{n(b[0])}" y2="{n(b[1])}" stroke="#1E2126"/>')
    for i, (lab, v, col) in enumerate(rows):
        u = i * step; h = 12 + HMAX * math.log10(1 + v) / math.log10(1 + mxv)
        mx_, my_ = iso(u + bw / 2, bd / 2)                       # floor centre of the bar = local origin
        P = lambda uu, vv, z: (iso(uu, vv, z)[0] - mx_, iso(uu, vv, z)[1] - my_)
        top = [P(u, 0, h), P(u + bw, 0, h), P(u + bw, bd, h), P(u, bd, h)]
        left = [P(u, bd, 0), P(u + bw, bd, 0), P(u + bw, bd, h), P(u, bd, h)]
        right = [P(u + bw, 0, 0), P(u + bw, bd, 0), P(u + bw, bd, h), P(u + bw, 0, h)]
        dl = .35 + i * .16
        c.add(f'<g transform="translate({n(mx_)} {n(my_)})"><g class="bar" style="animation-delay:{n(dl, 2)}s">'
              f'<polygon points="{pts(left)}" fill="{shade(col, -.18)}"/><polygon points="{pts(right)}" fill="{shade(col, -.42)}"/>'
              f'<polygon points="{pts(top)}" fill="{shade(col, .22)}"/></g>'
              f'<g class="pv" style="animation-delay:{n(dl + .95, 2)}s">' + c.text(0, -h - 18, fmt(v), 17, "800", col, "middle") + "</g></g>")
        lx, ly = iso(u + bw, bd + 4); c.t(lx - 4, ly + 22, lab, 11, mono=True, fill=MUTED, anchor="middle")
    c.style(".bar{transform-origin:0 0}.pv{transform-box:fill-box;transform-origin:50% 100%}")
    c.motion(kf("bar", [(0, "transform:scaleY(.001)"), (11, "transform:scaleY(1.06)"), (15, "transform:scaleY(1)"), (88, "transform:scaleY(1)"), (96, "transform:scaleY(.001)"), (100, "transform:scaleY(.001)")])
             + kf("pv", [(0, "opacity:0;transform:scale(.3)"), (3, "opacity:0;transform:scale(.3)"), (7, "opacity:1;transform:scale(1.25)"), (10, "transform:scale(1)"), (88, "opacity:1;transform:scale(1)"), (95, "opacity:0;transform:scale(.3)"), (100, "opacity:0")])
             + ".bar{animation:bar 9s ease-out infinite backwards}.pv{animation:pv 9s ease-out infinite backwards}")
    # rank coin
    rk, score = rank_of(D); cx, cy, r = 506, 236, 56
    c.define('<linearGradient id="gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFF0B0"/><stop offset=".45" stop-color="#F2B73C"/><stop offset="1" stop-color="#B9791A"/></linearGradient>'
             '<linearGradient id="goldE" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#C98A22"/><stop offset="1" stop-color="#7A4C0C"/></linearGradient>'
             '<linearGradient id="shine" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".7"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    c.define(f'<clipPath id="coin"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>')
    c.add(f'<ellipse cx="{cx}" cy="{cy + r + 26}" rx="{r * .9}" ry="9" fill="#000" opacity=".4"/>')
    c.add(f'<g class="coin"><circle cx="{cx}" cy="{cy + 8}" r="{r}" fill="url(#goldE)"/><circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#gold)"/>'
          f'<circle cx="{cx}" cy="{cy}" r="{r - 7}" fill="none" stroke="#8A5710" stroke-width="2"/><circle cx="{cx}" cy="{cy}" r="{r - 3}" fill="none" stroke="#FFF3C4" stroke-width="1" opacity=".7"/>'
          f'<g clip-path="url(#coin)"><rect class="shn" x="{cx - 90}" y="{cy - r - 10}" width="46" height="{2 * r + 20}" fill="url(#shine)" transform="skewX(-20)"/></g>'
          + c.text(cx, cy + 17, rk, 50 if len(rk) < 2 else 42, "800", "#FFF1B8", "middle", extra=f'transform="translate(0 1.5)"')
          + c.text(cx, cy + 15.5, rk, 50 if len(rk) < 2 else 42, "800", "#7A4C0C", "middle") + "</g>")
    c.t(cx, cy + r + 56, "rank", 15, "700", TEXT, "middle"); c.t(cx, cy + r + 76, f"score {score:.0f}/100", 12, mono=True, fill=MUTED, anchor="middle")
    c.style(".coin{transform-box:fill-box;transform-origin:50% 50%}")
    c.motion(kf("coin", [(0, "transform:scaleX(1)"), (66, "transform:scaleX(1) translateY(0)"), (74, "transform:scaleX(.04) translateY(-10px)"), (84, "transform:scaleX(1) translateY(0)"), (100, "transform:scaleX(1)")])
             + kf("shn", [(0, "opacity:0"), (84, "opacity:0"), (90, "opacity:1;transform:translateX(0) skewX(-20deg)"), (99, "opacity:1;transform:translateX(260px) skewX(-20deg)"), (100, "opacity:0")])
             + ".coin{animation:coin 6s ease-in-out infinite}")
    return c

# ───────────────────────────── 4b · languages (3D donut) ─────────────────────────────
LANG_COLORS = [TANG, BUTTER, SAGE, BLUSH, "#E8C9A0", "#C98B5E"]
def card_langs(D):
    H = 470; c = Card("04b-languages", W_HALF, H, label="Most used languages - tilted 3D donut")
    c.title("Most Used Languages", "by bytes across your repos", 36, 56); c.sample_tag(D["sample"])
    langs = D["langs"][:6]; tot = sum(l[2] for l in langs) or 1
    cx, cy, rx, ry, ir, depth = 190, 262, 142, 74, .52, 28
    irx, iry = rx * ir, ry * ir; gap = .014; a = -math.pi / 2; sl = []
    for i, (nm, _, b) in enumerate(langs):
        da = 2 * math.pi * b / tot; sl.append((i, nm, a, a + da, b / tot)); a += da
    E = lambda th, R1, R2, dz=0: (cx + R1 * math.cos(th), cy + R2 * math.sin(th) + dz)
    c.add(f'<ellipse cx="{cx}" cy="{cy + depth + 10}" rx="{rx + 14}" ry="{ry + 8}" fill="#000" opacity=".35"/>')
    groups = []
    for i, nm, a0, a1, fr in sl:
        col = LANG_COLORS[i]; b0, b1 = a0 + gap, a1 - gap; mid = (a0 + a1) / 2
        arcs = lambda t0, t1, R1, R2, sw, dz=0: f"A{n(R1)} {n(R2)} 0 {1 if (t1 - t0) % (2 * math.pi) > math.pi or t1 - t0 > math.pi else 0} {sw} "
        top = (f"M{n(E(b0, rx, ry)[0])} {n(E(b0, rx, ry)[1])}" + arcs(b0, b1, rx, ry, 1) + f"{n(E(b1, rx, ry)[0])} {n(E(b1, rx, ry)[1])}"
               + f"L{n(E(b1, irx, iry)[0])} {n(E(b1, irx, iry)[1])}" + arcs(b0, b1, irx, iry, 0) + f"{n(E(b0, irx, iry)[0])} {n(E(b0, irx, iry)[1])}Z")
        walls = ""
        f0, f1 = max(b0, 0), min(b1, math.pi)              # outer wall: front half (sin>0)
        if f1 > f0:
            walls += (f'<path d="M{n(E(f0, rx, ry)[0])} {n(E(f0, rx, ry)[1])}' + arcs(f0, f1, rx, ry, 1) + f"{n(E(f1, rx, ry)[0])} {n(E(f1, rx, ry)[1])}"
                      f"L{n(E(f1, rx, ry, depth)[0])} {n(E(f1, rx, ry, depth)[1])}" + arcs(f0, f1, rx, ry, 0) + f'{n(E(f0, rx, ry, depth)[0])} {n(E(f0, rx, ry, depth)[1])}Z" fill="{shade(col, -.42)}"/>')
        k0, k1 = max(b0, -math.pi), min(b1, 0)             # inner wall: back half (sin<0)
        if k1 > k0:
            walls = (f'<path d="M{n(E(k0, irx, iry)[0])} {n(E(k0, irx, iry)[1])}' + arcs(k0, k1, irx, iry, 1) + f"{n(E(k1, irx, iry)[0])} {n(E(k1, irx, iry)[1])}"
                     f"L{n(E(k1, irx, iry, depth)[0])} {n(E(k1, irx, iry, depth)[1])}" + arcs(k0, k1, irx, iry, 0) + f'{n(E(k0, irx, iry, depth)[0])} {n(E(k0, irx, iry, depth)[1])}Z" fill="{shade(col, -.6)}"/>') + walls
        lift = f"--lx:{n(math.cos(mid) * 12)}px;--ly:{n(math.sin(mid) * 7 - 12)}px"
        inner = f'<g class="{"lift" if i == 0 else ""}" style="{lift}">{walls}<path d="{top}" fill="{col}"/><path d="{top}" fill="url(#sheen)" opacity=".5"/></g>'
        groups.append((math.sin(mid), f'<g class="sl" style="animation-delay:{n(i * .14, 2)}s">{inner}</g>'))
    c.define('<linearGradient id="sheen" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".35"/><stop offset=".6" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    for _, g in sorted(groups): c.add(g)
    c.t(cx, cy + 5, f"{len(langs)} langs", 14, mono=True, fill=MUTED, anchor="middle")
    c.style(".sl,.lift{transform-box:view-box}")
    c.motion(kf("sl", [(0, "opacity:0;transform:translateY(-60px)"), (5, "opacity:1;animation-timing-function:ease-in"), (13, "transform:translateY(0)"), (15, "transform:translateY(-7px)"), (17, "transform:translateY(0)"),
                       (92, "opacity:1;transform:translateY(0)"), (97, "opacity:0;transform:translateY(-40px)"), (100, "opacity:0;transform:translateY(-60px)")])
             + kf("lift", [(0, "transform:none"), (44, "transform:none"), (54, "transform:translate(var(--lx),var(--ly))"), (74, "transform:translate(var(--lx),var(--ly))"), (84, "transform:none"), (100, "transform:none")])
             + ".sl{animation:sl 11s ease-out infinite backwards}.lift{animation:lift 11s ease-in-out infinite}")
    ly0 = 150
    for i, (nm, colr, b) in enumerate(langs):
        y = ly0 + i * 46; col = LANG_COLORS[i]
        c.add(f'<circle cx="372" cy="{y - 5}" r="6" fill="{col}"/>'); c.t(388, y, nm, 16, "700")
        c.t(W_HALF - 36, y, f"{100 * b / tot:.1f}%", 14, mono=True, fill=col, anchor="end")
        c.add(f'<rect x="388" y="{y + 10}" width="{W_HALF - 36 - 388}" height="5" rx="2.5" fill="#1C1E22"/><rect class="lb" x="388" y="{y + 10}" width="{n((W_HALF - 36 - 388) * b / tot)}" height="5" rx="2.5" fill="{col}" style="animation-delay:{n(1 + i * .12, 2)}s"/>')
    c.style(".lb{transform-box:fill-box;transform-origin:0 50%}")
    c.motion(kf("lb", [(0, "transform:scaleX(0)"), (6, "transform:scaleX(0)"), (14, "transform:scaleX(1)"), (92, "transform:scaleX(1)"), (97, "transform:scaleX(0)"), (100, "transform:scaleX(0)")]) + ".lb{animation:lb 11s ease-out infinite backwards}")
    return c


# ───────────────────────────── 5 · streak ─────────────────────────────
def dstr(d, year=False): return f"{d.strftime('%b')} {d.day}" + (f", {d.year}" if year else "")
def rng_str(r):
    if not r: return "no streak yet"
    a, b = r; same = a.year == b.year == TODAY.year
    if a == b: return dstr(a, not same)
    return f"{dstr(a, not same)} – {'Today' if b == TODAY else dstr(b, not same)}"

def card_streak(D):
    H = 316; c = Card("05-streak", W_FULL, H, label="Contribution streak"); c.sample_tag(D["sample"])
    cur, cur_r, best, best_r = streaks(D["days"]); total = sum(D["days"].values()); first = D["created"]
    for x in (427, 853): c.add(f'<line x1="{x}" y1="46" x2="{x}" y2="{H - 46}" stroke="{BORDER}"/>')
    cols = [213, 640, 1067]; R = 62; cy = 146
    def col(x, big, bigc, label, sub, i):
        c.add(f'<g class="rise" style="animation-delay:{n(.15 + i * .18, 2)}s">' + c.text(x, 254, label, 20, "700", TEXT, "middle") + c.text(x, 278, sub, 13, mono=True, fill=MUTED, anchor="middle") + "</g>")
    c.add(f'<g class="rise">' + c.text(cols[0], 168, fmt(total), 66, "800", SAGE, "middle") + "</g>"); col(cols[0], "", "", "Total contributions", f"{dstr(first, True)} – Today", 0)
    c.add('<g class="rise" style="animation-delay:.33s">' + c.text(cols[2], 168, str(best), 66, "800", BLUSH, "middle") + c.text(cols[2], 194, "days" if best != 1 else "day", 13, mono=True, fill=MUTED, anchor="middle") + "</g>")
    col(cols[2], "", "", "Longest streak", rng_str(best_r), 2)
    # current streak: ring + flame
    cx, C2 = cols[1], 2 * math.pi * R; frac = min(1.0, cur / max(best, cur, 1))
    c.define(f'<linearGradient id="sr" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{BUTTER}"/><stop offset="1" stop-color="{TANG}"/></linearGradient>')
    c.add(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="#1C1E22" stroke-width="10"/>')
    c.add(f'<g transform="rotate(-90 {cx} {cy})"><circle class="pr" cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="url(#sr)" stroke-width="10" stroke-linecap="round" '
          f'stroke-dasharray="{n(C2, 2)}" stroke-dashoffset="{n(C2 * (1 - frac), 2)}" style="--c:{n(C2, 2)}"/></g>')
    c.add('<g class="rise" style="animation-delay:.5s">' + c.text(cx, cy + 14, str(cur), 52, "800", BUTTER, "middle") + c.text(cx, cy + 36, "days" if cur != 1 else "day", 13, mono=True, fill=MUTED, anchor="middle") + "</g>")
    fx, fy = cx, cy - R - 2
    c.add(f'<g transform="translate({fx} {fy}) scale(1.15)"><g class="fl"><path d="M0 4C-15 2-22-12-15-28C-12-21-8-19-6-22C-9-35-2-46 7-54C7-39 20-33 20-15C20-5 11 4 0 4Z" fill="{TANG}"/>'
          f'<path class="fl2" d="M0 4C-9 3-12-5-8-14C-5-10-2-10 0-15C4-8 10-6 10-2C10 1 5 4 0 4Z" fill="{BUTTER}"/></g></g>')
    c.add('<g class="rise" style="animation-delay:.5s">' + c.text(cx, 254, "Current streak", 20, "700", TEXT, "middle") + c.text(cx, 278, rng_str(cur_r), 13, mono=True, fill=MUTED, anchor="middle") + "</g>")
    c.style(".rise{transform-box:fill-box}.fl{transform-box:fill-box;transform-origin:50% 100%}.fl2{transform-box:fill-box;transform-origin:50% 100%}")
    c.motion(kf("rise", [(0, "opacity:0;transform:translateY(12px)"), (100, "opacity:1;transform:none")]) + ".rise{animation:rise .8s cubic-bezier(.2,.8,.2,1) both}"
             + kf("pr", [(0, f"stroke-dashoffset:var(--c)"), (100, f"stroke-dashoffset:{n(C2 * (1 - frac), 2)}")]) + ".pr{animation:pr 1.8s .4s cubic-bezier(.3,.7,.2,1) both}"
             + kf("fl", [(0, "transform:scale(1,1) skewX(0)"), (25, "transform:scale(.96,1.08) skewX(-3deg)"), (50, "transform:scale(1.04,.95) skewX(2deg)"), (75, "transform:scale(.97,1.06) skewX(-2deg)"), (100, "transform:scale(1,1) skewX(0)")])
             + ".fl{animation:fl 1.1s ease-in-out infinite}.fl2{animation:fl .8s ease-in-out infinite reverse}")
    return c

# ───────────────────────────── 6 · contribution tetris ─────────────────────────────
def card_tetris(D):
    H = 430; c = Card("06-tetris", W_FULL, H, label="Contribution Tetris - the last year of contributions"); c.sample_tag(D["sample"])
    cells = grid_cells(D["days"]); mxv = max([x[3] for x in cells] + [1]); yr = sum(x[3] for x in cells)
    GX, GY, Pp, S = 78, 214, 21.7, 17.6; CY = 16.0; T0, DT = .7, .118
    c.title("Contribution Tetris", f"{fmt(yr)} contributions in the last year", 40, 56)
    xs = lambda col: GX + col * Pp; ys = lambda row: GY + row * Pp
    # gantry crane
    c.define('<pattern id="haz" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="14" fill="#FFD45C" opacity=".55"/></pattern>')
    legb = GY + 7 * Pp + 14
    for lx in (22, 1250): c.add(f'<rect x="{lx}" y="104" width="8" height="{n(legb - 104)}" rx="2" fill="#2A2D33" stroke="{BORDER}"/><rect x="{lx - 8}" y="{n(legb - 5)}" width="24" height="7" rx="2" fill="#2A2D33"/>')
    c.add(f'<rect x="22" y="100" width="1236" height="16" rx="4" fill="#2A2D33" stroke="{BORDER}"/><rect x="26" y="103" width="1228" height="10" rx="3" fill="url(#haz)"/>')
    x0c = xs(0) + S / 2; tx_end = 52 * Pp
    c.add(f'<g class="trol"><rect x="{n(x0c - 24)}" y="92" width="48" height="26" rx="5" fill="{BUTTER}" stroke="#8A6A12" stroke-width="1.5"/><circle cx="{n(x0c - 14)}" cy="118" r="4.5" fill="#3A3D44"/><circle cx="{n(x0c + 14)}" cy="118" r="4.5" fill="#3A3D44"/>'
          f'<rect x="{n(x0c - 10)}" y="98" width="20" height="8" rx="2" fill="#17120C" opacity=".75"/>'
          f'<g class="cab"><line x1="{n(x0c)}" y1="118" x2="{n(x0c)}" y2="152" stroke="#9AA0A8" stroke-width="2"/><rect x="{n(x0c - 9)}" y="150" width="18" height="8" rx="2" fill="#6A6F78"/>'
          f'<path class="jawL" d="M{n(x0c - 8)} 156 L{n(x0c - 15)} 172 L{n(x0c - 10)} 174 L{n(x0c - 3)} 158Z" fill="#9AA0A8"/><path class="jawR" d="M{n(x0c + 8)} 156 L{n(x0c + 15)} 172 L{n(x0c + 10)} 174 L{n(x0c + 3)} 158Z" fill="#9AA0A8"/>'
          f'<rect x="{n(x0c - S / 2)}" y="{CY + 154}" width="{S}" height="{S}" rx="3" fill="{TANG}" stroke="{BUTTER}" stroke-width="1.2"/></g></g>')
    c.style(".trol,.cab,.jawL,.jawR{transform-box:view-box}.jawL{transform-origin:%spx 156px}.jawR{transform-origin:%spx 156px}" % (n(x0c - 8), n(x0c + 8)))
    tA, tB = T0 + 52 * DT, 9.6
    c.motion(kf("trol", [(0, "transform:translateX(0)"), (100 * T0 / 16, "transform:translateX(0);animation-timing-function:linear"), (100 * tA / 16, f"transform:translateX({n(tx_end)}px)"), (100 * 7.4 / 16, f"transform:translateX({n(tx_end)}px);animation-timing-function:ease-in-out"), (100 * tB / 16, "transform:translateX(0)"), (100, "transform:translateX(0)")])
             + kf("cab", [(0, "transform:translateY(0)"), (50, "transform:translateY(3px)"), (100, "transform:translateY(0)")])
             + kf("jaw", [(0, "transform:rotate(0)"), (50, "transform:rotate(7deg)"), (100, "transform:rotate(0)")]) + kf("jawr", [(0, "transform:rotate(0)"), (50, "transform:rotate(-7deg)"), (100, "transform:rotate(0)")])
             + ".trol{animation:trol 16s linear infinite}.cab{animation:cab .236s ease-in-out infinite}.jawL{animation:jaw .472s ease-in-out infinite}.jawR{animation:jawr .472s ease-in-out infinite}")
    # labels
    seen = -9
    for col in range(53):
        for (cc, rr, d, v) in cells:
            if cc == col and d.day <= 7 and rr == 0 or (cc == col and d.day == 1):
                if col - seen >= 4: c.t(xs(col), GY - 9, d.strftime("%b"), 11, mono=True, fill=MUTED); seen = col
                break
    for rr, nm in ((1, "Mon"), (3, "Wed"), (5, "Fri")): c.t(GX - 12, ys(rr) + 13, nm, 11, mono=True, fill=MUTED, anchor="end")
    # blocks
    mask = []; cs = []; kfs = []
    for col in range(53):
        tc = T0 + col * DT; tcl = 12.0 + col * .012; P = lambda t: 100 * t / 16
        kfs.append(kf(f"k{col}", [(0, "opacity:0;transform:translateY(calc(var(--d) * -1))"), (P(tc) - .001, "opacity:0;transform:translateY(calc(var(--d) * -1))"),
            (P(tc), "opacity:1;transform:translateY(calc(var(--d) * -1));animation-timing-function:cubic-bezier(.5,0,.9,.5)"), (P(tc + .26), "transform:translateY(0);animation-timing-function:ease-out"),
            (P(tc + .34), "transform:translateY(-8px);animation-timing-function:ease-in"), (P(tc + .42), "transform:translateY(0);animation-timing-function:ease-out"),
            (P(tc + .47), "transform:translateY(-3px);animation-timing-function:ease-in"), (P(tc + .52), "transform:translateY(0) scale(1)"),
            (P(tcl), "opacity:1;transform:scale(1);animation-timing-function:ease-out"), (P(tcl + .38), "opacity:1;transform:scale(1.4)"), (P(tcl + .85), "opacity:0;transform:scale(0)"), (100, "opacity:0;transform:scale(0)")]))
        cs.append(f".k{col}{{animation-name:k{col}}}")
    c.style(".cl{transform-box:fill-box;transform-origin:center}")
    c.motion("".join(kfs) + "".join(cs) + ".cl{animation-duration:16s;animation-iteration-count:infinite;animation-timing-function:linear;animation-fill-mode:both}")
    best = max(cells, key=lambda x: (x[3], x[2])); today_cell = cells[-1]
    for (col, row, d, v) in cells:
        x, y = xs(col), ys(row)
        mask.append(f'<rect x="{n(x, 2)}" y="{n(y, 2)}" width="{S}" height="{S}" rx="3.5"/>')
        c.add(f'<rect class="cl k{col}" x="{n(x, 2)}" y="{n(y, 2)}" width="{S}" height="{S}" rx="3.5" fill="{HEAT[level(v, mxv)]}" style="--d:{n(y - (GY - 44) - 2)}px;animation-delay:{n(row * .022, 3)}s"/>')
    # light sweep through the squares
    c.define(f'<mask id="gm" maskUnits="userSpaceOnUse" x="{GX - 4}" y="{GY - 4}" width="{n(53 * Pp + 8)}" height="{n(7 * Pp + 8)}"><g fill="#fff">{"".join(mask)}</g></mask>')
    c.define('<linearGradient id="lt" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#FFF6DD" stop-opacity=".42"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    c.add(f'<g mask="url(#gm)"><rect class="lsw" x="{GX - 130}" y="{GY - 8}" width="110" height="{n(7 * Pp + 16)}" fill="url(#lt)" style="opacity:0"/></g>')
    c.motion(kf("lsw", [(0, "opacity:0;transform:translateX(0) skewX(-20deg)"), (100 * 8.0 / 16, "opacity:0;transform:translateX(0) skewX(-20deg)"), (100 * 8.05 / 16, "opacity:1"),
                        (100 * 11.2 / 16, f"opacity:1;transform:translateX({n(53 * Pp + 260)}px) skewX(-20deg)"), (100 * 11.25 / 16, "opacity:0"), (100, "opacity:0")]) + ".lsw{animation:lsw 16s linear infinite}")
    # busiest-day tooltip
    bc, br, bd_, bv = best; lab = f"{bd_.strftime('%b')} {bd_.day} · {bv} contribution{'s' if bv != 1 else ''}"
    tw_ = tw(lab, 12, mono=True) + 24; tx = min(max(xs(bc) + S / 2 - tw_ / 2, 40), W_FULL - 40 - tw_); below = br <= 3
    ty = ys(br) + S + 12 if below else ys(br) - 44
    pxm = xs(bc) + S / 2
    tri = f"M{n(pxm - 6)} {n(ty if below else ty + 30)}L{n(pxm)} {n(ty - 7 if below else ty + 37)}L{n(pxm + 6)} {n(ty if below else ty + 30)}Z"
    c.add(f'<g class="tip"><path d="{tri}" fill="{BUTTER}"/><rect x="{n(tx)}" y="{n(ty)}" width="{n(tw_)}" height="30" rx="9" fill="{BUTTER}"/>' + c.text(tx + tw_ / 2, ty + 20, lab, 12, fill=INK, anchor="middle", mono=True) + "</g>")
    c.add(f'<rect x="{n(xs(bc) - 2)}" y="{n(ys(br) - 2)}" width="{S + 4}" height="{S + 4}" rx="5" fill="none" stroke="{BUTTER}" stroke-width="1.6" class="tipb"/>')
    c.style(".tip,.tipb{opacity:0}.tip{transform-box:fill-box;transform-origin:50% " + ("0" if below else "100%") + "}")
    c.motion(kf("tip", [(0, "opacity:0;transform:scale(.6)"), (100 * 8.6 / 16, "opacity:0;transform:scale(.6)"), (100 * 8.9 / 16, "opacity:1;transform:scale(1.06)"), (100 * 9.1 / 16, "opacity:1;transform:scale(1)"),
                       (100 * 11.9 / 16, "opacity:1;transform:scale(1)"), (100 * 12.2 / 16, "opacity:0;transform:scale(.6)"), (100, "opacity:0")])
             + ".tip{animation:tip 16s linear infinite}.tipb{animation:tip 16s linear infinite}")
    if STATIC: c.style(".tip,.tipb{opacity:1}")
    # today pulses
    tc_ = today_cell; tcx, tcy = xs(tc_[0]) + S / 2, ys(tc_[1]) + S / 2
    c.add(f'<g class="tdv"><rect class="tdp" x="{n(tcx - S / 2 - 2)}" y="{n(tcy - S / 2 - 2)}" width="{S + 4}" height="{S + 4}" rx="5" fill="none" stroke="#fff" stroke-width="1.5"/></g>')
    c.style(".tdp{transform-box:fill-box;transform-origin:center}.tdv{opacity:0}")
    if STATIC: c.style(".tdv{opacity:1}")
    c.motion(kf("tdv", [(0, "opacity:0"), (100 * 7.2 / 16, "opacity:0"), (100 * 7.5 / 16, "opacity:1"), (100 * 12.0 / 16, "opacity:1"), (100 * 12.5 / 16, "opacity:0"), (100, "opacity:0")])
             + kf("tdp", [(0, "transform:scale(1);opacity:1"), (70, "transform:scale(1.9);opacity:0"), (100, "transform:scale(1.9);opacity:0")]) + ".tdv{animation:tdv 16s linear infinite}.tdp{animation:tdp 1.5s ease-out infinite}")
    # legend
    lx = GX + 53 * Pp - 6 * (S + 5) - 40; ly = GY + 7 * Pp + 26
    c.t(lx - 10, ly + 13, "Less", 12, mono=True, fill=MUTED, anchor="end")
    for i, col_ in enumerate(HEAT): c.add(f'<rect x="{n(lx + i * (S + 5))}" y="{n(ly)}" width="{S}" height="{S}" rx="3.5" fill="{col_}"/>')
    c.t(lx + 6 * (S + 5) + 4, ly + 13, "More", 12, mono=True, fill=MUTED)
    return c


# ───────────────────────────── 7 · contribution activity (3D ribbon) ─────────────────────────────
def card_ribbon(D):
    H = 500; c = Card("07-activity", W_FULL, H, label="Contribution activity - last 60 days as a 3D ribbon"); c.sample_tag(D["sample"])
    c.title("Contribution Activity", "last 60 days", 40, 56)
    N = 60; dates = [TODAY - dt.timedelta(days=N - 1 - i) for i in range(N)]; vals = [D["days"].get(d.isoformat(), 0) for d in dates]
    mx = max(vals + [1]); HM, x0, y0, step, Dp = 220, 112, 408, 16.4, 46
    X = [x0 + i * step for i in range(N)]
    sm = [(vals[max(i - 1, 0)] + 2 * vals[i] + vals[min(i + 1, N - 1)]) / 4 for i in range(N)]; smx = max(sm + [1])
    Hh = [6 + (HM - 6) * v / smx for v in sm]; xe = X[-1]
    P = lambda x, v, z=0: (x + v * .35, y0 - v * .62 - z)
    vf0, vf1 = -26, Dp + 30
    c.add(f'<polygon points="{pts([P(x0 - 24, vf0), P(xe + 24, vf0), P(xe + 24, vf1), P(x0 - 24, vf1)])}" fill="#14161A" stroke="{BORDER}"/>')
    g = []
    for k in range(8):
        v = vf0 + (vf1 - vf0) * k / 7; a, b = P(x0 - 24, v), P(xe + 24, v); g.append(f'<line x1="{n(a[0])}" y1="{n(a[1])}" x2="{n(b[0])}" y2="{n(b[1])}"/>')
    for i in range(0, N, 5):
        a, b = P(X[i], vf0), P(X[i], vf1); g.append(f'<line x1="{n(a[0])}" y1="{n(a[1])}" x2="{n(b[0])}" y2="{n(b[1])}"/>')
    c.add(f'<g stroke="#1F2227" stroke-width="1">{"".join(g)}</g>')
    c.define(f'<linearGradient id="rf" gradientUnits="userSpaceOnUse" x1="0" y1="{y0 - HM}" x2="0" y2="{y0}"><stop offset="0" stop-color="{TANG}"/><stop offset=".5" stop-color="#B8601F"/><stop offset="1" stop-color="#2B1B0D"/></linearGradient>')
    roofs = []
    for i in range(N - 1):
        t = ((Hh[i] + Hh[i + 1]) / 2 - 6) / (HM - 6); col = mix(BUTTER, TANG, min(1, t * 1.25)) if t > 0 else "#F2C95A"
        roofs.append(f'<polygon points="{pts([P(X[i], 0, Hh[i]), P(X[i + 1], 0, Hh[i + 1]), P(X[i + 1], Dp, Hh[i + 1]), P(X[i], Dp, Hh[i])])}" fill="{col}" stroke="#0F1012" stroke-opacity=".35" stroke-width=".6"/>')
    front = [P(x0, 0, 0)] + [P(X[i], 0, Hh[i]) for i in range(N)] + [P(xe, 0, 0)]
    cap = [P(xe, 0, 0), P(xe, Dp, 0), P(xe, Dp, Hh[-1]), P(xe, 0, Hh[-1])]
    edge = " ".join(f"{n(x)},{n(y)}" for x, y in [P(X[i], 0, Hh[i]) for i in range(N)])
    c.add(f'<g class="rib"><polygon points="{pts(cap)}" fill="#7A3F14"/>{"".join(roofs)}<polygon points="{pts(front)}" fill="url(#rf)"/>'
          f'<polyline points="{edge}" fill="none" stroke="#FFE7A8" stroke-opacity=".8" stroke-width="1.4" stroke-linejoin="round"/></g>')
    c.style(".rib{transform-origin:0 %spx}" % n(y0 - Dp * .25))
    c.motion(kf("rise", [(0, "transform:scaleY(.001)"), (100, "transform:scaleY(1)")]) + ".rib{animation:rise 1.7s cubic-bezier(.2,.9,.3,1) both}"
             + kf("fadein", [(0, "opacity:0"), (100, "opacity:1")]) + ".late{animation:fadein .6s ease-out 1.6s both}")
    for i in range(0, N, 10):
        x, y = P(X[i], vf0); c.t(x, y + 24, f"{dates[i].strftime('%b')} {dates[i].day}", 12, mono=True, fill=MUTED, anchor="middle")
    x, y = P(xe, vf0); c.t(x, y + 24, "today", 12, mono=True, fill=BUTTER, anchor="middle")
    pk = max(range(N), key=lambda i: (vals[i], i)); px, py = P(X[pk], Dp / 2, Hh[pk]); lab = f"Peak · {vals[pk]} on {dates[pk].strftime('%b')} {dates[pk].day}"
    tw_ = tw(lab, 13, mono=True) + 24; tx = min(max(px - tw_ / 2, 30), W_FULL - 30 - tw_)
    c.add(f'<g class="late"><line x1="{n(px)}" y1="{n(py - 6)}" x2="{n(px)}" y2="{n(py - 30)}" stroke="{BUTTER}" stroke-width="1.5"/><rect x="{n(tx)}" y="{n(py - 58)}" width="{n(tw_)}" height="28" rx="9" fill="{BUTTER}"/>'
          + c.text(tx + tw_ / 2, py - 39, lab, 13, fill=INK, anchor="middle", mono=True) + "</g>")
    ridge = " ".join(("M" if i == 0 else "L") + f"{n(P(X[i], Dp / 2, Hh[i])[0])},{n(P(X[i], Dp / 2, Hh[i])[1])}" for i in range(N))
    def dot(animated):
        if not animated: return f'<circle cx="{n(px)}" cy="{n(py)}" r="11" fill="{BUTTER}" opacity=".25"/><circle cx="{n(px)}" cy="{n(py)}" r="5" fill="#fff"/>'
        return (f'<g opacity="0"><animate attributeName="opacity" values="0;1" dur="0.01s" begin="1.8s" fill="freeze"/><circle r="11" fill="{BUTTER}" opacity=".25"/><circle r="5" fill="#fff"/>'
                f'<animateMotion dur="9s" begin="1.8s" repeatCount="indefinite" path="{ridge}" calcMode="linear"/></g>')
    c.dual(dot)
    return c

# ───────────────────────────── 8 · trophy cabinet ─────────────────────────────
METALS = {"gold": ("#FFF0B0", "#E9B23A", "#7A4C0C"), "silver": ("#FFFFFF", "#B9BEC6", "#4F545C"), "bronze": ("#FFD3A6", "#C77B3C", "#5E3212")}
def trophy_markup(c, tier, rank, animated, uid):
    hi, mid, lo = METALS[tier]; gid = f"m{uid}{'a' if animated else 's'}"
    anim = '<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="0.5 0" dur="5s" repeatCount="indefinite"/>' if animated else ""
    grad = (f'<linearGradient id="{gid}" x1="0" x2=".5" y1="0" y2="0" spreadMethod="repeat"><stop offset="0" stop-color="{lo}"/><stop offset=".25" stop-color="{hi}"/>'
            f'<stop offset=".5" stop-color="{lo}"/><stop offset=".75" stop-color="{mid}"/><stop offset="1" stop-color="{lo}"/>{anim}</linearGradient>')
    f = f"url(#{gid})"
    return (f'<defs>{grad}</defs><rect x="-28" y="-11" width="56" height="11" rx="2.5" fill="{f}"/><rect x="-6" y="-52" width="12" height="42" fill="{f}"/>'
            f'<ellipse cx="0" cy="-24" rx="11" ry="4.5" fill="{f}"/><path d="M-34 -120H34C34 -82 20 -54 0 -48C-20 -54 -34 -82 -34 -120Z" fill="{f}"/>'
            f'<ellipse cx="0" cy="-120" rx="34" ry="7" fill="{lo}"/><ellipse cx="0" cy="-120" rx="30" ry="5" fill="{mid}" opacity=".55"/>'
            f'<path d="M-33 -110C-62 -110-60 -76-31 -72M33 -110C62 -110 60 -76 31 -72" fill="none" stroke="{f}" stroke-width="7" stroke-linecap="round"/>'
            + c.text(0, -77, rank, 26, "800", "#FFFFFF", "middle", extra='opacity=".55" transform="translate(0 1.4)"') + c.text(0, -78, rank, 26, "800", lo, "middle"))

def card_trophies(D):
    H = 590; c = Card("08-trophies", W_FULL, H, label="Trophy cabinet - auto-ranked gold, silver and bronze"); c.sample_tag(D["sample"])
    c.title("Trophy Cabinet", "auto-ranked by thresholds: bronze, silver, gold", 40, 56)
    yrs = (TODAY - D["created"]).days / 365.25
    T = [("Commits", D["commits"], 500, 2000, TANG), ("Stars", D["stars"], 25, 100, BUTTER), ("Pull Requests", D["prs"], 25, 100, SAGE), ("Repos", D["repos"], 15, 40, BLUSH),
         ("Followers", D["followers"], 25, 100, TANG), ("Issues", D["issues"], 15, 60, BUTTER), ("Years", yrs, 2, 4, SAGE)]
    c.define('<linearGradient id="cone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF4DC" stop-opacity=".20"/><stop offset="1" stop-color="#FFF4DC" stop-opacity=".02"/></linearGradient>')
    c.add(f'<line x1="40" y1="100" x2="{W_FULL - 40}" y2="100" stroke="{BORDER}" stroke-width="2"/>')
    ty = 408; sw = (W_FULL - 80) / 7
    for k, (lab, v, sv, gv, col) in enumerate(T):
        cx = 40 + sw * (k + .5); tier = "gold" if v >= gv else "silver" if v >= sv else "bronze"; rank = {"gold": "#1", "silver": "#2", "bronze": "#3"}[tier]
        c.define(f'<radialGradient id="pool{k}" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{METALS[tier][0]}" stop-opacity=".45"/><stop offset="1" stop-color="{METALS[tier][0]}" stop-opacity="0"/></radialGradient>')
        c.add(f'<polygon class="cone" points="{n(cx - 9)},106 {n(cx + 9)},106 {n(cx + 66)},{ty} {n(cx - 66)},{ty}" fill="url(#cone)" style="animation-delay:{n(k * .3, 2)}s"/>'
              f'<rect x="{n(cx - 12)}" y="94" width="24" height="12" rx="4" fill="#2A2D33" stroke="{BORDER}"/><ellipse cx="{n(cx)}" cy="107" rx="9" ry="3" fill="#FFF4DC"/>')
        hw, hh_, dpt = 54, 30, 28     # pedestal (iso box)
        c.add(f'<polygon points="{n(cx - hw)},{ty} {n(cx)},{ty + hh_} {n(cx)},{ty + hh_ + dpt} {n(cx - hw)},{ty + dpt}" fill="#1E2024" stroke="{BORDER}"/>'
              f'<polygon points="{n(cx + hw)},{ty} {n(cx)},{ty + hh_} {n(cx)},{ty + hh_ + dpt} {n(cx + hw)},{ty + dpt}" fill="#15171A" stroke="{BORDER}"/>'
              f'<polygon points="{n(cx)},{ty - hh_} {n(cx + hw)},{ty} {n(cx)},{ty + hh_} {n(cx - hw)},{ty}" fill="#2A2D33" stroke="{BORDER}"/>'
              f'<ellipse cx="{n(cx)}" cy="{ty}" rx="46" ry="17" fill="url(#pool{k})"/>')
        c.add(f'<g transform="translate({n(cx)} {ty - 8})"><g class="bob" style="animation-delay:{n(k * -.5, 2)}s">')
        c.dual(lambda a, tier=tier, rank=rank, k=k: trophy_markup(c, tier, rank, a, k))
        c.add("</g></g>")
        yv = 496; c.t(cx, yv, lab, 17, "700", TEXT, "middle"); c.t(cx, yv + 22, (f"{v:.1f} yrs" if lab == "Years" else fmt(v)), 14, mono=True, fill=col, anchor="middle")
        nxt = None if tier == "gold" else (gv if tier == "silver" else sv); frac = 1 if nxt is None else min(1, v / nxt); bw = 112
        c.add(f'<rect x="{n(cx - bw / 2)}" y="{yv + 36}" width="{bw}" height="6" rx="3" fill="#1C1E22"/><rect class="pb" x="{n(cx - bw / 2)}" y="{yv + 36}" width="{n(bw * frac)}" height="6" rx="3" fill="{col}" style="animation-delay:{n(.4 + k * .1, 2)}s"/>')
        c.t(cx, yv + 62, "max tier" if nxt is None else f"next: {'gold' if tier == 'silver' else 'silver'} · {fmt(nxt)}", 11, mono=True, fill=MUTED, anchor="middle")
    c.style(".bob{transform-box:fill-box}.pb{transform-box:fill-box;transform-origin:0 50%}")
    c.motion(kf("bob", [(0, "transform:translateY(0)"), (50, "transform:translateY(-7px)"), (100, "transform:translateY(0)")]) + ".bob{animation:bob 3.6s ease-in-out infinite}"
             + kf("cone", [(0, "opacity:.55"), (50, "opacity:1"), (100, "opacity:.55")]) + ".cone{animation:cone 4s ease-in-out infinite}"
             + kf("pb", [(0, "transform:scaleX(0)"), (100, "transform:scaleX(1)")]) + ".pb{animation:pb 1.2s ease-out both}")
    return c

# ───────────────────────────── 9 · achievements ─────────────────────────────
GLYPHS = {
 "pull-shark": '<path d="M3 20C7 18 9 14 9 4C14 7 19 13 21 20Z" fill="currentColor"/><path d="M2 22.5c3-1.4 5 1.4 8 0s5 1.4 8 0 3-1 4-.4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
 "quickdraw": '<path d="M13.5 2L5 13.5h6L10 22l9-12h-6z" fill="currentColor"/>',
 "yolo": '<path d="M2 12c3-5 7-7 10-7s7 2 10 7c-3 5-7 7-10 7s-7-2-10-7z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><circle cx="12" cy="12" r="3.3" fill="currentColor"/>',
 "galaxy-brain": '<path d="M12 2c1 6 4 9 10 10-6 1-9 4-10 10-1-6-4-9-10-10 6-1 9-4 10-10z" fill="currentColor"/><path d="M19 3v4M17 5h4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
 "starstruck": '<path d="M12 2.5l2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4l-5.9 3.1 1.2-6.5-4.8-4.6 6.6-.9z" fill="currentColor"/>',
 "pair-extraordinaire": '<circle cx="9" cy="12" r="6" fill="none" stroke="currentColor" stroke-width="1.9"/><circle cx="15" cy="12" r="6" fill="currentColor" fill-opacity=".35" stroke="currentColor" stroke-width="1.9"/>',
 "arctic-code-vault-contributor": '<g stroke="currentColor" stroke-width="1.9" stroke-linecap="round" fill="none"><path d="M12 2v20M3.3 7l17.4 10M3.3 17L20.7 7"/><path d="M9.5 3.8L12 6l2.5-2.2M9.5 20.2L12 18l2.5 2.2"/></g>',
 "highlight": '<path d="M6 21V3h12l-3 5 3 5H8" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round"/>',
 "open-sourcerer": '<g fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><circle cx="6" cy="5" r="2.3"/><circle cx="6" cy="19" r="2.3"/><circle cx="18" cy="8" r="2.3"/><path d="M6 7.3v9.4M18 10.3c0 4-5 3.5-11 7"/></g>',
 "public-sponsor": '<path d="M12 21s-8-5.2-8-11a4.6 4.6 0 0 1 8-3 4.6 4.6 0 0 1 8 3c0 5.8-8 11-8 11z" fill="currentColor"/>',
 "heart-on-your-sleeve": '<path d="M12 21s-8-5.2-8-11a4.6 4.6 0 0 1 8-3 4.6 4.6 0 0 1 8 3c0 5.8-8 11-8 11z" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/>',
 "mars-2020-contributor": '<circle cx="12" cy="12" r="6.5" fill="currentColor"/><ellipse cx="12" cy="12" rx="11" ry="3.6" transform="rotate(-24 12 12)" fill="none" stroke="currentColor" stroke-width="1.5"/>',
}
def hexpts(cx, cy, r): return pts([(cx + r * math.cos(math.radians(-90 + 60 * i)), cy + r * math.sin(math.radians(-90 + 60 * i))) for i in range(6)])

def card_achievements(D):
    ach = D.get("ach") or sample_achievements(); per = 6; rows = math.ceil(len(ach) / per)
    H = 150 + rows * 190; c = Card("09-achievements", W_FULL, H, label="GitHub achievements"); c.sample_tag(D.get("ach_sample", True))
    c.title("GitHub Achievements", "badges earned on github.com/" + USER, 40, 56)
    pal = [TANG, BUTTER, SAGE, BLUSH]; chip = {2: BUTTER, 3: TANG, 4: BLUSH}
    for i, (slug, tier) in enumerate(ach):
        r_, k = divmod(i, per); cnt = min(per, len(ach) - r_ * per); cx = 640 + (k - (cnt - 1) / 2) * 190; cy = 186 + r_ * 190; col = pal[i % 4]
        gid = f"hx{i}"; c.define(f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{shade(col, .2)}"/><stop offset="1" stop-color="{shade(col, -.35)}"/></linearGradient>')
        name = ACH_NAMES.get(slug, slug.replace("-", " ").title())
        chipm = ""
        if tier > 1:
            cw = tw(f"x{tier}", 13, "800") + 16; chipm = f'<rect x="{n(cx + 24)}" y="{n(cy + 28)}" width="{n(cw)}" height="22" rx="11" fill="{chip.get(tier, BLUSH)}" stroke="{BG}" stroke-width="3"/>' + c.text(cx + 24 + cw / 2, cy + 44, f"x{tier}", 13, "800", INK, "middle")
        c.add(f'<g class="hsp" style="animation-delay:{n(.15 + i * .14, 2)}s"><g class="hfl" style="animation-delay:{n(1.5 + i * 1.3, 2)}s">'
              f'<polygon points="{hexpts(cx, cy, 62)}" fill="url(#{gid})"/><polygon points="{hexpts(cx, cy, 53)}" fill="#14161A"/><polygon points="{hexpts(cx, cy, 53)}" fill="none" stroke="{col}" stroke-opacity=".35"/>'
              f'<g transform="translate({n(cx - 28)} {n(cy - 28)}) scale(2.33)" style="color:{col}">{GLYPHS.get(slug, GLYPHS["starstruck"])}</g>{chipm}</g></g>')
        c.t(cx, cy + 92, name, 15, "700", TEXT, "middle")
    c.style(".hsp,.hfl{transform-box:fill-box;transform-origin:center}")
    c.motion(kf("hsp", [(0, "opacity:0;transform:rotate(-200deg) scale(0)"), (100, "opacity:1;transform:none")]) + ".hsp{animation:hsp .9s cubic-bezier(.2,1.1,.3,1) both}"
             + kf("hfl", [(0, "transform:scaleX(1)"), (80, "transform:scaleX(1)"), (86, "transform:scaleX(.04)"), (93, "transform:scaleX(1)"), (100, "transform:scaleX(1)")]) + ".hfl{animation:hfl 9s ease-in-out infinite}")
    return c


# ───────────────────────────── 10-12 · solid tiles, buttons, footer ─────────────────────────────
TILE_COLORS = [TANG, BLUSH, SAGE, BUTTER]

def tile_fx(c, w, h, idx, inner_fn, rx=18):
    """Solid-colour tile with a gentle float and a shine sweep; inner_fn draws content in tile coords (6px inset)."""
    c.define(f'<clipPath id="tc"><rect x="6" y="6" width="{w - 12}" height="{h - 12}" rx="{rx}"/></clipPath>')
    c.define('<linearGradient id="shn2" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    c.add(f'<g class="flt" style="animation-delay:{n(-idx * .9, 2)}s"><g clip-path="url(#tc)">{inner_fn()}'
          f'<rect class="shn2" x="-90" y="0" width="70" height="{h}" fill="url(#shn2)" style="animation-delay:{n(idx * .8, 2)}s"/></g></g>')
    c.style(".flt{transform-box:fill-box}.shn2{opacity:0}")
    c.motion(kf("flt", [(0, "transform:translateY(0)"), (50, "transform:translateY(-4px)"), (100, "transform:translateY(0)")]) + ".flt{animation:flt 3.8s ease-in-out infinite}"
             + kf("shn2", [(0, "opacity:0;transform:translateX(0) skewX(-20deg)"), (6, "opacity:1"), (24, f"opacity:1;transform:translateX({w + 160}px) skewX(-20deg)"), (25, "opacity:0"), (100, "opacity:0")]) + ".shn2{animation:shn2 7s linear infinite}")

def heading(name, title, sub):
    c = Card(name, W_FULL, 72, label=title); c.add(f'<circle cx="46" cy="36" r="6" fill="{TANG}"/>'); c.t(64, 45, title, 26, "700"); c.t(W_FULL - 40, 42, sub, 13, mono=True, fill=MUTED, anchor="end"); return c

def card_cp(D):
    out = [heading("10a-heading-cp", "Competitive Programming", "problems solved across four platforms")]
    for i, pl in enumerate(C["platforms"][:4]):
        col = pl["color"]; w, h = 310, 284; c = Card("10-cp-" + pl["key"], w, h, frame=False, label=f'{pl["name"]} - {pl["count"]} {pl["label"]}')
        frac = min(1, pl["count"] / max(pl["goal"], 1)); cnt = str(pl["count"])
        def inner(c=c, pl=pl, col=col, frac=frac, cnt=cnt):
            m = [f'<rect x="6" y="6" width="{w - 12}" height="{h - 12}" rx="18" fill="{col}"/>',
                 f'<g opacity=".15">{logo(c, pl["slug"], 120, 70, 190, INK)}</g>',
                 c.text(30, 58, pl["name"], 25, "800", INK), c.text(30, 80, "@" + pl["handle"], 12, mono=True, fill=INK, extra='opacity=".7"'),
                 c.text(30, 170, cnt, min(84, 250 / max(tw(cnt, 84, "800"), 1) * 84), "800", INK), c.text(30, 196, pl["label"], 13, mono=True, fill=INK, extra='opacity=".75"'),
                 f'<rect x="30" y="222" width="250" height="9" rx="4.5" fill="{INK}" opacity=".16"/><rect class="pbar" x="30" y="222" width="{n(250 * frac)}" height="9" rx="4.5" fill="{INK}" style="animation-delay:{n(.4 + i * .12, 2)}s"/>',
                 c.text(30, 252, f"goal {pl['goal']}", 12, mono=True, fill=INK, extra='opacity=".7"'), c.text(280, 252, f"{round(frac * 100)}%", 12, mono=True, fill=INK, anchor="end")]
            if pl.get("sample"): m.append(c.text(w - 26, 34, "sample", 10, mono=True, fill=INK, anchor="end", extra='opacity=".6"'))
            return "".join(m)
        tile_fx(c, w, h, i, inner)
        c.style(".pbar{transform-box:fill-box;transform-origin:0 50%}"); c.motion(kf("pbar", [(0, "transform:scaleX(0)"), (100, "transform:scaleX(1)")]) + ".pbar{animation:pbar 1.1s ease-out both}")
        out.append(c)
    return out

def card_projects(D):
    projs = [dict(p) for p in C["projects"][:4]]
    if all(p.get("sample") for p in projs) and D.get("pins"):
        for p, pin in zip(projs, D["pins"]): p.update(name=pin["name"], desc=pin["desc"] or p["desc"], url=pin["url"], lang=pin["lang"] or p["lang"], sample=False)
    out = [heading("11a-heading-projects", "Projects", "pinned-repo style, click a card to open it")]
    for i, pr in enumerate(projs):
        col = TILE_COLORS[i % 4]; w, h = W_HALF, 262; c = Card(f"11-project-{i + 1}", w, h, frame=False, label=f'Project {pr["name"]}')
        def inner(c=c, pr=pr, col=col):
            nm = pr["name"]
            while tw(nm, 28, "800") > 380 and len(nm) > 4: nm = nm[:-2]
            nm = nm + "…" if nm != pr["name"] else nm
            nw = tw(nm, 28, "800"); m = [f'<rect x="6" y="6" width="{w - 12}" height="{h - 12}" rx="18" fill="{col}"/>',
                 f'<circle cx="{w - 70}" cy="190" r="120" fill="{INK}" opacity=".06"/><circle cx="{w - 20}" cy="40" r="70" fill="#fff" opacity=".10"/>',
                 line_icon("book", 34, 38, INK, 1.0), c.text(68, 62, nm, 28, "800", INK)]
            cx_ = 68 + nw + 14; pw = tw("Public", 12, mono=True) + 22
            m.append(f'<rect x="{n(cx_)}" y="43" width="{n(pw)}" height="24" rx="12" fill="none" stroke="{INK}" stroke-opacity=".55"/>' + c.text(cx_ + pw / 2, 59.5, "Public", 12, mono=True, fill=INK, anchor="middle"))
            for k, l in enumerate(wrap(pr["desc"], w - 100, lambda t: tw(t, 17), 2)): m.append(c.text(36, 108 + k * 25, l, 17, "500", INK, extra='opacity=".88"'))
            lw = tw(pr["lang"], 13, mono=True) + 46; y = 184
            m.append(f'<rect x="36" y="{y}" width="{n(lw)}" height="36" rx="18" fill="{INK}" fill-opacity=".14"/><circle cx="55" cy="{y + 18}" r="5.5" fill="{INK}"/>' + c.text(68, y + 23, pr["lang"], 13, mono=True, fill=INK))
            x = 36 + lw + 12
            for t in pr["tech"][:5]:
                m.append(f'<rect x="{n(x)}" y="{y}" width="36" height="36" rx="11" fill="{INK}" fill-opacity=".14"/>{logo(c, t, x + 9, y + 9, 18, INK)}'); x += 44
            if pr.get("sample"): m.append(c.text(w - 26, 34, "sample", 10, mono=True, fill=INK, anchor="end", extra='opacity=".6"'))
            return "".join(m)
        tile_fx(c, w, h, i, inner); c.url = pr["url"]; out.append(c)
    return out

LINKS = lambda: [("email", "Email", "gmail", "mailto:" + C["email"]), ("linkedin", "LinkedIn", "linkedin", "https://www.linkedin.com/in/" + C["linkedin"] + "/"),
                 ("github", "GitHub", "github", PROFILE)] + [(p["key"], p["name"], p["slug"], p["url"]) for p in C["platforms"][:4]]

def card_buttons(D):
    out = []
    for i, (key, label, slug, url) in enumerate(LINKS()):
        w, h = 200, 64; c = Card("12-btn-" + key, w, h, frame=False, label=label)
        c.define(f'<linearGradient id="ug" x1="0" x2="1"><stop offset="0" stop-color="{TANG}"/><stop offset=".5" stop-color="{BUTTER}"/><stop offset="1" stop-color="{SAGE}"/></linearGradient>'
                 '<filter id="gl" x="-20%" y="-400%" width="140%" height="900%"><feGaussianBlur stdDeviation="3.2"/></filter>')
        lw = min(tw(label, 16, "700"), w - 74 - 16)
        c.add(f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="16" fill="{BG}" stroke="{BORDER}"/>')
        c.add(logo(c, slug, 20, 19, 26, on_dark(brand_hex(slug)))); c.t(58, 38, label, 16, "700", TEXT)
        c.add(f'<g class="ulg"><rect x="58" y="46" width="{n(lw)}" height="3" rx="1.5" fill="url(#ug)" filter="url(#gl)" class="glow"/><rect class="ul" x="58" y="46" width="{n(lw)}" height="3" rx="1.5" fill="url(#ug)"/></g>')
        c.style(".ul{transform-box:fill-box;transform-origin:0 50%}")
        c.motion(kf("ul", [(0, "transform:scaleX(.3)"), (100, "transform:scaleX(1)")]) + kf("glow", [(0, "opacity:.35"), (100, "opacity:1")])
                 + f".ul{{animation:ul 1.8s ease-in-out {n(i * .2, 2)}s infinite alternate}}.glow{{animation:glow 1.8s ease-in-out {n(i * .2, 2)}s infinite alternate}}")
        c.url = url; out.append(c)
    return out

def card_footer(D):
    msg = "Thanks for stopping by — let's build something that scales."; size = 22
    c = Card("12z-footer", W_FULL, 96, label=msg); total = tw("$ " + msg, size, mono=True); x0 = (W_FULL - total) / 2
    c.t(x0, 57, "$", size, mono=True, fill=SAGE)
    c.add(typewriter(c, [msg], x0 + tw("$ ", size, mono=True), 57, size, TEXT, 10, pre="ft"))
    return c

# ───────────────────────────── README ─────────────────────────────
def write_readme(cards):
    urls = {cd.name: getattr(cd, "url", None) for cd in cards}
    def img(name, w, alt):
        tag = f'<img src="profile/cards/{name}.svg" width="{w}" alt="{esc(alt)}"/>'
        return f'<a href="{esc(urls[name])}">{tag}</a>' if urls.get(name) else tag
    row = lambda items: '<p align="center">' + "".join(items) + "</p>"
    L = [f"<!-- generated by profile/render.py --readme; edit CONFIG there, not here -->", '<div align="center">', "",
         row([img("01-header", "100%", f'{C["name"]} - GitHub profile')]),
         row([f'<img src="https://komarev.com/ghpvc/?username={USER}&label=Profile%20views&color=FF8A3D&style=for-the-badge" alt="Profile views"/>']),
         row([img("02-about", "100%", "About me, as a chat")]), row([img("03-stack", "100%", "Tech stack")]),
         row([img("04a-github-stats", "49%", "GitHub stats"), img("04b-languages", "49%", "Most used languages")]),
         row([img("05-streak", "100%", "Contribution streak")]), row([img("06-tetris", "100%", "Contribution Tetris")]),
         row([img("07-activity", "100%", "Contribution activity, last 60 days")]), row([img("08-trophies", "100%", "Trophy cabinet")]),
         row([img("09-achievements", "100%", "GitHub achievements")]), row([img("10a-heading-cp", "100%", "Competitive programming")]),
         row([img("10-cp-" + p["key"], "24%", p["name"]) for p in C["platforms"][:4]]), row([img("11a-heading-projects", "100%", "Projects")]),
         row([img(f"11-project-{i}", "49%", f"Project {i}") for i in (1, 2)]), row([img(f"11-project-{i}", "49%", f"Project {i}") for i in (3, 4)]),
         row([img("12-btn-" + k, "13.4%", lab) for k, lab, _, _ in LINKS()]), row([img("12z-footer", "100%", "Thanks for stopping by")]), "", "</div>", ""]
    (ROOT.parent / "README.md").write_text("\n".join(L), encoding="utf-8")

# ───────────────────────────── main ─────────────────────────────
CARDS = []
CARDS.append(lambda D: card_header(D, D['avatar']))
CARDS.append(lambda D: card_about(D, D['avatar']))
CARDS.append(card_stack)
CARDS.append(lambda D: [card_gstats(D), card_langs(D)])
CARDS.append(card_streak)
CARDS.append(card_tetris)
CARDS.append(card_ribbon)
CARDS.append(card_trophies)
CARDS.append(card_achievements)
CARDS.append(card_cp)
CARDS.append(card_projects)
CARDS.append(card_buttons)
CARDS.append(card_footer)
def main():
    only = [a for a in sys.argv[1:] if not a.startswith("-")]; STAMP = "--readme" in sys.argv
    ensure_assets(); D = load_data(); D["avatar"] = avatar_image(D)
    ach = None if D["sample"] else scrape_achievements(); D["ach"] = ach or sample_achievements(); D["ach_sample"] = ach is None
    allc = []
    for build in CARDS:
        r = build(D); allc += r if isinstance(r, list) else [r]
    OUT.mkdir(parents=True, exist_ok=True)
    for cd in allc:
        if only and not any(o in cd.name for o in only): continue
        print(f"  {cd.name:<22}{cd.save() / 1024:7.1f} KB")
    if STAMP or not only: write_readme(allc)
    print("data:", "SAMPLE (set GITHUB_TOKEN for live data)" if D["sample"] else "live", "| fonts:", {k: FONT_SOURCE.get(k) for k in FONT_NAMES if k in _fonts})
    ph = [p["name"] for p in C["platforms"] if p.get("sample")] + [p["name"] for p in C["projects"] if p.get("sample")]
    if ph: print("placeholders still in use:", ", ".join(ph), "(edit CONFIG, set sample=False)")
if __name__ == "__main__": main()
