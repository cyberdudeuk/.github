"""Check that every cyberdudeuk repository's code of conduct carries the canonical core unchanged.

Defect this guards against (defect register, 30 Nov 2026): 15 repositories held 10 different codes of conduct,
several of which wrongly said GitHub's "Report content" reaches the maintainer on a personal account.

The canonical core is the block between the coc-core markers in this repository's CODE_OF_CONDUCT.md.
A repository with no CODE_OF_CONDUCT.md passes: GitHub falls back on this repository's file.
Fails closed: any network or parse error is a failure, never a pass.

Usage: python tools/check_coc_drift.py [--owner cyberdudeuk]
Reads only public data. GITHUB_TOKEN, if set, is used solely to raise the API rate limit.
"""
import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"
START = re.compile(r"<!-- coc-core:start (v\d+\.\d+\.\d+)\b")
END = "<!-- coc-core:end -->"
OWNER_PATTERN = re.compile(r"^[A-Za-z0-9-]{1,39}$")  # allowlist: GitHub login rules


def extract_core(text):
    """Return (version, core text) or raise ValueError if the markers are missing or malformed."""
    match = START.search(text)
    if not match or text.count(END) != 1 or text.index(END) < match.start():
        raise ValueError("coc-core markers missing or malformed")
    core = text[match.start(): text.index(END) + len(END)]
    return match.group(1), core.replace("\r\n", "\n").strip()


def _get(url, raw=False):
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
        "User-Agent": "cyberdudeuk-coc-drift-check",
    })
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # fixed https host only
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise
    return body if raw else json.loads(body)


def list_repos(owner):
    repos, page = [], 1
    while True:
        batch = _get(f"{API}/users/{owner}/repos?type=owner&per_page=100&page={page}")
        if not batch:
            return repos
        repos += [r["name"] for r in batch if not r["archived"] and not r["fork"] and not r["private"]]
        page += 1


def check(canonical_text, fetched):
    """fetched: {repo: text or None}. Returns list of problems (empty = pass)."""
    version, core = extract_core(canonical_text)
    problems = []
    for repo, text in sorted(fetched.items()):
        if text is None:
            continue  # inherits the default
        try:
            v, c = extract_core(text)
        except ValueError as err:
            problems.append(f"{repo}: {err}")
            continue
        if v != version:
            problems.append(f"{repo}: core is {v}, canonical is {version}")
        elif c != core:
            problems.append(f"{repo}: core text differs from canonical {version}")
    return problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner", default="cyberdudeuk")
    args = parser.parse_args()
    if not OWNER_PATTERN.match(args.owner):
        sys.exit("invalid owner")
    canonical = (pathlib.Path(__file__).resolve().parent.parent / "CODE_OF_CONDUCT.md").read_text(encoding="utf-8")
    fetched = {}
    for repo in list_repos(args.owner):
        if repo == ".github":
            continue
        fetched[repo] = _get(f"{API}/repos/{args.owner}/{repo}/contents/CODE_OF_CONDUCT.md", raw=True)
    problems = check(canonical, fetched)
    inherited = sorted(r for r, t in fetched.items() if t is None)
    print(f"checked {len(fetched)} repositories; {len(inherited)} inherit the default: {', '.join(inherited) or 'none'}")
    for p in problems:
        print(f"DRIFT {p}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
