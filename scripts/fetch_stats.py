#!/usr/bin/env python3
"""Pulls the live numbers shown on the profile into data/stats.json.

The numbers come from the GitHub API: public repositories, stars on the owner's own
(non-fork) repositories, and followers. If a request fails, the previous values are
kept, so the README never loses a number because of one bad request.

The account is read from GITHUB_USER (or GITHUB_REPOSITORY_OWNER, which GitHub Actions
sets: a profile repository is named after its owner). Or pass it:  fetch_stats.py <user>

Run:  python3 scripts/fetch_stats.py   (then python3 scripts/generate.py)
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "stats.json"
API = "https://api.github.com"


def request(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": "try-profile-readme-stats/1.0",
                                                      "Accept": "application/vnd.github+json"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def compact(n):
    """2840 -> "2.8K", 3200000 -> "3.2M"."""
    for size, unit in ((1_000_000, "M"), (1_000, "K")):
        if n >= size:
            return f"{n / size:.1f}".rstrip("0").rstrip(".") + unit
    return str(n)


def github(user):
    profile = request(f"/users/{user}")
    repos, page = [], 1
    while True:
        chunk = request(f"/users/{user}/repos?per_page=100&type=owner&page={page}")
        repos += chunk
        if len(chunk) < 100 or page >= 10:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]
    stats = {"Public repos": compact(profile["public_repos"]),
             "Stars": compact(sum(r["stargazers_count"] for r in own)),
             "Followers": compact(profile["followers"])}
    stats.update({f'{r["name"]} stars': compact(r["stargazers_count"]) for r in own})
    return stats


def main():
    user = (sys.argv[1] if len(sys.argv) > 1 else "") or os.environ.get("GITHUB_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER")
    old = json.loads(DATA.read_text()) if DATA.exists() else {"pages": {}}
    pages = dict(old["pages"])
    merged = dict(old["pages"].get("github", {}))
    if not user:
        print("warning: no GitHub user (set GITHUB_USER or pass it); keeping the previous numbers", file=sys.stderr)
    else:
        try:
            merged.update(github(user))
        except Exception as exc:  # keep the previous numbers
            print(f"warning: github: {exc}", file=sys.stderr)
    pages["github"] = merged
    if pages != old["pages"]:
        DATA.parent.mkdir(exist_ok=True)
        out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "pages": pages}
        DATA.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
        print("stats.json updated")
    else:
        print("no changes")


if __name__ == "__main__":
    main()
