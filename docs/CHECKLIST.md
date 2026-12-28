# Before you publish a benchmark

These checks are for benchmark authors who control the evaluation environment. BenchAuditor reads files and existing runs. It does not run your reference solutions or start containers.

## Check the answer

- [ ] Run the reference solution with the same grader and setup used for submissions. Explain the expected score, including any partial credit.
- [ ] Recompute the expected values, units and tolerances. Confirm that the requested target is possible within the time and resource limits.
- [ ] For questions with a cutoff date, verify when each required fact first became available.

## Check what the solver can see

- [ ] Make every required input, file convention and scoring rule discoverable from the instructions or supplied materials. Check each configuration separately if some solvers receive additional tools.
- [ ] Inspect setup scripts, mounted directories and downloadable files for unintended access to answer keys or private tests.

## Check what changes the score

- [ ] Submit an equivalent answer in another permitted format. Try reordered fields, alternative date formats and ordinary formatting changes.
- [ ] Remove a required deliverable or introduce a material error. Confirm that the corresponding check runs and affects the final score.
- [ ] For rendered, visual, or 3D/geometric outputs, submit a blank or render-failing artifact and a wrong-data output with matching labels. Confirm the grader rejects failed renders (without a blank fallback) and penalizes wrong geometry or plotted values.
- [ ] Run a multi-task batch in different orders (including an empty or crashing submission right after a full-credit task) to confirm per-task metric state resets cleanly and cannot carry scores across tasks.
- [ ] Follow each validity check through to the recorded result. Check the difference between partial credit, passing the task and receiving full credit.
- [ ] Test how a missing file, failed grading service or timeout changes the result and the number of runs counted.

## Make a score traceable

- [ ] Keep the task revision, submission, grader version, score and reason together. If you can share examples, remove personal data, credentials and restricted content first.

[Back to BenchAuditor](../README.md)
