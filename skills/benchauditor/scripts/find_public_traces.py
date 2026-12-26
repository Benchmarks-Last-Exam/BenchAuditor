#!/usr/bin/env python3
"""Zero-dependency public trajectory discovery & lightweight preflight tool.

Supports privacy-aware network modes (`offline`, `public`, `auto`), full
HuggingFace API `Link: rel="next"` pagination, revision pinning, and streamed
byte-budget enforcement.

Usage:
    # 1. Public benchmark discovery
    python3 find_public_traces.py --query "<benchmark-name>" --network-mode public

    # 2. Offline-only README link scan (zero external network requests)
    python3 find_public_traces.py --readme /path/to/README.md --network-mode offline

    # 3. Inspect the current main branch of a public dataset
    python3 find_public_traces.py --inspect-hf <org>/<dataset> --revision main --network-mode public

    # 4. Selectively download ONLY lightweight verifier receipts (streamed <= 25 MB cap)
    python3 find_public_traces.py --inspect-hf org/dataset --network-mode public \
        --fetch-receipts ./traces_receipts --max-mb 25
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

USER_AGENT = "benchauditor/0.1.0 (public-trace-discovery)"

RECEIPT_NAMES = {
    "reward.json",
    "reward.txt",
    "ctrf.json",
    "test-stdout.txt",
    "test-stderr.txt",
    "result.json",
    "result.txt",
    "verifier.json",
    "run_meta.json",
    "results.json",
    "summary.json",
    "grade.json",
    "verifier-result.json",
    "harbor-trial-result.json",
    "scores.json",
    "leaderboard.json",
}

RECEIPT_EXTS = (".csv", ".tsv")


def _is_public_host(host: str) -> bool:
    if not host or host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith((".local", ".internal")):
        return False
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_global
    except ValueError:
        return "." in host


def _parse_next_link(link_header: str | None, base_url: str = "", allowed_host: str | None = None) -> str | None:
    if not link_header:
        return None
    for part in link_header.split(","):
        if 'rel="next"' in part:
            m = re.search(r"<([^>]+)>", part)
            if m:
                href = m.group(1).strip()
                resolved = urllib.parse.urljoin(base_url, href) if base_url else href
                if allowed_host:
                    p = urllib.parse.urlparse(resolved)
                    if p.scheme != "https" or (p.hostname or "").lower() != allowed_host.lower():
                        return None
                return resolved
    return None


def _http_get_json_with_headers(url: str, timeout: int = 20) -> tuple[Any, dict[str, str]]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            headers = {k.lower(): v for k, v in resp.headers.items()}
            return json.loads(resp.read().decode("utf-8", errors="replace")), headers
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return {"_error": str(exc), "_url": url}, {}


def _http_get_json(url: str, timeout: int = 15) -> Any:
    data, _ = _http_get_json_with_headers(url, timeout=timeout)
    return data


def is_lightweight_receipt(rel_path: str, size_bytes: int | None = None) -> bool:
    """Return True if a file path is a lightweight verifier receipt or summary."""
    p = rel_path.lower().strip("/")
    name = p.rsplit("/", 1)[-1]
    if size_bytes is not None and size_bytes > 5 * 1024 * 1024:
        return False
    if name in RECEIPT_NAMES:
        return True
    if name.endswith(RECEIPT_EXTS) and (
        "result" in p or "score" in p or "summary" in p or "eval" in p or "leaderboard" in p or "/" not in p
    ):
        return True
    if "/verifier/" in f"/{p}" and name.endswith((".txt", ".json", ".log")):
        return True
    if "/analysis/" in f"/{p}" and name.endswith((".json", ".csv", ".md")):
        return True
    return False


def score_candidate(name: str, description: str, downloads: int = 0) -> int:
    """Heuristic relevance score prioritizing real trajectory/eval dumps."""
    blob = f"{name} {description}".lower()
    score = 0
    for kw, pts in (
        ("trajector", 40),
        ("trace", 35),
        ("rollout", 35),
        ("experiment", 25),
        ("leaderboard", 20),
        ("eval", 15),
        ("result", 15),
        ("run", 10),
        ("log", 10),
        ("harbor", 10),
    ):
        if kw in blob:
            score += pts
    if downloads >= 1000:
        score += 15
    elif downloads >= 100:
        score += 8
    elif downloads >= 10:
        score += 3
    return score


def extract_readme_links(text: str) -> list[dict[str, str]]:
    """Extract public HuggingFace dataset, GitHub, and cloud bucket links by verified hostname."""
    urls = sorted(set(re.findall(r"https?://[^\s\)\]>\"'`]+", text)))
    out = []
    for u in urls:
        u_clean = u.rstrip(".,;:")
        parsed = urllib.parse.urlparse(u_clean)
        host = (parsed.hostname or "").lower()
        path_low = (parsed.path or "").lower()
        if not _is_public_host(host):
            continue
        kind = None
        if host in ("huggingface.co", "www.huggingface.co") and path_low.startswith("/datasets/"):
            kind = "hf_dataset"
        elif host in ("github.com", "www.github.com") and any(
            k in path_low for k in ("trajector", "experiment", "leaderboard", "eval", "trace", "run", "result")
        ):
            kind = "github_traces"
        elif any(host == d or host.endswith("." + d) for d in ("s3.amazonaws.com", "storage.googleapis.com", "r2.dev")) or host in ("wandb.ai", "www.wandb.ai"):
            kind = "cloud_bucket"
        elif "leaderboard" in path_low or "leaderboard" in host:
            kind = "leaderboard_or_eval"
        if kind:
            out.append({"kind": kind, "url": u_clean})
    return out


def search_huggingface(query: str, limit: int = 8) -> tuple[list[dict[str, Any]], list[str]]:
    seen: dict[str, dict[str, Any]] = {}
    warnings: list[str] = []
    clean_q = re.sub(r"['\"`]", "", query).strip()
    q_variants = [f"{clean_q} trajectories", clean_q]
    if clean_q != query:
        q_variants.append(query)
    for q in q_variants:
        url = f"https://huggingface.co/api/datasets?search={urllib.parse.quote(q)}&limit={limit}&sort=downloads&direction=-1"
        data = _http_get_json(url)
        if isinstance(data, dict) and "_error" in data:
            warnings.append(f"HF search failed for {q!r}: {data['_error']}")
            continue
        if not isinstance(data, list):
            continue
        for item in data:
            repo_id = item.get("id") or item.get("_id")
            if not repo_id or repo_id in seen:
                continue
            desc = str(item.get("description") or "")
            tags = " ".join(str(t) for t in (item.get("tags") or []))
            dl = int(item.get("downloads") or 0)
            rel = score_candidate(repo_id, f"{desc} {tags}", dl)
            seen[repo_id] = {
                "source": "huggingface",
                "repo_id": repo_id,
                "url": f"https://huggingface.co/datasets/{repo_id}",
                "downloads": dl,
                "likes": int(item.get("likes") or 0),
                "relevance_score": rel,
                "likely_traces": any(k in f"{repo_id} {desc}".lower() for k in ("trajector", "trace", "rollout", "eval", "run", "log", "result", "leaderboard")),
            }
    ranked = sorted(seen.values(), key=lambda x: (-x["relevance_score"], -x["downloads"]))
    return ranked[:limit], warnings


def search_github(query: str, limit: int = 5) -> tuple[list[dict[str, Any]], list[str]]:
    warnings: list[str] = []
    q_enc = urllib.parse.quote(f"{query} trajectories OR leaderboard OR evals OR benchmark")
    url = f"https://api.github.com/search/repositories?q={q_enc}&sort=stars&order=desc&per_page={limit}"
    data = _http_get_json(url)
    if isinstance(data, dict) and "_error" in data:
        warnings.append(f"GitHub search failed: {data['_error']}")
        return [], warnings
    items = data.get("items") if isinstance(data, dict) else []
    results = []
    for it in items or []:
        full = it.get("full_name") or ""
        desc = it.get("description") or ""
        stars = int(it.get("stargazers_count") or 0)
        results.append({
            "source": "github",
            "repo_id": full,
            "url": it.get("html_url") or "",
            "stars": stars,
            "description": desc[:160],
            "relevance_score": score_candidate(full, desc, stars),
        })
    results.sort(key=lambda x: (-x["relevance_score"], -x["stars"]))
    return results[:limit], warnings


def inspect_hf_dataset(
    repo_id: str,
    revision: str = "main",
    max_entries: int = 20000,
    max_pages: int = 25,
) -> dict[str, Any]:
    """Inspect a HuggingFace dataset file tree with full Link-header pagination."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo_id):
        return {"repo_id": repo_id, "revision": revision, "error": f"Invalid HuggingFace dataset repo_id: {repo_id!r}"}
    rev_enc = urllib.parse.quote(revision, safe="")
    next_url: str | None = f"https://huggingface.co/api/datasets/{repo_id}/tree/{rev_enc}?recursive=true"
    all_entries: list[dict[str, Any]] = []
    pages_fetched = 0
    truncated = False

    while next_url and pages_fetched < max_pages and len(all_entries) < max_entries:
        data, headers = _http_get_json_with_headers(next_url, timeout=25)
        if isinstance(data, dict) and "_error" in data:
            if pages_fetched == 0:
                return {"repo_id": repo_id, "revision": revision, "error": data["_error"]}
            truncated = True
            break
        if not isinstance(data, list):
            if pages_fetched == 0:
                return {"repo_id": repo_id, "revision": revision, "error": "Unexpected HF tree API response"}
            truncated = True
            break
        all_entries.extend(data)
        pages_fetched += 1
        next_url = _parse_next_link(headers.get("link"), base_url=next_url, allowed_host="huggingface.co")

    if next_url or len(all_entries) >= max_entries:
        truncated = True
    all_entries = all_entries[:max_entries]

    total_files = 0
    total_bytes = 0
    receipts: list[dict[str, Any]] = []
    heavy_files: list[dict[str, Any]] = []
    for entry in all_entries:
        if entry.get("type") != "file":
            continue
        path = str(entry.get("path") or "")
        size = int(entry.get("size") or (entry.get("lfs") or {}).get("size") or 0)
        total_files += 1
        total_bytes += size
        if is_lightweight_receipt(path, size):
            receipts.append({"path": path, "size_bytes": size})
        elif size >= 10 * 1024 * 1024:
            heavy_files.append({"path": path, "size_mb": round(size / (1024 * 1024), 2)})

    receipt_bytes = sum(r["size_bytes"] for r in receipts)
    return {
        "repo_id": repo_id,
        "revision": revision,
        "url": f"https://huggingface.co/datasets/{repo_id}/tree/{revision}",
        "pages_fetched": pages_fetched,
        "inspected_entries": len(all_entries),
        "truncated": truncated,
        "total_files": total_files,
        "total_size_mb": round(total_bytes / (1024 * 1024), 2),
        "receipt_file_count": len(receipts),
        "receipt_total_mb": round(receipt_bytes / (1024 * 1024), 2),
        "sample_receipts": [r["path"] for r in receipts[:12]],
        "largest_heavy_files": sorted(heavy_files, key=lambda x: -x["size_mb"])[:5],
        "_all_receipts": receipts,
    }


def fetch_hf_receipts(
    repo_id: str,
    receipts: list[dict[str, Any]],
    out_dir: pathlib.Path,
    max_mb: float,
    revision: str = "main",
) -> dict[str, Any]:
    """Download lightweight receipts with strict streamed byte-budget enforcement."""
    out_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = int(max_mb * 1024 * 1024)
    rev_enc = urllib.parse.quote(revision, safe="")
    downloaded = 0
    downloaded_bytes = 0
    transferred_bytes = 0
    skipped = 0
    errors: list[str] = []

    out_root = out_dir.resolve()
    for r in receipts:
        if transferred_bytes >= max_bytes:
            skipped += 1
            continue
        raw_rel = str(r["path"])
        if "\\" in raw_rel or raw_rel.startswith("/") or ".." in pathlib.PurePosixPath(raw_rel).parts:
            errors.append(f"Blocked unsafe path outside output directory: {raw_rel!r}")
            continue
        rel = raw_rel.lstrip("/")
        dst = (out_root / rel).resolve()
        try:
            dst.relative_to(out_root)
        except ValueError:
            errors.append(f"Blocked unsafe path outside output directory: {raw_rel!r}")
            continue
        encoded = urllib.parse.quote(rel, safe="/")
        url = f"https://huggingface.co/datasets/{repo_id}/resolve/{rev_enc}/{encoded}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            chunks: list[bytes] = []
            file_bytes = 0
            exceeded = False
            with urllib.request.urlopen(req, timeout=20) as resp:
                while True:
                    remaining = max_bytes - transferred_bytes
                    if remaining <= 0:
                        exceeded = True
                        break
                    chunk = resp.read(min(65536, remaining + 1))
                    if not chunk:
                        break
                    transferred_bytes += len(chunk)
                    file_bytes += len(chunk)
                    if transferred_bytes > max_bytes:
                        exceeded = True
                        break
                    chunks.append(chunk)
            if exceeded:
                skipped += 1
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b"".join(chunks))
            downloaded += 1
            downloaded_bytes += file_bytes
        except Exception as exc:
            errors.append(f"{rel}: {exc}")

    return {
        "out_dir": str(out_dir),
        "revision": revision,
        "downloaded_files": downloaded,
        "downloaded_mb": round(downloaded_bytes / (1024 * 1024), 2),
        "transferred_mb": round(transferred_bytes / (1024 * 1024), 2),
        "skipped_by_budget": skipped,
        "errors": errors[:10],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Discover and preflight public benchmark trajectories (zero dependencies).")
    ap.add_argument("--query", help="Published benchmark name to search on HuggingFace & GitHub (replace with the benchmark name).")
    ap.add_argument("--readme", type=pathlib.Path, help="Optional local README.md to scan for trace/leaderboard links.")
    ap.add_argument("--inspect-hf", help="HuggingFace dataset ID (org/name) to preflight file sizes and receipts.")
    ap.add_argument("--revision", default="main", help="Pinned HuggingFace git revision/branch/commit (default: main).")
    ap.add_argument("--fetch-receipts", type=pathlib.Path, help="Optional output directory to download lightweight receipts from --inspect-hf.")
    ap.add_argument("--max-mb", type=float, default=25.0, help="Strict streamed byte cap in MB for --fetch-receipts (default: 25).")
    ap.add_argument("--max-pages", type=int, default=25, help="Max HF tree API pages to follow (default: 25).")
    ap.add_argument("--network-mode", choices=("offline", "public", "auto"), default="auto",
                    help="Privacy mode: offline (no HTTP), public (allow external search), auto (HTTP only for explicit public URLs/datasets).")
    ap.add_argument("--limit", type=int, default=8, help="Max candidates per source (default: 8).")
    ap.add_argument("--out", type=pathlib.Path, help="Optional JSON output path.")
    args = ap.parse_args(argv)

    if not args.query and not args.readme and not args.inspect_hf:
        ap.error("Provide at least one of --query, --readme, or --inspect-hf.")

    report: dict[str, Any] = {"network_mode": args.network_mode, "warnings": []}
    had_fatal_error = False

    readme_links: list[dict[str, str]] = []
    if args.readme:
        if args.readme.exists():
            readme_links = extract_readme_links(args.readme.read_text(encoding="utf-8", errors="ignore"))
            report["readme_links"] = readme_links
        else:
            report["warnings"].append(f"README not found: {args.readme}")
            had_fatal_error = True

    if args.query:
        if args.network_mode != "public":
            report["warnings"].append(
                f"Skipped external --query search in `{args.network_mode}` privacy mode to protect unpublished benchmark names. "
                "Re-run with `--network-mode public` for published benchmarks."
            )
        else:
            hf_res, hf_w = search_huggingface(args.query, limit=args.limit)
            gh_res, gh_w = search_github(args.query, limit=min(5, args.limit))
            report["query"] = args.query
            report["huggingface_candidates"] = hf_res
            report["github_candidates"] = gh_res
            report["warnings"].extend(hf_w + gh_w)
            if hf_w and gh_w and not hf_res and not gh_res:
                had_fatal_error = True

    if args.inspect_hf:
        if args.network_mode == "offline":
            report["warnings"].append("Blocked --inspect-hf in `offline` privacy mode.")
            had_fatal_error = True
        else:
            info = inspect_hf_dataset(args.inspect_hf, revision=args.revision, max_pages=args.max_pages)
            all_receipts = info.pop("_all_receipts", [])
            report["hf_preflight"] = info
            if "error" in info:
                had_fatal_error = True
            elif args.fetch_receipts and all_receipts:
                report["fetch_result"] = fetch_hf_receipts(
                    args.inspect_hf, all_receipts, args.fetch_receipts, args.max_mb, revision=args.revision
                )
                if report["fetch_result"]["errors"] and report["fetch_result"]["downloaded_files"] == 0:
                    had_fatal_error = True

    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(text)
    return 1 if had_fatal_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
