"""The bundled official Obsidian Connector skills and the plugin/marketplace manifests."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
SKILLS = PLUGIN / "skills"
LOCK = json.loads((PLUGIN / "vendor" / "obsidian-skills.lock.json").read_text(encoding="utf-8"))
OWN_SKILLS = {"obsidian", "setup"}
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def frontmatter(path: Path) -> dict[str, str]:
    m = FRONTMATTER.match(path.read_text(encoding="utf-8"))
    assert m, f"{path} has no frontmatter"
    out = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(":")
        out[key.strip()] = value.strip()
    return out


def test_lock_pins_official_release():
    assert LOCK["upstream"] == "https://github.com/obsidianmd/obsidian-skills"
    assert re.fullmatch(r"[0-9a-f]{40}", LOCK["commit"]) and LOCK["tag"] == LOCK["version"]
    assert LOCK["license"] == "MIT"
    license_text = (ROOT / LOCK["license_file"]).read_text(encoding="utf-8")
    assert license_text.startswith("MIT License") and "Steph Ango" in license_text
    assert set(LOCK["skills"]) == {"obsidian-markdown", "obsidian-bases", "json-canvas", "obsidian-cli",
                                   "obsidian-headless", "defuddle", "knap"}


def test_vendored_files_are_byte_identical_to_the_pin():
    on_disk = {p.relative_to(SKILLS).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
               for name in LOCK["skills"] for p in (SKILLS / name).rglob("*") if p.is_file()}
    assert on_disk == LOCK["files"], "vendored skills differ from the lock; re-run scripts/sync_obsidian_skills.py"


@pytest.mark.parametrize("folder", sorted(p.name for p in SKILLS.iterdir() if p.is_dir()))
def test_every_skill_has_valid_frontmatter(folder):
    fm = frontmatter(SKILLS / folder / "SKILL.md")
    assert fm.get("name") == folder, "Agent Skills spec: name must match the folder"
    assert len(fm.get("description", "")) > 20
    assert folder in OWN_SKILLS or folder in LOCK["skills"]


def test_manifests_agree_and_point_to_real_files():
    claude = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    codex = json.loads((PLUGIN / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    agents = json.loads((ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
    entry = market["plugins"][0]
    assert claude["name"] == codex["name"] == entry["name"] == agents["plugins"][0]["name"] == "obsidian"
    assert claude["version"] == codex["version"] == entry["version"]
    assert (ROOT / entry["source"]).resolve() == PLUGIN.resolve()
    assert (ROOT / agents["plugins"][0]["source"]["path"]).resolve() == PLUGIN.resolve()
    for manifest in (claude, codex):
        assert (PLUGIN / manifest["mcpServers"]).is_file()
    assert (PLUGIN / codex["skills"]).is_dir()
    assert (PLUGIN / codex["extensions"]["com.openai"]["onboardingSkill"]).is_file()
    mcp = json.loads((PLUGIN / ".mcp.json").read_text(encoding="utf-8"))
    assert "obsidian" in mcp["mcpServers"]


def _fake_upstream(tmp_path: Path, tag: str) -> Path:
    repo = tmp_path / "upstream"
    skill = repo / "plugins" / "obsidian" / "skills" / "obsidian-markdown"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_bytes(b"---\nname: obsidian-markdown\ndescription: test skill\n---\nBody\n")
    (repo / "plugins" / "obsidian" / "plugin.json").write_text(json.dumps({"version": tag}), encoding="utf-8")
    (repo / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    run = {"cwd": repo, "check": True, "capture_output": True}
    subprocess.run(["git", "init", "-q"], **run)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A"], **run)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"], **run)
    subprocess.run(["git", "tag", tag], **run)
    return repo


def test_sync_script_reproduces_lock_and_keeps_own_skills(tmp_path):
    upstream = _fake_upstream(tmp_path, "9.9.9")
    plugin = tmp_path / "plugin"
    (plugin / "skills" / "obsidian").mkdir(parents=True)
    (plugin / "skills" / "obsidian" / "SKILL.md").write_text("ours", encoding="utf-8")
    script = ROOT / "scripts" / "sync_obsidian_skills.py"
    cmd = [sys.executable, str(script), str(upstream), "--tag", "9.9.9", "--plugin-dir", str(plugin)]
    subprocess.run(cmd, check=True, capture_output=True)
    lock = json.loads((plugin / "vendor" / "obsidian-skills.lock.json").read_text(encoding="utf-8"))
    assert lock["skills"] == ["obsidian-markdown"] and lock["tag"] == "9.9.9"
    assert (plugin / "skills" / "obsidian" / "SKILL.md").read_text(encoding="utf-8") == "ours"
    first = (plugin / "vendor" / "obsidian-skills.lock.json").read_bytes()
    subprocess.run(cmd, check=True, capture_output=True)
    assert (plugin / "vendor" / "obsidian-skills.lock.json").read_bytes() == first


def test_sync_script_refuses_wrong_tag_or_dirty_checkout(tmp_path):
    upstream = _fake_upstream(tmp_path, "1.0.0")
    script = ROOT / "scripts" / "sync_obsidian_skills.py"
    plugin = tmp_path / "plugin"
    bad = subprocess.run([sys.executable, str(script), str(upstream), "--tag", "2.0.0", "--plugin-dir", str(plugin)],
                         capture_output=True, encoding="utf-8")
    assert bad.returncode == 2 and "not found" in bad.stderr
    (upstream / "LICENSE").write_text("tampered", encoding="utf-8")
    dirty = subprocess.run([sys.executable, str(script), str(upstream), "--tag", "1.0.0", "--plugin-dir", str(plugin)],
                           capture_output=True, encoding="utf-8")
    assert dirty.returncode == 2 and "local changes" in dirty.stderr
    assert not plugin.exists()


@pytest.mark.skipif(shutil.which("claude") is None, reason="Claude Code CLI not installed")
def test_claude_cli_validates_plugin_and_marketplace():
    for target in (PLUGIN, ROOT):
        out = subprocess.run(["claude", "plugin", "validate", str(target)], capture_output=True, encoding="utf-8")
        assert out.returncode == 0, out.stdout + out.stderr
