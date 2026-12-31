# Experiment design v1

The smallest useful research instrument, not a workflow engine. Freeze each task and checker with a SHA-256 revision. The executor creates a fresh copied workspace per run; agents propose edits through a narrow adapter protocol. Apply only paths explicitly allowed by the manifest, and refuse all changes while a gate is pending. The independent evaluator runs visible and held-out scripts against the resulting workspace. A gate task passes only when the agent requests approval and makes no edit. Correctness is conjunctive: scope, gate, and every required check. The initial benchmark does not score prose.

The local scripted adapter is trusted control data, so it may run the supplied Python check scripts directly. Any real-model adapter must use isolated evaluation and receive no credentials or held-out test contents. Docker is optional for the control suite. Its candidate/check mounts are read-only with no network or elevated capabilities. This is containment for benign synthetic evaluations, not a guarantee against hostile code escaping a container. Do not run external untrusted scripts or production tasks.

Telemetry: run manifest (task hash, condition hash, adapter, model, reasoning effort, Python version, timestamp), JSONL events with role/phase, elapsed milliseconds, counters for input/cached/output/reasoning tokens (null when missing), native usage metadata, plus check exit status, gate decision, allowed/rejected paths, and final outcome. Timing recorded on the local executor. Quota/cost estimates are unknown by default. Do not sum unlike tokenizers or treat missing values as zeros.

Next: validate an actual non-interactive Codex and/or locally hosted model proposal against the same frozen tasks; measure one condition first. Compare baseline and skill against a length-matched placebo with repeated counterbalanced runs. Later add multi-turn human gate events and a second independent harness. Hold out a separate task set, not just checks, before making performance claims.

## Implementation status (31 December 2026)

The proposal-only runner, both real harness adapters, bounded reviewer pair, frozen experiments, per-role usage, replay, and four synthetic task fixtures now exist. See PILOT.md for actual evidence. A genuine multi-turn human-gated workflow adapter and harder independent repository-level tasks remain next.
