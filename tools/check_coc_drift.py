"""Check that every cyberdudeuk repository's code of conduct carries the canonical core unchanged.

Defect this guards against (defect register, 30 Nov 2026): 15 repositories held 10 different codes of conduct,
several of which wrongly said GitHub's "Report content" reaches the maintainer on a personal account.

The canonical core is the block between the coc-core markers in this repository's CODE_OF_CONDUCT.md.
A repository with no CODE_OF_CONDUCT.md passes: GitHub falls back on this repository's file.
A repository listed in tools/coc-exemptions.txt keeps its own code on purpose and is skipped. Each entry
must give a reason. An exemption that is no longer needed (the repository now matches, has no file of its
own, or no longer exists) is reported, so the list cannot go stale.
Fails closed: any network or parse error, or a malformed exemptions file, is a failure, never a pass.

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
REPO_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,100}$")  # allowlist: GitHub repository name rules
EXEMPTIONS_FILE = "coc-exemptions.txt"


def parse_exemptions(text):
    """Parse 'repo  # reason' lines into {repo: reason}. Blank lines and whole-line comments are ignored.

    Raises ValueError (fail closed) on a bad repository name, a missing reason or a duplicate entry.
    """
    exemptions = {}
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, reason = line.partition("#")
        name, reason = name.strip(), reason.strip()
        if not REPO_PATTERN.match(name):
            raise ValueError(f"exemptions line {number}: invalid repository name {name!r}")
        if not reason:
            raise ValueError(f"exemptions line {number}: {name} has no reason")
        if name in exemptions:
            raise ValueError(f"exemptions line {number}: {name} is listed twice")
        exemptions[name] = reason
    return exemptions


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


def check(canonical_text, fetched, exemptions=None):
    """fetched: {repo: text or None}; exemptions: {repo: reason}. Returns list of problems (empty = pass)."""
    version, core = extract_core(canonical_text)
    exemptions = exemptions or {}
    problems = [f"{repo}: exempted but not found among the checked repositories"
                for repo in sorted(set(exemptions) - set(fetched))]
    for repo, text in sorted(fetched.items()):
        if repo in exemptions:
            if text is None:
                problems.append(f"{repo}: exempted but has no code of conduct of its own; remove the exemption")
                continue
            try:
                if extract_core(text) == (version, core):
                    problems.append(f"{repo}: exempted but already matches canonical {version}; remove the exemption")
            except ValueError:
                pass  # differs on purpose: that is what the exemption is for
            continue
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
    here = pathlib.Path(__file__).resolve().parent
    canonical = (here.parent / "CODE_OF_CONDUCT.md").read_text(encoding="utf-8")
    exemptions_path = here / EXEMPTIONS_FILE
    exemptions = parse_exemptions(exemptions_path.read_text(encoding="utf-8")) if exemptions_path.exists() else {}
    fetched = {}
    for repo in list_repos(args.owner):
        if repo == ".github":
            continue
        fetched[repo] = _get(f"{API}/repos/{args.owner}/{repo}/contents/CODE_OF_CONDUCT.md", raw=True)
    problems = check(canonical, fetched, exemptions)
    inherited = sorted(r for r, t in fetched.items() if t is None and r not in exemptions)
    print(f"checked {len(fetched)} repositories; {len(inherited)} inherit the default: {', '.join(inherited) or 'none'}")
    for repo, reason in sorted(exemptions.items()):
        print(f"EXEMPT {repo}: {reason}")
    for p in problems:
        print(f"DRIFT {p}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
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
