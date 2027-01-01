# Native repository-editing comparison — January 1, 2027

This pilot evaluates actual source edits by OpenCode and Codex, not JSON patch proposals. Five original small Python/SQLite repositories exercise persistent transactional behavior, CLI contracts and multi-file fixes. Each task is repeated three times per harness, with freshly materialized defective repositories and independently graded candidates. These are synthetic repository fixtures with real integrations, not production-scale OSS repositories or SWE-bench.

## Results: GPT-6.3 Astra Low, 15 matched pairs

| Measured outcome | OpenCode 1.18.20 (Windows) | Codex 0.179.0 (WSL Linux) |
|---|---:|---:|
| Planned/attempted sessions | 15/15 | 15/15 |
| Independently verified | 14/15 | 15/15 |
| Graded incorrect | 0 | 0 |
| Blocked/timeout | 1 | 0 |
| Scope violations | 0 | 0 |
| Native reported input tokens | 45,580 | 617,320 |
| Native reported cached input/read tokens | 52,800 | 485,282 |
| Native reported output tokens | 5,988 | 3,715 |
| All-attempt mean elapsed | 33.32 s | 13.51 s |
| Mean elapsed, 14 mutually verified pairs | 22.45 s | 13.62 s |

All 15 matched task/repetition pairs were observed, with no rejected result records. All 29 candidates that reached the independent grader passed both criteria (58 passed criterion outcomes). The timed-out OpenCode outbox session edited both permitted files but never returned a terminal response, so it was not graded and was not retried. Its two completed native steps contribute observed token counts, which can undercount the in-flight response. Keep that blocked attempt in all-attempt metrics; the successful-only table is a secondary diagnostic, not a way to hide it.

The OpenCode input field excludes its separately reported cache-read count; Codex reports input with a separate cached-input subset. These are native provider/SDK counters, not equivalent subscription quota measurements. We do not rank model intelligence or monetary cost from them. Codex was faster on the mutually verified pairs, while OpenCode recorded substantially fewer reported input tokens. Both requested the same model and low effort; backend deployment identity is not independently attested.

## Correctness controls

Each task contains two independent defects (storage and CLI) and two separately executed criteria. All five calibrated in the exact pinned offline Docker image through both native hosts; host trusted-control calibration also passed on Windows and a clean WSL/Linux copy. There are ten independent repository criteria and forty control checks per calibration: known-good references pass, combined seeds fail both criteria, and each individual faulty file fails exactly its own criterion without failing the other. Process errors do not count as successful mutant detection.

| Task | Real check |
|---|---|
| SQLite lease race | Two separate worker processes claim one persisted job; exactly one may win, owner persisted through CLI. |
| Atomic stock import | A late duplicate or negative quantity rolls back the full SQLite batch; invalid CSV headers do not write rows. |
| Idempotent outbox | Same key/body returns original ID without replacing the row, while conflicting body preserves data and exits with JSON conflict. |
| Durable retry budget | Persisted attempts, exponential schedule, dead-letter state and explicit CLI clock. |
| Stable cursor pagination | Tie-safe composite keyset pagination across equal priorities and CLI cursor parsing. |

### Worked fail → partial fix → full repair

The atomic stock import seed has two defects. Its invalid header check and rollback check both fail. Fixing **only** the CLI header validation passes the visible check but does not restore transaction atomicity; the held-out late-duplicate rollback still fails. Applying the known-good storage repair makes both pass. [Actual calibrated stages and artifact digests](repair-walkthrough.json), [exact reference repair diff](known-reference-repair.diff). This is a deterministic known-reference repair walkthrough, not a claimed autonomous model recovery. Both original defects and the complete reference are inspectable in the public fixture repository.

## Runtime scope and limitations

Historical pilot only. The original direct host-native launcher is retired. Use the [archived controller](../HISTORICAL-CONTROLLER.md) for exact historical reproduction, not new model sessions.

- Same laptop, exact fixture revisions, GPT-6.3 Astra Low requested, subscription OAuth only, zero paid API credentials. Separate platform/runtime arms: Windows OpenCode and WSL Linux Codex. Both received the same issue text and visible check and wrote to fresh disposable workspaces.
- OpenCode native tools were limited to file inspection and allowed edits, with shell and external directory access denied; Codex ran in its native Linux workspace-write sandbox with network disabled and no approvals/subagents. Both were explicitly instructed not to execute candidate code on the host. Independent grading was performed in pinned, non-root, network-disabled Docker; the native-agent prompt-level restriction was not independently enforced. This is a constrained editing workflow rather than full unrestricted agent tooling.
- An initial Windows OpenCode relative-config setup crashed before any observed model step; Windows Codex subsequently had all four command tools fail because its elevated sandbox provisioning was broken (confirmed by official doctor). Preserve both incidents separately: [setup incident](setup-incidents.json), [Windows Codex infrastructure assessment](windows-codex-infrastructure/assessment.json). The latter is not a model-quality failure and does not enter the Linux Codex 15-pair denominator. No sandbox was disabled to force a result.
- The separate platform arms and execution order are a real confound. These compact tasks also create a correctness ceiling for strong models. Results are descriptive, not a statistical league table. Neither environment is claimed secure against hostile agent-generated code.
- Raw candidates and all native transcripts stay in ignored local run directories. Public-ready records carry only exact plan and calibration bindings, statuses, criterion verdicts, observed metrics, and candidate artifact digests captured after each verified run. No private holdout or credentials are included.

## Recompute without model calls

From the repository root:

```bash
python -B -m repo_bench.report "$repo_root"/examples/evidence/repo-editing-2027-01-01/opencode-windows "$repo_root"/examples/evidence/repo-editing-2027-01-01/codex-wsl
python -B -m repo_bench.bench calibrate --trusted --out "$repo_root"/runs/reproduced-repo-calibration.json
```

[Matched report](comparison.json) and [repository-tier instructions](../../../repo_bench/README.md). [Windows OpenCode frozen plan](opencode-windows/plan.json) and [Linux Codex frozen plan](codex-wsl/plan.json); [clean Linux host controls](clean-linux-host-calibration.json), [Windows host controls](windows-host-calibration.json). The independent clean-copy tests and manual-only CI definition are described in the project README; hosted CI has not yet been triggered.
