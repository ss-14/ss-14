#!/usr/bin/env python3
"""neofetch-style profile card -> assets/card-{dark,light}-{wide,narrow}.svg

Stdlib only. Edit FIELDS below and re-run, or let update_readme.py call
build(oss=[...]) so the `oss` line tracks merged upstream PRs automatically.

Base attributes are the final frame; SMIL only hides things during the short
intro, so renderers without animation still show the full card.
"""
import html
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USER, HOST = "sahith", "github"
FIELDS = [
    ("edu", "ABV-IIITM gwalior · 2025–2029"),
    ("field", "maths & scientific computing"),
    ("loc", "hyderabad, india"),
    ("into", "backend · machine learning · dev tools"),
    ("lang", "python · c++ · java · c · sql"),
    ("tools", "fastapi · scikit-learn · numpy · docker"),
    ("now", "open source · building dev tools"),
    ("oss", None),  # filled from upstream PRs
    ("cp", "200+ problems · leetcode & codeforces"),
]
OSS_DEFAULT = ["fossasia/visdom"]
THEMES = {
    "dark": dict(bg="#0d1117", bar="#161b22", border="#30363d", dot="#484f58",
                 fg="#e6edf3", muted="#8b949e", accent="#f778ba",
                 shades=["#3d0f26", "#5e1a3b", "#80264f", "#a33466",
                         "#c9447f", "#f778ba", "#ff9bce", "#ffc1e0"]),
    "light": dict(bg="#ffffff", bar="#f6f8fa", border="#d0d7de", dot="#afb8c1",
                  fg="#1f2328", muted="#656d76", accent="#bf3989",
                  shades=["#ffeff7", "#ffd3eb", "#ffadda", "#ff80c8",
                          "#e85aad", "#bf3989", "#99286e", "#772057"]),
}
GLYPH_S = [".####.", "##..##", "##....", ".####.", "....##", "##..##", ".####."]
FS, LH = 17, 25
CW = FS * 0.6
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"
CMD = "neofetch"
CONTACT = "contact"
T0, STEP = 0.5, 0.08


def esc(s):
    return html.escape(s, quote=False)


def text(x, y, s, fill, weight="400", size=FS):
    w = len(s) * size * 0.6
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-size="{size}" '
            f'font-weight="{weight}" textLength="{w:.1f}" '
            f'lengthAdjust="spacingAndGlyphs">{esc(s)}</text>')


def logo(x, y, px):
    d = []
    for k in range(2):  # "SS"
        ox = x + k * (len(GLYPH_S[0]) + 1) * px
        for r, row in enumerate(GLYPH_S):
            for c, ch in enumerate(row):
                if ch == "#":
                    d.append(f"M{ox + c * px:.0f} {y + r * px:.0f}h{px}v{px}h-{px}z")
    return "".join(d), (2 * len(GLYPH_S[0]) + 1) * px, len(GLYPH_S) * px


def card(t, narrow, oss):
    fields = [(k, v if v is not None else " · ".join(oss)) for k, v in FIELDS]
    keyw = (max(len(k) for k, _ in fields) + 2) * CW
    valw = max(len(v) for _, v in fields) * CW
    info_h = (len(fields) + 2) * LH
    m = 32                                       # margin
    top = 34 + 40                                # bar + command line
    if narrow:
        px = 10
        d, lw, lh = logo(m + 4, top + 24, px)
        ix, iy = m, top + 24 + lh + 44            # info under the logo
        W = int(m * 2 + keyw + valw)
    else:
        px = 15
        ix = m + 13 * px + 56
        iy = top + 24
        d, lw, lh = logo(m + 8, iy - FS + (info_h - 7 * px) / 2, px)
        W = int(ix + keyw + valw + m)
    blocks_y = iy + info_h - 4
    prompt_y = blocks_y + 52
    H = int(prompt_y + 20)

    done = T0 + STEP * len(CMD)
    D = done + 0.5

    def steps(pairs, attr):
        kt = ";".join(f"{tm / D:.3f}" for tm, _ in pairs)
        vs = ";".join(str(v) for _, v in pairs)
        return (f'<animate attributeName="{attr}" values="{vs}" keyTimes="{kt}" '
                f'calcMode="discrete" dur="{D:.2f}s" fill="freeze"/>')

    cx = m + 4 * CW                              # after "~ $ "
    cursor_x = cx + len(CONTACT) * CW
    typing = [(0, 0)] + [(T0 + i * STEP, i) for i in range(1, len(CMD) + 1)]
    reveal = steps([(tm, f"{i * CW:.1f}") for tm, i in typing], "width")
    reveal_out = steps([(0, 0), (done + 0.15, 1)], "opacity")
    reveal_end = steps([(0, 0), (D - 0.01, 1)], "opacity")

    out = []
    title_y = iy
    out.append(f'<text x="{ix:.1f}" y="{title_y:.1f}" font-size="{FS}" font-weight="700" '
               f'textLength="{(len(USER) + len(HOST) + 1) * CW:.1f}" lengthAdjust="spacingAndGlyphs">'
               f'<tspan fill="{t["accent"]}">{USER}</tspan><tspan fill="{t["fg"]}">@</tspan>'
               f'<tspan fill="{t["accent"]}">{HOST}</tspan></text>')
    out.append(text(ix, title_y + LH, "-" * (len(USER) + len(HOST) + 1), t["muted"]))
    for n, (k, v) in enumerate(fields):
        y = title_y + LH * (n + 2)
        out.append(text(ix, y, k, t["accent"], "700"))
        out.append(text(ix + keyw, y, v, t["fg"]))
    sw = 26
    for n, c in enumerate(t["shades"]):
        out.append(f'<rect x="{ix + n * (sw + 4):.1f}" y="{blocks_y:.1f}" width="{sw}" '
                   f'height="16" rx="2" fill="{c}"/>')

    blink = (f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" '
             f'dur="1.1s" begin="{D:.2f}s" repeatCount="indefinite"/>')
    title = f"{USER}@{HOST}: ~"
    alt = "; ".join(f"{k}: {v}" for k, v in fields)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t">
<title id="t">neofetch card for {USER}. {esc(alt)}</title>
<defs><clipPath id="c"><rect x="{cx:.1f}" y="{top - 20}" width="{len(CMD) * CW:.1f}" height="28">{reveal}</rect></clipPath></defs>
<g font-family="{FONT}">
<rect x="1" y="1" width="{W - 2}" height="{H + 10}" rx="10" fill="{t['bg']}" stroke="{t['border']}"/>
<path d="M1 11a10 10 0 0 1 10-10h{W - 22}a10 10 0 0 1 10 10v23H1z" fill="{t['bar']}"/>
<line x1="1" y1="34" x2="{W - 1}" y2="34" stroke="{t['border']}"/>
<circle cx="22" cy="17.5" r="6" fill="{t['dot']}"/><circle cx="42" cy="17.5" r="6" fill="{t['dot']}"/><circle cx="62" cy="17.5" r="6" fill="{t['dot']}"/>
{text(W / 2 - len(title) * 13 * 0.3, 22, title, t["muted"], size=13)}
{text(m, top, "~ $", t["accent"], "700")}
<g clip-path="url(#c)">{text(cx, top, CMD, t["fg"])}</g>
<g>{reveal_out}
<path d="{d}" fill="{t['accent']}" opacity="0.28" transform="translate({px / 3:.1f} {px / 3:.1f})"/>
<path d="{d}" fill="{t['accent']}"/>
{chr(10).join(out)}
</g>
<g>{reveal_end}{text(m, prompt_y, "~ $", t["accent"], "700")}{text(cx, prompt_y, CONTACT, t["fg"])}<rect x="{cursor_x:.1f}" y="{prompt_y - 15:.1f}" width="{CW:.1f}" height="19" fill="{t['accent']}">{blink}</rect></g>
</g>
</svg>
'''


def contact_link(t, label, width):
    """Separate images let GitHub link each part of the terminal footer."""
    left, right = label == "mail", label == "leetcode"
    # The three widths match the README percentages at a total width of 600.
    x = 1 if left else -10
    end = width - 1 if right else width + 10
    divider = "" if left else f'<path d="M0 12v20" stroke="{t["border"]}" stroke-width="2"/>'
    size = 15
    start = (width - len(label) * size * 0.6 - 21) / 2
    icon = start + len(label) * size * 0.6 + 9
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="44" viewBox="0 0 {width} 44">
<rect x="{x}" y="-10" width="{end - x}" height="53" rx="8" fill="{t['bar']}" stroke="{t['border']}"/>
<path d="M0 0.5H{width}" stroke="{t['border']}"/>
{divider}
<g font-family="{FONT}">{text(start, 27, label, t["fg"], "700", size)}</g>
<path d="M{icon} 27l10-10m-9 0h9v9" fill="none" stroke="{t['accent']}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
'''


def build(oss=None):
    oss = oss or OSS_DEFAULT
    os.makedirs(os.path.join(ROOT, "assets"), exist_ok=True)
    changed = False
    for theme, t in THEMES.items():
        images = {f"card-{theme}-{size}": card(t, size == "narrow", oss)
                  for size in ("wide", "narrow")}
        for label, width in (("mail", 198), ("linkedin", 204), ("leetcode", 198)):
            images[f"contact-{theme}-{label}"] = contact_link(t, label, width)
        for name, svg in images.items():
            path = os.path.join(ROOT, "assets", f"{name}.svg")
            old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
            if svg != old:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(svg)
                changed = True
    return changed


if __name__ == "__main__":
    build()
    for f in sorted(os.listdir(os.path.join(ROOT, "assets"))):
        print(f, os.path.getsize(os.path.join(ROOT, "assets", f)))
