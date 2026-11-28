"""Vendor Obsidian's official Connector skills (obsidianmd/obsidian-skills) into plugin/skills/.

Usage:  python scripts/sync_obsidian_skills.py <obsidian-skills-checkout> [--tag 1.2.3]

The checkout must be at the given release tag; the script refuses anything else. Skills are
copied byte for byte (never edited here) and every file's sha256 is recorded in
plugin/vendor/obsidian-skills.lock.json, which tests/test_connector_bundle.py verifies.
Updating later: clone the new tag and run this with --tag <new>.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM_SKILLS = Path("plugins") / "obsidian" / "skills"
REPO = "https://github.com/obsidianmd/obsidian-skills"


def git(checkout: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(checkout), *args], capture_output=True, encoding="utf-8",
                          check=True).stdout.strip()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--tag", default="1.2.3")
    parser.add_argument("--plugin-dir", type=Path, default=ROOT / "plugin",
                        help="plugin folder to update (default: this repo's plugin/)")
    args = parser.parse_args(argv)
    checkout = args.checkout.resolve()
    dest = args.plugin_dir / "skills"
    vendor = args.plugin_dir / "vendor"
    lock_path = vendor / "obsidian-skills.lock.json"

    try:
        tag_commit = git(checkout, "rev-list", "-n1", args.tag)
    except subprocess.CalledProcessError:
        print(f"error: tag {args.tag!r} not found in {checkout}", file=sys.stderr)
        return 2
    head = git(checkout, "rev-parse", "HEAD")
    if head != tag_commit:
        print(f"error: checkout is at {head[:7]}, not tag {args.tag} ({tag_commit[:7]}). "
              f"Run: git -C {checkout} checkout {args.tag}", file=sys.stderr)
        return 2
    if git(checkout, "status", "--porcelain"):
        print("error: checkout has local changes; use a clean clone", file=sys.stderr)
        return 2

    src_root = checkout / UPSTREAM_SKILLS
    skills = sorted(p.name for p in src_root.iterdir() if (p / "SKILL.md").is_file())
    previous = json.loads(lock_path.read_text(encoding="utf-8"))["skills"] if lock_path.exists() else []
    for name in set(previous) | set(skills):  # replace vendored folders only, never our own skills
        target = dest / name
        if target.exists():
            shutil.rmtree(target)
    files: dict[str, str] = {}
    for name in skills:
        shutil.copytree(src_root / name, dest / name)
        for path in sorted((dest / name).rglob("*")):
            if path.is_file():
                files[path.relative_to(dest).as_posix()] = sha256(path)

    vendor.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(checkout / "LICENSE", vendor / "LICENSE-obsidian-skills")
    manifest = json.loads((checkout / "plugins" / "obsidian" / "plugin.json").read_text(encoding="utf-8"))
    lock = {
        "upstream": REPO,
        "tag": args.tag,
        "commit": tag_commit,
        "version": manifest.get("version"),
        "license": "MIT",
        "license_file": "plugin/vendor/LICENSE-obsidian-skills",
        "source_path": UPSTREAM_SKILLS.as_posix(),
        "skills": skills,
        "files": files,
    }
    lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(f"vendored {len(skills)} skills ({len(files)} files) from {args.tag} ({tag_commit[:7]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
