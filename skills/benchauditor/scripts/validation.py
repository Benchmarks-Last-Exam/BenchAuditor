"""Shared input checks for BenchAuditor. No network access."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import pathlib
import re
import sys
from typing import Any

PASS_FLAG_KEYS = ("passed", "pass", "success", "is_passed", "resolved", "all_pass", "strict_pass")
SCORE_KEYS = ("reward", "score", "final_score", "metric", "final_reward")
TASK_ID_KEYS = ("task_id", "task_name", "taskid", "task", "instance_id", "problem_id", "question_id")
NESTED_RECEIPT_SECTIONS = ("verifier", "summary", "result", "task", "evaluation", "value", "verifier_result")
EXPLICIT_TASK_SECTIONS = ("meta", "metadata", "config", *NESTED_RECEIPT_SECTIONS)
TRIAL_RECEIPT_NAMES = (
    "reward.json", "grade.json", "reward.txt", "result.txt",
    "run_meta.json",
    "provenance.json",
    "verifier-result.json",
    "harbor-trial-result.json",
    "native-results.json",
    "verifier.json",
    "eval_result.json",
    "scores.json",
    "results.json",
    "result.json",
    "summary.json",
)
STATUS_KEYS = ("outcome", "status", "state", "result_status")
_FAIL_STRINGS = frozenset(("false", "0", "fail", "failed", "no"))
_PASS_STRINGS = frozenset(("true", "1", "pass", "passed", "yes"))
# A graded answer can legitimately fail or time out. Only explicit non-grading
# statuses override a recorded score or pass flag.
_UNGRADED_STATUS_TOKENS = frozenset(("HARNESS_FAILURE", "INFRA_FAILURE", "UNGRADED", "SKIPPED"))
_FAIL_STATUS_TOKENS = _UNGRADED_STATUS_TOKENS | frozenset((
    "FAILED", "FAIL", "ERROR", "ERRORED",
    "TIMEOUT", "TIMED_OUT", "CRASHED", "ABORTED", "CANCELLED", "CANCELED",
))
_PASS_STATUS_TOKENS = frozenset(("SUCCEEDED", "PASSED", "PASS", "SUCCESS"))
_GRADED_OUTCOME_TOKENS = frozenset(("SUCCEEDED", "PASSED", "PASS", "SUCCESS", "FAILED", "FAIL"))
_REF_LINES_RE = re.compile(r"^(.+)[:#]L?(\d+)(?:-L?(\d+))?$")


def raise_csv_field_limit() -> None:
    """Allow large submission or trajectory cells in CSV files across POSIX and Windows."""
    limit = min(sys.maxsize, 1 << 30)
    while limit > csv.field_size_limit():
        try:
            csv.field_size_limit(limit)
            return
        except OverflowError:
            limit //= 10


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


def scan_root_id(path: pathlib.Path) -> str:
    """Distinguish scan directories without writing local absolute paths to summaries."""
    return hashlib.sha256(os.fsencode(os.path.normcase(path.resolve()))).hexdigest()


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


def extract_explicit_task_id(val: Any) -> str | None:
    """Extract a task ID from an explicitly requested field (string, structured dict, or non-bool int)."""
    tid = extract_task_id(val)
    if tid:
        return tid
    if isinstance(val, int) and not isinstance(val, bool):
        return str(val)
    return None


def extract_explicit_key_from_dict(data: dict[str, Any], key: str) -> str | None:
    """Extract a task ID from an explicit key at top-level or inside standard nested receipt sections."""
    if not isinstance(data, dict):
        return None
    if key in data:
        tid = extract_explicit_task_id(data[key])
        if tid:
            return tid
    for section_key in EXPLICIT_TASK_SECTIONS:
        sec = data.get(section_key)
        if isinstance(sec, dict) and key in sec:
            tid = extract_explicit_task_id(sec[key])
            if tid:
                return tid
    return None


def _dict_row_task_id(
    obj: dict[str, Any],
    explicit_task_col: str | None = None,
    *,
    allow_id_key: bool = False,
) -> tuple[str | None, str | None]:
    """Return (key_name, extracted_tid) for receipt identity checks."""
    if explicit_task_col:
        extracted = extract_explicit_key_from_dict(obj, explicit_task_col)
        if extracted is not None:
            return explicit_task_col, extracted
        if explicit_task_col in obj:
            return explicit_task_col, None
        for section_key in EXPLICIT_TASK_SECTIONS:
            sec = obj.get(section_key)
            if isinstance(sec, dict) and explicit_task_col in sec:
                return explicit_task_col, None
    if "task_id" in obj and obj["task_id"] is not None:
        return "task_id", extract_task_id(obj["task_id"])
    keys = (*TASK_ID_KEYS[1:], "id") if allow_id_key else TASK_ID_KEYS[1:]
    for key in keys:
        if key in obj and obj[key] not in (None, ""):
            extracted = extract_task_id(obj[key])
            if extracted is not None:
                return key, extracted
    return None, None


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


def parse_finite_float(val: Any) -> float | None:
    if val is None or val == "" or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        try:
            num = float(val)
        except OverflowError:
            return None
        return num if math.isfinite(num) else None
    try:
        num = float(str(val).strip())
        return num if math.isfinite(num) else None
    except (ValueError, OverflowError):
        return None


def extract_score(data: Any, depth: int = 0) -> float | None:
    """Extract a finite numeric score from standard top-level or nested receipt sections."""
    if not isinstance(data, dict):
        return parse_finite_float(data)
    if depth < 4:
        for key in (*SCORE_KEYS, "overall", "metrics", "rewards", *NESTED_RECEIPT_SECTIONS):
            if key in data:
                val = extract_score(data[key], depth + 1)
                if val is not None:
                    return val
    return None


def _receipt_sources(obj: dict[str, Any]) -> list[dict[str, Any]]:
    return [obj] + [obj[k] for k in NESTED_RECEIPT_SECTIONS if isinstance(obj.get(k), dict)]


def explicit_pass_flag(obj: dict[str, Any]) -> tuple[str, bool] | None:
    """Return the first explicit grading pass/fail flag from top-level or standard nested receipt sections."""
    sources = _receipt_sources(obj)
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
        raw_out = src.get("outcome")
        if isinstance(raw_out, str):
            tok = raw_out.strip().upper()
            if tok in ("FAILED", "FAIL"):
                return ("outcome", False)
            if tok in _PASS_STATUS_TOKENS and first_pass is None:
                first_pass = ("outcome", True)
    return first_pass


def execution_failure_status(obj: dict[str, Any], *, ungraded_only: bool = False) -> tuple[str, str] | None:
    """Find a failure status, optionally restricting the search to ungraded attempts."""
    tokens = _UNGRADED_STATUS_TOKENS if ungraded_only else _FAIL_STATUS_TOKENS
    for src in _receipt_sources(obj):
        if not ungraded_only and "errored" in src and parse_pass_bool(src.get("errored")) is True:
            return ("errored", "true")
        for skey in STATUS_KEYS:
            raw_status = src.get(skey)
            if not isinstance(raw_status, str):
                continue
            tok = raw_status.strip().upper()
            if tok in tokens:
                return (skey, raw_status.strip())
    return None


def has_grading_signal(obj: dict[str, Any]) -> bool:
    """Exclude placeholder grades from attempts that did not reach grading."""
    if execution_failure_status(obj, ungraded_only=True):
        return False
    return extract_score(obj) is not None or explicit_pass_flag(obj) is not None


def _check_dict_receipt(
    obj: dict[str, Any],
    task_id: str,
    *,
    require_pass: bool,
    require_graded: bool = False,
    pass_threshold: float | None = None,
    allow_id_key: bool = False,
    explicit_task_col: str | None = None,
) -> None:
    # Identity check: prefer explicit --task-col when present, else standard task_id / TASK_ID_KEYS
    id_key, extracted = _dict_row_task_id(obj, explicit_task_col, allow_id_key=allow_id_key)
    if id_key is not None and extracted != task_id:
        raise ValueError(f"Receipt {id_key} differs from the ledger")
    score = extract_score(obj)
    flag_info = explicit_pass_flag(obj)
    fail_status = execution_failure_status(obj)
    if require_graded and not has_grading_signal(obj):
        if fail_status is not None:
            raise ValueError(f"Receipt is ungraded ({fail_status[0]}={fail_status[1]})")
        raise ValueError("Receipt has no graded attempt with a score or pass flag")
    if not require_pass:
        return
    if flag_info is not None and flag_info[1] is False:
        raise ValueError(f"Receipt records {flag_info[0]}=false")
    if fail_status is not None:
        raise ValueError(f"Receipt records {fail_status[0]}={fail_status[1]}")
    if pass_threshold is not None and score is not None and score < pass_threshold:
        raise ValueError(f"Receipt score {score} is below pass threshold {pass_threshold}")


def _check_jsonl_receipt(
    path: pathlib.Path,
    task_id: str,
    start: int | None,
    end: int | None,
    *,
    require_pass: bool,
    require_graded: bool = False,
    pass_threshold: float | None = None,
    explicit_task_col: str | None = None,
) -> str:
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
            _check_dict_receipt(
                obj,
                task_id,
                require_pass=require_pass,
                require_graded=require_graded,
                pass_threshold=pass_threshold,
                allow_id_key=True,
                explicit_task_col=explicit_task_col,
            )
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
        id_key, rtid = _dict_row_task_id(row, explicit_task_col, allow_id_key=True)
        if id_key is not None:
            has_task_key = True
        if rtid == task_id or id_key is None:
            matching.append(row)
    if has_task_key and not matching:
        raise ValueError("Receipt task_id differs from the ledger")
    graded_rows = [r for r in matching if has_grading_signal(r)]
    if require_graded and not graded_rows:
        raise ValueError("Receipt has no graded attempt with a score or pass flag")
    if require_pass and matching:
        eval_rows = graded_rows or matching
        fail_reasons: list[str] = []
        for r in eval_rows:
            f = explicit_pass_flag(r)
            fs = execution_failure_status(r)
            sc = extract_score(r)
            if f is not None and f[1] is False:
                fail_reasons.append(f"Receipt records {f[0]}=false")
            elif fs is not None:
                fail_reasons.append(f"Receipt records {fs[0]}={fs[1]}")
            elif pass_threshold is not None and sc is not None and sc < pass_threshold:
                fail_reasons.append(f"Receipt score {sc} is below pass threshold {pass_threshold}")
            else:
                fail_reasons.append("")
        if fail_reasons and all(fail_reasons):
            raise ValueError(fail_reasons[0])
    return "local"


def _check_csv_receipt(
    path: pathlib.Path,
    task_id: str,
    start: int | None,
    end: int | None,
    *,
    require_pass: bool,
    require_graded: bool = False,
    pass_threshold: float | None = None,
    explicit_task_col: str | None = None,
) -> str:
    with path.open("rb") as stream:
        raw = stream.read(1_000_001)
    if len(raw) > 1_000_000:
        return "large"
    if not raw.strip():
        raise ValueError("Empty receipt")
    raise_csv_field_limit()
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

    explicit_csv_key = explicit_task_col.lower().strip() if explicit_task_col else None

    def _validate_csv_row(row: dict[str, str]) -> tuple[str | None, tuple[str, bool] | None, float | None, bool]:
        rtid = None
        if explicit_csv_key and explicit_csv_key in row:
            rtid = row[explicit_csv_key]
        else:
            for k in (*TASK_ID_KEYS, "id"):
                if k in row and row[k]:
                    rtid = row[k]
                    break
        ungraded = execution_failure_status(row, ungraded_only=True)
        if ungraded:
            return rtid, (ungraded[0], False), None, False
        flag_info = None
        graded = False
        for k in PASS_FLAG_KEYS:
            if k in row and row[k] != "":
                flag = parse_pass_bool(row[k])
                if flag is not None:
                    graded = True
                if flag is False:
                    flag_info = (k, False)
                    break
                if flag is True and flag_info is None:
                    flag_info = (k, True)
        if flag_info is None or flag_info[1] is True:
            if "errored" in row and parse_pass_bool(row["errored"]) is True:
                flag_info = ("errored", False)
            else:
                for skey in STATUS_KEYS:
                    tok = row.get(skey, "").strip().upper()
                    if not tok:
                        continue
                    if skey == "outcome" and tok in _GRADED_OUTCOME_TOKENS:
                        graded = True
                    if tok in _FAIL_STATUS_TOKENS:
                        flag_info = (skey, False)
                        break
                    if tok in _PASS_STATUS_TOKENS and flag_info is None:
                        flag_info = (skey, True)
        score = None
        for k in SCORE_KEYS:
            if k in row and row[k] != "":
                score = parse_finite_float(row[k])
                if score is not None:
                    graded = True
                    break
        return rtid, flag_info, score, graded

    if start is not None and end is not None:
        selected = [r for rs, re_, r in rows_with_lines if rs <= end and re_ >= start]
        if not selected:
            raise ValueError("Receipt line does not reference a CSV data row")
        for row in selected:
            rtid, flag_info, score, graded = _validate_csv_row(row)
            if rtid is not None and rtid != task_id:
                raise ValueError("Receipt task_id differs from the ledger")
            if require_graded and not graded:
                raise ValueError("Receipt has no graded attempt with a score or pass flag")
            if require_pass:
                if flag_info is not None and flag_info[1] is False:
                    raise ValueError(f"Receipt records {flag_info[0]}=false")
                if pass_threshold is not None and score is not None and score < pass_threshold:
                    raise ValueError(f"Receipt score {score} is below pass threshold {pass_threshold}")
        return "local"

    matched_rows: list[tuple[tuple[str, bool] | None, float | None, bool]] = []
    has_task_col = False
    for _, _, row in rows_with_lines:
        rtid, flag_info, score, graded = _validate_csv_row(row)
        if rtid is not None:
            has_task_col = True
        if rtid == task_id or rtid is None:
            matched_rows.append((flag_info, score, graded))
    if has_task_col and not matched_rows:
        raise ValueError("Receipt task_id differs from the ledger")
    graded_rows = [m for m in matched_rows if m[2]]
    if require_graded and not graded_rows:
        raise ValueError("Receipt has no graded attempt with a score or pass flag")
    if require_pass and matched_rows:
        eval_rows = graded_rows or matched_rows
        fail_reasons: list[str] = []
        for flag_info, score, _ in eval_rows:
            if flag_info is not None and flag_info[1] is False:
                fail_reasons.append(f"Receipt records {flag_info[0]}=false")
            elif pass_threshold is not None and score is not None and score < pass_threshold:
                fail_reasons.append(f"Receipt score {score} is below pass threshold {pass_threshold}")
            else:
                fail_reasons.append("")
        if fail_reasons and all(fail_reasons):
            raise ValueError(fail_reasons[0])
    return "local"


def _check_trial_siblings(path, task_id, roots, explicit_task_col):
    """A standalone citation may lack a scan summary. Check only trusted trial receipts."""
    if path.name not in TRIAL_RECEIPT_NAMES:
        return
    trial = path.parent
    if trial.name == "verifier" and trial not in roots:
        trial = trial.parent
    for folder in (trial, trial / "verifier"):
        for name in TRIAL_RECEIPT_NAMES:
            candidate = folder / name
            if candidate == path or candidate.suffix != ".json":
                continue
            try:
                other = candidate.resolve(strict=True)
                if not any(other.is_relative_to(root) for root in roots) or not other.is_file():
                    continue
                with other.open("rb") as stream:
                    raw = stream.read(1_000_001)
                if len(raw) > 1_000_000:
                    continue
                data = strict_json(raw)
            except (OSError, RuntimeError, ValueError):
                continue
            if not isinstance(data, dict):
                continue
            status = execution_failure_status(data, ungraded_only=True)
            if status:
                _, tid = _dict_row_task_id(data, explicit_task_col)
                if tid is None or tid == task_id:
                    raise ValueError(f"Trial is ungraded ({name} records {status[0]}={status[1]})")


def check_receipt(
    ref,
    task_id,
    roots,
    *,
    require_pass=True,
    require_graded=None,
    pass_threshold=None,
    explicit_task_col=None,
):
    """Check local evidence without guessing an unspecified pass threshold or fetching URLs."""
    if require_graded is None:
        require_graded = bool(require_pass)
    path = reference_file(ref, roots, require_lines=False)
    if path is None:
        return "remote"
    ref_name, start, end = parse_ref_lines(ref)
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        return _check_jsonl_receipt(
            path,
            task_id,
            start,
            end,
            require_pass=require_pass,
            require_graded=require_graded,
            pass_threshold=pass_threshold,
            explicit_task_col=explicit_task_col,
        )
    if suffix == ".csv":
        return _check_csv_receipt(
            path,
            task_id,
            start,
            end,
            require_pass=require_pass,
            require_graded=require_graded,
            pass_threshold=pass_threshold,
            explicit_task_col=explicit_task_col,
        )
    if require_graded or require_pass:
        # A linked receipt can have a different name or trial directory at its target.
        cited = roots[0] / ref_name.replace("\\", "/")
        if cited != path:
            _check_trial_siblings(cited, task_id, roots, explicit_task_col)
        _check_trial_siblings(path, task_id, roots, explicit_task_col)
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
            _check_dict_receipt(
                obj,
                task_id,
                require_pass=require_pass,
                require_graded=require_graded,
                pass_threshold=pass_threshold,
                allow_id_key=False,
                explicit_task_col=explicit_task_col,
            )
    elif suffix == ".txt":
        num = parse_finite_float(raw.decode("utf-8-sig", errors="replace").strip())
        if require_pass and pass_threshold is not None and num is not None and num < pass_threshold:
            raise ValueError(f"Receipt score {num} is below pass threshold {pass_threshold}")
    return "local"
