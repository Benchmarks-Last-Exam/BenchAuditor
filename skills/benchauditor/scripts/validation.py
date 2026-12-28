"""Shared input checks for BenchAuditor. No network access."""

from __future__ import annotations

import csv
import io
import json
import math
import pathlib
import re
from typing import Any

PASS_FLAG_KEYS = ("passed", "pass", "success", "is_passed", "resolved", "all_pass", "strict_pass")
TASK_ID_KEYS = ("task_id", "task_name", "taskid", "task", "instance_id", "problem_id", "question_id")
NESTED_RECEIPT_SECTIONS = ("verifier", "summary", "result", "task", "evaluation", "value")
_FAIL_STRINGS = frozenset(("false", "0", "fail", "failed", "no"))
_PASS_STRINGS = frozenset(("true", "1", "pass", "passed", "yes"))
_REF_LINES_RE = re.compile(r"^(.+)[:#]L?(\d+)(?:-L?(\d+))?$")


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


def parse_ref_lines(ref: str) -> tuple[str, int | None, int | None]:
    match = _REF_LINES_RE.fullmatch(ref)
    if not match:
        return ref, None, None
    start = int(match[2])
    end = int(match[3] or match[2])
    return match[1], start, end


def reference_file(ref, roots, *, require_lines):
    if re.fullmatch(r"https?://[^/\s?#]+(?:[/?#]\S*)?", ref, re.I):
        return None
    base, start, end = parse_ref_lines(ref)
    if start is None or end is None:
        if require_lines:
            raise ValueError("Expected file:line, file:start-end or URL")
        return local_file(ref, roots)
    path = local_file(base, roots)
    if not 1 <= start <= end:
        raise ValueError("Invalid line range")
    with path.open("rb") as stream:
        for number, _ in enumerate(stream, 1):
            if number == end:
                return path
    raise ValueError("Line outside file")


def extract_task_id(val: Any) -> str | None:
    """Extract a canonical task ID string from a flat string or structured dict (e.g. Harbor task_id object)."""
    if isinstance(val, str):
        s = val.strip()
        return s or None
    if isinstance(val, dict):
        for key in ("name", "task_id", "task_name", "key", "id", "instance_id", "problem_id", "question_id"):
            sub = val.get(key)
            if isinstance(sub, str) and sub.strip():
                return sub.strip()
        raw_path = val.get("path")
        if isinstance(raw_path, str) and raw_path.strip():
            norm = raw_path.strip().replace("\\", "/").rstrip("/")
            name = pathlib.PurePosixPath(norm).name
            if name and name not in (".", "..", "/"):
                return name
    return None


def parse_pass_bool(val: Any) -> bool | None:
    if val is None or val == "":
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val) if val in (0, 1, 0.0, 1.0) else None
    s = str(val).strip().lower()
    if s in _PASS_STRINGS:
        return True
    if s in _FAIL_STRINGS:
        return False
    return None


def explicit_pass_flag(obj: dict[str, Any]) -> tuple[str, bool] | None:
    """Return the first explicit pass/fail flag from top-level or standard nested receipt sections."""
    sources = [obj] + [obj[k] for k in NESTED_RECEIPT_SECTIONS if isinstance(obj.get(k), dict)]
    first_pass: tuple[str, bool] | None = None
    for src in sources:
        for key in PASS_FLAG_KEYS:
            if key not in src:
                continue
            flag = parse_pass_bool(src.get(key))
            if flag is False:
                return (key, False)
            if flag is True and first_pass is None:
                first_pass = (key, True)
        outcome = str(src.get("outcome", "")).strip().upper()
        if outcome in ("FAILED", "FAIL"):
            return ("outcome", False)
        if outcome in ("SUCCEEDED", "PASSED", "PASS", "SUCCESS") and first_pass is None:
            first_pass = ("outcome", True)
    return first_pass


def _check_dict_receipt(obj: dict[str, Any], task_id: str, *, require_pass: bool, allow_id_key: bool = False) -> None:
    # Identity check: verify explicit task_id (supporting Harbor dict objects) or fallback task keys
    if "task_id" in obj and obj["task_id"] is not None:
        extracted = extract_task_id(obj["task_id"])
        if extracted != task_id:
            raise ValueError("Receipt task_id differs from the ledger")
    else:
        keys = (*TASK_ID_KEYS[1:], "id") if allow_id_key else TASK_ID_KEYS[1:]
        for key in keys:
            if key in obj and obj[key] not in (None, ""):
                extracted = extract_task_id(obj[key])
                if extracted is not None and extracted != task_id:
                    raise ValueError(f"Receipt {key} differs from the ledger")
                break
    if not require_pass:
        return
    flag_info = explicit_pass_flag(obj)
    if flag_info is not None and flag_info[1] is False:
        raise ValueError(f"Receipt records {flag_info[0]}=false")


def _check_jsonl_receipt(path: pathlib.Path, task_id: str, start: int | None, end: int | None, *, require_pass: bool) -> str:
    if start is not None and end is not None:
        matched_lines: list[str] = []
        with path.open("rb") as stream:
            for lineno, raw_line in enumerate(stream, 1):
                if lineno < start:
                    continue
                if lineno > end:
                    break
                if len(raw_line) > 1_000_000:
                    return "large"
                text = raw_line.decode("utf-8-sig" if lineno == 1 else "utf-8", errors="replace").strip()
                if text:
                    matched_lines.append(text)
        if not matched_lines:
            raise ValueError("Empty receipt")
        for line_text in matched_lines:
            obj = strict_json(line_text)
            if not isinstance(obj, dict) or not obj:
                raise ValueError("Empty or failed JSONL receipt")
            _check_dict_receipt(obj, task_id, require_pass=require_pass, allow_id_key=True)
        return "local"

    with path.open("rb") as stream:
        raw = stream.read(1_000_001)
    if len(raw) > 1_000_000:
        return "large"
    if not raw.strip():
        raise ValueError("Empty receipt")
    rows: list[dict[str, Any]] = []
    for raw_line in raw.decode("utf-8-sig", errors="replace").splitlines():
        s = raw_line.strip()
        if not s:
            continue
        obj = strict_json(s)
        if isinstance(obj, dict) and obj:
            rows.append(obj)
    if not rows:
        raise ValueError("Empty or failed JSONL receipt")
    matching = []
    has_task_key = False
    for row in rows:
        rtid = None
        for k in (*TASK_ID_KEYS, "id"):
            if row.get(k) not in (None, ""):
                rtid = extract_task_id(row[k])
                if rtid is not None:
                    has_task_key = True
                    break
        if rtid == task_id or rtid is None:
            matching.append(row)
    if has_task_key and not matching:
        raise ValueError("Receipt task_id differs from the ledger")
    if require_pass and matching:
        flags = [explicit_pass_flag(r) for r in matching]
        if all(f is not None and f[1] is False for f in flags):
            raise ValueError(f"Receipt records {flags[0][0]}=false")
    return "local"


def _check_csv_receipt(path: pathlib.Path, task_id: str, start: int | None, end: int | None, *, require_pass: bool) -> str:
    with path.open("rb") as stream:
        raw = stream.read(1_000_001)
    if len(raw) > 1_000_000:
        return "large"
    if not raw.strip():
        raise ValueError("Empty receipt")
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    cols = reader.fieldnames or []
    if not cols:
        raise ValueError("Empty receipt")
    rows_with_lines: list[tuple[int, int, dict[str, str]]] = []
    prev_end = 1
    for raw_row in reader:
        cur_end = reader.line_num
        row_start = prev_end + 1
        prev_end = cur_end
        norm_row = {k.lower().strip(): (v or "").strip() for k, v in raw_row.items() if k is not None}
        rows_with_lines.append((row_start, cur_end, norm_row))
    if not rows_with_lines:
        raise ValueError("Empty receipt")

    def _validate_csv_row(row: dict[str, str]) -> tuple[str | None, tuple[str, bool] | None]:
        rtid = None
        for k in (*TASK_ID_KEYS, "id"):
            if k in row and row[k]:
                rtid = row[k]
                break
        flag_info = None
        for k in PASS_FLAG_KEYS:
            if k in row and row[k] != "":
                flag = parse_pass_bool(row[k])
                if flag is False:
                    flag_info = (k, False)
                    break
                if flag is True and flag_info is None:
                    flag_info = (k, True)
        return rtid, flag_info

    if start is not None and end is not None:
        selected = [r for rs, re_, r in rows_with_lines if rs <= end and re_ >= start]
        if not selected:
            raise ValueError("Receipt line does not reference a CSV data row")
        for row in selected:
            rtid, flag_info = _validate_csv_row(row)
            if rtid is not None and rtid != task_id:
                raise ValueError("Receipt task_id differs from the ledger")
            if require_pass and flag_info is not None and flag_info[1] is False:
                raise ValueError(f"Receipt records {flag_info[0]}=false")
        return "local"

    matched_flags: list[tuple[str, bool] | None] = []
    has_task_col = False
    for _, _, row in rows_with_lines:
        rtid, flag_info = _validate_csv_row(row)
        if rtid is not None:
            has_task_col = True
        if rtid == task_id or rtid is None:
            matched_flags.append(flag_info)
    if has_task_col and not matched_flags:
        raise ValueError("Receipt task_id differs from the ledger")
    if require_pass and matched_flags and all(f is not None and f[1] is False for f in matched_flags):
        raise ValueError(f"Receipt records {matched_flags[0][0]}=false")
    return "local"


def check_receipt(ref, task_id, roots, *, require_pass=True):
    """Check local evidence without guessing a pass threshold or fetching URLs."""
    path = reference_file(ref, roots, require_lines=False)
    if path is None:
        return "remote"
    _, start, end = parse_ref_lines(ref)
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        return _check_jsonl_receipt(path, task_id, start, end, require_pass=require_pass)
    if suffix == ".csv":
        return _check_csv_receipt(path, task_id, start, end, require_pass=require_pass)
    with path.open("rb") as stream:
        raw = stream.read(1_000_001)
    if len(raw) > 1_000_000:
        return "large"
    if not raw.strip():
        raise ValueError("Empty receipt")
    if suffix == ".json":
        obj = strict_json(raw)
        if obj in (None, {}, [], "") or obj is False:
            raise ValueError("Empty or failed JSON receipt")
        if isinstance(obj, dict):
            _check_dict_receipt(obj, task_id, require_pass=require_pass, allow_id_key=False)
    return "local"
