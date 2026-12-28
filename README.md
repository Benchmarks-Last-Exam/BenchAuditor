# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/benchauditor-light.svg"><img src="docs/benchauditor.svg" width="32" alt=""></picture>&nbsp;BenchAuditor

<p align="center">
  <a href="README.zh-CN.md">Simplified Chinese</a>&nbsp;·
  <a href="#how-benchauditor-finds-errors">Method</a>&nbsp;·
  <a href="#quick-start">Quick&nbsp;start</a>&nbsp;·
  <a href="#how-a-review-works">Workflow</a>&nbsp;·
  <a href="#report-preview">Report</a>&nbsp;·
  <a href="#offline-demo">Demo</a>&nbsp;·
  <a href="#installation-and-updates">Install</a>&nbsp;·
  <a href="#faq">FAQ</a>&nbsp;·
  <a href="#research-background">Research</a>
</p>

![Benchmarks’ Last Exam. Audit the tasks behind the scores.](docs/cover-en.webp)

<p align="center">
  <a href="https://github.com/Benchmarks-Last-Exam/BenchAuditor/actions/workflows/ci.yml"><img src="docs/badges/ci.svg" alt="CI on GitHub Actions" height="26"></a>
  <a href="#offline-demo"><img src="docs/badges/python.svg" alt="Python 3.10+" height="26"></a>
  <a href="skills/benchauditor/SKILL.md"><img src="docs/badges/skills.svg" alt="Read SKILL.md" height="26"></a>
  <a href="LICENSE"><img src="docs/badges/license.svg" alt="MIT license" height="26"></a>
</p>

**We use benchmarks to test AI. Who tests the benchmarks?**

BenchAuditor is an open-source [Agent Skill](https://agentskills.io/home) from [Benchmarks’ Last Exam (BLE)](https://benchmarks-last-exam.com/). It compares what a task asks the model to do with what the grading code actually checks.

If a score surprises you, add the model’s submission and grading record from that run. BenchAuditor can trace the score to specific rules without asking the model to repeat the task. [See the evidence in a sample report](#report-preview).

## Vision

*Let the real world define AI progress.*

## How BenchAuditor finds errors

Equally valid solutions should earn equal credit. Errors that change the outcome should cost points.

<picture>
  <source media="(max-width: 640px)" srcset="docs/method-en-mobile.svg">
  <img src="docs/method-en.svg" alt="BLE audit workflow. Compare the task, environment and verifier. Trace evidence both ways, challenge proposed refusals and assign a task verdict. Human reviewers resolve disputes." width="100%">
</picture>

[Open the full diagram](docs/method-en.svg) · Adapted from Figure 1 of the BLE paper. The BLE team runs [controlled experiments](#research-background) and reviews disputed cases separately.

**Two-way checks.** The agent compares the task requirements, environment and grading code. It looks for submissions a suspect rule might misgrade and traces unexpected scores back to the rules.

**Score tracing.** The agent matches each run’s recorded actions and final submission to the component scores before clipping or averaging.

**Review and verdict.** The reviewer looks for counterevidence in the original files and explains why each concern was confirmed, dismissed or left open.

## Quick start

Use Claude Code, Cursor, Codex, Gemini CLI, GitHub Copilot, OpenCode or another agent that supports skills. It needs to read and write files and run **Python 3.10+**. The scripts use only the standard library.

We recommend running BenchAuditor with a compatible agent harness and a model suited to long-running tasks and subagent delegation, such as GPT-Astra 6.3, Gemini Neon or Claude Opus 5.X.

### 1. Install in your project

Run the [skills CLI](https://github.com/vercel-labs/skills) from your project root. You’ll need Node.js 22.20+ and Git access to this repository. You can also [install without Node.js](#installation-and-updates).

```bash
npx skills add Benchmarks-Last-Exam/BenchAuditor
```

When `npx skills list` shows `benchauditor`, start a new session in the same project.

<details>
<summary>Choose one or more agents</summary>

Use `-a` to choose the agents. This example installs BenchAuditor for Claude Code and Cursor in the same project.

```bash
npx skills add Benchmarks-Last-Exam/BenchAuditor -a claude-code cursor
```

| Agent | Option |
| --- | --- |
| Claude Code | `-a claude-code` |
| Cursor | `-a cursor` |
| Codex | `-a codex` |
| Gemini CLI | `-a gemini-cli` |
| GitHub Copilot | `-a github-copilot` |
| OpenCode | `-a opencode` |
| Windsurf | `-a windsurf` |
| Kimi Code CLI | `-a kimi-code-cli` |
| Qwen Code | `-a qwen-code` |
| CodeBuddy | `-a codebuddy` |
| TRAE | `-a trae` |
| TRAE CN | `-a trae-cn` |

Use `--copy` if your project blocks symbolic links. Add `-g` for a global install where supported. See [agent names and installation paths](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).

</details>

### 2. Try the three bundled tasks

Paste this prompt into your agent to review the [fictional tasks](skills/benchauditor/examples/mini-bench/tasks/) and [simulated runs](skills/benchauditor/examples/mini-bench/traces/) included with the skill.

```text
Use benchauditor offline.
Open examples/mini-bench/ in the installed skill.
Audit the tasks using only tasks/ and traces/.
Skip the sample report and prewritten findings.
Save a new report with evidence for each verdict.
```

Check that the report covers **3 tasks** and **2 grading records**, then compare each verdict with the [sample report](skills/benchauditor/examples/sample-report.md). To try the scripts without a model, run the [offline demo](#offline-demo).

> [!NOTE]
> Offline mode disables external evidence searches. Your agent may still send files to its model provider and incur charges. Only share files you have permission to send. BenchAuditor reads existing runs without rerunning tasks or starting containers.

### 3. Review your own benchmark

Provide the task instructions, reference answers and grading rules, including any shared grading code. Choose a prompt and replace the example paths.

**With past runs**, pair each submission with its grading record. Passing and failing runs from different models can reveal unstated requirements.

```text
Use the benchauditor skill.
Review ./my-benchmark/ using the runs in ./my-traces/.
Check how each submission was scored.
Cite the evidence for each finding.
```

**With source files alone**, the agent can still confirm some defects, such as a wrong reference answer or a missing check.

```text
Use the benchauditor skill.
Review ./my-benchmark/ offline.
Use only the source files.
Compare each task with its grading rules.
Flag anything that needs a run to verify.
```

**For JSONL or CSV, pass the file path** (`./runs.jsonl` or `./runs.csv`). A directory scan looks for grading records such as `reward.json` and `grade.json` and can miss score tables.

<details>
<summary>Input folders, JSONL and CSV examples</summary>

Keep your layout if each run can be matched to a task and revision. This example uses a shared grader.

```text
my-benchmark/
├── tasks/
│   └── sum-01/
│       ├── prompt.txt
│       ├── input.txt
│       └── answer.txt
└── grader.py
my-traces/
└── sum-01/
    ├── output.txt
    └── verifier/
        └── reward.json
```

Use one JSONL record per attempt, with the submission and score together when available.

```jsonl
{"task_id":"sum-01","model":"demo","submission":"17","score":1,"passed":true}
```

Here’s the same attempt in long-form CSV.

```csv
task_id,model,submission,score,passed
sum-01,demo,17,1,true
```

Use the benchmark’s task IDs and include a score or an explicit pass flag. Supply the original submission separately if the row omits it. A wide table with one score column per model helps you choose runs to inspect, but it can’t show what the model submitted.

When running the scanner, set `--full-score` only if you know the maximum. Use `--pass-threshold` for the official pass mark. If the threshold is 3.5 out of 5, a score of 4 earns a pass but only partial credit.

</details>

## How a review works

![The Hunter compares tasks and grading rules, then checks existing runs. The Judge reviews each finding.](docs/review-en.webp)

The **Hunter** identifies a potential grading error, the rule behind it and how it might affect particular submissions. The **Judge** checks each concern against the original evidence and looks for errors the Hunter missed.

If your agent supports subagents, a separate Judge works in a fresh session. Otherwise, one agent makes both passes. Section 6 of the report records the review method.

### Five kinds of defects and the evidence behind them

| Code | What went wrong |
| --- | --- |
| C1 | The reference answer or grading logic is wrong. |
| C2 | The grader penalizes a valid solution for an unstated requirement. |
| C3 | The grader fails to check a key requirement. |
| C4 | The solver can access a hidden answer or bypass a required step and still earn credit. |
| C5 | Another serious problem makes the score unreliable. |

In `audit.json`, `observed` means a submission and its grading record show the error. A `source` finding follows directly from the task files and grading code.

BenchAuditor reviews up to five tasks per batch and produces one report. It checks that each task has a verdict and the Judge reviewed every concern.

[Review protocol](skills/benchauditor/SKILL.md#workflow) · [Evidence guide](skills/benchauditor/references/trace-signals.md) · [Checks against false positives](skills/benchauditor/references/false-positive-guards.md)

## Report preview

Sections 1–2 of `audit_report.md` give the revision, task count and evidence sources. [Section 5](skills/benchauditor/examples/sample-report.md#5-task-level-ledger) lists each verdict and its evidence. [Section 6](skills/benchauditor/examples/sample-report.md#6-audit-boundaries) explains the review method and its limits.

| 3 fictional tasks · 2 simulated grading records |
| :--- |
| [![Refused](docs/badges/refused.svg)](skills/benchauditor/examples/sample-report.md#refused) &nbsp; **[Currency conversion](skills/benchauditor/examples/mini-bench/tasks/task-future-fx/prompt.txt)** <br> The exchange rate available by the cutoff gave **100 USD**. The [grader](skills/benchauditor/examples/mini-bench/tasks/task-future-fx/rubric.json) expected **99.39 USD** based on a rate published later. The correct answer [earned zero](skills/benchauditor/examples/mini-bench/traces/task-future-fx/verifier/grade.json). |
| [![Doubtful](docs/badges/doubtful.svg)](skills/benchauditor/examples/sample-report.md#doubtful) &nbsp; **[GPU training](skills/benchauditor/examples/mini-bench/tasks/task-unrun-gpu/prompt.txt)** <br> Only the task instructions are available. Without the grader or a passing run, the reviewer can’t verify the scoring. |
| [![Accepted](docs/badges/accepted.svg)](skills/benchauditor/examples/sample-report.md#accepted) &nbsp; **[Integer sum](skills/benchauditor/examples/mini-bench/tasks/task-clean-sum/input.txt)** <br> The model submitted **17**, the exact sum. The [grading record](skills/benchauditor/examples/mini-bench/traces/task-clean-sum/verifier/reward.json) confirms it passed. |

Each [verdict](#how-benchauditor-finds-errors) applies to the **task**. A model can fail a sound task.

- **Refused** means the reviewer confirmed a material scoring defect.
- **Doubtful** means a material concern remains open or key evidence is missing. **Doubtful / Unverified** indicates missing evidence alone. A matching grading record or reference run can resolve it.
- **Accepted** requires a verified run of the grader on that task revision and no outstanding material concerns. Source files alone are insufficient.

For accepted tasks, `evidence_basis` records what the reviewer verified.

| Value | Evidence |
| --- | --- |
| `pass-verified` | A model or reference solution passed or earned full credit. |
| `continuous-scored` | The task has a continuous or partial-credit scale with no pass mark. The reviewer verified the score. |
| `fail-only-verified` | No passing run was available. The evidence met all four conditions for attributing failure to the solver. |

[Full report](skills/benchauditor/examples/sample-report.md) · [Structured findings](skills/benchauditor/examples/mini-bench/audit.json) · [Task files and runs](skills/benchauditor/examples/mini-bench/)

## Offline demo

Python can reproduce the sample report from [prewritten findings](skills/benchauditor/examples/mini-bench/audit.json). The scanner finds two scores and no run for `task-unrun-gpu`. The report uses saved verdicts, so editing a log alone won’t change them. For a new review, [ask your agent](#2-try-the-three-bundled-tasks).

Run the block for your system from the project or repository root. For global or custom installs, start in the `benchauditor/` folder containing `SKILL.md`. The commands print the report and save it with `trace_summary.json` in a temporary directory.

<details>
<summary>macOS and Linux</summary>

```bash
(
set -e
skill=.
for base in . .agents .claude .codebuddy .trae agent; do
  if [ -f "$base/skills/benchauditor/SKILL.md" ]; then
    skill="$base/skills/benchauditor"
    break
  fi
done
if [ ! -f "$skill/examples/mini-bench/task_ids.json" ]; then
  echo "Open the BenchAuditor skill folder first." >&2
  exit 1
fi
cd "$skill"
demo=examples/mini-bench
out=$(mktemp -d)
python3 scripts/scan_traces.py "$demo/traces" --task-ids "$demo/task_ids.json" --full-score 1 --out "$out/trace_summary.json"
python3 scripts/render_report.py "$demo/audit.json" --out "$out/audit_report.md"
python3 scripts/lint_report.py "$out/audit_report.md" --audit-json "$demo/audit.json"
cat "$out/audit_report.md"
)
```

</details>

<details>
<summary>Windows PowerShell</summary>

```powershell
$skill = "."
foreach ($base in ".", ".agents", ".claude", ".codebuddy", ".trae", "agent") {
  if (Test-Path "$base/skills/benchauditor/SKILL.md") {
    $skill = "$base/skills/benchauditor"
    break
  }
}
if (!(Test-Path "$skill/examples/mini-bench/task_ids.json")) {
  throw "Open the BenchAuditor skill folder first."
}
Push-Location $skill -ErrorAction Stop
try {
  $demo = "examples/mini-bench"
  $out = Join-Path $env:TEMP ("benchauditor-" + [guid]::NewGuid())
  New-Item -ItemType Directory -Path $out -ErrorAction Stop | Out-Null
  python -X utf8 scripts/scan_traces.py "$demo/traces" --task-ids "$demo/task_ids.json" --full-score 1 --out "$out/trace_summary.json"
  if ($LASTEXITCODE) { throw "Scan failed" }
  python -X utf8 scripts/render_report.py "$demo/audit.json" --out "$out/audit_report.md"
  if ($LASTEXITCODE) { throw "Render failed" }
  python -X utf8 scripts/lint_report.py "$out/audit_report.md" --audit-json "$demo/audit.json"
  if ($LASTEXITCODE) { throw "Report check failed" }
  Get-Content -Encoding utf8 "$out/audit_report.md"
} finally {
  Pop-Location
}
```

</details>

## Installation and updates

[Download BenchAuditor.zip](https://github.com/Benchmarks-Last-Exam/BenchAuditor/releases/latest/download/BenchAuditor.zip) · [Release history](https://github.com/Benchmarks-Last-Exam/BenchAuditor/releases)

The skills CLI, standalone ZIP and both plugins use the same [skill](skills/benchauditor/). Choose one method per agent. Before switching, back up your changes and remove the old installation.

<details>
<summary>Install in a project without Node.js</summary>

Copy the entire [`skills/benchauditor/`](skills/benchauditor/) folder into your agent’s skills directory. Keep the scripts, references and examples alongside `SKILL.md`. Paths are relative to the project root.

- `.agents/skills/` · Cursor, Codex, Gemini CLI, GitHub Copilot, OpenCode, Windsurf, Kimi Code CLI, Qwen Code
- `.claude/skills/` · Claude Code
- `.codebuddy/skills/` · CodeBuddy
- `.trae/skills/` · TRAE, TRAE CN
- `agent/skills/` · [Eve](https://github.com/vercel/eve/blob/main/docs/skills.mdx)

For Claude Code, check for `.claude/skills/benchauditor/SKILL.md`, then start a new session from the project root.

For Eve, copy the folder or extract the standalone ZIP into `agent/skills/`. Skills CLI 1.12.2 rewrites the skill’s version field when installing for Eve. This breaks the version check and suppresses update notices.

</details>

<details>
<summary>Install the standalone ZIP across projects</summary>

Download `BenchAuditor.zip`, which contains a single `benchauditor/` folder. GitHub’s **Source code** archive includes the whole repository.

Open a terminal in your downloads folder. For Claude Code, replace `.agents` with `.claude`. For other agents, check the [global installation path](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).

On macOS or Linux, run both commands.

```bash
mkdir -p ~/.agents/skills
unzip BenchAuditor.zip -d ~/.agents/skills
```

On Windows, use PowerShell.

```powershell
$skills = Join-Path $HOME ".agents/skills"
Expand-Archive -LiteralPath ".\BenchAuditor.zip" -DestinationPath $skills
Set-Location (Join-Path $skills "benchauditor")
```

Make sure `benchauditor/SKILL.md` is in the skills directory, then start a new session.

</details>

<details>
<summary>Install the Claude Code plugin</summary>

In a terminal with a recent version of Claude Code, run the following command.

```bash
claude plugin install benchauditor --marketplace Benchmarks-Last-Exam/BenchAuditor
```

Run `claude plugin details benchauditor@benchmarks-last-exam`. You should see one skill. Start a new session and try the [three bundled tasks](#2-try-the-three-bundled-tasks).

</details>

<details>
<summary>Use the Codex plugin or skill installer</summary>

For the **plugin**, run both commands with a recent Codex CLI.

```bash
codex plugin marketplace add https://github.com/Benchmarks-Last-Exam/BenchAuditor.git --ref main
codex plugin add benchauditor@benchmarks-last-exam
```

Check the installation with `codex plugin list`. Start a new session and prefix your review request with `$benchauditor:benchauditor`.

For the **standalone skill**, send this to Codex. Start a new session and invoke the skill with `$benchauditor`.

```text
$skill-installer install https://github.com/Benchmarks-Last-Exam/BenchAuditor/tree/main/skills/benchauditor
```

</details>

<details>
<summary>Check or update an installation</summary>

In the folder containing `SKILL.md`, run `python3 -B scripts/self_check_golden.py`. In PowerShell, use `python -X utf8 -B .\scripts\self_check_golden.py`. If Windows blocks symbolic link creation, the test suite may skip those checks.

- **Skills CLI** · Run `npx skills update benchauditor` in the project. Add `-g` for a global install.
- **Manual install** · Replace the skill folder. To stay on a specific revision, copy the folder from that Git commit.
- **Claude Code plugin** · Run `claude plugin marketplace update benchmarks-last-exam`, then `claude plugin update benchauditor@benchmarks-last-exam`.
- **Codex plugin** · Run `codex plugin marketplace upgrade benchmarks-last-exam` to update from `main`.

Start a new session after updating.

BenchAuditor records the version locally on first use. After an upgrade, it shows the [release notes](skills/benchauditor/CHANGELOG.md) once, at the next review. The check runs offline. Set `BENCHAUDITOR_STATE_DIR` to an absolute path to choose where to store the version.

</details>

## FAQ

<details>
<summary>My agent can’t find BenchAuditor</summary>

Start a new session in the project. For a CLI install, run `npx skills list`. Find `benchauditor/SKILL.md` in your [agent’s skills directory](#installation-and-updates) and give the agent that path. For the standalone skill, use `/benchauditor` in Claude Code or `$benchauditor` in Codex.

</details>

<details>
<summary>The scanner found zero runs</summary>

Pass the JSONL or CSV file itself. For a directory, look for [supported grading records](skills/benchauditor/examples/mini-bench/traces/). Check the task IDs, `warnings` and `dropped_record_count` in `trace_summary.json`. An empty index can mean the scanner didn’t recognize the format.

</details>

<details>
<summary>I only have task files</summary>

Use the source-only prompt. If evidence is missing, you can later add the grader, original submission and grading record for the same revision. Offline reviews can use local runs.

</details>

<details>
<summary>I can’t find the report</summary>

Look for the path in your agent’s reply. The agent saves each review in a new `benchauditor-results/` folder outside the inputs and the BenchAuditor checkout, adding a number if needed. The [Python demo](#offline-demo) prints a temporary path.

</details>

## Research background

The [Benchmarks’ Last Exam team](https://benchmarks-last-exam.com/benchmarks/) tests selected findings by changing a submission while keeping the grader fixed. A change in notation that preserves the answer should leave the score unchanged. A critical error should lower it.

For interactive tasks, the team can replay a run and compare scores before and after changing one action. These experiments are separate from BenchAuditor’s review of existing files and runs.

## Contributing

Keep reports, verdicts and working files from **real benchmarks** out of this repository. The [tutorial](skills/benchauditor/examples/mini-bench/) and [sample report](skills/benchauditor/examples/sample-report.md) use fictional tasks.

To report a missed defect or a false alarm, [open an issue](https://github.com/Benchmarks-Last-Exam/BenchAuditor/issues/new) with the smallest synthetic example that reproduces it. Include the expected and actual scores. Remove credentials and personal information.

For a new check, include two similar cases, one it should flag and one it should let pass. Before opening a pull request, run `python3 -B tools/check_docs.py` from the repository root and `python3 -B scripts/self_check_golden.py` from the [skill folder](skills/benchauditor/). Update both READMEs if the instructions change.

---

[Benchmarks’ Last Exam](https://benchmarks-last-exam.com/benchmarks/) publishes independent benchmark reviews and open-source tools for checking task quality.

We welcome [suggestions](https://github.com/Benchmarks-Last-Exam/BenchAuditor/issues/new) and [pull requests](https://github.com/Benchmarks-Last-Exam/BenchAuditor/compare) to improve how we review benchmarks and post-training tasks. You can help by refining a rule, adding a test or making the tool easier to use.

[Author checklist](docs/CHECKLIST.md) · [Release notes](https://github.com/Benchmarks-Last-Exam/BenchAuditor/releases) · [MIT license](LICENSE)
