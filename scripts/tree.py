#!/usr/bin/env python3
"""A pixel cherry blossom tree that grows with contributions. Stdlib only.

  size    from contributions in the last year (GraphQL contributionCalendar)
  bloom   from contributions plus visitor waterings
  water   visitors open an issue titled exactly "tree: water"; one per user
          per UTC day; each watering leaves a petal on the ground

Commands
  process OUT.json   refresh contributions, handle open "tree..." issues,
                     render; replies to post are saved in OUT.json
  respond OUT.json   post saved replies and close the issues
  grow               refresh contributions and render (daily job)
  render             render from state only (no network)

Untrusted input (titles, logins) arrives only through API responses and is
validated here; nothing is passed to a shell.
"""
import datetime
import hashlib
import html
import json
import math
import os
import random
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "garden", "state.json")
README = os.path.join(ROOT, "README.md")
ASSETS = os.path.join(ROOT, "assets")
REPO = os.environ.get("GITHUB_REPOSITORY", "ss-14/ss-14")
USER = os.environ.get("PROFILE_USER", "ss-14")
START, END = "<!-- garden:start -->", "<!-- garden:end -->"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/assets"

TITLE_RE = re.compile(r"^tree: water$")
LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
KEEP_HANDLED = 200
FULL_SIZE = 500      # contributions for a fully grown tree
FULL_BLOOM = 400     # contributions (+ 2 per watering) for full bloom
STAGES = ["seed", "sprout", "sapling", "young tree", "in bloom", "full bloom"]

# ---------- state ----------

def new_state():
    return {"contributions": 0, "waterings": 0, "recent": [],
            "last_water": {}, "handled": []}


def load():
    if not os.path.exists(STATE):
        return new_state()
    with open(STATE, encoding="utf-8") as f:
        return json.load(f)


def save_state(state):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1, sort_keys=True)
        f.write("\n")


def growth(state):
    c = max(state["contributions"], 0)
    g = min(1.0, math.log1p(c) / math.log1p(FULL_SIZE))
    b = min(1.0, (c + 2 * state["waterings"]) / FULL_BLOOM)
    return g, b


def stage(state):
    g, b = growth(state)
    if g < 0.15:
        return 0
    if g < 0.35:
        return 1
    if g < 0.6:
        return 2
    if b < 0.5:
        return 3
    return 4 if b < 0.9 else 5


# ---------- watering ----------

def water(state, login, title, today):
    if not TITLE_RE.match(title.strip()):
        return False, "i only understand the title `tree: water`. use the link in the README."
    if not LOGIN_RE.match(login or ""):
        return False, "couldn't read your username, sorry."
    if state["last_water"].get(login) == today:
        return False, "you've already watered it today. come back tomorrow!"
    state["last_water"] = {u: d for u, d in state["last_water"].items() if d == today}
    state["last_water"][login] = today
    state["waterings"] += 1
    state["recent"] = ([login] + [p for p in state["recent"] if p != login])[:5]
    return True, (f"watered! that's watering #{state['waterings']}. a petal from you "
                  f"is now on the ground under the tree. thanks!")


def process(state, issues, today):
    replies = []
    for issue in issues:
        num = issue["number"]
        if num in state["handled"]:
            replies.append({"issue": num, "ok": True, "body": "already counted, closing."})
            continue
        if issue.get("user", {}).get("type") == "Bot":
            ok, body = False, "bots can't water the tree, sorry."
        else:
            ok, body = water(state, issue["user"]["login"], issue["title"], today)
        state["handled"] = (state["handled"] + [num])[-KEEP_HANDLED:]
        replies.append({"issue": num, "ok": ok, "body": body})
    return replies


# ---------- drawing ----------

THEMES = {
    "dark": dict(bg="#0d1117", bar="#161b22", border="#30363d", dot="#484f58",
                 fg="#e6edf3", muted="#8b949e", accent="#f778ba",
                 wood="#8a5a44", wood2="#5c3a2c", ground="#30363d",
                 petals=["#ffc1e0", "#f778ba", "#d4508f"]),
    "light": dict(bg="#ffffff", bar="#f6f8fa", border="#d0d7de", dot="#afb8c1",
                  fg="#1f2328", muted="#656d76", accent="#bf3989",
                  wood="#8b5a3c", wood2="#6b4330", ground="#d0d7de",
                  petals=["#ffadda", "#e85aad", "#bf3989"]),
}
W, PX, COLS, ROWS = 784, 6, 120, 38
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"


def rng_for(*parts):
    return random.Random(int(hashlib.sha256(repr(parts).encode()).hexdigest()[:12], 16))


def grow_cells(g, b, waterings):
    """Return {(x, y): kind}, kind in wood/wood2/p0/p1/p2/ground, plus petal spawn points."""
    cells = {}
    ground = ROWS - 2
    for x in range(10, COLS - 10):
        cells[(x, ground + 1)] = "ground"

    tips = []
    depth_max = 1 + round(g * 5)
    trunk = 3 + g * 7

    def line(x0, y0, x1, y1, width, kind):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            x = round(x0 + (x1 - x0) * i / n)
            y = round(y0 + (y1 - y0) * i / n)
            for dx in range(-(width // 2), width - width // 2):
                if 0 <= x + dx < COLS and 0 <= y < ground + 1:
                    cells[(x + dx, y)] = kind

    def branch(path, x, y, ang, length, depth):
        r = rng_for("b", path)
        x1 = x + math.cos(ang) * length * 1.3     # widen a little: canvas is wide
        y1 = y - math.sin(ang) * length
        width = 3 if depth == 0 else 2 if depth <= 2 else 1
        line(x, y, x1, y1, width, "wood" if depth < 2 else "wood2")
        if depth >= depth_max:
            tips.append((x1, y1, depth))
            return
        if depth >= 2:
            tips.append((x1, y1, depth))
        kids = 3 if r.random() < 0.5 and depth > 0 else 2
        for k in range(kids):
            spread = r.uniform(0.3, 0.55)
            a = ang + spread * (1 if k == 0 else -1 if k == 1 else r.uniform(-0.3, 0.3))
            a = a * 0.8 + (math.pi / 2) * 0.2      # keep reaching up, not out
            branch(path + str(k), x1, y1, a, length * r.uniform(0.68, 0.8), depth + 1)

    branch("", COLS / 2, ground, math.pi / 2, trunk, 0)

    # canopy: blobs around tips, filled by bloom fraction
    canopy = set()
    rad = 1.4 + g * 2.4 if depth_max > 1 else 1.2
    for i, (tx, ty, d) in enumerate(tips):
        r = rng_for("c", i)
        rr = rad * (0.7 if d < depth_max else 1.0)
        for dx in range(-int(rr * 2) - 1, int(rr * 2) + 2):
            for dy in range(-int(rr) - 1, int(rr) + 2):
                if (dx / 2) ** 2 + dy ** 2 <= rr ** 2 * r.uniform(0.7, 1.15):
                    x, y = round(tx + dx), round(ty + dy)
                    if 0 <= x < COLS and 1 <= y < ground:
                        canopy.add((x, y))
    canopy = sorted(canopy)
    r = rng_for("bloom")
    r.shuffle(canopy)
    density = 0.15 + 0.7 * b if g >= 0.15 else 0.5
    blooms = canopy[: round(len(canopy) * density)]
    for x, y in blooms:
        cells[(x, y)] = "p%d" % rng_for("p", x, y).randrange(3)

    # one fallen petal per watering (capped so the ground doesn't fill up)
    r = rng_for("ground")
    spots = list(range(12, COLS - 12))
    r.shuffle(spots)
    for x in spots[: min(waterings, 60)]:
        cells[(x, ground)] = "p%d" % rng_for("g", x).randrange(3)

    spawn = blooms[:: max(1, len(blooms) // 7)][:7] if blooms else []
    return cells, spawn


def runs_path(cells, kind, ox, oy):
    """Merge horizontal runs into one path for a small file."""
    pts = sorted((y, x) for (x, y), k in cells.items() if k == kind)
    d, i = [], 0
    while i < len(pts):
        y, x = pts[i]
        j = i
        while j + 1 < len(pts) and pts[j + 1] == (y, pts[j][1] + 1):
            j += 1
        w = (j - i + 1) * PX
        d.append(f"M{ox + x * PX} {oy + y * PX}h{w}v{PX}h-{w}z")
        i = j + 1
    return "".join(d)


def svg(state, t):
    g, b = growth(state)
    cells, spawn = grow_cells(g, b, state["waterings"])
    ox, oy = (W - COLS * PX) // 2, 74
    H = oy + ROWS * PX + 18
    colours = {"ground": t["ground"], "wood": t["wood"], "wood2": t["wood2"],
               "p0": t["petals"][0], "p1": t["petals"][1], "p2": t["petals"][2]}
    paths = "".join(f'<path fill="{c}" d="{runs_path(cells, k, ox, oy)}"/>'
                    for k, c in colours.items())
    fall = []
    ground_y = oy + (ROWS - 2) * PX
    for i, (x, y) in enumerate(spawn):
        r = rng_for("fall", i)
        drop = ground_y - (oy + y * PX)
        drift = r.choice([-1, 1]) * r.randint(4, 14) * PX
        dur = r.uniform(7, 12)
        begin = r.uniform(0, 8)
        fall.append(
            f'<rect x="{ox + x * PX}" y="{oy + y * PX}" width="{PX}" height="{PX}" '
            f'fill="{t["petals"][i % 3]}" opacity="0">'
            f'<animateTransform attributeName="transform" type="translate" '
            f'values="0 0;{drift / 2:.0f} {drop / 2:.0f};{drift} {drop}" dur="{dur:.1f}s" '
            f'begin="{begin:.1f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.1;0.85;1" '
            f'dur="{dur:.1f}s" begin="{begin:.1f}s" repeatCount="indefinite"/></rect>')
    title = "sahith@github: ~/garden"
    cmd = "./grow --from contributions"
    s = stage(state)
    label = (f"pixel cherry blossom tree, stage {s} of 5 ({STAGES[s]}), grown from "
             f"{state['contributions']} contributions this year, watered {state['waterings']} times")
    tx = lambda x, y, s_, fill, w="400", size=17: (
        f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{w}" '
        f'textLength="{len(s_) * size * 0.6:.1f}" lengthAdjust="spacingAndGlyphs">{html.escape(s_)}</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t">
<title id="t">{html.escape(label)}</title>
<g font-family="{FONT}">
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="10" fill="{t['bg']}" stroke="{t['border']}"/>
<path d="M1 11a10 10 0 0 1 10-10h{W - 22}a10 10 0 0 1 10 10v23H1z" fill="{t['bar']}"/>
<line x1="1" y1="34" x2="{W - 1}" y2="34" stroke="{t['border']}"/>
<circle cx="22" cy="17.5" r="6" fill="{t['dot']}"/><circle cx="42" cy="17.5" r="6" fill="{t['dot']}"/><circle cx="62" cy="17.5" r="6" fill="{t['dot']}"/>
{tx(W / 2 - len(title) * 13 * 0.3, 22, title, t["muted"], size=13)}
{tx(32, 64, "~ $", t["accent"], "700")}{tx(32 + 4 * 10.2, 64, cmd, t["fg"])}
{paths}
{"".join(fall)}
</g>
</svg>
'''


def esc(s):
    return html.escape(s, quote=True)


def water_link(text):
    q = urllib.parse.urlencode({"title": "tree: water",
                                "body": "just press submit. a bot will water the tree for you."})
    return f'<a href="https://github.com/{REPO}/issues/new?{q}">{text}</a>'


def section(state):
    s = stage(state)
    recent = state["recent"]
    last = "nobody yet"
    if recent:
        last, out = "", ""
        for p in recent:
            piece = (" · " if out else "") + p
            if len("water    0000 · last ") + len(out) + len(piece) > 40:
                break
            out += piece
        last = out or recent[0][:18]
    alt = (f"pixel cherry blossom tree, stage {s} of 5 ({STAGES[s]}), grown from "
           f"{state['contributions']} contributions this year")
    return "\n".join([
        "<picture>",
        f'  <source media="(prefers-color-scheme: dark)" srcset="{RAW}/tree-dark.svg">',
        f'  <source media="(prefers-color-scheme: light)" srcset="{RAW}/tree-light.svg">',
        f'  <img alt="{esc(alt)}" src="{RAW}/tree-dark.svg" width="100%">',
        "</picture>",
        "",
        "<pre>",
        "$ ./garden --status",
        esc(f"stage    {s}/5 · {STAGES[s]}"),
        esc(f"grown    {state['contributions']} contributions this year"),
        esc(f"water    {state['waterings']} · last {last}" if recent
            else "water    0 · be the first"),
        "",
        water_link("→ water the tree") + " (once a day)",
        "</pre>",
    ])


def render(state):
    save_state(state)
    os.makedirs(ASSETS, exist_ok=True)
    for name, t in THEMES.items():
        with open(os.path.join(ASSETS, f"tree-{name}.svg"), "w", encoding="utf-8") as f:
            f.write(svg(state, t))
    with open(README, encoding="utf-8") as f:
        text = f.read()
    i, j = text.index(START) + len(START), text.index(END)
    with open(README, "w", encoding="utf-8") as f:
        f.write(text[:i] + "\n" + section(state) + "\n" + text[j:])


# ---------- network ----------

def api(method, path, data=None):
    req = urllib.request.Request(
        f"https://api.github.com{path}", method=method,
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                 "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
    return json.loads(body) if body else None


def fetch_contributions():
    q = ("query($l:String!){user(login:$l){contributionsCollection"
         "{contributionCalendar{totalContributions}}}}")
    res = api("POST", "/graphql", {"query": q, "variables": {"l": USER}})
    return res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]


def open_tree_issues():
    issues = api("GET", f"/repos/{REPO}/issues?state=open&sort=created&direction=asc&per_page=100")
    return [i for i in issues if "pull_request" not in i
            and i["title"].strip().lower().startswith("tree")]


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    state = load()
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    if cmd in ("process", "grow"):
        state["contributions"] = fetch_contributions()
    if cmd == "process":
        replies = process(state, open_tree_issues(), today)
        with open(argv[2], "w") as f:
            json.dump(replies, f)
    if cmd in ("process", "grow", "render"):
        render(state)
    elif cmd == "respond":
        with open(argv[2]) as f:
            for r in json.load(f):
                base = f"/repos/{REPO}/issues/{r['issue']}"
                api("POST", f"{base}/comments", {"body": r["body"]})
                api("PATCH", base, {"state": "closed",
                                    "state_reason": "completed" if r["ok"] else "not_planned"})
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
