"""Shared input checks for BenchAuditor. No network access."""

from __future__ import annotations

import json
import math
import pathlib
import re


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key {key!r}")
        result[key] = value
    return result


def _finite(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Non-finite JSON number {value!r}")
    return number


def strict_json(text):
    return json.loads(text, object_pairs_hook=_unique, parse_float=_finite, parse_constant=_finite)


def parse_stage_json(text: str, *, finish_reason: str | None = None) -> dict:
    """Validate a host's final response. Never infer completion from a JSON fragment."""
    if finish_reason is not None and finish_reason not in ("stop", "end_turn", "completed"):
        raise ValueError(f"Incomplete or unknown stage termination: {finish_reason!r}")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Empty stage output")
    obj = strict_json(text.removeprefix("\ufeff"))
    if not isinstance(obj, dict) or not obj:
        raise ValueError("Expected a nonempty stage object")
    return obj


def trusted_dirs(paths):
    roots = []
    for path in paths:
        root = pathlib.Path(path).resolve(strict=True)
        if not root.is_dir():
            raise ValueError(f"Expected directory: {path}")
        roots.append(root)
    return tuple(roots)


def local_file(name, roots):
    name = name.replace("\\", "/")
    if pathlib.PureWindowsPath(name).anchor or ".." in pathlib.Path(name).parts or "://" in name:
        raise ValueError("Use a path relative to --evidence-root or an HTTP(S) URL")
    path = (roots[0] / name).resolve(strict=True)
    if not any(path.is_relative_to(root) for root in roots):
        raise ValueError("Outside trusted evidence directories")
    if not path.is_file():
        raise ValueError("Expected a regular file")
    return path


def reference_file(ref, roots, *, require_lines):
    if re.fullmatch(r"https?://[^/\s?#]+(?:[/?#]\S*)?", ref, re.I):
        return None
    match = re.fullmatch(r"(.+)[:#]L?(\d+)(?:-L?(\d+))?", ref)
    if not match:
        if require_lines:
            raise ValueError("Expected file:line, file:start-end or URL")
        return local_file(ref, roots)
    path = local_file(match[1], roots)
    start, end = int(match[2]), int(match[3] or match[2])
    if not 1 <= start <= end:
        raise ValueError("Invalid line range")
    with path.open("rb") as stream:
        for number, _ in enumerate(stream, 1):
            if number == end:
                return path
    raise ValueError("Line outside file")


def check_receipt(ref, task_id, roots, *, require_pass=True):
    """Check local evidence without guessing a pass threshold or fetching URLs."""
    path = reference_file(ref, roots, require_lines=False)
    if path is None:
        return "remote"
    with path.open("rb") as stream:
        raw = stream.read(1_000_001)
    if len(raw) > 1_000_000:
        return "large"
    if not raw.strip():
        raise ValueError("Empty receipt")
    if path.suffix.lower() == ".json":
        obj = strict_json(raw)
        if obj in (None, {}, [], "") or obj is False:
            raise ValueError("Empty or failed JSON receipt")
        if isinstance(obj, dict):
            if "task_id" in obj and str(obj["task_id"]) != task_id:
                raise ValueError("Receipt task_id differs from the ledger")
            if not require_pass:
                return "local"  # A wrongful deduction can have a failed receipt.
            for key in ("passed", "pass", "success", "resolved", "all_pass", "strict_pass"):
                if str(obj.get(key)).strip().lower() in ("false", "0", "fail", "failed", "no"):
                    raise ValueError(f"Receipt records {key}=false")
    return "local"
