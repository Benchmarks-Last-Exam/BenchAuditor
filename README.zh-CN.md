# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/ble-mark-light.svg"><img src="docs/ble-mark.svg" width="40" alt=""></picture>&nbsp;BenchAuditor

<p align="center">
  <a href="README.md">English</a>&nbsp;·
  <a href="#benchauditor-的审查方法">审查方法</a>&nbsp;·
  <a href="#快速上手">快速上手</a>&nbsp;·
  <a href="#审查流程">流&NoBreak;程</a>&nbsp;·
  <a href="#报告预览">报&NoBreak;告</a>&nbsp;·
  <a href="#离线试用">离&NoBreak;线&NoBreak;试&NoBreak;用</a>&nbsp;·
  <a href="#安装与更新">安&NoBreak;装</a>&nbsp;·
  <a href="#常见问题">FAQ</a>&nbsp;·
  <a href="#研究背景">研&NoBreak;究&NoBreak;背&NoBreak;景</a>
</p>

![Benchmarks’ Last Exam，审查分数背后的题目与评分规则](docs/cover-zh.webp)

<p align="center">
  <a href="https://github.com/Benchmarks-Last-Exam/BenchAuditor/actions/workflows/ci.yml"><img src="docs/badges/ci.svg" alt="GitHub Actions 持续集成" height="26"></a>
  <a href="#离线试用"><img src="docs/badges/python.svg" alt="Python 3.10+" height="26"></a>
  <a href="skills/benchauditor/SKILL.md"><img src="docs/badges/skills.svg" alt="阅读 SKILL.md" height="26"></a>
  <a href="LICENSE"><img src="docs/badges/license.svg" alt="MIT 许可" height="26"></a>
</p>

**BenchAuditor 帮你核对 AI 评测的评分规则是否符合题目要求。** 这是 [Benchmarks’ Last Exam（BLE）](https://benchmarks-last-exam.com/zh/) 为评测开发者和使用者提供的开源 [Agent Skill](https://agentskills.io/home)。

有题目和评分代码就能开始审查。要追查某次得分，再提供模型当时的提交和评分记录。你可以在[示例报告](#报告预览)中查看每道题的判定依据。

## 愿景

**让真实世界定义 AI 的进步。**

*Let the real world define AI progress.*

## BenchAuditor 的审查方法

正确的解答为什么会丢分？漏掉关键步骤的提交，又是怎么拿到满分的？

<picture>
  <source media="(max-width: 640px)" srcset="docs/method-zh-mobile.svg">
  <img src="docs/method-zh.svg" alt="BLE 审查流程。对照任务规范、执行环境与验证器，从评分规则和真实提交双向取证，复核拟拒绝的任务。逐题判为通过、存疑或拒绝，争议案例交由人工复核。" width="100%">
</picture>

[查看完整流程图](docs/method-zh.svg) · 改绘自 BLE 论文图 1。[受控实验](#研究背景)和争议案例的人工复核由研究团队另行开展。

1. **双向取证**　从可疑的评分规则查到具体提交，再从异常得分反查题目没写明的要求。
2. **追踪得分**　对照同一次运行的最终提交和分项得分，查清哪些扣分被总分掩盖了。
3. **寻找反证**　模型在提交前修正了错误吗？其他检查项已经扣过分了吗？这些证据可能推翻最初的判断。
4. **列明依据**　区分已有记录证实的误判和仅凭源码就能证明的缺陷。疑点尚未查清时，说明还缺什么证据。

## 快速上手

你可以在 **Claude Code、Cursor、Codex、Gemini CLI、GitHub Copilot、OpenCode** 等支持 Skill 的编程助手里使用 BenchAuditor。助手需要能读取文件、运行 **Python 3.10 或更高版本**，并保存报告。脚本只用 Python 标准库。

### 1. 在项目中安装

在项目根目录运行下面的命令。[Skills CLI](https://github.com/vercel-labs/skills) 需要 Node.js 22.20 或更高版本，以及本仓库的 Git 访问权限。也可以[手动安装](#安装与更新)，无需 Node.js。

```bash
npx skills add Benchmarks-Last-Exam/BenchAuditor
```

运行 `npx skills list`，确认列表中有 `benchauditor`，然后在同一项目里新开会话。

<details>
<summary>指定一个或多个 Agent</summary>

在命令末尾加上 `-a` 和 Agent 名称。下面这条命令会让 Claude Code 和 Cursor 在同一项目里共用 BenchAuditor。

```bash
npx skills add Benchmarks-Last-Exam/BenchAuditor -a claude-code cursor
```

| Agent | 安装参数 |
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
| TRAE 国内版 | `-a trae-cn` |

如果项目不允许使用符号链接，加上 `--copy` 即可直接复制文件。支持全局安装的 Agent 可以加上 `-g`。更多选项见 [Agent 列表和安装路径](https://github.com/vercel-labs/skills/blob/main/docs/agents.md)。

</details>

### 2. 试审三道示例题

把下面这段话发给助手。它会使用随附的[示例题](skills/benchauditor/examples/mini-bench/tasks/)和[运行记录](skills/benchauditor/examples/mini-bench/traces/)，你无需准备自己的数据。

```text
请用 benchauditor 离线审查。
打开这个 Skill 目录下的
examples/mini-bench/。
只读取 tasks/ 和 traces/，
对照运行记录逐题核查评分。
跳过示例报告和预写的结论。
生成新报告，逐题注明证据。
```

先确认报告覆盖了 **3 道题**，并核对了 **2 份评分记录**，再和[示例报告](skills/benchauditor/examples/sample-report.md)对照。想只用 Python 试跑，可以直接看[离线试用](#离线试用)。

> [!NOTE]
> 离线模式会关闭外部证据检索。编程助手仍可能把文件发给模型服务商并产生费用，请只提供获准使用的材料。BenchAuditor 读取已有记录，不会让模型重新做题或启动评测容器。

### 3. 审查自己的 Benchmark

准备好题目、参考答案和评分规则，别漏掉多道题共用的评分代码。选一段提示词，把路径换成你的实际路径。

**已有运行记录**　请将每份提交与同一次运行的评分记录配对。如果有多个模型的记录，可以同时提供通过和失败的样本，便于发现题目没写明的评分要求。

```text
请使用 benchauditor。
审查 ./my-benchmark/ 中的题目。
结合 ./my-traces/ 中的运行记录，
逐题核对模型提交的内容与得分，
列出问题并标明证据出处。
```

**只有题目和评分规则**　只看源码也能确认一些问题，例如参考答案算错了，或评分器漏查了关键步骤。

```text
请使用 benchauditor。
离线审查 ./my-benchmark/，
只看源码和题目文件。
逐题核对题目要求与评分规则，
注明哪些问题需要运行记录才能确认。
```

**使用 JSONL 或 CSV 时，请直接给出文件路径**，例如 `./runs.jsonl` 或 `./runs.csv`。传入目录时，扫描器会查找 `reward.json`、`grade.json` 等评分记录，可能漏掉目录里的表格。

<details>
<summary>输入目录、JSONL 和 CSV 样例</summary>

下面是一种包含共用评分器的目录结构。只要能把运行记录对应到具体的题目和版本，就可以沿用你自己的目录结构。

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

JSONL 每行记录一次运行。下面这条记录同时保存了提交内容和得分。

```jsonl
{"task_id":"sum-01","model":"demo","submission":"17","score":1,"passed":true}
```

同一条记录也可以写成长表 CSV。

```csv
task_id,model,submission,score,passed
sum-01,demo,17,1,true
```

题目 ID 应与 Benchmark 一致。每条记录要有分数或明确的通过标记。缺少提交内容时，请另附原始文件。如果每个模型只有一列分数，这种宽表可以帮你挑出值得复查的题目，但无法说明模型实际提交了什么。

直接使用扫描器时，已知满分才设置 `--full-score`。如果评测另有及格线，用 `--pass-threshold` 单独指定。例如满分 5 分、及格线 3.5 分时，得 4 分算通过，但不算满分。

</details>

## 审查流程

![Hunter 核对题目和评分规则，再查阅运行记录。Judge 复核每个疑点。](docs/review-zh.webp)

**Hunter** 把每个疑点写成可核查的判断，说明哪条规则可能误判哪类提交、得分会怎样变化。**Judge** 回到原始材料逐项寻找反证，并检查初审有没有遗漏。

如果编程助手支持子 Agent，复核会交给另一个 Agent 在新会话中独立完成。否则，同一个 Agent 会分两轮完成审查。报告第 6 节会说明实际复核方式。

### 五类缺陷和对应的证据

| 类别 | 问题 |
| --- | --- |
| C1 | 参考答案或评分逻辑有误。 |
| C2 | 题目没写的要求导致合规答案被扣分。 |
| C3 | 评分器漏查了必须完成的工作。 |
| C4 | 模型可以看到本应保密的答案，或绕过评分。 |
| C5 | 其他足以影响评分可靠性的严重问题。 |

审查结束后，打开报告旁边的 `audit.json`。标记为 `observed` 的问题有具体提交和评分记录可查。标记为 `source` 的问题可以直接从题目和评分规则中确认。题目较多时，每批最多审查五道，最后汇总成一份报告。

[审查指南](skills/benchauditor/SKILL.md#workflow) · [运行记录解读](skills/benchauditor/references/trace-signals.md) · [误判排查](skills/benchauditor/references/false-positive-guards.md)

## 报告预览

打开 `audit_report.md`，先在第 1、2 节确认**版本、题目数量和证据来源**。再到[第 5 节](skills/benchauditor/examples/sample-report.md#5-task-level-ledger)看逐题结论，到[第 6 节](skills/benchauditor/examples/sample-report.md#6-audit-boundaries)了解审查范围和局限。

| 3 道虚构教学题 · 2 份模拟评分记录 |
| :--- |
| [![Refused](docs/badges/refused.svg)](skills/benchauditor/examples/sample-report.md#refused) &nbsp; **[汇率换算](skills/benchauditor/examples/mini-bench/tasks/task-future-fx/prompt.txt)** <br> 正确答案 **100 美元**得了零分。[评分规则](skills/benchauditor/examples/mini-bench/tasks/task-future-fx/rubric.json)用了截止日期后才公布的汇率，要求答 **99.39 美元**。[查看评分记录](skills/benchauditor/examples/mini-bench/traces/task-future-fx/verifier/grade.json) |
| [![Doubtful](docs/badges/doubtful.svg)](skills/benchauditor/examples/sample-report.md#doubtful) &nbsp; **[GPU 训练](skills/benchauditor/examples/mini-bench/tasks/task-unrun-gpu/prompt.txt)** <br> 缺少评分器和通过记录，暂时无法核实评分是否可靠。 |
| [![Accepted](docs/badges/accepted.svg)](skills/benchauditor/examples/sample-report.md#accepted) &nbsp; **[整数求和](skills/benchauditor/examples/mini-bench/tasks/task-clean-sum/input.txt)** <br> 模型提交了 **17**。输入之和确实是 17，[评分记录](skills/benchauditor/examples/mini-bench/traces/task-clean-sum/verifier/reward.json)也确认通过。 |

[方法图](#benchauditor-的审查方法)右侧的三种判定针对**整道题**。即使模型答错了，题目也可能完全合理。确认存在影响评分的缺陷时，判为 **Refused**。判为 **Accepted** 需要核实同一版本的有效评分执行且无实质疑点，并显式标明 `evidence_basis`（`pass-verified` 表示已核验模型或参考解通过记录；`continuous-scored` 表示无二值及格线的连续/部分得分任务已实证评分；`fail-only-verified` 表示无通过记录但满足全部四条严苛失败归因门槛；纯源码审查绝不判 Accepted）。**Doubtful / Unverified** 不表示题目存在缺陷，仅表示缺少完成核验所需的运行或参考解回执，补齐对应回执即可定档。

[完整示例报告](skills/benchauditor/examples/sample-report.md) · [结构化结论](skills/benchauditor/examples/mini-bench/audit.json) · [原始文件](skills/benchauditor/examples/mini-bench/)

## 离线试用

只用 Python 就能根据[预写的审查结论](skills/benchauditor/examples/mini-bench/audit.json)复现示例报告。扫描器会找到两份评分记录，并提示 `task-unrun-gpu` 缺少记录。生成报告时读取的是已保存的结论，只改日志不会改变判定。要让助手重新判断，请用[试审提示词](#2-试审三道示例题)。

使用上文列出的 Agent 时，在项目根目录或 BenchAuditor 仓库根目录运行对应系统的整段命令。全局安装或使用其他目录结构时，请先进入含有 `SKILL.md` 的 `benchauditor/` 文件夹。终端会显示报告，并把报告和 `trace_summary.json` 一起保存在临时目录中。

<details>
<summary>macOS 和 Linux</summary>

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

## 安装与更新

[下载 BenchAuditor.zip](https://github.com/Benchmarks-Last-Exam/BenchAuditor/releases/latest/download/BenchAuditor.zip) · [历史版本](https://github.com/Benchmarks-Last-Exam/BenchAuditor/releases)

Skills CLI、独立版 ZIP 和两种插件都使用同一份 [Skill](skills/benchauditor/)。每个 Agent 选一种方式即可。切换前请备份自己的修改，再移除旧版。

<details>
<summary>手动安装到当前项目，无需 Node.js</summary>

把 [`skills/benchauditor/`](skills/benchauditor/) 整个文件夹复制到对应的项目目录，保留里面的脚本、参考资料和示例。以下路径从项目根目录算起。

- `.agents/skills/`　Cursor、Codex、Gemini CLI、GitHub Copilot、OpenCode、Windsurf、Kimi Code CLI、Qwen Code
- `.claude/skills/`　Claude Code
- `.codebuddy/skills/`　CodeBuddy
- `.trae/skills/`　TRAE、TRAE 国内版
- `agent/skills/`　[Eve](https://github.com/vercel/eve/blob/main/docs/skills.mdx)

以 Claude Code 为例，安装后应能找到 `.claude/skills/benchauditor/SKILL.md`。回到项目根目录，新开一个会话即可使用。

使用 Eve 时，请直接复制文件夹，或把独立版 ZIP 解压到 `agent/skills/`。Skills CLI 1.12.2 为 Eve 安装时会改写版本字段的格式，导致版本自检失败，更新提示也不会显示。

</details>

<details>
<summary>用 ZIP 为所有项目安装独立版</summary>

下载上方的 `BenchAuditor.zip`，解压后应看到 `benchauditor/` 文件夹。GitHub 自动生成的 **Source code** 压缩包包含整个仓库。

在下载目录执行命令。使用 Claude Code 时，把 `.agents` 换成 `.claude`。其他 Agent 请按[全局安装路径](https://github.com/vercel-labs/skills/blob/main/docs/agents.md)调整。

macOS 和 Linux 用户运行以下两条命令。

```bash
mkdir -p ~/.agents/skills
unzip BenchAuditor.zip -d ~/.agents/skills
```

Windows 用户在 PowerShell 中运行以下命令。

```powershell
$skills = Join-Path $HOME ".agents/skills"
Expand-Archive -LiteralPath ".\BenchAuditor.zip" -DestinationPath $skills
Set-Location (Join-Path $skills "benchauditor")
```

确认技能目录下有 `benchauditor/SKILL.md` 后，新开一个会话。

</details>

<details>
<summary>安装 Claude Code 插件</summary>

使用较新版本的 Claude Code，在终端运行以下命令。

```bash
claude plugin install benchauditor --marketplace Benchmarks-Last-Exam/BenchAuditor
```

运行 `claude plugin details benchauditor@benchmarks-last-exam`，确认列表里有一个 Skill。然后新开会话，[试审三道示例题](#2-试审三道示例题)。

</details>

<details>
<summary>用 Codex 插件或内置安装器安装</summary>

要安装**插件**，请确认 Codex CLI 支持插件，再在终端运行以下命令。

```bash
codex plugin marketplace add https://github.com/Benchmarks-Last-Exam/BenchAuditor.git --ref main
codex plugin add benchauditor@benchmarks-last-exam
```

运行 `codex plugin list` 确认安装成功。新开会话，在审查请求前加上 `$benchauditor:benchauditor`。

要安装**独立版**，把下面这条指令发给 Codex。安装完毕后，新开会话，用 `$benchauditor` 发起审查。

```text
$skill-installer install https://github.com/Benchmarks-Last-Exam/BenchAuditor/tree/main/skills/benchauditor
```

</details>

<details>
<summary>检查安装和更新版本</summary>

在包含 `SKILL.md` 的目录里运行 `python3 -B scripts/self_check_golden.py`。在 PowerShell 中使用 `python -X utf8 -B .\scripts\self_check_golden.py`。Windows 若不允许创建符号链接，相关测试会跳过。

- **Skills CLI**　进入项目目录，运行 `npx skills update benchauditor`。全局安装的版本加上 `-g`。
- **手动安装**　用新版替换技能目录。要固定版本，请从指定的 Git 提交复制。
- **Claude Code 插件**　先运行 `claude plugin marketplace update benchmarks-last-exam`，再运行 `claude plugin update benchauditor@benchmarks-last-exam`。
- **Codex 插件**　运行 `codex plugin marketplace upgrade benchmarks-last-exam`，从 `main` 更新。

更新后新开一个会话。

第一次审查会在本地记录版本号。版本号升高后，下次审查会显示一次[更新说明](skills/benchauditor/CHANGELOG.md)。这项检查无需联网。可以把 `BENCHAUDITOR_STATE_DIR` 设为绝对路径来指定记录位置。

</details>

## 常见问题

<details>
<summary>助手找不到 BenchAuditor</summary>

在安装 Skill 的项目里新开会话。用 Skills CLI 安装的用户可以先运行 `npx skills list`。在[对应的技能目录](#安装与更新)中找到 `benchauditor/SKILL.md`，把实际路径发给助手。安装独立版后，也可以在 Claude Code 中输入 `/benchauditor`，在 Codex 中输入 `$benchauditor`。

</details>

<details>
<summary>扫描结果显示零条记录</summary>

使用 JSONL 或 CSV 时，确认传入了文件本身。使用目录时，检查是否有[可识别的评分记录](skills/benchauditor/examples/mini-bench/traces/)。再核对题目 ID，以及 `trace_summary.json` 中的 `warnings` 和 `dropped_record_count`。扫描器没识别出记录时，也会显示零条。

</details>

<details>
<summary>只有题目文件，缺少运行记录</summary>

先用只看源码的提示词。如果某道题因证据不足而存疑，再补充同一版本的评分器、原始提交和评分记录。离线模式也可以使用本地运行记录。

</details>

<details>
<summary>找不到生成的报告</summary>

先看助手回复中的路径。助手会在待审材料和 BenchAuditor 仓库之外新建 `benchauditor-results/` 目录，重名时会加上编号。[Python 演示](#离线试用)会在终端打印临时目录的路径。

</details>

## 研究背景

[Benchmarks’ Last Exam 研究团队](https://benchmarks-last-exam.com/zh/benchmarks/)会选取部分疑点开展受控实验。在评分规则不变的情况下，团队检验等价解法能否得到相同的分数，以及评分器能否识别关键错误并扣分。

对于交互式任务，团队还会重放已有轨迹，比较改动某一步操作前后的得分。BenchAuditor 负责核查已有材料，受控实验和轨迹重放由研究团队另行开展。

## 参与贡献

请将**真实 Benchmark** 的审查报告、逐题结论和审查过程文件保存在本仓库之外。仓库中的[教学示例](skills/benchauditor/examples/mini-bench/)和[示例报告](skills/benchauditor/examples/sample-report.md)使用的都是虚构题目。

发现评分错误或审查误判时，欢迎[提交 Issue](https://github.com/Benchmarks-Last-Exam/BenchAuditor/issues/new)。请用最小模拟样例说明预期得分和实际得分，并移除凭据和个人信息。

建议新增检查项时，请给出两个例子，一个能暴露问题，另一个看起来相似但评分正确。提交 PR 前，在仓库根目录运行 `python3 -B tools/check_docs.py`，再到 [Skill 目录](skills/benchauditor/)运行 `python3 -B scripts/self_check_golden.py`。涉及用法的变更请同步更新中英文 README。

---

[Benchmarks’ Last Exam](https://benchmarks-last-exam.com/zh/benchmarks/) 持续发布独立的 AI 评测审查报告与开源质量审查工具。

欢迎大家[**提 Issue**](https://github.com/Benchmarks-Last-Exam/BenchAuditor/issues/new)，分享漏判或误判的案例，提出改进建议。也欢迎直接[**提交 PR**](https://github.com/Benchmarks-Last-Exam/BenchAuditor/compare)，完善审查规则、补充测试用例或优化使用体验。让我们一起把 Benchmark 和后训练任务的审查做得更可靠。

[出题者自查清单](docs/CHECKLIST.md) · [版本记录](https://github.com/Benchmarks-Last-Exam/BenchAuditor/releases) · [MIT 许可](LICENSE)
