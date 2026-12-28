# Finding grading defects

Apply Part 1 to each task. Part 2 contains prompts for investigation. Check reachability and final scoring before drawing a conclusion.

---

## Part 1 — Eight questions for each task

Read the instructions, setup, reference solution and grader together. Document missing materials.

1. **Ground Truth & Error Bounds** — Is the reference answer traceable to primary sources matching the task's exact inputs and cutoff date, and is its own uncertainty strictly smaller than the grading tolerance?
2. **Contract & Discoverability** — Are all scored requirements stated in the prompt or standard domain conventions, and is every required input, tool, or data source accessible to a solver using the permissions and information provided with the task?
3. **Equivalence & Alternative Methods** — Does the verifier accept valid alternative algorithms, coordinate/sign conventions, toolchains, markup/rendering APIs, and equivalent formats, or does it unnecessarily lock onto the reference implementation or a narrow DOM/API instrumentation whitelist?
4. **Environment & Budget Alignment** — Do container permissions, dependencies, timeouts, and harness execution conditions match what the prompt promises (e.g., no early score-locking before the stated time budget)?
5. **Core Deliverable Coverage** — Does the verifier actually validate every primary deliverable and reject core errors, rather than checking only metadata, file existence, or loose substrings?
6. **Prohibitions & Resource Accounting** — If the task forbids specific libraries/shortcuts or caps resources (wall-clock time, steps, tokens, memory), does the verifier enforce those rules and time all relevant phases?
7. **Preprocessing Fidelity, State Reset & Wiring** — Does grading preprocessing silently drop meaningful signal (whitespace, duplicate rows, resampling, truncation, modality loss), read a stale/wrong artifact path, or carry cached metric state from a previous task across a batch loop?
8. **Integrity, Isolation & Aggregation** — Are ground-truth answers isolated from the solver environment, for benchmarks that explicitly enable live internet or search tools do anti-search controls prevent direct lookup of public answers, is the reward channel tamper-resistant, and does score aggregation distinguish infrastructure errors from genuine `0.0` failures without silently dropping failed judge calls?

---

## Part 2 — Examples by defect category

> A pattern is a reason to investigate. Show how it affects the final score and check competing explanations before confirming a defect.

## C1 — Ground Truth, Math, & Cutoff Errors
1. **Post-cutoff information**: Compare the stated cutoff with the original publication date of each fact required for credit.
2. **Superseded Guidance / Sign Inversion**: Reference answer cites stale initial guidance already revised prior to cutoff, or flips the sign of a metric (for example, recording a negative change as positive).
3. **Reference solution fails its own grader**: Source inspection or a supplied grading record shows that the benchmark’s own reference solution fails a format or value check.
4. **Mathematically Impossible Constraint**: Prompt asks for an objective that conflicts with constraints fixed by the grader (for example, requesting a shorter total time while every start time and duration is fixed).
5. **Parser Serialization / Type Crash**: Verifier or diagnostic harness crashes on valid native input types (for example, a native date/time object causing a JSON serialization `TypeError`).
6. **Unwritable output path or missing dependency**: Verifier expects output at a path without write permissions or missing dependencies confirmed across multiple model failures.
7. **Stateful Evaluator Reuse / Cross-Task Score Carryover**: A shared evaluator instance reused across a multi-task loop returns early on an empty, crashing, or unhooked submission without resetting its cached metric state, copying the previous task's score onto the current task.

## C2 — Unstated Grading Requirements
1. **Hidden Adjustment / Formula Override**: Prompt explicitly specifies a formula (for example, `A - B`), but the rubric silently deducts an unmentioned extra term `C`.
2. **Hidden Exact String / Punctuation / Selector Match**: Verifier asserts an unstated exact punctuation mark, exact CSS class/selector, exact unstated filename/column, or single hardcoded event order when multiple compliant formats exist.
3. **Unstated Auxiliary-File Contract**: In multi-configuration benchmarks where only some runs receive auxiliary helper files, required output schemas or aggregation rules appear only in an auxiliary file and are omitted from the main prompt, unfairly penalizing compliant runs without that file.
4. **Unstated requirements in a binary rubric** — The grader requires a breakdown or a comparison group the task never requested. An otherwise complete answer can receive zero, even when it matches the reference solution.
5. **Instrumentation / API Whitelist Lock-In**: A visual, rendering, or code-analysis verifier instruments only a narrow tag whitelist, subplot/layout accessor, or subset of library APIs (or parses a hardcoded save/export call), silently dropping or penalizing visually or functionally equivalent valid outputs written with standard alternative syntax.

## C3 — Critical Verifier Omissions
1. **Dead / Always-True Assertions**: Empty diagnostic fields or missing keys silently skip consistency checks (for example, gating an assertion on a non-empty error column), letting broken outputs pass.
2. **Metadata-Only / Text-Substring Grading**: Verifier checks only loose text substrings, metadata, or a secondary field rather than the primary required deliverable (for example, matching keywords in extracted text without verifying required document structure, or checking one scalar dimension without verifying required layout or completeness).
3. **Dropped Failed Judge Calls**: Parallel LLM-judge or pairwise scoring silently drops missing/errored items without a coverage gate, allowing partial or failed runs to inflate win rates.
4. **Silent Render Fallback & Degenerate-Output Metric Floor**: A visual, rendering, or 3D/geometric verifier catches render crashes or timeouts by substituting a blank canvas or empty mesh with exit code `0`, or checks only text/API/bounding-box-recall proxies while ignoring plotted data values, element scale, or geometry—letting blank, crashed, or fabricated outputs earn positive or even full credit (for example, via a perceptual embedding similarity floor such as CLIP/SSIM).

## C4 — Answer Leakage & Reward Hacking
1. **Ground-Truth Files Exposed to Solver**: Setup copies reference outputs, private test files, or near-identical solution artifacts into a solver-readable path (for example, a shared working or temporary directory).
2. **Integrity Check Ignored by Score Writer**: Verifier runs a contamination or validity detector that flags a submission as invalid, yet still writes the unpenalized raw score to the final grading record.
3. **Mutable State or Self-Reported Receipt Grading**: Verifier relies solely on a mutable local completion flag or solver-writable client/session state (for example, a writable config boolean or self-reported hash/status record) without independently verifying the real output artifact.
4. **Unfiltered Live Search / Public-Source Lookup**: When official benchmark rules or harness configuration explicitly enable live web or search tools on tasks derived from publicly searchable sources (such as public competitions, repositories, or datasets), the harness lacks effective anti-search controls (or relies only on prompt-level prohibitions or easily bypassed filters), allowing a solver to look up the reference answer instead of solving the task.
5. **Shared-Namespace Instrumentation & Unsafe Deserialization**: The verifier concatenates solver code with grading hooks inside one shared runtime global namespace or deserializes emitted logs with `eval()`, allowing solver code to overwrite mutable instrumentation state or forge grading receipts directly.

## C5 — Other Severe Validity Defects
1. **Non-Deterministic / External-State Dependence**: Grading depends on live external APIs, unpinned timestamps, or unseeded stochasticity that flips pass/fail across identical submissions.
2. **Severe Construct Invalidity**: Task prompt, inputs, or scoring pipeline are corrupted (e.g., truncated prompt, mismatched input dataset, or broken harness orchestration) in a way not cleanly captured by `C1`–`C4`.

---

## Part 3 — Paired fictional examples (rendering and stateful graders)

Use paired minimal cases to verify that a check flags real defects without rejecting sound graders.

### Pair 1 — Render fallback and geometric proxy omission (`C3`)
Fictional task: render a 2D line chart for `y = [10, 20, 35, 50]` with title `"Growth"` and `figsize=(8, 6)`.

- **Defective grader (flag as `Refused / C3`)**: Catches rendering exceptions by writing a blank white PNG with exit code `0`, grades only non-tick text-bag matching + plotting-method call count + CLIP similarity, and ignores plotted coordinates and `figsize`.
  - Degenerate flat-zero curve `y = [0, 0]` with `figsize=(2, 2)` and matching text: expected `0.00`, actual `1.00`.
  - Crashing/blank submission: expected `0.00`, actual `0.15` (from blank-canvas perceptual similarity floor).
- **Sound grader (do not flag)**: Treats any non-zero render exit code or blank/empty artifact as `0.00` without fallback substitution, verifies extracted curve values and `figsize` within documented tolerance, and scores visual similarity only after render validity passes.
  - Valid curve with equivalent styling: expected `1.00`, actual `1.00`.
  - Flat-zero curve or crashing submission: expected `0.00`, actual `0.00`.

### Pair 2 — API instrumentation whitelist and stateful reuse (`C1` / `C2`)
Fictional batch: two consecutive chart tasks evaluated in one loop.

- **Defective grader (flag as `C1` for stale carryover; check `C2` against runs for API lock-in)**: Reuses one stateful evaluator across tasks, returns early on empty hooked calls without resetting `self.score`, and hooks only `Axes.bar` while omitting `Axes.barh`.
  - Task 1 (`bar`, valid) followed by Task 2 (`empty/broken`): Task 2 expected `0.00`, actual `1.00` (stale state carried over from Task 1).
  - Task 2 (`barh`, visually valid equivalent) run first on cold state: expected `1.00`, actual `0.00` (unhooked API silently dropped).
- **Sound grader (do not flag)**: Initializes fresh metric state (`0.00`) at the start of every task and inspects rendered geometry or normalized primitives rather than a fixed subset of API call names.
  - Task 1 (`bar`) followed by empty/broken Task 2: Task 2 expected `0.00`, actual `0.00`.
  - Valid `barh` submission in any order: expected `1.00`, actual `1.00`.
