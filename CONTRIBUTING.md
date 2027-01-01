# Contributing to Agentic Workflow Eval

This research prototype welcomes proposals for reproducible LLM and coding agent evaluations. Good contributions make a benchmark more useful, not merely larger.

## Add a benchmark task

- Start with a concrete software engineering contract and a known defect. Use original synthetic fixtures or material with verified redistribution rights.
- Include a correct reference, defective seed, and independent visible/held-out criteria. Add isolated mutants, especially subtle wrong implementations. Each mutant should fail the intended criterion and pass the others.
- Run `python -B -m workflow_eval calibrate --tasks TASK_ID` on trusted fixtures, and the same command with `--docker-image` for isolated runtime calibration. Do not execute unknown fixture code on the host. See [EVAL-V2.md](EVAL-V2.md).
- Add tests proving separate failures are reported, that calibration fails closed, and that hidden oracles never enter model prompts. Keep tests deterministic and avoid environment-specific timing thresholds.

## Add or improve a model/harness adapter

Preserve the proposal-only semantics unless introducing a distinct, clearly documented interactive adapter. Use the `Adapter` protocol in `workflow_eval/core.py`, return whole proposed edits without mutating workspace, preserve the provider model ID, reasoning effort and native usage. Missing usage is null. Explicitly bound calls and preserve failed/interrupted call evidence. Never fabricate approval or execute unchecked model code on the host. Add the adapter/config mapping to the freeze and reporting contracts and test actual mismatches.

## Run comparisons

Freeze task revisions, condition, model and harness before running. Vary one factor at a time; use paired repetitions and `contrast` to report confounding and missing evidence. Separate scripted controls from actual model results. Do not use private holdout tasks for tuning. Do not present small or cherry-picked runs as a universal leaderboard. Include observed runtime, calls, and incomplete telemetry.

## Local checks

```bash
python -B -m unittest discover -s tests -q
python -B -m workflow_eval control --out runs/contribution-controls
```

No model calls are required for these checks. Keep raw runs, credentials, private test cases, employer/client source and unlicensed third-party materials out of proposed changes. Original project material uses the [MIT License](LICENSE); see [licensing and provenance](NOTICE.md).

## Portable adapter submissions

Use [the versioned adapter contract](bench_api/README.md) to prepare a public fixture, run your chosen harness, grade its response independently, and produce a JSON submission with `python -B -m bench_api bundle` and `validate`. Submit only sanitized result metadata, never raw provider logs, credentials, private holdouts or client files. A structurally valid submission is self-reported; a reviewer may regrade only an inspected benign synthetic candidate, using its original request, calibration and response. Never automatically execute community submissions. Include all planned attempts, frozen release identity, configuration, limitations and native counter semantics. The byte-hashed repository/challenge fixture directories and runner files intentionally preserve their exact checkout bytes through `.gitattributes`; changing bytes creates a new revision, even if behavior is unchanged.
