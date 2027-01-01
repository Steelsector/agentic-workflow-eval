# Repository editing diagnostic tier

Five original, small multi-file Python/SQLite repositories, each with a genuine CLI and persisted state. These are **synthetic repository fixtures**, not cloned production OSS repositories or a SWE-bench replacement.

Every task has two independently seeded defects (storage and CLI). The agent receives only the defective code, a task description and the visible check; external held-out checks and known-good references are not placed in the editing workspace. Before model runs, both reference checks must pass, the combined defective seed must fail both, and each single-file defect must fail exactly one requirement while passing the other. The checks use real subprocesses and SQLite databases, not mocks. The contention criterion uses confirmed readiness, multiple independent rounds and persistent winner verification; its defective implementation no longer contains an artificial sleep.

## Reproduce calibration (no model allowance)

```bash
python -B -m repo_bench.bench calibrate --trusted --out runs/repo-host-calibration.json
python -B -m repo_bench.bench calibrate --out runs/repo-calibration.json
python -B -m repo_bench.bench plan --out runs/repo-plan
```

The trusted variant is only for the original reference/seed controls. The Docker calibration uses the pinned, network-disabled, non-root Python runtime; this is a benign synthetic evaluation, not hostile-code isolation. Checks share the contained runtime with candidate subprocesses, so the operator must inspect candidates before grading; never automatically run external submissions. Candidate-attributable crashes fail the relevant criterion, while unavailable or invalid grader sessions remain distinct.

## Native editing workflows

The original pilot compared native OpenCode Windows and Codex WSL Linux, with 30 planned sessions, platform differences, and prompt-level execution restrictions. Its frozen evidence and exact historical source are retained in [the pilot](../examples/evidence/repo-editing-2027-01-01/README.md). The direct host-native launcher has been retired: it did not independently enforce a no-candidate-execution policy or the same project-wide reservation boundary. It is not a supported current entry point.

To benchmark additional native harnesses, use the [portable adapter](../bench_api/README.md) to prepare a task, run the agent in an independently isolated disposable environment outside this controller, capture allowed edits, and grade reviewed synthetic candidates. The illustrative plan remains available; it does not start or reserve model calls. Compare validated result submissions with the portable reporter. The original model-run path uses a project-wide frozen registry; any separate external harness must enforce its own frozen session budget. Token/cache/turn semantics remain provider-specific.

Historical comparisons can be recomputed against the archived exact source without any additional model calls; see [historical reproduction](../examples/evidence/HISTORICAL-CONTROLLER.md).
