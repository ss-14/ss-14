#!/usr/bin/env python3
"""Community tic-tac-toe played through issues. Stdlib only.

Visitors play X by opening an issue titled exactly "game: move N" (N = 1-9).
A simple bot answers as O. State lives in game/state.json; the board is
rendered into README.md between <!-- game:start --> and <!-- game:end -->.

Commands
  process OUT.json   handle every open "game..." issue, oldest first, write
                     state + README, and save the replies to post in OUT.json
  respond OUT.json   post the saved replies and close the issues
  reset              start a fresh round (scores are kept)
  render             re-render the README section from state

Untrusted input (issue titles, logins) only ever arrives through the API
response or env vars and is validated here; nothing is run through a shell.
"""
import html
import json
import os
import random
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "game", "state.json")
README = os.path.join(ROOT, "README.md")
REPO = os.environ.get("GITHUB_REPOSITORY", "ss-14/ss-14")
START, END = "<!-- game:start -->", "<!-- game:end -->"

TITLE_RE = re.compile(r"^game: move ([1-9])$")
LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6),
         (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
KEEP_HANDLED = 200


# ---------- pure game logic ----------

def new_state():
    return {"round": 1, "board": [" "] * 9, "players": [], "recent": [],
            "scores": {}, "tally": {"community": 0, "bot": 0, "draw": 0},
            "handled": []}


def new_round(state):
    state["round"] += 1
    state["board"] = [" "] * 9
    state["players"] = []


def winner(board):
    for a, b, c in LINES:
        if board[a] != " " and board[a] == board[b] == board[c]:
            return board[a]
    return "draw" if " " not in board else None


def bot_move(board, seed):
    """Win if possible, else block, else centre/corner/edge with a little luck."""
    free = [i for i in range(9) if board[i] == " "]
    for mark in ("O", "X"):
        for i in free:
            trial = board[:]
            trial[i] = mark
            if winner(trial) == mark:
                return i
    rng = random.Random(seed)
    if 4 in free and rng.random() < 0.7:
        return 4
    corners = [i for i in (0, 2, 6, 8) if i in free]
    if corners and rng.random() < 0.7:
        return rng.choice(corners)
    return rng.choice(free)


def play(state, login, title):
    """Apply one issue to state. Returns (accepted, reply)."""
    m = TITLE_RE.match(title.strip())
    if not m:
        return False, ("i only understand titles like `game: move 5`. "
                       "use the links in the README to play.")
    if not LOGIN_RE.match(login or ""):
        return False, "couldn't read your username, sorry."
    if login in state["players"]:
        return False, (f"one move per player per round, and you've had yours "
                       f"in round {state['round']}. come back next round.")
    cell = int(m.group(1)) - 1
    board = state["board"]
    if board[cell] != " ":
        return False, f"cell {cell + 1} is taken. pick a free one from the README."

    rnd = state["round"]
    board[cell] = "X"
    state["players"].append(login)
    state["recent"] = ([login] + [p for p in state["recent"] if p != login])[:5]
    state["scores"][login] = state["scores"].get(login, 0) + 1
    reply = f"X on {cell + 1}."

    result = winner(board)
    if result is None:
        o = bot_move(board, f"{rnd}-{''.join(board)}")
        board[o] = "O"
        reply += f" bot answered with O on {o + 1}."
        result = winner(board)

    if result == "X":
        state["scores"][login] += 3
        state["tally"]["community"] += 1
        reply += f" that's a win for the community in round {rnd}, +3 for you."
    elif result == "O":
        state["tally"]["bot"] += 1
        reply += f" the bot takes round {rnd}. revenge is one issue away."
    elif result == "draw":
        state["tally"]["draw"] += 1
        reply += f" round {rnd} is a draw."
    if result:
        new_round(state)
        reply += f" round {state['round']} has started."
    else:
        reply += " your move is on the board."
    return True, reply + " thanks for playing!"


# ---------- rendering ----------

def move_link(n):
    q = urllib.parse.urlencode({"title": f"game: move {n}",
                                "body": "just press submit. a bot will play your move."})
    return f'<a href="https://github.com/{REPO}/issues/new?{q}">{n}</a>'


def esc(s):
    return html.escape(s, quote=True)


def fit(prefix, items, empty, width=60):
    """Join items with ' · ' but stop before the visible line passes width."""
    out = prefix
    for k, item in enumerate(items):
        piece = (" · " if k else "") + item
        if len(out) + len(piece) > width:
            break
        out += piece
    return esc(out if out != prefix else prefix + empty)


def render(state):
    b = state["board"]
    cell = lambda i: move_link(i + 1) if b[i] == " " else f"<b>{b[i]}</b>"
    row = lambda r: "   " + " │ ".join(cell(r * 3 + c) for c in range(3))
    sep = "  ───┼───┼───"
    t = state["tally"]
    top = sorted(state["scores"].items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    board_lines = [row(0), sep, row(1), sep, row(2)]
    lines = [
        "<pre>",
        f"$ ./tictactoe --round {state['round']}",
        "you play X against a bot. click a free number",
        "(it opens an issue, just press submit)",
        "",
        *board_lines,
        "",
        f"score    community {t['community']} · bot {t['bot']} · draw {t['draw']}",
        fit("recent   ", state["recent"], "nobody yet, be the first"),
        fit("top      ", [f"{p} {s}" for p, s in top], "-"),
        "</pre>",
    ]
    return "\n".join(lines)


def splice(text, start, end, body):
    i, j = text.index(start) + len(start), text.index(end)
    return text[:i] + "\n" + body + "\n" + text[j:]


# ---------- io ----------

def load():
    if not os.path.exists(STATE):
        return new_state()
    with open(STATE, encoding="utf-8") as f:
        return json.load(f)


def save(state):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1, sort_keys=True)
        f.write("\n")
    with open(README, encoding="utf-8") as f:
        text = f.read()
    with open(README, "w", encoding="utf-8") as f:
        f.write(splice(text, START, END, render(state)))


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


def open_game_issues():
    issues = api("GET", f"/repos/{REPO}/issues?state=open&sort=created"
                        f"&direction=asc&per_page=100")
    return [i for i in issues if "pull_request" not in i
            and i["title"].strip().lower().startswith("game")]


def process(state, issues):
    """Pure-ish: mutates state, returns replies. Used by CLI and tests."""
    replies = []
    for issue in issues:
        num = issue["number"]
        if num in state["handled"]:  # moved earlier, reply got lost
            replies.append({"issue": num, "ok": True, "body": "already played, closing."})
            continue
        if issue.get("user", {}).get("type") == "Bot":
            ok, body = False, "bots can't play, sorry."
        else:
            ok, body = play(state, issue["user"]["login"], issue["title"])
        state["handled"] = (state["handled"] + [num])[-KEEP_HANDLED:]
        replies.append({"issue": num, "ok": ok, "body": body})
    return replies


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "process":
        state = load()
        replies = process(state, open_game_issues())
        save(state)
        with open(argv[2], "w") as f:
            json.dump(replies, f)
    elif cmd == "respond":
        with open(argv[2]) as f:
            replies = json.load(f)
        for r in replies:
            base = f"/repos/{REPO}/issues/{r['issue']}"
            api("POST", f"{base}/comments", {"body": r["body"]})
            api("PATCH", base, {"state": "closed",
                                "state_reason": "completed" if r["ok"] else "not_planned"})
    elif cmd == "reset":
        state = load()
        new_round(state)
        save(state)
    elif cmd == "render":
        save(load())
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
