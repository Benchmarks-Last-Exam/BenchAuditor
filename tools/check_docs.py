#!/usr/bin/env python3
"""Check the two READMEs offline. Never execute Markdown as a shell script."""

import html
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "skills/benchauditor"
SKILL = ROOT / FOLDER
REPO = "Benchmarks-Last-Exam/BenchAuditor"
INSTALL = f"npx skills add {REPO}"
CLAUDE = f"claude plugin install benchauditor --marketplace {REPO}"
CODEX_SKILL = f"$skill-installer install https://github.com/{REPO}/tree/main/{FOLDER}"
ZIP = f"https://github.com/{REPO}/releases/latest/download/BenchAuditor.zip"
AGENTS = """claude-code cursor codex gemini-cli github-copilot opencode
            windsurf kimi-code-cli qwen-code codebuddy trae trae-cn""".split()
DEMO = [
    ["scripts/scan_traces.py", "$demo/traces", "--task-ids", "$demo/task_ids.json",
     "--full-score", "1", "--out", "$out/trace_summary.json"],
    ["scripts/render_report.py", "$demo/audit.json", "--out", "$out/audit_report.md"],
    ["scripts/lint_report.py", "$out/audit_report.md", "--audit-json", "$demo/audit.json"],
]


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def sections(path):
    """Separate prose from the fenced examples used in this repository."""
    text = path.read_text(encoding="utf-8")
    fences = re.compile(r"^```([^\n]*)\n(.*?)^```[ \t]*$", re.M | re.S)
    prose = fences.sub("", text)
    check("```" not in prose, f"{path.name}: unclosed code fence")
    return prose, [(lang.strip(), body.strip()) for lang, body in fences.findall(text)]


def heading_text(heading):
    return html.unescape(re.sub(r"<[^>]+>", "", heading)).strip()


def anchors(path):
    text, _ = sections(path)
    ids = set(re.findall(r"""\b(?:id|name)=["']([^"']+)["']""", text))
    for heading in re.findall(r"^#{1,6} +(.+)$", text, re.M):
        slug = re.sub(r"[^\w -]", "", heading_text(heading).lower()).replace(" ", "-")
        anchor = slug
        suffix = 0
        while anchor in ids:
            suffix += 1
            anchor = f"{slug}-{suffix}"
        ids.add(anchor)
    return ids


def check_links(path, text, translation):
    links = re.findall(r"\]\(\s*([^\s)]+)", text)
    links += re.findall(r"""\b(?:href|src|srcset)\s*=\s*["']([^"']*)["']""", text, re.I)
    check(translation in links, f"{path.name}: missing language link to {translation}")
    check(ZIP in links, f"{path.name}: missing latest release download {ZIP}")
    for link in links:
        parts = urlsplit(html.unescape(link.strip("<>")))
        if parts.scheme or parts.netloc:
            continue
        target = (path.parent / unquote(parts.path)).resolve() if parts.path else path
        check(link and target.is_relative_to(ROOT) and target.exists(),
              f"{path.name}: missing target {link!r}")
        if parts.fragment:
            check(target.suffix == ".md" and unquote(parts.fragment) in anchors(target),
                  f"{path.name}: missing section {link}")


def read_examples(filename, translation):
    path = ROOT / filename
    text, blocks = sections(path)
    title = heading_text(text.partition("\n")[0])
    check(title.split() == ["#", "BenchAuditor"], f"{filename}: check the project title")
    check_links(path, text, translation)
    agents = re.findall(r"^\|.*?`-a ([a-z-]+)`", text, re.M)
    check(sorted(agents) == sorted(AGENTS), f"{filename}: check the agent options table")
    examples = [(lang, body) for lang, body in blocks if lang in ("bash", "powershell", "jsonl", "csv")]
    for command in (("bash", INSTALL), ("bash", CLAUDE), ("text", CODEX_SKILL)):
        check(command in blocks, f"{filename}: missing installation command {command[1]}")
    for lang, prefix in (("bash", ["python3"]), ("powershell", ["python", "-X", "utf8"])):
        demos = [body for tag, body in examples if tag == lang and "scan_traces.py" in body]
        check(len(demos) == 1, f"{filename}: expected one {lang} demo")
        demo = demos[0]
        # A single-agent install can use its own directory instead of .agents/.
        roots = [".", ".agents", ".claude", ".codebuddy", ".trae", "agent"]
        if lang == "bash":
            search = "for base in " + " ".join(roots) + "; do"
            fallback, change_dir = "skill=.", 'cd "$skill"'
        else:
            search = "foreach ($base in " + ", ".join(f'"{p}"' for p in roots) + ")"
            fallback, change_dir = '$skill = "."', "Push-Location $skill"
        expected = (search, fallback, f'"$base/{FOLDER}/SKILL.md"', f'"$base/{FOLDER}"',
                    change_dir, "examples/mini-bench")
        check(all(part in demo for part in expected), f"{filename}: check {lang} demo path selection")
        commands = [shlex.split(line) for line in demo.splitlines() if line.lstrip().startswith("python")]
        check(commands == [prefix + args for args in DEMO], f"{filename}: check {lang} demo commands")
    return examples


def run_examples(examples, out):
    # Use only the argument lists defined above, independently of the README text.
    def run(args):
        subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=SKILL, check=True)

    for args in DEMO:
        run([a.replace("$demo", "examples/mini-bench").replace("$out", str(out)) for a in args])
    summary = json.loads((out / "trace_summary.json").read_text(encoding="utf-8"))
    check(summary["total_trials"] == 2 and summary["missing_trace_tasks"] == ["task-unrun-gpu"],
          "Expected two scored runs and one missing run in the demo")
    report = (out / "audit_report.md").read_text(encoding="utf-8")
    check(report == (SKILL / "examples/sample-report.md").read_text(encoding="utf-8"),
          "Generated report differs from the sample")

    for fmt in ("jsonl", "csv"):
        samples = [body for lang, body in examples if lang == fmt]
        check(len(samples) == 1, f"Expected one {fmt} sample")
        sample = out / f"runs.{fmt}"
        sample.write_text(samples[0] + "\n", encoding="utf-8")
        result = out / f"{fmt}.json"
        run(["scripts/scan_traces.py", str(sample), "--out", str(result)])
        scan = json.loads(result.read_text(encoding="utf-8"))
        check(scan["total_trials"] == 1 and scan["tasks"][0]["passed_count"] == 1
              and scan["tasks"][0]["task_id"] == "sum-01" and len(scan["artifact_dossier"]) == 1
              and not scan["dropped_record_count"], f"Expected one passing sum-01 run in {fmt}")


if __name__ == "__main__":
    english = read_examples("README.md", "README.zh-CN.md")
    chinese = read_examples("README.zh-CN.md", "README.md")
    check(english == chinese, "README commands and input examples differ between languages")
    with tempfile.TemporaryDirectory() as tmp:
        run_examples(english, Path(tmp))
    print("OK: English and Chinese README links, installation commands, demo and run formats")
