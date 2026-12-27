# BenchAuditor changes

## 0.1.0

Try the three bundled tasks in your coding agent or reproduce the sample report offline with Python.

- Install the skill in your project with the skills CLI, use the Codex plugin, or download the standalone ZIP.
- Review up to five tasks per batch, check findings against recorded submissions, distinguish scoring defects from minor non-blocking factual limitations without prescribing fixes, and record explicit `evidence_basis` (`pass-verified`, `continuous-scored`, or guarded `fail-only-verified`) on Accepted tasks so continuous-score and hard frontier tasks are not misclassified as Doubtful.
- The English and Chinese guides include JSONL and CSV examples, an annotated report and troubleshooting steps.

在编程助手里试审随附的三道题，或用 Python 离线复现示例报告。

- 可以通过 Skills CLI 安装到项目中，也可以使用 Codex 插件或下载独立版 ZIP。
- 每批最多审查五道题。审查时对照已有提交核实疑点，区分影响评分的缺陷与非阻断次要事实局限，只报告核实问题、不提供修题建议；并在 Accepted 任务中显式记录 `evidence_basis`（`pass-verified` / `continuous-scored` / 受四条门槛约束的 `fail-only-verified`），避免无二值通过线的连续分题与前沿难题被误判为 Doubtful。
- 中英文指南都提供 JSONL 和 CSV 样例、报告解读和常见问题排查方法。

## 0.0.1

Install BenchAuditor as a Codex plugin or a standalone skill. Each review checks for missing records and distinguishes confirmed grading errors from risks that still need verification.

支持安装 Codex 插件或独立版 Skill。审查时会检查运行记录是否缺失，区分已确认的评分错误和待核实的疑点。
