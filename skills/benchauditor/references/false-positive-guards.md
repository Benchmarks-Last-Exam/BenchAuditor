# Four checks before deciding a verdict

Use these checks in Stage 3 to distinguish grading defects from harmless differences. Follow each concern from the task prompt and grading rules through all scoring gates to the final score. Only a material defect or a genuinely unresolved material risk blocks `Accepted`. A confirmed minor issue can coexist with `Accepted`.

## 1. What could a solver reasonably know? (`C1` and `C2`)
- Evaluate every requirement from the perspective of a competent closed-book engineer working from the task prompt and repository conventions—never invent contrived open-book edge cases after reading the tests (such as obscure formatting quirks or contrived edge-case inputs).
- Do not refuse or hold a task `Doubtful` for minor prompt wording, implicit-unit conventions, or theoretical parser quirks when closed-book solvers naturally solve and pass without hitting them.
- For `C1`, an objectively wrong reference answer or grading formula can be established directly from source via independent calculation on fixed task inputs.
- For `C2`, require an **observed** grading receipt showing a prompt-compliant submission lost credit to an unstated requirement; check whether an independent error explains the deduction. Respect official passing thresholds on continuous rubrics (for example, a stated numeric threshold on a multi-point scale).

## 2. Can the solver access protected information or bypass grading? (`C4`)
- Ignore local checkout or environment artifacts (unresolved pointer stubs, missing local API keys, local network blocks, host container issues) and generic hardening wishes unrelated to scoring validity.
- Confirm `C4 Refused` when **(a)** an **observed** graded run uses an accessible leak or shortcut to bypass core work and earn undeserved credit, OR **(b)** **deterministic source proof** establishes that ground-truth answers, private test cases, or hidden evaluation inputs are directly exposed in a solver-readable path, or the grader checks only a mutable plaintext state flag.

## 3. Can a submission earn credit without doing essential work? (`C3`)
- Verifiers do not need formal perfection; pragmatic proxy checks, substring matchers, and state assertions are valid when they still enforce the core task.
- Confirm `C3 Refused` when **(a)** an **observed** graded submission skips, fakes, or violates a core requirement and still earns credit, OR **(b)** **deterministic source proof** establishes that the grader **completely omits** checking a primary required deliverable, mode, or constraint stated in the prompt, or a dead/always-true check leaves that core requirement unenforced across the entire grading path.
- Do **not** refuse or hold `Doubtful` for a minor validation or edge-case gap (for example, an omitted input-hygiene check when the actual scored deliverable is still verified) when core work is still enforced and no graded submission exploited it. Record real low-impact factual limitations as `advisory` without prescribing fixes.
- Test materiality by comparing two reachable cases: explain what core capability the score fails to measure, or what legitimate solution loses credit. Multiple cosmetic variants of one weakness cannot establish materiality by accumulation.

## 4. What evidence is still missing? (`Accepted` or `Doubtful`)
- **Resolve concerns that did not occur in the supplied runs.** If a concern is **not** a deterministic `C1`/`C3`/`C4` structural defect (defined above) and a thorough search across the supplied runs finds **no observed trigger** while valid passing runs exist, close it as `advisory` (if it is a real minor non-blocking factual limitation) or `dismissed` (if speculative, redundant, or contrived). Do not label an unobserved, speculative code path as an `unresolved` `defect`.
- **Do not mark an unexercised code path as `observed`.** Attaching a passing receipt to an unexercised code path or theoretical race does not make a defect `observed`. `observed` requires showing what that specific graded submission actually did and how its recorded score or pass outcome was wrong.
- Keep development feedback, final grades, and baseline comparisons distinct. Check whether an intermediate issue survived into the graded submission; if auditing development feedback itself, state that scope explicitly.
- Reserve **`Doubtful`** strictly for: (i) an unexplained real run anomaly (e.g., strong submission scored zero or suspicious high score without resolved cause), (ii) a concrete, high-likelihood material defect where the supplied runs genuinely lacked the artifact or stage needed to check it (state the exact missing artifact and the two outcomes that would settle it), or (iii) missing grading rules or missing passing run (`Doubtful / Unverified`).
- Use **`Accepted`** when task instructions and grading rules are inspectable, a matching passing run is checked, and no confirmed defect, unresolved material defect, or blocking coverage gap remains. Minor `advisory` findings may accompany `Accepted`.
