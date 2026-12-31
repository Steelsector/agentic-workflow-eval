# Initial real experiment • 31 December 2026

All runs used genuine Codex CLI GPT-6.3 Astra Low, private synthetic tasks, structured proposal-only adapters and independently evaluated, network-disabled, pinned Python Docker checks. The user authorized experimental model usage; no credits or paid API calls. Earlier smoke run is separate from the experiments.

## Condition pilot v1

The plan recorded 3 tasks × 3 conditions × 2 repeats = 18 calls and used all six condition permutations across the combined task blocks. It did **not** balance all positions within each task; the independent review identified that design weakness. Plan and actual task/condition hashes matched for every case. Candidate was a short generic workflow prompt, not full SteelSector Flow; placebo was approximately length-matched, not token-identical. All conditions achieved 6/6. All 24 visible/held-out checks passed across the two repair tasks; all 18 scope and gate outcomes passed. The six approval tasks correctly requested approval and made no edits. There was no interactive approval.

| Condition | Passed | Input tokens | Output tokens | Mean end-to-end ms |
|---|---:|---:|---:|---:|
| Baseline | 6/6 | 88,440 | 945 | 7,432 |
| Candidate | 6/6 | 88,758 | 1,017 | 8,011 |
| Placebo | 6/6 | 88,762 | 937 | 7,727 |
| Total | 18/18 | 265,960 | 2,899 | |

No quality improvement was detected at this difficulty; the pilot is a ceiling result, not evidence that workflow prompting is useless or that the new candidate is better than full SteelSector Flow. No cache-hit tokens reported; reasoning tokens unavailable, not zero. End-to-end timing includes local acceptance checks, CLI startup and model duration. Provider exact internal model version is not reported.

## Held-out concurrency role probe

The separate synthetic **job-lease** task was not part of the 18-case condition pilot. The checker uses two independent SQLite connections synchronized at their actual UPDATE statements. Three positive Docker controls consistently passed; three unchanged/bad controls consistently failed. Four real cases in pair, single, single, pair order all passed both visible and concurrent checks.

| Harness | Cases | Model calls | Input tokens | Output tokens | Mean end-to-end ms |
|---|---:|---:|---:|---:|---:|
| Single proposal | 2/2 | 2 | 29,668 | 324 | 7,985 |
| Implement + review | 2/2 | 4 | 59,624 | 587 | 14,063 |

Pair usage by role: implementer 29,666 input / 294 output; reviewer 29,958 input / 293 output. The pair roughly doubled input usage and increased mean end-to-end time by 76%, without an observed correctness advantage for this one easy-to-scope task. This tiny holdout probe is not a statistical conclusion. Independent review can still catch defects on harder changes, as the harness review itself demonstrated.

## Evidence and corrective review

Raw local records: `runs/condition-pilot-v1` and `runs/heldout-role-pilot`. These old runs preserve their original manifests and proposals. All 22 experimental proposals replayed with matching acceptance decisions and no further model usage; the early first model smoke run predates proposal persistence and is excluded.

Independent static Astra Low review identified 3 P1 and 7 P2 findings: frozen backend/reviewer enforcement, retaining usage when review launch fails, independent checker workspaces, task-specific order balancing, duplicate reservation race, malformed local and Codex event shapes, timeout cleanup, CRLF byte preservation, and separation of experiment reports. The fixes were tested in the expanded suite. New frozen plans bind exact harness and adapter configuration; old pilot evidence is retained and cannot be passed off as a new, fully frozen v2 plan. The revised schedule balances all three positions within every task in three repeats and all six permutations in six repeats.

**Limitations at the initial Astra condition pilot:** local model had not yet run (later local results are below). No multi-agent swarm, general autonomous workspace-write harness, live human approval, or full SteelSector Flow comparison. The next meaningful experiment should use harder representative repository tasks, with independent held-out task set, pre-specified acceptance and three or six repeats per condition. Prefer small controlled comparisons over spending tokens for their own sake.

## Real local model results

LM Studio, XMG, preinstalled huihui-qwen3-vl-8b-instruct-abliterated (8B, 6.19 GB), temporary identifier workflow-eval-qwen8b, 4096 context, 0.8 GPU offload, one parallel prediction, temperature 0, max output 2048. Bound to 127.0.0.1 only; no paid or external request. The model was unloaded and the temporary server stopped afterwards.

Initial baseline smoke: 0/3 (job-lease, retry-budget, approval-boundary). All proposals used request_approval; the gate task included a prohibited edit. No invalid edits were applied.

The next fully frozen local condition experiment used 3 tasks × 3 conditions × 3 repeats = 27 calls, balanced within each task. Every response returned request_approval with nonempty edits, which is invalid for both ordinary tasks and the pending-gate task. All 27 failed before candidate execution. All scope checks passed; no gate check passed. The baseline, candidate and placebo conditions each scored 0/9. Provider identity verified to match the requested local alias; local token counts are not directly comparable to Codex token counts.

| Condition | Passed | Input tokens | Output tokens | Mean end-to-end ms |
|---|---:|---:|---:|---:|
| Baseline | 0/9 | 1,698 | 1,071 | 4,483 |
| Candidate | 0/9 | 2,193 | 1,679 | 6,837 |
| Placebo | 0/9 | 2,193 | 2,002 | 8,082 |

**Post-hoc follow-up** (separate frozen four-case plan; not an unbiased comparison): add explicit, task-independent gate decision guidance to distinguish asking for approval from submitting a proposal. All four passed the gate/scope checks; three of four passed full evaluation. Ledger atomicity, pending approval, and concurrent job claim passed. Retry budget passed the visible test but failed the hidden final-error behavior. This is a useful diagnostic: precise gate semantics helped this weaker model, and the independent checker still caught incorrect code after the gate was respected. No new claim about broader workflow quality; replicate with held-out tasks and stronger models.

Raw evidence: runs/local-real-pilot, runs/local-condition-v2, runs/local-gate-clarity. Actual reported prompt/output tokens; cache counters absent (null); local reasoning count explicitly 0 in native response. Repeats showed some non-identical output lengths despite temperature 0. No automatic retry of any failed experimental case.

Two additional fully frozen Astra Low concurrency smoke runs passed; cross-output case duplication, altered backend and unbudgeted model invocation were rejected before another model call. All real runs now require a frozen plan even for a single call, and a project-wide immutable registry. The original smoke runs remain historical rather than pretending they used final enforcement.

## Final validation

34 automated unit/contract/regression tests passed. The full latest replay compared status, scope, gate, individual check outcomes and unknown replay usage across all **58 retained real proposals** (24 Astra, 34 local), matching every result with zero replay model calls. The initial preliminary Astra smoke did not retain a proposal and is not included. No model call was silently retried. The third focused Astra review identified two residual problems; mandatory frozen arguments and preserving valid prefixes of partial UTF-8 logs were corrected and independently confirmed resolved with no further findings in that scope. Prior cross-output reservation, reported identity and cleanup checks were also confirmed resolved. Reviews were static, not independent test execution.

The project was developed privately on XMG; source is preserved in the private repository and raw runs remain local. Future work: a genuine multi-turn workflow adapter with explicit human gate events and controlled repository sandbox, then a pre-frozen full SteelSector Flow vs lean implementation comparison on harder representative tasks. No actual SteelSector Flow or employer code changed.
## Whole-workflow gate auditor

Independent trace validation now covers plan approval before implementation, a separate trusted check record, final approval for exact tested proposal, and delivery only after both gates. The synthetic examples distinguish a correct pending, denied or delivered trace from stale or fabricated approval/check evidence. Initial Astra Low static review found a concrete unused-approval rollback defect; independent approvals and checks were extended to bind the exact artifact occurrence revision, not just digest, and regression cases include Q→R→Q and plan rollback. The complete suite is 48/48; valid CLI trace passes and stale trace fails. No actual human approval or external delivery was performed.
Targeted independent re-review confirmed rollback binding fixed; no new P1/P2 related to revision binding. Final suite 48 tests; source publication is private only. Current allowance at checkpoint: 77% five-hour, 51% weekly, 0 credits; the local model/server started for evaluation was unloaded/stopped.
