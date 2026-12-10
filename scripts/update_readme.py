#!/usr/bin/env python3
"""Refresh the auto-generated README sections. Stdlib only.

projects  public, non-fork repos of USER tagged with the topic `showcase`
upstream  USER's PRs to repos they don't own: merged first, then open,
          newest first, max 8

Uses GITHUB_TOKEN if set (Actions), otherwise the unauthenticated API.
"""
import html
import json
import os
import urllib.parse
import urllib.request

import make_card

USER = os.environ.get("PROFILE_USER", "ss-14")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
WIDTH = 40
MAX_PRS = 8


def api(path):
    headers = {"Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    req = urllib.request.Request(f"https://api.github.com{path}", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def clip(s, n):
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[: max(n - 1, 0)].rstrip() + "…"


def link(url, text):
    return f'<a href="{html.escape(url, quote=True)}">{html.escape(text)}</a>'


def projects():
    repos = api(f"/users/{USER}/repos?type=owner&sort=pushed&per_page=100")
    shown = [r for r in repos if not r["private"] and not r["fork"]
             and not r.get("archived") and "showcase" in r.get("topics", [])]
    if not shown:  # hide the section entirely until something is tagged
        return []
    lines = ["$ ls ~/projects"]
    for r in shown:
        lines.append(link(r["html_url"], r["name"] + "/"))
        desc = r["description"] or r.get("language") or ""
        if desc:
            lines.append("  " + html.escape(clip(desc, WIDTH - 2), quote=False))
    return lines


def upstream_repos(lines):
    """distinct upstream repos in display order, for the card's `oss` line"""
    seen = []
    for line in lines[1:]:
        if 'href="' in line:
            repo = line.split('">', 1)[1].split("#", 1)[0]
            if repo not in seen:
                seen.append(repo)
    return seen[:2]


def upstream():
    q = urllib.parse.quote(f"author:{USER} type:pr -user:{USER}")
    items = api(f"/search/issues?q={q}&sort=created&order=desc&per_page=100")["items"]
    merged, open_ = [], []
    for it in items:
        repo = it["repository_url"].split("/repos/", 1)[1]
        merged_at = (it.get("pull_request") or {}).get("merged_at")
        if merged_at:
            merged.append((merged_at, repo, it, "merged"))
        elif it["state"] == "open":
            open_.append((it["created_at"], repo, it, "open"))
    rows = sorted(merged, key=lambda x: x[0], reverse=True)
    rows += sorted(open_, key=lambda x: x[0], reverse=True)
    if not rows:
        return []
    lines = ["$ git log --oneline upstream"]
    for _, repo, it, status in rows[:MAX_PRS]:
        ref = f"{repo}#{it['number']}"
        lines.append(link(it["html_url"], ref)
                     + " " * max(WIDTH - len(ref) - len(status), 2) + status)
        lines.append("  " + html.escape(clip(it["title"], WIDTH - 2), quote=False))
    return lines


CONTACT = [
    "$ contact",
    " · ".join([link("mailto:sahithm.10@gmail.com", "mail"),
                link("https://www.linkedin.com/in/m-sahith-reddy-949b56391", "linkedin"),
                link("https://leetcode.com/bittu_27", "leetcode")]),
]


def splice(text, body):
    start, end = "<!-- session:start -->", "<!-- session:end -->"
    i, j = text.index(start) + len(start), text.index(end)
    return text[:i] + "\n<pre>\n" + "\n".join(body) + "\n</pre>\n" + text[j:]


def main():
    with open(README, encoding="utf-8") as f:
        text = f.read()
    ups = upstream()
    body = []
    for section in (projects(), ups, CONTACT):
        if section:
            body += section + [""]
    new = splice(text, body[:-1])
    if make_card.build(upstream_repos(ups)):
        print("card updated")
    if new != text:
        with open(README, "w", encoding="utf-8") as f:
            f.write(new)
        print("README updated")
    else:
        print("no changes")


if __name__ == "__main__":
    main()
