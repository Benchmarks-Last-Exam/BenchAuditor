# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/ble-mark-light.svg"><img src="docs/ble-mark.svg" width="40" alt=""></picture>&nbsp;BenchAuditor

<p align="center">
  <a href="README.zh-CN.md">简体中文</a>&nbsp;·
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

**BenchAuditor checks whether an AI benchmark scores what it asks models to do.** It’s an open-source [Agent Skill](https://agentskills.io/home) from [Benchmarks’ Last Exam (BLE)](https://benchmarks-last-exam.com/) for people who build or use AI evaluations.

Start with the task files and grading code. Add a model’s submission and its grading record to investigate a particular score. The [sample report](#report-preview) shows the evidence behind each verdict.

## 愿景

**让真实世界定义 AI 的进步。**

*Let the real world define AI progress.*

## How BenchAuditor finds errors

Why did a correct answer lose points? How did a submission earn full credit while skipping a required step?

<picture>
  <source media="(max-width: 640px)" srcset="docs/method-en-mobile.svg">
  <img src="docs/method-en.svg" alt="BLE audit workflow. Compare the task, environment and verifier. Trace evidence both ways, challenge proposed refusals and assign a task verdict. Human reviewers resolve disputes." width="100%">
</picture>

[Open the full diagram](docs/method-en.svg) · Adapted from Figure 1 of the BLE paper. The research team conducts [controlled experiments](#research-background) and reviews disputed cases separately.

1. **Follow the evidence both ways.** Find submissions that triggered a questionable rule. Work backward from unexpected scores to uncover hidden requirements.
2. **Trace the score.** Match the final submission to the score breakdown from the same run. Look at individual checks to see what the overall score hides.
3. **Look for counterevidence.** Did the solver correct the mistake before submitting? Did another check catch it? Either can rule out a suspected grading error.
4. **Show what the evidence supports.** Distinguish a misgraded submission from a defect the code alone proves. If a question remains open, name the missing evidence.

## Quick start

Use **Claude Code, Cursor, Codex, Gemini CLI, GitHub Copilot, OpenCode** or another agent that supports skills. Your agent needs to read files, run **Python 3.10+** and save the report. The scripts use only the standard library.

### 1. Install in your project

From your project root, run the [skills CLI](https://github.com/vercel-labs/skills). It needs Node.js 22.20+ and Git access to this repository. You can also [install without Node.js](#installation-and-updates).

```bash
npx skills add Benchmarks-Last-Exam/BenchAuditor
```

Check that `npx skills list` shows `benchauditor`, then open a new session in the same project.

<details>
<summary>Choose one or more agents</summary>

Use `-a` to select agents by name. For example, this installs BenchAuditor for both Claude Code and Cursor in the current project.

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

Use `--copy` if your project doesn’t allow symbolic links. Add `-g` to install across projects where your agent supports it. See the [full list of agents and paths](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).

</details>

### 2. Try the three bundled tasks

Paste this into your agent. It can review the [sample tasks](skills/benchauditor/examples/mini-bench/tasks/) and [recorded runs](skills/benchauditor/examples/mini-bench/traces/) without a benchmark of your own.

```text
Use benchauditor offline.
Open examples/mini-bench/ in
the installed skill. Audit the
tasks using only tasks/ and
traces/. Skip the sample report
and prewritten findings.
Save a new report with evidence
for each verdict.
```

Check that the report covers **3 tasks** and accounts for **2 grading records**. Compare your findings with the [sample report](skills/benchauditor/examples/sample-report.md). To try the tools without a model, run the [offline demo](#offline-demo).

> [!NOTE]
> Offline mode disables external evidence searches. Your coding agent may still send files to its model provider and incur charges. Use only material you have permission to share. BenchAuditor reads existing runs without redoing tasks or starting containers.

### 3. Review your own benchmark

Give the agent the task instructions, answer keys and grading rules, including any shared scoring code. Replace the paths below with yours.

**With past runs** · Pair each submission with its own grading record. If available, include passing and failing runs from different models to help uncover unstated requirements.

```text
Use the benchauditor skill.
Review ./my-benchmark/ using
the runs in ./my-traces/.
Check how each submission
was scored. Cite the evidence
for each finding.
```

**With source files only** · You can still confirm a wrong answer key or a missing check.

```text
Use the benchauditor skill.
Review ./my-benchmark/ offline.
Use only the source files.
Compare each task with its
grading rules. Flag anything
that needs a run to verify.
```

**For JSONL or CSV, give the file path** (`./runs.jsonl` or `./runs.csv`). A directory scan looks for grading records such as `reward.json` and `grade.json`. It can miss a score table inside that directory.

<details>
<summary>Input folders, JSONL and CSV examples</summary>

Here’s one possible layout for a task with a shared grader. Keep your existing structure if the agent can match each run to its task and revision.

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

For JSONL, use one record per attempt. This example keeps the submission and the score together.

```jsonl
{"task_id":"sum-01","model":"demo","submission":"17","score":1,"passed":true}
```

The same attempt in long-form CSV looks like this.

```csv
task_id,model,submission,score,passed
sum-01,demo,17,1,true
```

Match the task ID to the benchmark. Include a score or an explicit pass flag. If the row omits the submission, supply the original file separately. A wide table with one score column per model helps you pick runs to inspect. It cannot show what a model submitted.

When using the scanner directly, set `--full-score` only for a known maximum. Set `--pass-threshold` independently for an official pass mark. A 4/5 can pass at 3.5 without earning full credit.

</details>

## How a review works

![The Hunter compares tasks and grading rules, then checks existing runs. The Judge reviews each finding.](docs/review-en.webp)

The **Hunter** makes each concern testable by identifying the rule, the submissions it might affect and the expected change in score. The **Judge** checks the original evidence, challenges each finding and looks for anything the Hunter missed.

When the host supports subagents, a separate Judge reviews the evidence in a fresh session. Otherwise, one agent performs both passes. Section 6 of the report records which approach was used.

### Five kinds of defects and the evidence behind them

| Code | What went wrong |
| --- | --- |
| C1 | The reference answer or grading logic is wrong. |
| C2 | A valid submission loses credit for a requirement the task never stated. |
| C3 | The grader misses an essential part of the task. |
| C4 | The solver can see a protected answer or bypass grading. |
| C5 | Another serious problem makes the score unreliable. |

In a new review, open `audit.json` beside the report. An `observed` finding points to a graded submission. A `source` finding follows directly from the task files and scoring rules. The agent reviews up to five tasks at a time and combines the results into one report.

[Review protocol](skills/benchauditor/SKILL.md#workflow) · [Evidence guide](skills/benchauditor/references/trace-signals.md) · [Checks against false positives](skills/benchauditor/references/false-positive-guards.md)

## Report preview

Start with the **revision, task count and evidence** in sections 1–2 of `audit_report.md`. Then use [section 5](skills/benchauditor/examples/sample-report.md#5-task-level-ledger) to inspect individual decisions and [section 6](skills/benchauditor/examples/sample-report.md#6-audit-boundaries) to see what the review covered.

| 3 fictional tasks · 2 simulated grading records |
| :--- |
| [![Refused](docs/badges/refused.svg)](skills/benchauditor/examples/sample-report.md#refused) &nbsp; **[Currency conversion](skills/benchauditor/examples/mini-bench/tasks/task-future-fx/prompt.txt)** <br> The correct **100 USD** earned zero. The [grader](skills/benchauditor/examples/mini-bench/tasks/task-future-fx/rubric.json) expected **99.39 USD** using a rate published after the cutoff. [See the score](skills/benchauditor/examples/mini-bench/traces/task-future-fx/verifier/grade.json) |
| [![Doubtful](docs/badges/doubtful.svg)](skills/benchauditor/examples/sample-report.md#doubtful) &nbsp; **[GPU training](skills/benchauditor/examples/mini-bench/tasks/task-unrun-gpu/prompt.txt)** <br> The grader and a passing run are missing. The reviewer can’t verify that the task is scored correctly. |
| [![Accepted](docs/badges/accepted.svg)](skills/benchauditor/examples/sample-report.md#accepted) &nbsp; **[Integer sum](skills/benchauditor/examples/mini-bench/tasks/task-clean-sum/input.txt)** <br> The submission was **17**. The values add up to 17 and the [receipt](skills/benchauditor/examples/mini-bench/traces/task-clean-sum/verifier/reward.json) confirms a pass. |

The three verdicts in the [method diagram](#how-benchauditor-finds-errors) apply to **tasks**. A model can fail a sound task. A confirmed scoring defect warrants **Refused**. **Accepted** requires verified grader execution for that revision with no material concerns, explicitly tagged by `evidence_basis` (`pass-verified` for passing/oracle runs, `continuous-scored` for continuous/partial-credit graders, or `fail-only-verified` when all four strict failure-attribution guards hold; source-only reviews are never accepted). **Doubtful / Unverified** does not mean the task is broken — it means required grading or reference-run evidence is missing or incomplete, and supplying that receipt resolves the verdict.

[Full report](skills/benchauditor/examples/sample-report.md) · [Structured findings](skills/benchauditor/examples/mini-bench/audit.json) · [Review the original files](skills/benchauditor/examples/mini-bench/)

## Offline demo

With Python alone, reproduce the sample report from [prewritten findings](skills/benchauditor/examples/mini-bench/audit.json). The scanner reads two scores and flags `task-unrun-gpu` as missing. The renderer reads the saved verdicts, so changing a log alone won’t change them. For a fresh judgment, [ask your agent](#2-try-the-three-bundled-tasks).

Run one block from the project root for the agents listed above, or from a BenchAuditor checkout. For global installs and other layouts, start inside the `benchauditor/` folder that contains `SKILL.md`. The commands print the report and save it with `trace_summary.json` in a temporary folder.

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

The skills CLI, the standalone ZIP and both plugins use the same [skill folder](skills/benchauditor/). Choose one method per agent. If you switch, back up your changes and remove the old installation first.

<details>
<summary>Install in a project without Node.js</summary>

Copy the entire [`skills/benchauditor/`](skills/benchauditor/) folder into your agent’s directory, relative to the project root. Keep the scripts, references and examples alongside `SKILL.md`.

- `.agents/skills/` · Cursor, Codex, Gemini CLI, GitHub Copilot, OpenCode, Windsurf, Kimi Code CLI, Qwen Code
- `.claude/skills/` · Claude Code
- `.codebuddy/skills/` · CodeBuddy
- `.trae/skills/` · TRAE, TRAE CN
- `agent/skills/` · [Eve](https://github.com/vercel/eve/blob/main/docs/skills.mdx)

For example, Claude Code should find `.claude/skills/benchauditor/SKILL.md`. Start a new session from the project root.

For Eve, copy the folder directly or extract the standalone ZIP into `agent/skills/`. Skills CLI 1.12.2 rewrites the version field for Eve, which breaks the version self-check and suppresses update notices.

</details>

<details>
<summary>Install the standalone ZIP across projects</summary>

Use the `BenchAuditor.zip` download above. It contains one `benchauditor/` folder. GitHub’s **Source code** archive contains the entire repository.

Run these commands in your download folder. For Claude Code, change `.agents` to `.claude`. Check the [global path](https://github.com/vercel-labs/skills/blob/main/docs/agents.md) for other agents.

On macOS or Linux, run both commands.

```bash
mkdir -p ~/.agents/skills
unzip BenchAuditor.zip -d ~/.agents/skills
```

In Windows PowerShell, run these commands.

```powershell
$skills = Join-Path $HOME ".agents/skills"
Expand-Archive -LiteralPath ".\BenchAuditor.zip" -DestinationPath $skills
Set-Location (Join-Path $skills "benchauditor")
```

Check that the skills folder contains `benchauditor/SKILL.md`, then start a new session.

</details>

<details>
<summary>Install the Claude Code plugin</summary>

Run this in a terminal with a recent version of Claude Code.

```bash
claude plugin install benchauditor --marketplace Benchmarks-Last-Exam/BenchAuditor
```

Run `claude plugin details benchauditor@benchmarks-last-exam` to check that it lists one skill. Start a new session and try the [three bundled tasks](#2-try-the-three-bundled-tasks).

</details>

<details>
<summary>Use the Codex plugin or skill installer</summary>

For the **plugin**, run these commands in a terminal with a recent Codex CLI.

```bash
codex plugin marketplace add https://github.com/Benchmarks-Last-Exam/BenchAuditor.git --ref main
codex plugin add benchauditor@benchmarks-last-exam
```

Run `codex plugin list` to check the installation. In a new session, start your request with `$benchauditor:benchauditor`.

For the **standalone skill**, send this to Codex and use `$benchauditor` in a new session.

```text
$skill-installer install https://github.com/Benchmarks-Last-Exam/BenchAuditor/tree/main/skills/benchauditor
```

</details>

<details>
<summary>Check or update an installation</summary>

From the folder containing `SKILL.md`, run `python3 -B scripts/self_check_golden.py`. In PowerShell, use `python -X utf8 -B .\scripts\self_check_golden.py`. Windows can skip symlink tests if it denies permission to create them.

- **Skills CLI** · Run `npx skills update benchauditor` in your project. Add `-g` for a user-wide install.
- **Manual install** · Replace the skill folder with a fresh copy. To pin a revision, copy it from that Git commit.
- **Claude Code plugin** · Run `claude plugin marketplace update benchmarks-last-exam`, then `claude plugin update benchauditor@benchmarks-last-exam`.
- **Codex plugin** · Run `codex plugin marketplace upgrade benchmarks-last-exam` to refresh from `main`.

Start a new session after updating.

The first review stores a local version marker. When the version number increases, the next review shows the [change notes](skills/benchauditor/CHANGELOG.md) once. The check makes no network requests. Set `BENCHAUDITOR_STATE_DIR` to an absolute path to choose where the marker lives.

</details>

## FAQ

<details>
<summary>My agent can’t find BenchAuditor</summary>

Start a new session in the project where you installed the skill. Run `npx skills list` for a CLI install. Look for `benchauditor/SKILL.md` in your [agent’s skills directory](#installation-and-updates) and point the agent to that file. For the standalone skill, Claude Code accepts `/benchauditor` and Codex accepts `$benchauditor`.

</details>

<details>
<summary>The scanner found zero runs</summary>

Check that you passed the JSONL or CSV file itself. For a directory, look for a [supported grading record](skills/benchauditor/examples/mini-bench/traces/). Check the task IDs, `warnings` and `dropped_record_count` in `trace_summary.json`. An empty index can mean the scanner didn’t recognize the format.

</details>

<details>
<summary>I only have task files</summary>

Use the source-only prompt. To resolve a missing-evidence verdict, add the grader, the original submission and the scoring record for the same task revision. Offline reviews can still use local runs.

</details>

<details>
<summary>I can’t find the report</summary>

Follow the path in your agent’s reply. Each review gets a fresh `benchauditor-results/` folder outside the benchmark inputs and the BenchAuditor repository, numbered if needed. The [Python demo](#offline-demo) prints a temporary path.

</details>

## Research background

The [Benchmarks’ Last Exam research team](https://benchmarks-last-exam.com/benchmarks/) tests selected findings with controlled experiments. The team keeps the grader fixed and checks whether equivalent solutions earn equal credit and whether a critical mistake costs points.

For interactive tasks, the team can replay recorded actions and compare scores before and after changing one step. These experiments and replays are separate from BenchAuditor’s review of existing files and runs.

## Contributing

Keep audit reports, task verdicts and working files from **real benchmarks** outside this repository. The [tutorial](skills/benchauditor/examples/mini-bench/) and its [sample report](skills/benchauditor/examples/sample-report.md) use fictional tasks.

Found a grading mistake or a false alarm? [Open an issue](https://github.com/Benchmarks-Last-Exam/BenchAuditor/issues/new) with a minimal synthetic example showing the expected and recorded scores. Remove credentials and personal information.

To propose a new check, include a case it should flag and a similar case it should leave alone. Run `python3 -B tools/check_docs.py` from the checkout and `python3 -B scripts/self_check_golden.py` from the [skill folder](skills/benchauditor/) before opening a pull request. Update both READMEs for changes to user instructions.

---

[Benchmarks’ Last Exam](https://benchmarks-last-exam.com/benchmarks/) publishes independent benchmark reviews and open tools for evaluating task quality.

If BenchAuditor misses a problem, flags a sound task or could work better, [**open an issue**](https://github.com/Benchmarks-Last-Exam/BenchAuditor/issues/new) and share your suggestions. We also welcome [**pull requests**](https://github.com/Benchmarks-Last-Exam/BenchAuditor/compare) that refine the review rules, add test cases or make BenchAuditor easier to use. Together, we can make reviews of benchmarks and post-training tasks more reliable.

[Author checklist](docs/CHECKLIST.md) · [Release notes](https://github.com/Benchmarks-Last-Exam/BenchAuditor/releases) · [MIT license](LICENSE)
