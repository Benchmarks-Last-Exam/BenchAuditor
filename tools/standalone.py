#!/usr/bin/env python3
"""Check the shared skill and plugin entry points, then stage a standalone copy."""

import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
NAME = "benchauditor"


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def check_review_outputs(tracked):
    """Catch force-added outputs and renamed reports before packaging."""
    ignored = subprocess.check_output(
        ["git", "ls-files", "--cached", "--ignored", "--exclude-per-directory=.gitignore"], cwd=ROOT
    )
    check(not ignored, f"Remove ignored files from version control:\n{ignored.decode()}")
    examples = Path("skills") / NAME / "examples"
    tutorial = examples / "mini-bench/audit.json"
    demo = json.loads((ROOT / tutorial).read_text(encoding="utf-8"))
    check(demo.get("benchmark") == "Three fictional tasks", "Keep the tutorial fictional")
    for path in tracked:
        if path in (tutorial, examples / "sample-report.md"):
            continue  # check_docs.py verifies the sample against the tutorial.
        if path.suffix.lower() not in {".md", ".json", ".jsonl"} or (ROOT / path).is_symlink():
            continue
        text = (ROOT / path).read_text(encoding="utf-8-sig")
        report = "## 5. Task-Level Ledger" in text and "## 6. Audit Boundaries" in text
        audit = all(key in text for key in ('"task_id"', '"verdict"', '"finding_reviews"'))
        check(not (report or audit), f"Keep audit results outside BenchAuditor: {path}")


def stage(destination):
    market = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text(encoding="utf-8"))
    entry, = market["plugins"]
    check(entry["name"] == NAME and entry["source"] == {"source": "local", "path": "./"},
          "Codex marketplace must load the repository root")
    claude = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    plugin, = claude["plugins"]
    check(claude["name"] == market["name"] and plugin["name"] == NAME and plugin["source"] == "./",
          "Claude Code marketplace must load the same plugin from the repository root")
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    folder = Path("skills") / NAME
    skill = ROOT / folder
    # A second entry point can cause installers to select the wrong folder.
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    tracked = [Path(item.decode()) for item in files.split(b"\0") if item]
    check_review_outputs(tracked)
    check([p for p in tracked if p.name == "SKILL.md"] == [folder / "SKILL.md"],
          f"Expected a single skill at skills/{NAME}/SKILL.md")
    instructions = (skill / "SKILL.md").read_text(encoding="utf-8")
    version = manifest["version"]
    check(manifest["name"] == NAME and f"name: {NAME}\n" in instructions, "Skill and plugin name mismatch")
    check(re.fullmatch(r"\d+\.\d+\.\d+", version) and f'  version: "{version}"' in instructions,
          "Skill and plugin version mismatch")
    check((skill / "CHANGELOG.md").read_text(encoding="utf-8").startswith(f"# BenchAuditor changes\n\n## {version}\n\n"),
          "Include release notes for the installed version")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    check("unzip BenchAuditor.zip " in readme
          and f"codex plugin add {NAME}@{market['name']}" in readme
          and f"v{version}" not in readme, "Check the installation commands in the README")
    # Local builds and CI must pass the same bilingual checks before staging any files.
    subprocess.run([sys.executable, "-B", "-X", "utf8", str(ROOT / "tools/check_docs.py")],
                   cwd=ROOT, check=True)

    # Only package tracked files. A developer's local outputs must stay out of the ZIP.
    paths = [p.relative_to(folder) for p in tracked if p.is_relative_to(folder)]
    out = destination / NAME
    out.mkdir(parents=True, exist_ok=False)
    for rel in paths:
        check(not (skill / rel).is_symlink(), f"Cannot package a symlink: {rel}")
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_bytes((skill / rel).read_bytes())
    (out / "LICENSE").write_bytes((ROOT / "LICENSE").read_bytes())


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
