#!/usr/bin/env python3
"""Write assets/header-dark.svg and assets/header-light.svg. Stdlib only.

A terminal window: title bar with three dots, `whoami` typed out, the answer,
then a prompt with a blinking cursor. SMIL only, no JS, one accent colour.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEMES = {
    "dark": dict(bg="#0d1117", bar="#161b22", border="#30363d", dot="#484f58",
                 fg="#e6edf3", muted="#8b949e", accent="#3fb950"),
    "light": dict(bg="#ffffff", bar="#f6f8fa", border="#d0d7de", dot="#afb8c1",
                  fg="#1f2328", muted="#656d76", accent="#1a7f37"),
}
NAME = "sahith"
TAGLINE = "backend · machine learning · open source"
CMD = "whoami"
TITLE = "sahith@github: ~"
FS = 18            # body font size
CW = FS * 0.6      # monospace advance; textLength pins it across fonts
X0 = 32            # left margin
STEP = 0.11        # seconds per typed char
T0 = 0.6           # typing starts


def text(x, y, s, fill, size=FS, weight="400", extra=""):
    width = len(s) * size * 0.6
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
            f'font-weight="{weight}" textLength="{width:.1f}" '
            f'lengthAdjust="spacingAndGlyphs"{extra}>{s}</text>')


def svg(t):
    """Base attributes are the *final* frame, so a renderer without SMIL still
    shows the whole header. Every animation runs from 0s over D seconds and
    only hides things early on, then freezes at that final frame."""
    prompt = "~ $"
    px = X0 + (len(prompt) + 1) * CW              # where typed text starts
    done = T0 + STEP * len(CMD)                    # typing finished
    D = done + 0.7                                 # whole intro

    def steps(pairs, attr):
        """discrete animation from (time, value) pairs; first time must be 0"""
        kt = ";".join(f"{tm / D:.3f}" for tm, _ in pairs)
        vs = ";".join(str(v) for _, v in pairs)
        return (f'<animate attributeName="{attr}" values="{vs}" keyTimes="{kt}" '
                f'calcMode="discrete" dur="{D:.2f}s" fill="freeze"/>')

    typing = [(0, 0)] + [(T0 + i * STEP, i) for i in range(len(CMD) + 1)][1:]
    reveal = steps([(tm, f"{i * CW:.1f}") for tm, i in typing], "width")
    cur_x = steps([(tm, f"{px + i * CW:.1f}") for tm, i in typing], "x")
    cur_off = steps([(0, 1), (done + 0.15, 0)], "opacity")
    show = lambda at: steps([(0, 0), (at, 1)], "opacity")
    blink = (f'<animate attributeName="opacity" values="1;1;0;0" '
             f'keyTimes="0;0.5;0.5;1" dur="1.1s" begin="{D:.2f}s" '
             f'repeatCount="indefinite"/>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 210" width="800" height="210" role="img" aria-labelledby="t">
<title id="t">terminal: whoami → {NAME}, {TAGLINE}</title>
<defs><clipPath id="c"><rect x="{px:.1f}" y="60" height="30" width="{len(CMD) * CW:.1f}">{reveal}</rect></clipPath></defs>
<g font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace">
<rect x="1" y="1" width="798" height="208" rx="10" fill="{t['bg']}" stroke="{t['border']}"/>
<path d="M1 11a10 10 0 0 1 10-10h778a10 10 0 0 1 10 10v23H1z" fill="{t['bar']}"/>
<line x1="1" y1="34" x2="799" y2="34" stroke="{t['border']}"/>
<circle cx="22" cy="17.5" r="6" fill="{t['dot']}"/><circle cx="42" cy="17.5" r="6" fill="{t['dot']}"/><circle cx="62" cy="17.5" r="6" fill="{t['dot']}"/>
{text(400 - len(TITLE) * 13 * 0.3, 22, TITLE, t["muted"], 13)}
{text(X0, 80, prompt, t['accent'], weight="700")}
<g clip-path="url(#c)">{text(px, 80, CMD, t['fg'])}</g>
<rect x="{px + len(CMD) * CW:.1f}" y="65" width="{CW:.1f}" height="20" fill="{t['accent']}" opacity="0">{cur_x}{cur_off}</rect>
<g>{show(done + 0.25)}{text(X0, 128, NAME, t['fg'], 38, "700")}</g>
<g>{show(done + 0.45)}{text(X0, 158, TAGLINE, t['muted'])}</g>
<g>{show(done + 0.65)}{text(X0, 192, prompt, t['accent'], weight="700")}<rect x="{px:.1f}" y="177" width="{CW:.1f}" height="20" fill="{t['accent']}">{blink}</rect></g>
</g>
</svg>
'''


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "assets"), exist_ok=True)
    for name, theme in THEMES.items():
        path = os.path.join(ROOT, "assets", f"header-{name}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg(theme))
        print(path, os.path.getsize(path), "bytes")
