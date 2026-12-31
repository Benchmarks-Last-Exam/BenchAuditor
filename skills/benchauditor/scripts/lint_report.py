#!/usr/bin/env python3
"""Deterministic quality linter for BenchAuditor audit reports and audit.json.

Checks:
  1. Required 6 top-level sections exist.
  2. Explicit `Scope Mode: Trace-Backed | Source-Only | Mixed` declaration exists in Section 1
     (formatting like **Source-Only** or `Source-Only` cannot bypass the gate).
  3. Verdict counts (Accepted / Doubtful / Refused) are internally consistent with Total Tasks
     (when declared) and with Section 5 tables.
  4. Defect distribution table (C1-C5 + optional Unverified row) matches BOTH Section 1 totals
     AND per-category counts extracted from Section 5 detail rows.
  5. Zero duplicate task IDs across or within Section 5 Refused / Doubtful / Accepted tables.
  6. Every Refused and Doubtful row cites a concrete `file:line` or URL, declares fault/blocker
     location ([Input] / [Evaluator] / [Blocker]), and declares persistence ([Persistent] / [Conditional]).
  7. Zero `Accepted` verdicts when overall scope is Source-Only.
  8. Flag common local home-directory paths.
  9. Optional `--audit-json <path>` validates per-task structured records and execution receipts.

Usage:
  python3 lint_report.py <report.md> [--audit-json audit.json]
"""

from __future__ import annotations

import argparse
from validation import (
    check_receipt,
    parse_ref_lines,
    parse_stage_json,
    reference_file,
    scan_root_id,
    strict_json,
    trusted_dirs,
)
import pathlib
import re
import sys
from collections import Counter
from typing import Any

REQUIRED_SECTIONS = [
    r"^##\s+1\.\s+Executive Summary",
    r"^##\s+2\.\s+Scope\s*(?:&|and)\s*Version",
    r"^##\s+3\.\s+Defect Distribution",
    r"^##\s+4\.\s+Representative Cases",
    r"^##\s+5\.\s+Task-Level Ledger",
    r"^##\s+6\.\s+Audit Boundaries",
]

LOCAL_HOME_PATTERNS = [
    r"/Users/[A-Za-z0-9_.-]+/",
    r"/home/[A-Za-z0-9_.-]+/",
]

VALID_VERDICTS = ("Accepted", "Doubtful", "Refused")
VALID_EVIDENCE_BASES = ("pass-verified", "continuous-scored", "fail-only-verified")
VALID_CATEGORIES = ("None", "C1", "C2", "C3", "C4", "C5", "Unverified")
VALID_SCOPE_MODES = ("trace-backed", "source-only", "mixed")
VALID_FINDING_STATUSES = ("confirmed", "unresolved", "dismissed")


def _strip_md(s: str) -> str:
    """Remove markdown code/emphasis wrappers without corrupting internal underscores."""
    t = s.strip()
    while len(t) >= 2 and (
        (t.startswith("**") and t.endswith("**"))
        or (t.startswith("__") and t.endswith("__"))
        or (t.startswith("~~") and t.endswith("~~"))
    ):
        t = t[2:-2].strip()
    while len(t) >= 2 and (
        (t.startswith("`") and t.endswith("`"))
        or (t.startswith("*") and t.endswith("*"))
    ):
        t = t[1:-1].strip()
    return t


def _strip_fenced_and_comments(text: str) -> str:
    """Remove HTML comments and fenced code blocks so hidden/example text cannot spoof reports."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    out: list[str] = []
    in_fence = False
    fence_char = ""
    for line in text.splitlines():
        s = line.lstrip()
        if not in_fence and (s.startswith("```") or s.startswith("~~~")):
            in_fence = True
            fence_char = s[:3]
            continue
        if in_fence and s.startswith(fence_char):
            in_fence = False
            fence_char = ""
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out)


def _extract_table_rows(section_text: str) -> list[list[str]]:
    rows = []
    for line in section_text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        inner = s[1:-1] if s.endswith("|") and not s.endswith("\\|") else s[1:]
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", inner)]
        if cells and not all(set(c) <= {"-", ":", " "} for c in cells):
            rows.append(cells)
    return rows


def _extract_row_category(row: list[str]) -> str | None:
    """Extract C1-C5 or Unverified from a Section 5 table row (prefer column 1)."""
    candidates = [row[1]] + row if len(row) > 1 else row
    for cell in candidates:
        clean = _strip_md(cell)
        m = re.search(r"\b(C[1-5]|Unverified)\b", clean)
        if m:
            return m.group(1)
    return None


def lint_audit_json(data: Any) -> list[str]:
    """Validate structured per-task audit.json records."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["audit.json root must be a JSON object"]

    scope_mode = str(data.get("scope_mode", "")).strip()
    if scope_mode.lower() not in VALID_SCOPE_MODES:
        errors.append(f"audit.json invalid or missing `scope_mode`: {scope_mode!r} (expected Trace-Backed, Source-Only, or Mixed)")

    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        errors.append("audit.json `tasks` must be a non-empty list")
        return errors

    seen_ids: set[str] = set()
    for i, t in enumerate(tasks):
        if not isinstance(t, dict):
            errors.append(f"audit.json tasks[{i}] must be an object")
            continue
        tid = str(t.get("task_id", "")).strip() if isinstance(t.get("task_id"), str) else ""
        if not tid:
            errors.append(f"audit.json tasks[{i}] missing `task_id`")
        elif any(ch in tid for ch in ("\n", "\r", "`")):
            errors.append(f"audit.json task `{tid}` contains disallowed newline or backtick character")
        elif tid in seen_ids:
            errors.append(f"audit.json duplicate `task_id`: {tid}")
        else:
            seen_ids.add(tid)

        v = str(t.get("verdict", "")).strip()
        if v not in VALID_VERDICTS:
            errors.append(f"audit.json task `{tid}` invalid verdict: {v!r}")
            continue

        cat = str(t.get("category", "")).strip()
        if cat not in VALID_CATEGORIES:
            errors.append(f"audit.json task `{tid}` invalid category: {cat!r}")

        if v == "Accepted":
            if scope_mode.lower() == "source-only":
                errors.append(f"audit.json task `{tid}` cannot be Accepted in Source-Only scope")
            if cat != "None":
                errors.append(f"audit.json Accepted task `{tid}` must have category 'None' (got {cat!r})")
            raw_eb = t.get("evidence_basis")
            eb = raw_eb.strip() if isinstance(raw_eb, str) else ""
            if eb not in VALID_EVIDENCE_BASES:
                errors.append(
                    f"audit.json Accepted task `{tid}` requires valid `evidence_basis` "
                    f"(got {raw_eb!r}; expected one of {VALID_EVIDENCE_BASES})"
                )
            raw_rec = t.get("execution_receipt")
            receipt = raw_rec.strip() if isinstance(raw_rec, str) else ""
            low_rec = receipt.lower().strip(" .`*_")
            if not receipt:
                errors.append(f"audit.json Accepted task `{tid}` missing `execution_receipt`")
            elif "\n" in receipt or "\r" in receipt:
                errors.append(f"audit.json Accepted task `{tid}` `execution_receipt` must be single-line")
            elif low_rec in ("none", "n/a", "na", "tbd", "null", "unknown", "source only", "source-only", "looks good", "ok", "pass", "passed"):
                errors.append(f"audit.json Accepted task `{tid}` has placeholder `execution_receipt`: {receipt!r}")
            elif not re.search(r"https?://|[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-/]+|[A-Za-z0-9_.\-]+\.[A-Za-z0-9]{1,6}\b", receipt):
                errors.append(f"audit.json Accepted task `{tid}` `execution_receipt` must reference a concrete file path or URL (got {receipt!r})")
        elif v in ("Refused", "Doubtful"):
            if v == "Refused" and cat not in ("C1", "C2", "C3", "C4", "C5"):
                errors.append(f"audit.json Refused task `{tid}` must have category C1-C5 (got {cat!r})")
            if v == "Doubtful" and cat not in ("C1", "C2", "C3", "C4", "C5", "Unverified"):
                errors.append(f"audit.json Doubtful task `{tid}` must have category C1-C5 or Unverified (got {cat!r})")
            fl = str(t.get("fault_location", "")).strip()
            allowed_fl = ("Input", "Evaluator") if v == "Refused" else ("Input", "Evaluator", "Blocker")
            if fl not in allowed_fl:
                errors.append(f"audit.json {v} task `{tid}` invalid fault_location: {fl!r}")
            pers = str(t.get("persistence", "")).strip()
            if pers not in ("Persistent", "Conditional"):
                errors.append(f"audit.json {v} task `{tid}` invalid persistence: {pers!r}")
            ev = t.get("evidence") or []
            if isinstance(ev, str):
                ev = [ev]
            if not isinstance(ev, list):
                errors.append(f"Invalid evidence list for {tid}")
                continue
            ev_blob = " ".join(str(x) for x in ev)
            if not re.search(r"(?:[A-Za-z0-9_.\-/]*[./][A-Za-z0-9_.\-/]+[:#]L?\d+|https?://\S+)", ev_blob):
                errors.append(f"audit.json {v} task `{tid}` missing concrete file:line or URL in `evidence`")

    return errors


def lint_markdown(text: str) -> list[str]:
    errors: list[str] = []
    text = _strip_fenced_and_comments(text)

    # 1. Required sections
    for pat in REQUIRED_SECTIONS:
        if not re.search(pat, text, re.M):
            errors.append(f"Missing required section matching: {pat}")

    # 2. Local home paths
    for pat in LOCAL_HOME_PATTERNS:
        if re.search(pat, text):
            errors.append(f"Contains a host-specific path matching: {pat}")

    # 3. Require explicit Scope Mode declaration in Section 1 (handling bold/code emphasis on value)
    m_s1 = re.search(r"^##\s+1\.\s+Executive Summary.*?(?=^##\s+2\.|\Z)", text, re.M | re.S)
    s1_raw = m_s1.group(0) if m_s1 else text[:1500]
    m_mode = re.search(r"[*_`~]*Scope Mode[*_`~]*:\s*[*_`~]*(Trace-Backed|Source-Only|Mixed)[*_`~]*\b", s1_raw, re.I)
    declared_mode = m_mode.group(1).lower() if m_mode else None
    if not declared_mode:
        errors.append("Missing explicit `Scope Mode: Trace-Backed | Source-Only | Mixed` declaration in Section 1")

    # 4. Parse verdict counts & optional Total from Section 1 table
    verdicts: dict[str, int] = {}
    s1_total: int | None = None
    for row in _extract_table_rows(s1_raw):
        if len(row) < 2:
            continue
        k = _strip_md(row[0])
        v_str = _strip_md(row[1])
        if k in VALID_VERDICTS and v_str.isdigit():
            verdicts[k] = int(v_str)
        elif k.lower() in ("total", "total tasks", "total audited") and v_str.isdigit():
            s1_total = int(v_str)

    for label in VALID_VERDICTS:
        if label not in verdicts:
            errors.append(f"Missing `{label}` count row in Executive Summary table")

    if len(verdicts) == 3:
        verdict_sum = verdicts["Accepted"] + verdicts["Doubtful"] + verdicts["Refused"]
        if s1_total is not None and s1_total != verdict_sum:
            errors.append(f"Section 1 Total ({s1_total}) != Accepted + Doubtful + Refused ({verdict_sum})")

        # Also cross-check against `Total Tasks Audited: N` or `Task Count: N` in Section 2 if declared
        m_s2 = re.search(r"^##\s+2\.\s+Scope.*?(?=^##\s+3\.|\Z)", text, re.M | re.S)
        if m_s2:
            s2_clean = re.sub(r"[*_`~]+", "", m_s2.group(0))
            m_tot2 = re.search(r"(?:Total Tasks(?:\s+Audited)?|Task Count)\s*[:|]\s*(\d+)\b", s2_clean, re.I)
            if m_tot2:
                s2_total = int(m_tot2.group(1))
                if s2_total != verdict_sum:
                    errors.append(f"Section 2 Total Tasks ({s2_total}) != Accepted + Doubtful + Refused ({verdict_sum})")

    # 5. Guard against ungrounded Accepted when Scope Mode is Source-Only
    if verdicts.get("Accepted", 0) > 0 and declared_mode == "source-only":
        errors.append("Ungrounded `Accepted` count > 0 in a Source-Only audit")

    # 6. Parse Section 3 C1-C5 (+ optional Unverified) distribution
    m_s3 = re.search(r"^##\s+3\.\s+Defect Distribution.*?(?=^##\s+4\.|\Z)", text, re.M | re.S)
    s3_text = m_s3.group(0) if m_s3 else ""
    s3_refused_by_cat: dict[str, int] = {}
    s3_doubtful_by_cat: dict[str, int] = {}
    c_r_sum = 0
    c_d_sum = 0
    seen_cats: set[str] = set()
    for row in _extract_table_rows(s3_text):
        if len(row) < 4:
            continue
        k = _strip_md(row[0])
        m_cat = re.match(r"^(C[1-5]|Unverified)\b", k)
        if not m_cat:
            continue
        cat = m_cat.group(1)
        r_s, d_s, t_s = _strip_md(row[1]), _strip_md(row[2]), _strip_md(row[3])
        if not (r_s.isdigit() and d_s.isdigit() and t_s.isdigit()):
            continue
        r_n, d_n, tot_n = int(r_s), int(d_s), int(t_s)
        if r_n + d_n != tot_n:
            errors.append(f"Defect distribution row {cat}: {r_n} + {d_n} != {tot_n}")
        if cat in seen_cats:
            errors.append(f"Duplicate category row `{cat}` in Section 3")
            continue
        seen_cats.add(cat)
        if cat == "Unverified":
            if r_n != 0:
                errors.append(f"`Unverified` row must have 0 Refused (found {r_n})")
            s3_doubtful_by_cat["Unverified"] = d_n
            c_d_sum += d_n
        else:
            s3_refused_by_cat[cat] = r_n
            s3_doubtful_by_cat[cat] = d_n
            c_r_sum += r_n
            c_d_sum += d_n

    c_found = len(seen_cats & {"C1", "C2", "C3", "C4", "C5"})
    if c_found < 5:
        missing_cats = sorted({"C1", "C2", "C3", "C4", "C5"} - seen_cats)
        errors.append(f"Expected all 5 distinct category rows (C1-C5) in Section 3, missing: {missing_cats}")
    elif "Refused" in verdicts and "Doubtful" in verdicts:
        if c_r_sum != verdicts["Refused"]:
            errors.append(f"Section 3 Refused sum ({c_r_sum}) != Section 1 Refused ({verdicts['Refused']})")
        if c_d_sum != verdicts["Doubtful"]:
            errors.append(f"Section 3 Doubtful sum ({c_d_sum}) != Section 1 Doubtful ({verdicts['Doubtful']})")

    # 7. Inspect Section 5 task-level ledger: counts, duplicates, category parity, citations, tags
    m_s5 = re.search(r"^##\s+5\.\s+Task-Level Ledger.*?(?=^##\s+6\.|\Z)", text, re.M | re.S)
    if m_s5:
        s5 = m_s5.group(0)
        seen_task_tier: dict[str, str] = {}
        s5_cats: dict[str, Counter[str]] = {"Refused": Counter(), "Doubtful": Counter()}

        for sub_name in ("Refused", "Doubtful", "Accepted"):
            sub_matches = list(re.finditer(rf"^###\s+{sub_name}\b.*?(?=^###\s+|\Z)", s5, re.M | re.S))
            if len(sub_matches) > 1:
                errors.append(f"Section 5 contains duplicate `### {sub_name}` subsections ({len(sub_matches)} found)")
            m_sub = sub_matches[0] if sub_matches else None
            expected = verdicts.get(sub_name, 0)
            if not m_sub:
                if sub_name in ("Refused", "Doubtful") and expected > 0:
                    errors.append(f"Section 5 missing `### {sub_name}` subsection for {expected} tasks")
                continue

            rows = _extract_table_rows(m_sub.group(0))
            data_rows = rows[1:] if len(rows) > 1 else []
            if sub_name in ("Refused", "Doubtful") and len(data_rows) != expected:
                errors.append(f"Section 5 `{sub_name}` table has {len(data_rows)} rows, expected {expected}")
            if sub_name == "Accepted" and data_rows and len(data_rows) != expected:
                errors.append(f"Section 5 `Accepted` table has {len(data_rows)} rows, expected {expected}")

            for row in data_rows:
                tid = _strip_md(row[0])
                if tid in seen_task_tier:
                    errors.append(f"Duplicate task `{tid}` in Section 5 (already listed under `{seen_task_tier[tid]}` and again under `{sub_name}`)")
                else:
                    seen_task_tier[tid] = sub_name

                if sub_name == "Accepted":
                    continue

                row_str = " | ".join(row)
                has_cite = bool(re.search(r"(?:[A-Za-z0-9_.\-/]*[./][A-Za-z0-9_.\-/]+[:#]L?\d+|https?://\S+)", row_str))
                if not has_cite:
                    errors.append(f"Section 5 `{sub_name}` row missing concrete `file:line` or URL citation: {tid[:40]}")

                row_cat = _extract_row_category(row)
                if not row_cat:
                    errors.append(f"Section 5 `{sub_name}` row missing valid category (C1-C5/Unverified): {tid[:40]}")
                elif sub_name == "Refused" and row_cat == "Unverified":
                    errors.append(f"Section 5 `Refused` row cannot use category `Unverified`: {tid[:40]}")
                else:
                    s5_cats[sub_name][row_cat] += 1

                if sub_name == "Refused":
                    if not re.search(r"\[(Input|Evaluator)\]", row_str):
                        errors.append(f"Section 5 `Refused` row missing [Input] or [Evaluator] tag: {tid[:40]}")
                    if not re.search(r"\[(Persistent|Conditional)\]", row_str):
                        errors.append(f"Section 5 `Refused` row missing [Persistent] or [Conditional] tag: {tid[:40]}")
                else:
                    if not re.search(r"\[(Input|Evaluator|Blocker)\]", row_str):
                        errors.append(f"Section 5 `Doubtful` row missing [Input], [Evaluator], or [Blocker] tag: {tid[:40]}")
                    if not re.search(r"\[(Persistent|Conditional)\]", row_str):
                        errors.append(f"Section 5 `Doubtful` row missing [Persistent] or [Conditional] tag: {tid[:40]}")

        # Cross-check Section 5 per-category counts against Section 3 summary
        if c_found == 5:
            for cat in ("C1", "C2", "C3", "C4", "C5"):
                if s5_cats["Refused"][cat] != s3_refused_by_cat.get(cat, 0):
                    errors.append(
                        f"Category mismatch for `{cat}` Refused: Section 3 says {s3_refused_by_cat.get(cat, 0)}, "
                        f"Section 5 detail rows have {s5_cats['Refused'][cat]}"
                    )
                if s5_cats["Doubtful"][cat] != s3_doubtful_by_cat.get(cat, 0):
                    errors.append(
                        f"Category mismatch for `{cat}` Doubtful: Section 3 says {s3_doubtful_by_cat.get(cat, 0)}, "
                        f"Section 5 detail rows have {s5_cats['Doubtful'][cat]}"
                    )
            if s5_cats["Doubtful"]["Unverified"] != s3_doubtful_by_cat.get("Unverified", 0):
                errors.append(
                    f"Category mismatch for `Unverified` Doubtful: Section 3 says {s3_doubtful_by_cat.get('Unverified', 0)}, "
                    f"Section 5 detail rows have {s5_cats['Doubtful']['Unverified']}"
                )

    return errors


def lint_report_against_audit_json(text: str, data: dict[str, Any]) -> list[str]:
    """Cross-check that report.md counts, scope mode, and per-task rows match audit.json."""
    errors: list[str] = []
    text = _strip_fenced_and_comments(text)
    raw_tasks = data.get("tasks") or []
    if not isinstance(raw_tasks, list):
        return errors
    tasks = [t for t in raw_tasks if isinstance(t, dict)]

    expected_v = Counter(str(t.get("verdict", "")).strip() for t in tasks)
    m_s1 = re.search(r"^##\s+1\.\s+Executive Summary.*?(?=^##\s+2\.|\Z)", text, re.M | re.S)
    s1_raw = m_s1.group(0) if m_s1 else text[:1500]
    m_mode = re.search(r"[*_`~]*Scope Mode[*_`~]*:\s*[*_`~]*(Trace-Backed|Source-Only|Mixed)[*_`~]*\b", s1_raw, re.I)
    rep_mode = m_mode.group(1).lower() if m_mode else ""
    json_mode = str(data.get("scope_mode", "")).strip().lower()
    if rep_mode and json_mode and rep_mode != json_mode:
        errors.append(f"Scope Mode mismatch: report says `{rep_mode}`, audit.json says `{json_mode}`")

    rep_verdicts: dict[str, int] = {}
    for row in _extract_table_rows(s1_raw):
        if len(row) >= 2:
            k, v_str = _strip_md(row[0]), _strip_md(row[1])
            if k in VALID_VERDICTS and v_str.isdigit():
                rep_verdicts[k] = int(v_str)
    for label in VALID_VERDICTS:
        if label in rep_verdicts and rep_verdicts[label] != expected_v[label]:
            errors.append(
                f"Verdict count mismatch for `{label}`: report says {rep_verdicts[label]}, "
                f"audit.json has {expected_v[label]}"
            )

    # Cross-check per-task (task_id, verdict, category) parity for Refused and Doubtful in Section 5
    expected_map = {
        str(t.get("task_id", "")).strip(): (str(t.get("verdict", "")).strip(), str(t.get("category", "")).strip())
        for t in tasks
        if str(t.get("verdict", "")).strip() in ("Refused", "Doubtful")
    }
    m_s5 = re.search(r"^##\s+5\.\s+Task-Level Ledger.*?(?=^##\s+6\.|\Z)", text, re.M | re.S)
    if m_s5:
        s5 = m_s5.group(0)
        found_map: dict[str, tuple[str, str]] = {}
        for sub_name in ("Refused", "Doubtful"):
            m_sub = re.search(rf"^###\s+{sub_name}\b.*?(?=^###\s+|\Z)", s5, re.M | re.S)
            if not m_sub:
                continue
            rows = _extract_table_rows(m_sub.group(0))
            for row in rows[1:]:
                tid = _strip_md(row[0])
                cat = _extract_row_category(row) or ""
                found_map[tid] = (sub_name, cat)
        for tid, exp_vc in sorted(expected_map.items()):
            if tid not in found_map:
                errors.append(f"Task `{tid}` ({exp_vc[0]}/{exp_vc[1]}) in audit.json is missing from report Section 5")
            elif found_map[tid] != exp_vc:
                errors.append(
                    f"Task `{tid}` mismatch: report has {found_map[tid][0]}/{found_map[tid][1]}, "
                    f"audit.json has {exp_vc[0]}/{exp_vc[1]}"
                )
        for tid, got_vc in sorted(found_map.items()):
            if tid not in expected_map:
                errors.append(f"Task `{tid}` ({got_vc[0]}/{got_vc[1]}) in report Section 5 is not in audit.json Refused/Doubtful")

        # Also cross-check ### Accepted task IDs when an Accepted table is present
        m_acc = re.search(r"^###\s+Accepted\b.*?(?=^###\s+|\Z)", s5, re.M | re.S)
        if m_acc or any(isinstance(t, dict) and t.get("verdict") == "Accepted" for t in tasks):
            acc_rows = _extract_table_rows(m_acc.group(0))[1:] if m_acc else []
            if not acc_rows:
                errors.append("Missing Accepted ledger rows for audit.json")
            else:
                expected_acc = {
                    str(t.get("task_id", "")).strip()
                    for t in tasks
                    if isinstance(t, dict) and str(t.get("verdict", "")).strip() == "Accepted"
                }
                found_acc = {_strip_md(r[0]) for r in acc_rows}
                for tid in sorted(found_acc - expected_acc):
                    errors.append(f"Accepted task `{tid}` in report Section 5 is not Accepted in audit.json")
                for tid in sorted(expected_acc - found_acc):
                    errors.append(f"Accepted task `{tid}` in audit.json is missing from report Section 5 Accepted table")
                has_basis_col = any(len(row) >= 4 for row in acc_rows)
                receipt_map = {
                    _strip_md(row[0]): _strip_md(row[2] if has_basis_col else row[1])
                    for row in acc_rows
                    if len(row) > (2 if has_basis_col else 1)
                }
                basis_map = {
                    _strip_md(row[0]): _strip_md(row[1])
                    for row in acc_rows
                    if has_basis_col and len(row) > 1
                }
                for t in tasks:
                    if isinstance(t, dict) and t.get("verdict") == "Accepted":
                        tid = str(t.get("task_id", "")).strip()
                        if receipt_map.get(tid) != str(t.get("execution_receipt", "")).strip():
                            errors.append(f"Accepted task {tid}: receipt differs between report and audit.json")
                        expected_basis = str(t.get("evidence_basis") or "").strip()
                        if has_basis_col and basis_map.get(tid) != expected_basis:
                            errors.append(f"Accepted task {tid}: evidence_basis differs between report and audit.json")
    return errors


def check_citations(refs, location, roots=None):
    if not isinstance(refs, list) or not refs or not all(isinstance(r, str) and r.strip() for r in refs):
        return [f"{location}: expected a nonempty evidence array"]
    errors = []
    if roots:
        for ref in refs:
            try:
                reference_file(ref, roots, require_lines=True)
            except (ValueError, OSError, RuntimeError) as exc:
                errors.append(f"{location}: {ref}: {exc}")
    return errors


def check_defect_proof(review, task, scope, roots, *, summary_index=None, explicit_task_col=None):
    """Check the evidence link. Only the reviewer can establish causation."""
    label = f"{task['task_id']}/{review['id']}"
    primary = str(review["id"]).strip() == task.get("primary_finding")
    if review.get("basis") == "source":
        proof = review.get("source_proof") if review.get("source_proof") is not None else review.get("reference_error")
        if primary and str(task.get("category")).strip() not in ("C1", "C3", "C4"):
            return [f"{label}: only a deterministic C1, C3 or C4 defect permits refusal without a graded run"]
        if not isinstance(proof, str) or not proof.strip():
            return [f"{label}: source defect needs a source_proof or reference_error explanation"]
        return []
    if review.get("basis") != "observed":
        return []  # The caller reports missing or invalid bases.
    if str(scope).strip().lower() == "source-only":
        return [f"{label}: observed defect is incompatible with Source-Only"]
    receipt = review.get("receipt")
    if not isinstance(receipt, str) or not receipt.strip():
        return [f"{label}: observed defect needs a grading receipt"]
    refs = task.get("evidence")
    if primary and receipt not in (refs if isinstance(refs, list) else [refs]):
        return [f"{label}: include the primary receipt in task evidence"]
    if roots:
        try:
            reference_file(receipt, roots, require_lines=True)
            receipt_task_col = _resolve_receipt_task_col(
                explicit_task_col,
                str(task["task_id"]).strip(),
                receipt,
                summary_index,
                roots=roots,
            )
            check_receipt(
                receipt,
                task["task_id"],
                roots,
                require_pass=False,
                explicit_task_col=receipt_task_col,
            )
        except (ValueError, OSError, RuntimeError) as exc:
            return [f"{label}: invalid grading receipt {receipt}: {exc}"]
    return []


def lint_candidates_against_audit_json(
    candidates_data: Any,
    audit_data: dict[str, Any],
    roots=None,
    *,
    summary_index=None,
    explicit_task_col: str | None = None,
) -> list[str]:
    """Reconcile Hunter candidates.json against Judge audit.json finding_reviews."""
    errors: list[str] = []
    if not isinstance(candidates_data, dict):
        return ["candidates.json root must be a JSON object mapping task_id -> list of findings"]
    tasks = audit_data.get("tasks")
    if not isinstance(tasks, list):
        return ["audit.json missing `tasks` list for candidate reconciliation"]

    audit_by_id: dict[str, dict[str, Any]] = {}
    for t in tasks:
        if isinstance(t, dict):
            tid = str(t.get("task_id", "")).strip()
            if tid:
                audit_by_id[tid] = t

    cand_ids = {str(k).strip() for k in candidates_data.keys() if str(k).strip()}
    for tid in sorted(cand_ids - set(audit_by_id.keys())):
        errors.append(f"candidates.json task `{tid}` is missing from audit.json")
    for tid in sorted(set(audit_by_id.keys()) - cand_ids):
        errors.append(f"audit.json task `{tid}` is missing from candidates.json")

    for raw_tid, raw_cands in sorted(candidates_data.items()):
        tid = str(raw_tid).strip()
        if tid not in audit_by_id:
            continue
        if not isinstance(raw_cands, list):
            errors.append(f"candidates.json `{tid}` must map to a list of findings")
            continue
        expected_fids: list[str] = []
        seen_fids: set[str] = set()
        for ci, item in enumerate(raw_cands):
            if not isinstance(item, dict):
                errors.append(f"candidates.json `{tid}`[{ci}] must be an object")
                continue
            label = f"candidates.json {tid}[{ci}]"
            if not isinstance(item.get("claim"), str) or not item["claim"].strip():
                errors.append(f"{label}: missing claim")
            if str(audit_data.get("scope_mode", "")).strip().lower() in ("mixed", "trace-backed"):
                note = item.get("trace_check")
                if not isinstance(note, str) or not note.strip():
                    errors.append(f"{label}: missing Hunter trace_check for this concern")
            errors.extend(check_citations(item.get("evidence"), label, roots))
            fid = item["id"].strip() if isinstance(item.get("id"), str) else ""
            if not fid:
                errors.append(f"candidates.json `{tid}`[{ci}] missing finding `id`")
            elif fid in seen_fids:
                errors.append(f"candidates.json `{tid}` duplicate finding `id`: `{fid}`")
            else:
                seen_fids.add(fid)
                expected_fids.append(fid)

        task = audit_by_id[tid]
        verdict = str(task.get("verdict", "")).strip()
        category = str(task.get("category", "")).strip()
        reviews = task.get("finding_reviews")
        if reviews is None:
            if expected_fids or verdict == "Refused":
                errors.append(f"audit.json task `{tid}` missing `finding_reviews` required for candidate reconciliation")
            reviews = []
        elif not isinstance(reviews, list):
            errors.append(f"audit.json task `{tid}` `finding_reviews` must be a list")
            continue

        reviewed_ids: set[str] = set()
        confirmed_defects: set[str] = set()
        unresolved_defect = False
        missing_coverage = False
        for ri, rev in enumerate(reviews):
            if not isinstance(rev, dict):
                errors.append(f"audit.json `{tid}` finding_reviews[{ri}] must be an object")
                continue
            rid = str(rev.get("id", "")).strip()
            st = str(rev.get("status", "")).strip().lower()
            rs = rev["reason"].strip() if isinstance(rev.get("reason"), str) else ""
            if not rid:
                errors.append(f"audit.json `{tid}` finding_reviews[{ri}] missing `id`")
                continue
            if rid in reviewed_ids:
                errors.append(f"audit.json `{tid}` duplicate finding review `id`: `{rid}`")
                continue
            reviewed_ids.add(rid)
            if rid not in seen_fids and not re.fullmatch(r"J[1-9][0-9]*", rid):
                errors.append(f"audit.json `{tid}` finding_reviews references unknown non-Judge id `{rid}` not in candidates.json[{tid}]")
            if st not in VALID_FINDING_STATUSES:
                errors.append(f"audit.json `{tid}` finding `{rid}` invalid status: {st!r} (expected confirmed/unresolved/dismissed)")
            if st == "confirmed" and rev.get("basis") not in ("observed", "source"):
                errors.append(f"{tid}/{rid}: confirmed findings need basis observed or source")
            kind = rev.get("kind", "defect" if st == "dismissed" else None)
            if kind not in ("defect", "advisory", "coverage"):
                errors.append(f"{tid}/{rid} requires kind defect, advisory or coverage")
            if kind == "coverage":
                if st != "unresolved":
                    errors.append(f"Coverage gap {tid}/{rid} must be unresolved")
                missing_coverage = True
            elif kind == "defect":
                if st == "confirmed":
                    confirmed_defects.add(rid)
                    errors.extend(
                        check_defect_proof(
                            rev,
                            task,
                            audit_data.get("scope_mode"),
                            roots,
                            summary_index=summary_index,
                            explicit_task_col=explicit_task_col,
                        )
                    )
                elif st == "unresolved":
                    unresolved_defect = True
            if not rs:
                errors.append(f"audit.json `{tid}` finding `{rid}` missing non-empty `reason`")

        for fid in expected_fids:
            if fid not in reviewed_ids:
                errors.append(f"audit.json `{tid}` omitted Hunter candidate `{fid}` from `finding_reviews`")

        primary = task.get("primary_finding")
        if verdict == "Refused":
            if not isinstance(primary, str) or primary not in confirmed_defects:
                errors.append(f"Refused task {tid} needs primary_finding naming a confirmed material defect")
        elif primary is not None:
            errors.append(f"{tid}: primary_finding is only for Refused tasks")
        if verdict == "Accepted" and (confirmed_defects or unresolved_defect or missing_coverage):
            errors.append(f"Accepted task {tid} cannot have confirmed or unresolved defects or blocking gaps")
        if verdict == "Doubtful":
            if confirmed_defects:
                errors.append(f"Doubtful task {tid} has a confirmed material defect")
            if category == "Unverified":
                if unresolved_defect or not missing_coverage:
                    errors.append(f"{tid}: Unverified requires a coverage gap and no unresolved defect")
            elif not unresolved_defect:
                errors.append(f"Doubtful/{category} task {tid} needs an unresolved material defect")

    return errors


_RUN_FACTS_URL_RE = re.compile(r"https?://[^\s)\"'<>`]+", re.I)
_RUN_FACTS_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_:/\\])([A-Za-z0-9_.\-][A-Za-z0-9_./\\\-]*/[A-Za-z0-9_.\-]+(?::\d+(?:-\d+)?)?)"
)


def _iter_strings(val: Any):
    if isinstance(val, str):
        yield val
    elif isinstance(val, list):
        for x in val:
            yield from _iter_strings(x)


def _has_resolvable_ref(item: dict[str, Any], parent: dict[str, Any], roots) -> bool:
    texts: list[str] = []
    for src in (item, parent):
        for key in ("submitted_excerpt", "gate", "expected_or_error", "receipt", "evidence", "result", "run", "path", "trace_path"):
            texts.extend(_iter_strings(src.get(key)))
    for text in texts:
        if _RUN_FACTS_URL_RE.search(text):
            return True
        for match in _RUN_FACTS_PATH_RE.finditer(text):
            token = match.group(1).rstrip(".,;:')\"]")
            if not token:
                continue
            if roots is None:
                return True
            bare = re.sub(r":\d+(?:-\d+)?$", "", token)
            for cand in (token, bare):
                try:
                    reference_file(cand, roots, require_lines=False)
                    return True
                except (OSError, RuntimeError, ValueError):
                    continue
    return False


def _extract_run_fact_deductions(entry: Any) -> list[tuple[dict[str, Any], dict[str, Any]]] | None:
    """Accept flat deduction lists, per-run objects, or lists of run objects with deductions/facts."""
    deduction_keys = ("gate", "submitted_excerpt", "expected_or_error")
    if isinstance(entry, dict):
        if any(k in entry for k in deduction_keys):
            return [(entry, {})]
        for list_key in ("deductions", "facts"):
            if list_key in entry:
                sub = entry[list_key]
                if not isinstance(sub, list) or not all(isinstance(x, dict) for x in sub):
                    return None
                return [(x, entry) for x in sub]
        return None
    if isinstance(entry, list):
        out: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for elem in entry:
            if not isinstance(elem, dict):
                return None
            if any(k in elem for k in deduction_keys):
                out.append((elem, {}))
            else:
                found = False
                for list_key in ("deductions", "facts"):
                    if list_key in elem:
                        sub = elem[list_key]
                        if not isinstance(sub, list) or not all(isinstance(x, dict) for x in sub):
                            return None
                        out.extend((x, elem) for x in sub)
                        found = True
                        break
                if not found:
                    return None
        return out
    return None


def _discover_trace_summaries(
    audit_path: pathlib.Path,
    explicit_summaries: list[pathlib.Path] | None = None,
) -> tuple[list[pathlib.Path], list[str]]:
    """Collect explicit or auto-discovered trace_summary*.json files (including parent dir for split batches)."""
    errors: list[str] = []
    if explicit_summaries:
        found: list[pathlib.Path] = []
        seen: set[pathlib.Path] = set()
        for raw_p in explicit_summaries:
            p = pathlib.Path(raw_p)
            if not p.is_file():
                errors.append(f"Missing trace summary file: {p}")
                continue
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(p)
        return found, errors

    resolved_parent = audit_path.resolve().parent
    search_dirs = [resolved_parent]
    # Support standard `review_batches.py split` layout: <out>/batches/<0001>/audit.json
    if resolved_parent.parent.name == "batches":
        search_dirs.append(resolved_parent.parent.parent)

    found = []
    seen = set()
    for d in search_dirs:
        if not d.is_dir():
            continue
        for p in sorted(d.glob("trace_summary*.json")):
            if not p.is_file():
                continue
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(p)
    return found, errors


def _tasks_requiring_run_facts(
    audit_path: pathlib.Path,
    audit: Any,
    scoped_ids: set[str],
    trace_summaries: list[pathlib.Path] | None = None,
) -> tuple[set[str], list[str]]:
    """Identify tasks with failing or sub-maximum runs across all linked trace_summary*.json files."""
    if not isinstance(audit, dict):
        return set(), []
    if str(audit.get("scope_mode", "")).strip().lower() not in ("trace-backed", "mixed"):
        return set(), []
    summary_paths, errors = _discover_trace_summaries(audit_path, trace_summaries)
    if not summary_paths:
        return set(), errors
    required: set[str] = set()
    for summary_path in summary_paths:
        try:
            summary = strict_json(summary_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            errors.append(f"Cannot read trace summary {summary_path}: {exc}")
            continue
        if not isinstance(summary, dict):
            errors.append(f"Trace summary {summary_path} must be a JSON object")
            continue
        for tid in summary.get("zero_full_credit_tasks") or []:
            if isinstance(tid, str) and tid in scoped_ids:
                required.add(tid)
        for row in summary.get("tasks") or []:
            if not isinstance(row, dict):
                continue
            tid = row.get("task_id")
            if not isinstance(tid, str) or tid not in scoped_ids:
                continue
            trials = row.get("trials") or 0
            passed = row.get("passed_count") or 0
            unknown = row.get("unknown_pass_count") or 0
            fc_passed = row.get("full_credit_passed")
            min_r = row.get("min_reward")
            if trials > 0 and passed < (trials - unknown):
                required.add(tid)
            elif isinstance(fc_passed, int) and trials > 0 and fc_passed < trials:
                required.add(tid)
            elif isinstance(min_r, (int, float)) and min_r == 0.0:
                required.add(tid)
            elif any(r == 0.0 for r in (row.get("rewards_sample") or []) if isinstance(r, (int, float))):
                required.add(tid)
    return required, errors


def lint_run_facts(
    run_facts: Any,
    scoped_ids: set[str],
    required_ids: set[str],
    roots=None,
) -> list[str]:
    """Validate optional/required run_facts.json using flexible outer containers and strict core fields."""
    errors: list[str] = []
    if not isinstance(run_facts, dict):
        return ["run_facts.json must be a JSON object mapping task_id to deduction facts"]
    for tid, entry in run_facts.items():
        if scoped_ids and tid not in scoped_ids:
            errors.append(f"run_facts.json contains unknown task_id outside scope: `{tid}`")
            continue
        pairs = _extract_run_fact_deductions(entry)
        if pairs is None:
            errors.append(
                f"run_facts.json `{tid}` must be a deduction list or run object containing `deductions`/`facts`"
            )
            continue
        if not pairs and tid in required_ids:
            errors.append(f"run_facts.json `{tid}` has failing/zero-credit runs and needs at least one deduction entry")
            continue
        for idx, (ded, parent) in enumerate(pairs):
            label = f"run_facts.json `{tid}`[{idx}]"
            for field in ("gate", "submitted_excerpt", "expected_or_error"):
                val = ded.get(field)
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"{label}: missing non-empty `{field}`")
            if not _has_resolvable_ref(ded, parent, roots):
                errors.append(
                    f"{label}: must include at least one resolvable workspace file path or HTTP(S) URL (not vague prose)"
                )
    for tid in sorted(required_ids):
        if tid not in run_facts:
            errors.append(f"run_facts.json missing required task with failing/zero-credit runs: `{tid}`")
    return errors


def lint_inputs(
    audit_path,
    audit,
    candidates_path=None,
    ids_path=None,
    run_facts_path=None,
    *,
    hunter_finish=None,
    roots=None,
    trace_summaries=None,
    summary_index=None,
    explicit_task_col=None,
):
    """Reconcile the review stages with the independently enumerated scope."""
    errors = []
    ids_path = ids_path or audit_path.with_name("task_ids.json")
    candidates_path = candidates_path or audit_path.with_name("candidates.json")
    scoped_ids: set[str] = set()
    try:
        ids = strict_json(ids_path.read_text(encoding="utf-8-sig"))
        if not isinstance(ids, list) or not ids or not all(
            isinstance(t, str) and t.strip() and t == t.strip() for t in ids
        ):
            errors.append("task_ids.json must contain a non-empty array of non-blank task IDs")
        elif len(set(ids)) != len(ids):
            errors.append("Duplicate ID in task_ids.json")
        else:
            scoped_ids = set(ids)
            if isinstance(audit, dict) and isinstance(audit.get("tasks"), list):
                actual = {str(t.get("task_id", "")).strip() for t in audit["tasks"] if isinstance(t, dict)}
                for tid in sorted(scoped_ids - actual):
                    errors.append(f"Missing scoped task: {tid}")
                for tid in sorted(actual - scoped_ids):
                    errors.append(f"Unexpected task outside scope: {tid}")
    except (OSError, ValueError) as exc:
        errors.append(f"Cannot read task list {ids_path}: {exc}")
    try:
        candidates = parse_stage_json(candidates_path.read_text(encoding="utf-8-sig"), finish_reason=hunter_finish)
        if isinstance(audit, dict):
            errors.extend(
                lint_candidates_against_audit_json(
                    candidates,
                    audit,
                    roots,
                    summary_index=summary_index,
                    explicit_task_col=explicit_task_col,
                )
            )
    except (OSError, ValueError) as exc:
        errors.append(f"Cannot read candidates {candidates_path}: {exc}")

    rf_explicit = run_facts_path is not None
    rf_path = run_facts_path or audit_path.with_name("run_facts.json")
    required_rf, summary_errors = _tasks_requiring_run_facts(audit_path, audit, scoped_ids, trace_summaries=trace_summaries)
    errors.extend(summary_errors)
    if isinstance(audit, dict) and isinstance(audit.get("tasks"), list):
        for t in audit["tasks"]:
            if isinstance(t, dict) and str(t.get("verdict", "")).strip() == "Accepted":
                if str(t.get("evidence_basis", "")).strip() == "fail-only-verified":
                    ftid = str(t.get("task_id", "")).strip()
                    if ftid in scoped_ids:
                        required_rf.add(ftid)
    if rf_explicit or rf_path.exists():
        try:
            rf_data = strict_json(rf_path.read_text(encoding="utf-8-sig"))
            errors.extend(lint_run_facts(rf_data, scoped_ids, required_rf, roots=roots))
        except (OSError, ValueError) as exc:
            errors.append(f"Cannot read run_facts {rf_path}: {exc}")
    elif required_rf:
        missing = ", ".join(sorted(required_rf))
        errors.append(f"Missing run_facts.json beside audit.json for tasks with failing/zero-credit runs: {missing}")
    return errors


def add_checks(ap):
    ap.add_argument("--evidence-root", type=pathlib.Path, default=pathlib.Path.cwd(),
                    help="Resolve local evidence and receipts from this directory (default: current directory)")
    ap.add_argument("--allow-link-root", action="append", default=[], type=pathlib.Path,
                    help="Additional trusted directory for linked evidence (repeatable)")
    ap.add_argument("--run-facts", type=pathlib.Path,
                    help="Optional Hunter run_facts.json (default: run_facts.json beside audit.json when present)")
    ap.add_argument("--trace-summary", action="append", default=[], type=pathlib.Path,
                    help="Optional trace_summary JSON file(s) used to verify run_facts obligations (repeatable; default auto-discovers trace_summary*.json)")
    ap.add_argument("--task-col", help="Explicit task ID column or receipt JSON field name (overrides task_col recorded in trace_summary*.json)")
    ap.add_argument("--finish-reason", help="Judge completion signal from the host")
    ap.add_argument("--hunter-finish-reason", help="Hunter completion signal from the host")


def _norm_rel_path(val: str) -> str:
    return val.strip().replace("\\", "/").lstrip("./")


def _paths_match(cited_file: str, dossier_file: str, roots=None, root_id=None) -> bool:
    if root_id and roots:
        # The dossier path is relative to the scan directory, which may be
        # nested inside the evidence root. A suffix alone is ambiguous.
        try:
            resolved = reference_file(cited_file, roots, require_lines=False)
            if resolved is None:
                return False
            rel = pathlib.Path(dossier_file.replace("\\", "/"))
            cited = roots[0] / cited_file.replace("\\", "/")
            depth = len(rel.parts)
            for path in (cited, resolved):
                if depth and depth < len(path.parts) and pathlib.Path(*path.parts[-depth:]) == rel:
                    if scan_root_id(path.parents[depth - 1]) == root_id:
                        return True
        except (OSError, RuntimeError, ValueError):
            pass
        return False

    # Older summaries lack a scan directory identifier.
    c_norm = _norm_rel_path(cited_file)
    d_norm = _norm_rel_path(dossier_file)
    if not c_norm or not d_norm:
        return False
    if c_norm == d_norm or c_norm.endswith("/" + d_norm) or d_norm.endswith("/" + c_norm):
        return True
    if roots:
        try:
            c_real = reference_file(c_norm, roots, require_lines=False)
            d_real = reference_file(d_norm, roots, require_lines=False)
            if c_real is not None and d_real is not None and c_real == d_real:
                return True
        except (OSError, RuntimeError, ValueError):
            pass
    return False


def _load_trace_summary_index(
    audit_path: pathlib.Path,
    trace_summaries: list[pathlib.Path] | None,
) -> dict[str, Any]:
    """Index artifact_dossier entries, pass thresholds, and task_col from all linked trace_summary*.json files."""
    summary_paths, _ = _discover_trace_summaries(audit_path, trace_summaries)
    by_task: dict[str, list[dict[str, Any]]] = {}
    task_thresholds: dict[str, set[float]] = {}
    global_thresholds: set[float] = set()
    task_cols: dict[str, set[str | None]] = {}
    global_task_cols: set[str | None] = set()
    for sp in summary_paths:
        try:
            summary = strict_json(sp.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if not isinstance(summary, dict):
            continue
        raw_th = summary.get("pass_threshold")
        th = float(raw_th) if isinstance(raw_th, (int, float)) and not isinstance(raw_th, bool) else None
        if th is not None:
            global_thresholds.add(th)
        raw_tc = summary.get("task_col")
        tc = raw_tc if isinstance(raw_tc, str) and raw_tc.strip() else None
        global_task_cols.add(tc)
        for row in summary.get("tasks") or []:
            if isinstance(row, dict) and isinstance(row.get("task_id"), str) and row["task_id"].strip():
                rtid = row["task_id"].strip()
                if th is not None:
                    task_thresholds.setdefault(rtid, set()).add(th)
                task_cols.setdefault(rtid, set()).add(tc)
        for drow in summary.get("artifact_dossier") or []:
            if not isinstance(drow, dict):
                continue
            tid = drow.get("task_id")
            if not isinstance(tid, str) or not tid.strip():
                continue
            tid = tid.strip()
            if th is not None:
                task_thresholds.setdefault(tid, set()).add(th)
            task_cols.setdefault(tid, set()).add(tc)
            raw_rec = drow.get("receipt")
            rec_file, rec_start, rec_end = (parse_ref_lines(raw_rec) if isinstance(raw_rec, str) and raw_rec.strip() else (None, None, None))
            artifacts = [a for a in (drow.get("artifacts") or []) if isinstance(a, str) and a.strip()]
            entry = {
                "scan_root_id": summary.get("scan_root_id"),
                "receipt_file": rec_file,
                "receipt_line": rec_start,
                "receipt_line_end": rec_end,
                "artifacts": artifacts,
                "reward": drow.get("reward"),
                "explicit_passed": drow.get("explicit_passed"),
                "passed": drow.get("passed"),
                "threshold": th,
                "task_col": tc,
            }
            by_task.setdefault(tid, []).append(entry)
    return {
        "by_task": by_task,
        "task_thresholds": task_thresholds,
        "global_thresholds": global_thresholds,
        "task_cols": task_cols,
        "global_task_cols": global_task_cols,
    }


def _resolve_receipt_task_col(
    cli_task_col: str | None,
    tid: str,
    ref: str,
    summary_index: dict[str, Any] | None,
    roots=None,
) -> str | None:
    if cli_task_col:
        return cli_task_col
    if not summary_index:
        return None
    matched = _match_dossier_entries(tid, ref, summary_index, roots=roots)
    if matched:
        m_cols = {m.get("task_col") for m in matched}
        return next(iter(m_cols)) if len(m_cols) == 1 else None
    task_cols_map = summary_index.get("task_cols") or {}
    if tid in task_cols_map:
        t_cols = task_cols_map[tid]
        return next(iter(t_cols)) if len(t_cols) == 1 else None
    g_cols = summary_index.get("global_task_cols") or set()
    return next(iter(g_cols)) if len(g_cols) == 1 else None


def _match_dossier_entries(
    tid: str,
    ref: str,
    summary_index: dict[str, Any],
    roots=None,
) -> list[dict[str, Any]]:
    entries = summary_index.get("by_task", {}).get(tid) or []
    if not entries:
        return []
    ref_file, ref_start, ref_end = parse_ref_lines(ref)
    matched: list[dict[str, Any]] = []
    for entry in entries:
        root_id = entry.get("scan_root_id")
        d_file = entry["receipt_file"]
        d_line = entry["receipt_line"]
        if d_file is not None:
            if d_line is not None and ref_start is not None and ref_end is not None:
                if not (ref_start <= d_line <= ref_end):
                    continue
            if _paths_match(ref_file, d_file, roots=roots, root_id=root_id):
                matched.append(entry)
        else:
            # Unscored harbor_tree trials keep candidate receipt paths inside artifacts
            if any(_paths_match(ref_file, art, roots=roots, root_id=root_id) for art in entry["artifacts"]):
                matched.append(entry)
    return matched


def load_checked(args):
    """Apply the same stage, inventory and receipt checks before rendering and linting."""
    path = args.audit_json
    try:
        audit = parse_stage_json(path.read_text(encoding="utf-8-sig"), finish_reason=args.finish_reason)
        roots = trusted_dirs((args.evidence_root, *args.allow_link_root))
    except (ValueError, OSError, RuntimeError) as exc:
        return None, [f"Cannot load audit or evidence roots: {exc}"]
    errors = lint_audit_json(audit)
    cli_task_col = getattr(args, "task_col", None)
    if cli_task_col is not None and not str(cli_task_col).strip():
        return None, ["--task-col must be a non-empty column or field name"]
    trace_summaries = getattr(args, "trace_summary", None) or None
    summary_index = _load_trace_summary_index(path, trace_summaries)
    errors.extend(lint_inputs(path, audit, args.candidates, args.task_ids,
                              getattr(args, "run_facts", None),
                              hunter_finish=args.hunter_finish_reason, roots=roots,
                              trace_summaries=trace_summaries,
                              summary_index=summary_index,
                              explicit_task_col=cli_task_col))
    if errors:
        return None, errors
    for task in audit["tasks"]:
        if task["verdict"].strip() != "Accepted":
            errors.extend(check_citations(task.get("evidence"), task["task_id"], roots))
            continue
        tid = task["task_id"].strip()
        basis = str(task.get("evidence_basis") or "").strip()
        # Support multiple evidence references joined by " and ".
        ref = task["execution_receipt"].strip()
        refs = re.split(r"(?<=\d) and (?=\S+/)", ref)
        task_ths = summary_index["task_thresholds"].get(tid) or summary_index["global_thresholds"]
        default_th = next(iter(task_ths)) if len(task_ths) == 1 else None
        graded_count = 0
        for item in refs:
            matched = _match_dossier_entries(tid, item, summary_index, roots=roots)
            item_th = default_th
            if matched:
                m_ths = {m["threshold"] for m in matched if m["threshold"] is not None}
                if len(m_ths) == 1:
                    item_th = next(iter(m_ths))
                if all(m["reward"] is None and m["explicit_passed"] is None for m in matched):
                    errors.append(f"Accepted task {tid}: {item}: Receipt is ungraded in trace_summary")
                    continue
                if basis == "pass-verified":
                    graded_m = [m for m in matched if m["reward"] is not None or m["explicit_passed"] is not None]
                    if graded_m and all(
                        m["passed"] is False
                        or (m["passed"] is None and m["threshold"] is not None and m["reward"] is not None and m["reward"] < m["threshold"])
                        for m in graded_m
                    ):
                        errors.append(
                            f"Accepted task {tid}: {item}: Receipt did not pass in trace_summary and cannot back pass-verified"
                        )
                        continue
            receipt_task_col = _resolve_receipt_task_col(cli_task_col, tid, item, summary_index, roots=roots)
            try:
                status = check_receipt(
                    item,
                    tid,
                    roots,
                    require_pass=(basis == "pass-verified"),
                    require_graded=(len(refs) == 1),
                    pass_threshold=item_th,
                    explicit_task_col=receipt_task_col,
                )
                if len(refs) > 1:
                    # For paired citations, check if at least one item provides a graded receipt
                    try:
                        check_receipt(
                            item,
                            tid,
                            roots,
                            require_pass=(basis == "pass-verified"),
                            require_graded=True,
                            pass_threshold=item_th,
                            explicit_task_col=receipt_task_col,
                        )
                        graded_count += 1
                    except ValueError:
                        pass
                else:
                    graded_count += 1
                if status == "remote":
                    print(f"Note: {tid} remote receipt was not fetched.", file=sys.stderr)
                elif status == "large":
                    print(f"Note: {tid} receipt exceeds 1 MB. Checked file presence only.", file=sys.stderr)
            except (OSError, RuntimeError, ValueError) as exc:
                errors.append(f"Accepted task {tid}: {item}: {exc}")
        if len(refs) > 1 and graded_count == 0 and not any(e.startswith(f"Accepted task {tid}:") for e in errors):
            errors.append(f"Accepted task {tid}: paired receipts contain no grading score or pass flag")
    return audit, errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic quality linter for BenchAuditor audit reports and audit.json.")
    ap.add_argument("report", type=pathlib.Path, help="Path to Markdown audit report")
    ap.add_argument("--audit-json", type=pathlib.Path, help="Optional structured audit.json to validate alongside the report")
    ap.add_argument("--candidates", type=pathlib.Path, help="Optional Hunter candidates.json to reconcile against audit.json finding_reviews")
    ap.add_argument("--task-ids", type=pathlib.Path, help="Task list (default: task_ids.json beside audit.json)")
    add_checks(ap)
    args = ap.parse_args(argv)

    if not args.report.exists():
        print(f"ERROR: file not found: {args.report}", file=sys.stderr)
        return 2

    md_text = args.report.read_text(encoding="utf-8")
    errs = lint_markdown(md_text)
    if args.audit_json:
        adata, problems = load_checked(args)
        errs.extend(problems)
        if adata is not None:
            errs.extend(lint_report_against_audit_json(md_text, adata))
    elif args.candidates or args.task_ids or args.run_facts or args.finish_reason or args.hunter_finish_reason or args.allow_link_root or args.task_col is not None:
        errs.append("Structured checks require --audit-json")
    else:
        print("Markdown only. Coverage, candidates and receipts were not checked.", file=sys.stderr)

    if errs:
        print(f"FAIL ({len(errs)} issues) in {args.report}:")
        for e in errs:
            print(f"  - {e}")
        return 1
    print(f"OK: {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
