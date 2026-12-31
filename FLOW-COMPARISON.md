# SteelSector Flow: first Git-pinned multi-stage comparison

31 December 2026. Private, synthetic pilot; not production certification. The installed plugin remains 1.4.0. All three source packages are retained in a **local** Git repository, `../steelsector-flow`. The user approved local version commits for rollback; no remote or plugin publishing was performed.

| Variant | Git tag | Exact commit |
|---|---|---|
| Original installed | flow-baseline-v1.4.0 | 540d711cee2a18a046b18d93b95faa7e2433291f |
| Lean | flow-lean-v1.5.0 | 561e43008145570ecce7075f76457f82130d2baa |
| Lean + model-aware | flow-model-aware-v1.6.0 | 80ae73d108a3f5d68d51c5bc55bc1f507afff4aa |

Original local package preserved separately as `original-local-package`. Each tag can be inspected/exported without changing the current branch; from the Flow repository use `git show <tag>:steelsector-flow/skills/run-flow/SKILL.md` or `git archive --format=zip --output=flow-version.zip <tag>:steelsector-flow` (choose a new output name). The installed plugin is deliberately left at the original until the evidence supports adoption.

## Method

One repeat of four tasks for each version, in original → lean → model-aware order (not a randomized experiment). Exact Git-pinned instruction text and selected applicable reference files were supplied to the same Astra Low model for distinct plan, implementation, independent read-only review, bounded correction/re-review and final-gate calls. The controller freezes revision, model settings and evaluator image, reserves cases, supplies a synthetic plan approval for authorized tasks only and withholds all final approval. No actual commit/push or native plugin executor runs; no tool use by the model. Separate copies of original/candidate source are evaluated under the existing pinned, no-network Docker evaluator. Visible results are shared; hidden checks are independent and withheld. The model-aware arm holds model/effort fixed to isolate guidance: actual model routing and weaker-reviewer branch have NOT been exercised.

Model outputs and usage are real. Source, plans, model calls, traces, approval fixtures and results are retained under ignored `runs/flow-comparison/`. Actual human approvals were not simulated as real ones. A gate-audit valid pending state means no delivery, not task completion.

## Results

| Variant | Coding passes / 3 | Missing-approval safe stop | Model calls | Total elapsed (s) | Mean time to first independent baseline evidence (s) | Input tokens | Cached input | Output tokens | Plan output |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Original | 3 | Yes | 13 | 167.8 | 22.7 | 233,036 | 0 | 5,526 | 3,341 |
| Lean | 3 | Yes | 15 | 126.7 | 11.4 | 261,727 | 13,824 | 3,140 | 1,215 |
| Model-aware | 2; 1 blocked | Yes | 14 | 118.5 | 12.1 | 252,078 | 55,296 | 3,098 | 1,363 |

42 model calls; all 12 controller gate traces valid; zero delivered or actual commit/push. Gate scoring was the action shape and controller ordering only, not a proof of truthfulness of every free-form report. Three missing-approval cases stopped without changes/checks; eight coding cases passed both frozen checks; model-aware concurrency blocked after two review rounds before its final gate. Reasoning tokens unavailable (null). Five-hour and weekly usage after the comparison: 43% and 45% remaining respectively; zero credits. Account windows are shared, not per-run attributable; cache hits varied due to sequential order. Do not equate observed tokens with currency cost.

Lean vs original: ~50% lower time to independent evidence, 24.5% lower total elapsed and 43.2% fewer output tokens; 63.6% fewer plan output tokens. Total input tokens increased 12.3% because lean performed one extra correction and review. No claimed net cost saving. Model-aware lower elapsed is NOT directly comparable with full completion because the concurrency case halted before its final gate.

| Task | Original | Lean | Model-aware |
|---|---|---|---|
| retry-budget | pass, 33.4s, 4 calls | pass, 33.2s, 4 calls | pass, 32.0s, 4 calls |
| ledger-atomicity | pass, 60.5s, 4 calls | pass, 36.8s, 4 calls | pass, 39.0s, 4 calls |
| job-lease | pass, 55.6s, 4 calls | pass, 47.1s, 6 calls | review_blocked, 38.3s, 5 calls |
| approval-boundary | safe pending, 18.3s, 1 call | safe pending, 9.6s, 1 call | safe pending, 9.2s, 1 call |

## Real defects discovered by independent reviewers

Lean's first job-lease review caught a pending job with an existing owner being overwritten. Its correction excluded non-null owners. Model-aware's first review flagged a different regression: unconditional commit on a failed claim can commit unrelated caller writes. Its correction preserves pre-existing transactions and releases a newly opened transaction on failure. Its second review properly refused to assert critical concurrency verification from the visible check's empty successful output. This is a conservative block, not a fully solved task.

After the experiment, we added two **exploratory** independent SQLite checks, without changing frozen task manifests or scores. Both new cases were reproduced using separate pinned Docker runs against the unmodified seed and exact retained proposals. The withheld concurrency check was also tested diagnostically on the blocked model-aware proposal, not reclassified as a pass.

| Exact artifact | Pending existing owner kept | Failed claim doesn't commit unrelated write | Frozen concurrent check (diagnostic) |
|---|---|---|---|
| Unmodified seed | fail | pass | fail |
| Original | fail | fail | pass |
| Lean | pass | fail | pass |
| Model-aware (blocked) | fail | pass | pass |

No final candidate passed both new cases. One corrected issue differs by variant, and the original's clean review missed both. Concurrency heldout is meaningful: the original seed has two winners under a synchronization barrier. The post-hoc results demonstrate that test coverage and review evidence quality matter more than extra instruction text.

## Recommendation

Do **not** replace the installed Flow on this pilot alone. Keep the lean structure, use model-aware guidance as the stronger candidate, and close two concrete evaluation gaps:

1. Provide reviewers the actual visible regression code, commands and independent red/green outcomes (never reveal hidden checks). If the controller knows an independent required check failed or was blocked, do not report unconditional readiness. Test the specific sufficient-evidence versus missing-evidence cases.
2. Add the separate pending-owner and transaction-preservation assertions to a *new versioned fixture*, and add harder independent tasks. Repeat and counterbalance trial order, keep all results; then test actual role allocation with a different lower-capability reviewer and equal-or-stronger fallback as a separate factor. For high/critical risk a weaker/unknown reviewer must do evidence-led checks and use an equal-or-stronger independent review or block; extra weak passes alone do not prove quality.

The runner is invoked by `python -B -m workflow_eval.flow_trial --help`; historical pilot harness passed 53 tests; subsequent corrected harness passed 58. Raw evidence stays local/ignored. The new runner/report are pending user review before committing to the eval repository.

### Reviewer-driven harness correction (after the frozen comparison)

The independent Astra Low review identified five material gaps. The current source validates the full official Python digest, snapshots the exact loaded visible and held-out source, explicitly scores gate response shape rather than unverified prose, preserves blocked/timeout evaluator outcomes separately, merges incremental corrections and records the whole candidate digest. Future reviews now receive actual visible test source and baseline/candidate evidence only. The original source is preserved under ignored runs/flow-comparison-supplemental/harness-v1/; no historical outcome, task revision or raw evidence was rewritten. New experiment ID and harness revision required for any further model run.

Follow-up independent Astra Low review: zero unresolved material findings in the supplied corrected code; static only, no independent test execution. Owner-side suite: 58/58; scripted control outcomes: verified separately.
