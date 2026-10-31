#!/usr/bin/env python3
"""Finish canonical Master verification + NASDAQ config restoration without Work.

Standard-library only. Read-only on the Masters. Does NOT train a model,
merge PRs, upload market data or checkpoints, or create encrypted backups.
Run on a trusted workstation that already holds the original Master ZIPs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from audit_preservation import SPECS, sha256_file
from restore_verified_configs import FILES, recover

BRANCH = "chore/source-migration-20261031"
REPO = Path(__file__).resolve().parents[1]
NAS_PREFIX = "NASDAQ_AI_MASTER_v1.8.0/project/"

def candidate_roots(extra: list[Path]) -> list[Path]:
    home = Path.home()
    paths = [*extra, home / "Downloads", home / "Desktop", home / "Documents"]
    results = []
    for item in paths:
        if item.is_dir() and item.resolve() not in results:
            results.append(item.resolve())
    return results

def discover(label: str, roots: list[Path]) -> Path | None:
    """Bounded filesystem discovery; validate *full* SHA, not filename alone."""
    spec = SPECS[label]
    prefix = Path(spec["filename"]).stem
    for folder in roots:
        for pattern in ("*.zip", "*/*.zip"):
            for candidate in sorted(folder.glob(pattern)):
                if (candidate.is_symlink() or not candidate.is_file()
                        or not candidate.name.startswith(prefix)
                        or candidate.stat().st_size != spec["size"]):
                    continue
                if sha256_file(candidate) == spec["sha256"]:
                    return candidate
    return None

def validate(label: str, original: Path) -> dict:
    """Require archive SHA and critical entries; NEVER extract raw market data."""
    spec = SPECS[label]
    original = original.expanduser().resolve(strict=True)
    if not original.is_file() or original.suffix.lower() != ".zip":
        raise ValueError(f"Missing ZIP original for {label}")
    if original.stat().st_size != spec["size"]:
        raise ValueError(f"Wrong canonical Master byte count for {label}")
    observed = sha256_file(original)
    if observed != spec["sha256"]:
        raise ValueError(f"Master SHA256 mismatch for {label}")
    with zipfile.ZipFile(original) as z:
        entries = z.infolist()
        names = [x.filename for x in entries]
        if len(names) != len(set(names)):
            raise ValueError(f"Duplicate entries in {label} ZIP")
        if set(spec["members"]) - set(names):
            raise ValueError(f"Missing critical {label} members")
        for item in entries:
            parts = item.filename.split("/")
            if (item.filename.startswith("/") or "\\" in item.filename
                    or any(p in (".", "..") for p in parts)
                    or stat.S_IFMT(item.external_attr >> 16) == stat.S_IFLNK):
                raise ValueError(f"Unsafe {label} ZIP member")
        count = len(entries)
    return {"status": "MASTER_SHA256_AND_REQUIRED_MEMBERS_VERIFIED",
            "expected_filename": spec["filename"],
            "size_bytes": spec["size"], "sha256": observed,
            "member_count": count, "source_paths_disclosed": False}

def git(args: list[str], *, cwd: Path = REPO) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, check=True,
                       stdout=subprocess.PIPE, text=True,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    return r.stdout.strip()

def assert_safe_git_branch(repo: Path) -> None:
    if git(["branch", "--show-current"], cwd=repo) != BRANCH:
        raise ValueError(f"Switch to existing {BRANCH} before --push")
    if git(["status", "--porcelain"], cwd=repo):
        raise ValueError("Git worktree must be clean before automatic commit/push")
    import re
    remote = git(["remote", "get-url", "origin"], cwd=repo)
    expected = r"(?:git@github[.]com:|https://github[.]com/|ssh://git@github[.]com/)javidsun/nazdaqAi(?:[.]git)?/?"
    if re.fullmatch(expected, remote) is None:
        raise ValueError("Origin is not the expected GitHub host and private NASDAQ repository")

def save_report(repo: Path, results: dict) -> Path:
    dest = repo / "docs/qa/MASTER_PRESERVATION_VERIFICATION.json"
    if dest.exists():
        raise ValueError("Existing preservation receipt; refusing overwrite")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")
    return dest

def finish(repo: Path, nasdaq: Path | None, rift: Path | None, *,
           push: bool = False) -> dict:
    repo = repo.resolve()
    if not (repo / "manifests/MASTER_RELEASES.json").is_file():
        raise ValueError("Run from the NASDAQ migration checkout")
    if push:
        assert_safe_git_branch(repo)
    found = {"NASDAQ": nasdaq, "RIFT": rift}
    if not any(found.values()):
        raise FileNotFoundError("No canonical Master found; supply --nasdaq/--rift paths")
    results = {"schema_version": "1.0",
               "generated_utc": datetime.now(timezone.utc).isoformat(),
               "scope": "PRESERVATION_ONLY_NO_MARKET_TRAINING",
               "masters": {}, "source_config_restored": False,
               "remote_push_completed": False, "independent_backup_completed": False}
    for label, path in found.items():
        results["masters"][label] = (validate(label, path) if path
                                     else {"status": "NOT_FOUND_NOT_VERIFIED"})
    if nasdaq:
        recover(nasdaq, repo)
        results["source_config_restored"] = True
    receipt = save_report(repo, results)
    if push:
        if not nasdaq:
            raise ValueError("--push requires original NASDAQ Master restoration")
        paths = ["legacy/" + rel for rel in FILES]
        paths += ["docs/qa/CONFIG_RESTORATION_RECEIPT.json",
                  str(receipt.relative_to(repo))]
        git(["add", "--", *paths], cwd=repo)
        staged = set(git(["diff", "--cached", "--name-only"], cwd=repo).splitlines())
        if staged != set(paths):
            raise ValueError(f"Unexpected staged files: {sorted(staged ^ set(paths))}")
        git(["commit", "-m", "fix: recover exact original NASDAQ config from verified canonical Master"],
            cwd=repo)
        git(["push", "origin", f"HEAD:refs/heads/{BRANCH}"], cwd=repo)
        results["remote_push_completed"] = True
        # Do not amend committed receipt to claim remote verification.
    return results

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--nasdaq", type=Path, help="Explicit original NASDAQ Master ZIP")
    p.add_argument("--rift", type=Path, help="Explicit original RIFT Master ZIP")
    p.add_argument("--search-root", type=Path, action="append", default=[])
    p.add_argument("--push", action="store_true",
                   help="Commit/push only 13 recovered configs and two SHA receipts")
    a = p.parse_args()
    roots = candidate_roots(a.search_root)
    nasdaq = a.nasdaq or discover("NASDAQ", roots)
    rift = a.rift or discover("RIFT", roots)
    result = finish(REPO, nasdaq, rift, push=a.push)
    print(json.dumps(result, indent=2, sort_keys=True))
    if a.push:
        print("Remote update attempted. GitHub CI MUST verify the 7 original tests.")

if __name__ == "__main__":
    main()
