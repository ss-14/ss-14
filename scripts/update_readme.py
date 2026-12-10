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

USER = os.environ.get("PROFILE_USER", "ss-14")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
WIDTH = 60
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
    if not shown:  # hide the block entirely until something is tagged
        return []
    lines = ["$ ls ~/projects"]
    pad = max([len(r["name"]) + 1 for r in shown] + [10]) + 2
    for r in shown:
        name = r["name"] + "/"
        desc = clip(r["description"] or r.get("language") or "", WIDTH - pad)
        lines.append(link(r["html_url"], name) + " " * (pad - len(name)) + html.escape(desc, quote=False))
    return lines


def upstream():
    q = urllib.parse.quote(f"author:{USER} type:pr -user:{USER}")
    items = api(f"/search/issues?q={q}&sort=created&order=desc&per_page=100")["items"]
    merged, open_ = [], []
    for it in items:
        repo = it["repository_url"].split("/repos/", 1)[1]
        merged_at = (it.get("pull_request") or {}).get("merged_at")
        if merged_at:
            merged.append((merged_at, repo, it))
        elif it["state"] == "open":
            open_.append((it["created_at"], repo, it))
    rows = sorted(merged, key=lambda x: x[0], reverse=True)
    rows += sorted(open_, key=lambda x: x[0], reverse=True)
    rows = rows[:MAX_PRS]

    lines = [f"$ git log --author={USER} --oneline upstream"]
    if not rows:
        lines.append("(no upstream PRs yet)")
    refs = [f"{repo}#{it['number']}" for _, repo, it in rows]
    pad = max([len(r) for r in refs] + [0]) + 2
    for ref, (_, repo, it) in zip(refs, rows):
        status = "merged" if (it.get("pull_request") or {}).get("merged_at") else "open"
        room = WIDTH - pad - len(status) - 2
        title = clip(it["title"], room)
        lines.append(link(it["html_url"], ref) + " " * (pad - len(ref))
                     + html.escape(title, quote=False) + " " * (room - len(title) + 2) + status)
    return lines


def splice(text, name, body):
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    i, j = text.index(start) + len(start), text.index(end)
    block = "\n<pre>\n" + "\n".join(body) + "\n</pre>\n" if body else "\n"
    return text[:i] + block + text[j:]


def main():
    with open(README, encoding="utf-8") as f:
        text = f.read()
    new = splice(splice(text, "projects", projects()), "upstream", upstream())
    if new != text:
        with open(README, "w", encoding="utf-8") as f:
            f.write(new)
        print("README updated")
    else:
        print("no changes")


if __name__ == "__main__":
    main()
