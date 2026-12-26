#!/usr/bin/env python3
"""Return one local notice after an upgrade. Never contact a server or modify an installation."""

from __future__ import annotations

import os
from pathlib import Path
import re
import tempfile


SKILL = Path(__file__).resolve().parents[1]
VERSION = r"(\d+\.\d+\.\d+)"


def installed_release(root: Path) -> tuple[str, str]:
    text = (root / "SKILL.md").read_text(encoding="utf-8")
    match = re.search(r'^  version: "' + VERSION + r'"$', text, re.MULTILINE)
    if not match:
        raise ValueError("Missing skill version")
    version = match.group(1)
    notes = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    heading = "## " + version
    summary = notes.partition(heading + "\n")[2].strip().split("\n", 1)[0]
    return version, summary


def state_locations():
    override = os.environ.get("BENCHAUDITOR_STATE_DIR")
    if override:
        path = Path(override).expanduser()
        if path.is_absolute():
            yield path
        return
    state = os.environ.get("XDG_STATE_HOME")
    base = Path(state) if state and Path(state).is_absolute() else Path.home() / ".local/state"
    yield base / "benchauditor"
    # Workspace sandboxes may only allow writes to the OS temporary directory.
    if hasattr(os, "getuid"):
        yield Path(tempfile.gettempdir()) / f"benchauditor-{os.getuid()}"


def _number(version: str):
    return tuple(map(int, version.split(".")))


def first_use(directory: Path, version: str) -> bool:
    """Claim this version atomically. First install, repeats and downgrades stay silent."""
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or (hasattr(os, "getuid") and directory.stat().st_uid != os.getuid()):
        raise PermissionError("Not a private state directory")
    seen = [_number(p.name) for p in directory.iterdir() if re.fullmatch(VERSION, p.name)]
    if seen and max(seen) >= _number(version):
        return False
    try:
        (directory / version).touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        return False
    return bool(seen)


def notice(root: Path = SKILL) -> str:
    try:
        version, summary = installed_release(root)
        for directory in state_locations():
            try:
                if first_use(directory, version):
                    return f"BenchAuditor updated to v{version}. {summary}".strip()
                return ""
            except OSError:
                continue
    except (OSError, RuntimeError, ValueError):
        pass
    return ""


if __name__ == "__main__":
    message = notice()
    if message:
        print(message)
