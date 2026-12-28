# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/benchauditor-light.svg"><img src="docs/benchauditor.svg" width="32" alt=""></picture>&nbsp;BenchAuditor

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

**我们用 Benchmark 检验 AI，谁来检验 Benchmark？**

BenchAuditor 是 [Benchmarks’ Last Exam（BLE）](https://benchmarks-last-exam.com/zh/) 团队开发的开源 [Agent Skill](https://agentskills.io/home)。只需提供题目和评分代码，就能逐题核查评分器是否按题意给分。

对某个分数有疑问时，再提供模型当时的提交和评分记录。BenchAuditor 会追查影响得分的规则，列出相应证据，无需模型重新作答。[查看示例报告](#报告预览)

## 愿景

**让真实世界定义 AI 的进步。**

*Let the real world define AI progress.*

## BenchAuditor 的审查方法

同样正确的解答应当获得相同的分数，影响结果的错误则应扣分。

<picture>
  <source media="(max-width: 640px)" srcset="docs/method-zh-mobile.svg">
  <img src="docs/method-zh.svg" alt="BLE 审查流程。对照任务规范、执行环境与验证器，从评分规则和真实提交双向取证，复核拟拒绝的任务。逐题判为通过、存疑或拒绝，争议案例交由人工复核。" width="100%">
</picture>

[查看完整流程图](docs/method-zh.svg) · 改绘自 BLE 论文图 1。图中的[受控实验](#研究背景)和人工复核由 BLE 团队另行开展。

**双向取证**　逐项对照任务要求、执行环境和评分代码。从可疑规则追查受影响的提交，也从异常得分反查规则。

**追踪得分**　核对同一次运行的操作记录、最终提交和汇总前的分项得分。

**复核与裁定**　依据原始材料逐项寻找反证，说明确认、排除或存疑的理由。

## 快速上手

你可以在 Claude Code、Cursor、Codex、Gemini CLI、GitHub Copilot、OpenCode 等支持 Skill 的编程助手中使用 BenchAuditor。助手需要能读写文件并运行 **Python 3.10 或更高版本**。脚本只用 Python 标准库。

我们建议使用具有较强长程工作能力和子线程（Subagent）调用能力的模型（如 GPT-Astra 6.3、Gemini Neon 或 Claude Opus 5.X），搭配兼容的 Harness 运行 BenchAuditor。

### 1. 在项目中安装

在项目根目录运行以下命令。[Skills CLI](https://github.com/vercel-labs/skills) 需要 Node.js 22.20 或更高版本，以及本仓库的 Git 访问权限。也可以[手动安装](#安装与更新)，无需 Node.js。

```bash
npx skills add Benchmarks-Last-Exam/BenchAuditor
```

运行 `npx skills list`。看到 `benchauditor` 后，在同一项目里新开会话。

<details>
<summary>指定一个或多个编程助手</summary>

用 `-a` 指定编程助手。下面的命令会在同一项目中为 Claude Code 和 Cursor 安装 BenchAuditor。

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

项目不允许使用符号链接时，可加上 `--copy` 直接复制文件。若编程助手支持全局安装，可加上 `-g`。详见 [Agent 列表和安装路径](https://github.com/vercel-labs/skills/blob/main/docs/agents.md)。

</details>

### 2. 试审三道示例题

Skill 自带[三道虚构题目](skills/benchauditor/examples/mini-bench/tasks/)和[两份模拟评分记录](skills/benchauditor/examples/mini-bench/traces/)。把下面的提示词发给助手即可试审。

```text
请用 benchauditor 离线审查。
打开这个 Skill 目录下的
examples/mini-bench/。
只读取 tasks/ 和 traces/，
对照运行记录逐题核查评分。
跳过示例报告和预写的结论。
生成新报告，逐题注明证据。
```

确认报告覆盖 **3 道题**、用到 **2 份评分记录**，再对照[示例报告](skills/benchauditor/examples/sample-report.md)逐题查看判定依据。只想用 Python 试跑脚本，可以直接看[离线试用](#离线试用)。

> [!NOTE]
> 离线模式会关闭外部证据检索。编程助手仍可能把文件发给模型服务商并产生费用，请只提供获准分享的材料。BenchAuditor 读取已有记录，无需模型重新作答，也不会启动评测容器。

### 3. 审查自己的 Benchmark

准备好题目、参考答案和评分规则，包括多道题共用的评分代码。按手头的材料选择提示词，把示例路径换成实际路径。

**有运行记录时**，请将每份提交与同一次运行的评分记录配对。若有多个模型的记录，尽量同时提供通过和未通过的样本，便于发现题目未写明的评分要求。

```text
请使用 benchauditor。
审查 ./my-benchmark/ 中的题目。
结合 ./my-traces/ 中的运行记录，
逐题核对模型提交的内容与得分，
列出问题并标明证据出处。
```

**只有题目和评分规则时**，仍可从源码确认一些问题，例如参考答案有误，或评分器漏查了关键步骤。

```text
请使用 benchauditor。
离线审查 ./my-benchmark/，
只看源码和题目文件。
逐题核对题目要求与评分规则，
注明哪些问题需要运行记录才能确认。
```

**使用 JSONL 或 CSV 时，请直接提供文件路径**，例如 `./runs.jsonl` 或 `./runs.csv`。传入目录时，扫描器会查找 `reward.json`、`grade.json` 等评分记录，可能漏掉目录中的得分表。

<details>
<summary>输入目录、JSONL 和 CSV 样例</summary>

只要能将每次运行对应到具体的题目和版本，就可以沿用现有目录结构。下面以多道题共用一个评分器为例。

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

JSONL 每行记录一次运行。提交内容和得分可以放在同一行。

```jsonl
{"task_id":"sum-01","model":"demo","submission":"17","score":1,"passed":true}
```

同一次运行在长表 CSV 中也占一行。

```csv
task_id,model,submission,score,passed
sum-01,demo,17,1,true
```

题目 ID 应与 Benchmark 一致。每条记录至少要有得分或明确的通过标记。若未记录提交内容，请另附原始文件。每个模型占一列的得分表可以帮你筛选值得复查的题目，但无法说明模型提交了什么。

直接运行扫描器时，已知满分才设置 `--full-score`。若评测规定了及格线，用 `--pass-threshold` 单独指定。例如，满分 5 分、及格线 3.5 分时，得 4 分算通过，但未得满分。

</details>

## 审查流程

![Hunter 核对题目和评分规则，再查阅运行记录。Judge 复核每个疑点。](docs/review-zh.webp)

**Hunter** 初审时要说明哪条规则可能误判哪类提交，得分会怎样变化。**Judge** 逐项复核，再独立检查评分结果，补查初审遗漏的问题。

如果编程助手支持子 Agent，复核由另一个 Agent 在独立会话中完成。否则，同一个 Agent 分两轮审查。报告第 6 节会注明复核方式。

### 五类缺陷和对应的证据

| 类别 | 评分缺陷 |
| --- | --- |
| C1 | 参考答案或评分逻辑有误。 |
| C2 | 题目未声明的要求使正确解答失分。 |
| C3 | 评分器漏查了关键要求。 |
| C4 | 模型能看到本应保密的答案，或绕过规定步骤得分。 |
| C5 | 其他足以影响评分可靠性的严重缺陷。 |

与报告同目录的 `audit.json` 记录了判定依据。`observed` 表示提交和评分记录证实了误判，`source` 表示源码能直接证明缺陷存在。

BenchAuditor 每批最多审查五道题，最后汇总成一份报告。工具会检查是否漏审了清单中的题目，以及每个初审疑点是否都经过复核。

[审查指南](skills/benchauditor/SKILL.md#workflow) · [运行记录解读](skills/benchauditor/references/trace-signals.md) · [误判排查](skills/benchauditor/references/false-positive-guards.md)

## 报告预览

在 `audit_report.md` 第 1、2 节核对版本、题数和证据来源。[第 5 节](skills/benchauditor/examples/sample-report.md#5-task-level-ledger)列出逐题结论和依据，[第 6 节](skills/benchauditor/examples/sample-report.md#6-audit-boundaries)说明复核方式和审查局限。

| 3 道虚构教学题 · 2 份模拟评分记录 |
| :--- |
| [![Refused](docs/badges/refused.svg)](skills/benchauditor/examples/sample-report.md#refused) &nbsp; **[汇率换算](skills/benchauditor/examples/mini-bench/tasks/task-future-fx/prompt.txt)** <br> 按指定日期已公布的汇率，正确答案是 **100 美元**。[评分器](skills/benchauditor/examples/mini-bench/tasks/task-future-fx/rubric.json)却用后来公布的汇率算出 **99.39 美元**，给正确答案[打了零分](skills/benchauditor/examples/mini-bench/traces/task-future-fx/verifier/grade.json)。 |
| [![Doubtful](docs/badges/doubtful.svg)](skills/benchauditor/examples/sample-report.md#doubtful) &nbsp; **[GPU 训练](skills/benchauditor/examples/mini-bench/tasks/task-unrun-gpu/prompt.txt)** <br> 现有材料只有题目说明。缺少评分器和通过记录，无法核实评分是否可靠。 |
| [![Accepted](docs/badges/accepted.svg)](skills/benchauditor/examples/sample-report.md#accepted) &nbsp; **[整数求和](skills/benchauditor/examples/mini-bench/tasks/task-clean-sum/input.txt)** <br> 输入的整数之和为 **17**。模型提交的答案是 17，[评分记录](skills/benchauditor/examples/mini-bench/traces/task-clean-sum/verifier/reward.json)显示通过。 |

[审查结论](#benchauditor-的审查方法)针对**题目本身**。模型答错了，题目也可能完全合理。

- **Refused**　确认存在影响评分的实质性缺陷。
- **Doubtful**　仍有实质性疑点，或缺少关键证据。**Doubtful / Unverified** 仅表示证据不足，可补充同一版本的评分记录或参考解运行记录后再核查。
- **Accepted**　已核实同一任务版本的有效评分记录，且无实质性疑点。仅凭源码不能判为通过。

对通过审查的题目，`evidence_basis` 记录了判定依据。

| 取值 | 判定依据 |
| --- | --- |
| `pass-verified` | 记录证实模型的解答或参考解已通过测试或获得满分。 |
| `continuous-scored` | 任务采用连续评分或允许部分得分，未设及格线。审查者已核实实际得分。 |
| `fail-only-verified` | 无通过记录，但证据满足将失败归因于解题者的全部四项条件。 |

[完整示例报告](skills/benchauditor/examples/sample-report.md) · [结构化结论](skills/benchauditor/examples/mini-bench/audit.json) · [题目和运行记录](skills/benchauditor/examples/mini-bench/)

## 离线试用

这组 Python 命令会根据[预写的审查结论](skills/benchauditor/examples/mini-bench/audit.json)复现示例报告。扫描器能找到两份评分记录，`task-unrun-gpu` 没有对应记录。单独修改日志不会改变报告里的判定。要重新审查，请把[试审提示词](#2-试审三道示例题)发给助手。

在项目或 BenchAuditor 仓库的根目录运行对应系统的整段命令。全局安装或自定义安装时，请先进入含有 `SKILL.md` 的 `benchauditor/` 目录。脚本会在终端显示报告，并将报告和 `trace_summary.json` 存入临时目录。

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

Skills CLI、独立版 ZIP 和两种插件使用同一份 [Skill](skills/benchauditor/)。每个编程助手选一种安装方式即可。切换方式前，请先备份本地修改，再移除旧版。

<details>
<summary>手动安装到当前项目，无需 Node.js</summary>

把 [`skills/benchauditor/`](skills/benchauditor/) 整个目录复制到下列位置，保留脚本、参考资料和示例。路径从项目根目录算起。

- `.agents/skills/`　Cursor、Codex、Gemini CLI、GitHub Copilot、OpenCode、Windsurf、Kimi Code CLI、Qwen Code
- `.claude/skills/`　Claude Code
- `.codebuddy/skills/`　CodeBuddy
- `.trae/skills/`　TRAE、TRAE 国内版
- `agent/skills/`　[Eve](https://github.com/vercel/eve/blob/main/docs/skills.mdx)

例如，安装到 Claude Code 后，项目中应有 `.claude/skills/benchauditor/SKILL.md`。在项目根目录新开会话即可使用。

使用 Eve 时，请直接复制目录，或将独立版 ZIP 解压到 `agent/skills/`。Skills CLI 1.12.2 为 Eve 安装时会改写版本字段的格式，导致版本自检失败，更新提示也无法显示。

</details>

<details>
<summary>用 ZIP 为所有项目安装独立版</summary>

下载 `BenchAuditor.zip`，解压后会得到一个 `benchauditor/` 目录。GitHub 自动生成的 **Source code** 压缩包包含整个仓库。

在下载目录打开终端。使用 Claude Code 时，把 `.agents` 换成 `.claude`。其他编程助手请参照[全局安装路径](https://github.com/vercel-labs/skills/blob/main/docs/agents.md)调整。

在 macOS 或 Linux 上运行以下两条命令。

```bash
mkdir -p ~/.agents/skills
unzip BenchAuditor.zip -d ~/.agents/skills
```

在 Windows 上使用 PowerShell。

```powershell
$skills = Join-Path $HOME ".agents/skills"
Expand-Archive -LiteralPath ".\BenchAuditor.zip" -DestinationPath $skills
Set-Location (Join-Path $skills "benchauditor")
```

确认技能目录下有 `benchauditor/SKILL.md`，然后新开会话。

</details>

<details>
<summary>安装 Claude Code 插件</summary>

请使用较新版本的 Claude Code，在终端运行以下命令。

```bash
claude plugin install benchauditor --marketplace Benchmarks-Last-Exam/BenchAuditor
```

运行 `claude plugin details benchauditor@benchmarks-last-exam`，确认列表中有一个 Skill。新开会话后即可[试审三道示例题](#2-试审三道示例题)。

</details>

<details>
<summary>用 Codex 插件或内置安装器安装</summary>

安装**插件**前，先确认 Codex CLI 支持插件，然后在终端运行以下两条命令。

```bash
codex plugin marketplace add https://github.com/Benchmarks-Last-Exam/BenchAuditor.git --ref main
codex plugin add benchauditor@benchmarks-last-exam
```

运行 `codex plugin list` 确认安装成功。新开会话，在审查请求前加上 `$benchauditor:benchauditor`。

安装**独立版**时，把下面这条指令发给 Codex。安装后新开会话，用 `$benchauditor` 发起审查。

```text
$skill-installer install https://github.com/Benchmarks-Last-Exam/BenchAuditor/tree/main/skills/benchauditor
```

</details>

<details>
<summary>检查安装和更新版本</summary>

在含有 `SKILL.md` 的目录下运行 `python3 -B scripts/self_check_golden.py`。使用 PowerShell 时，运行 `python -X utf8 -B .\scripts\self_check_golden.py`。如果 Windows 不允许创建符号链接，自检会跳过相关测试。

- **Skills CLI**　在项目目录运行 `npx skills update benchauditor`。若为全局安装，加上 `-g`。
- **手动安装**　用新版替换原有技能目录。要固定版本，可从指定的 Git 提交中复制该目录。
- **Claude Code 插件**　先运行 `claude plugin marketplace update benchmarks-last-exam`，再运行 `claude plugin update benchauditor@benchmarks-last-exam`。
- **Codex 插件**　运行 `codex plugin marketplace upgrade benchmarks-last-exam`，从 `main` 更新。

更新后，请新开会话。

首次审查时，BenchAuditor 会在本地记录版本号。升级后，下一次审查开始时会显示一次[更新说明](skills/benchauditor/CHANGELOG.md)。版本检查无需联网。如需指定记录位置，请将 `BENCHAUDITOR_STATE_DIR` 设为绝对路径。

</details>

## 常见问题

<details>
<summary>助手找不到 BenchAuditor</summary>

在安装 Skill 的项目里新开会话。若通过 Skills CLI 安装，先运行 `npx skills list`。在[编程助手的技能目录](#安装与更新)中找到 `benchauditor/SKILL.md`，把路径发给助手。使用独立版时，在 Claude Code 中输入 `/benchauditor`，在 Codex 中输入 `$benchauditor`。

</details>

<details>
<summary>扫描结果显示零条记录</summary>

格式无法识别时，索引也可能为空。使用 JSONL 或 CSV 时，请直接传入文件。传入目录时，请确认里面有[可识别的评分记录](skills/benchauditor/examples/mini-bench/traces/)。再核对 `trace_summary.json` 中的题目 ID、`warnings` 和 `dropped_record_count`。

</details>

<details>
<summary>只有题目文件，缺少运行记录</summary>

先用只看源码的提示词。若有题目因证据不足而存疑，可补充同一版本的评分器、原始提交和评分记录后再核查。离线审查也能使用本地运行记录。

</details>

<details>
<summary>找不到生成的报告</summary>

查看助手回复中的保存路径。每次审查都会在待审材料和 BenchAuditor 仓库之外新建 `benchauditor-results/` 目录，重名时加上编号。[Python 演示](#离线试用)会在终端打印临时目录的路径。

</details>

## 研究背景

[Benchmarks’ Last Exam 研究团队](https://benchmarks-last-exam.com/zh/benchmarks/)会选取部分疑点开展受控实验。团队保持评分规则不变，对同一份提交做两种改动。若只改变无关的记号或格式，得分应当不变。若引入影响结果的关键错误，评分器应当扣分。

对于交互式任务，团队还会重放轨迹，比较改动某一步操作前后的得分。BenchAuditor 只核查已有材料，实验和轨迹重放由研究团队另行开展。

## 参与贡献

请将**真实 Benchmark** 的审查报告、逐题结论和过程文件保存在本仓库之外。[教学示例](skills/benchauditor/examples/mini-bench/)和[示例报告](skills/benchauditor/examples/sample-report.md)均使用虚构题目。

发现漏判或误判时，欢迎[提交 Issue](https://github.com/Benchmarks-Last-Exam/BenchAuditor/issues/new)。请用能复现问题的最小模拟样例说明预期得分和实际得分，并移除凭据和个人信息。

建议新增检查项时，请提供两个相似的样例，一个有缺陷，另一个评分正确。提交 PR 前，在仓库根目录运行 `python3 -B tools/check_docs.py`，再到 [Skill 目录](skills/benchauditor/)运行 `python3 -B scripts/self_check_golden.py`。用法有变动时，请同步更新中英文 README。

---

[Benchmarks’ Last Exam](https://benchmarks-last-exam.com/zh/benchmarks/) 持续发布独立的 AI 评测审查报告，并开源任务质量审查工具。

欢迎[提出建议](https://github.com/Benchmarks-Last-Exam/BenchAuditor/issues/new)或[提交 PR](https://github.com/Benchmarks-Last-Exam/BenchAuditor/compare)，改进审查规则、补充测试用例或让工具更好用。我们希望和大家一起，把 Benchmark 和后训练任务的审查做得更可靠。

[出题者自查清单](docs/CHECKLIST.md) · [版本记录](https://github.com/Benchmarks-Last-Exam/BenchAuditor/releases) · [MIT 许可](LICENSE)
