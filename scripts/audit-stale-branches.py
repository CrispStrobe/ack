#!/usr/bin/env python3
"""Audit (and optionally prune) merged GitHub branches safely.

By default this script is read-only (dry-run). It queries GitHub via `gh`,
identifies branches whose head commit is already merged into `main` (or whose
pull request is already merged) while protecting default, release, stable,
gh-pages, and open-PR branches. Pass `--delete` explicitly to remove merged
branches.
"""

import argparse
import json
import re
import subprocess
import sys

PROTECTED_EXACT = {"main", "master", "default", "gh-pages"}
PROTECTED_PREFIXES = ("release-", "stable_", "evidence/")


def gh_json(args):
    out = subprocess.check_output(["gh", *args], text=True)
    return json.loads(out)


def list_branches(repo):
    out = subprocess.check_output(
        ["gh", "api", f"repos/{repo}/branches", "--paginate",
         "--jq", ".[] | {name: .name, sha: .commit.sha, protected: .protected}"],
        text=True,
    )
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def list_prs(repo):
    open_prs = gh_json(["pr", "list", "-R", repo, "--state", "open", "--limit", "200",
                        "--json", "headRefName,number"])
    merged_prs = gh_json(["pr", "list", "-R", repo, "--state", "merged", "--limit", "500",
                          "--json", "headRefName,headRefOid,number"])
    return open_prs, merged_prs


def is_protected(branch):
    name = branch["name"]
    if branch.get("protected") or name in PROTECTED_EXACT:
        return True
    if name.startswith(PROTECTED_PREFIXES):
        return True
    if re.match(r"^v\d+\.", name):
        return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="CrispStrobe/ack", help="owner/repo to audit")
    parser.add_argument("--delete", action="store_true",
                        help="Actually delete strictly-merged branches (default: dry-run)")
    parser.add_argument("--limit", type=int, default=0,
                        help="Maximum number of branches to delete (0 = no limit)")
    args = parser.parse_args()

    branches = list_branches(args.repo)
    open_prs, merged_prs = list_prs(args.repo)
    open_heads = {pr["headRefName"] for pr in open_prs}
    merged_by_head = {}
    for pr in merged_prs:
        merged_by_head.setdefault(pr["headRefName"], set()).add(pr.get("headRefOid"))

    protected = []
    open_pr_branches = []
    merged_exact = []
    other = []

    for b in branches:
        name = b["name"]
        sha = b["sha"]
        if is_protected(b):
            protected.append(name)
        elif name in open_heads:
            open_pr_branches.append(name)
        elif name in merged_by_head and sha in merged_by_head[name]:
            merged_exact.append(name)
        else:
            other.append(name)

    print(f"Repository: {args.repo}")
    print(f"Total remote branches: {len(branches)}")
    print(f"  Protected:              {len(protected)}")
    print(f"  Active open PRs:        {len(open_pr_branches)} ({', '.join(sorted(open_pr_branches)) or 'none'})")
    print(f"  Merged (exact PR head): {len(merged_exact)}")
    print(f"  Other / unmerged:       {len(other)}")

    if not args.delete:
        if merged_exact:
            print("\nSample merged branches eligible for pruning (first 25):")
            for name in sorted(merged_exact)[:25]:
                print(f"  {name}")
            if len(merged_exact) > 25:
                print(f"  ... and {len(merged_exact) - 25} more")
        print("\nDry-run only. Re-run with --delete to prune merged branches.")
        return 0

    targets = sorted(merged_exact)
    if args.limit > 0:
        targets = targets[:args.limit]
    deleted = 0
    for name in targets:
        res = subprocess.run(
            ["gh", "api", "-X", "DELETE", f"repos/{args.repo}/git/refs/heads/{name}"],
            capture_output=True, text=True,
        )
        if res.returncode != 0:
            print(f"FAILED to delete {name}: {res.stderr.strip()}", file=sys.stderr)
            return 1
        deleted += 1
        print(f"deleted {name}", flush=True)
    print(f"Deleted {deleted} merged branch(es).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
