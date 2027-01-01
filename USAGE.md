# Agentic Workflow Eval

Private prototype • Python 3.11+ • standard library only. A model- and harness-independent tool for evaluating coding-agent workflows, skills, human approval boundaries, outcomes and efficiency. SteelSector Flow is the first intended consumer, not a dependency.

## Verify the runner (no AI usage)

```powershell
python -B -m unittest discover -s tests -v
python -B -m workflow_eval control --out runs/control
python -B -m workflow_eval report runs/control
```

Known-good, known-bad, scope-violation and gate-violation controls run on separate temporary copies with versioned task manifests. Independent visible and held-out checks run on separate copies. The initial SQLite concurrency holdout uses two real connections and a synchronization barrier. A deterministic control pass is not proof of LLM effectiveness.

## Run bounded experiments

The private XMG workspace already has the official Python evaluator image below. On another machine obtain it from the official Docker registry first. All candidate code from real model adapters runs with no network, read-only candidate/check mounts, capped memory and process resources, and no credentials. This is containment for benign synthetic evaluation, not a security guarantee for hostile code.

```powershell
$image = 'python@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d'
$codex = Join-Path $env:LOCALAPPDATA 'Programs\OpenAI\Codex\bin\codex.exe'
python -B -m workflow_eval freeze single --repeats 1 --tasks job-lease --conditions baseline --max-calls 1 --docker-image $image --out runs/single-plan.json
python -B -m workflow_eval model-run job-lease --backend codex --codex-executable $codex --model gpt-6.3-astra --reasoning low --docker-image $image --experiment-id single --case-index 0 --repeat 1 --frozen-plan runs/single-plan.json --out runs/single
python -B -m workflow_eval freeze pair --backend codex-review --repeats 1 --tasks job-lease --conditions baseline --max-calls 2 --docker-image $image --out runs/pair-plan.json
python -B -m workflow_eval model-run job-lease --backend codex-review --max-model-calls 2 --codex-executable $codex --model gpt-6.3-astra --review-model gpt-6.3-astra --review-reasoning low --docker-image $image --experiment-id pair --case-index 0 --repeat 1 --frozen-plan runs/pair-plan.json --out runs/pair
python -B -m workflow_eval roles runs/pair
```

Both commands are explicitly invoked one-case, read-only model proposal experiments. No code is run by the model. The pair adapter uses one implementer and one reviewer, records usage separately per role and does not permit the reviewer to turn an unauthorized initial gate/scope action into a pass. If a human approval is required and absent, the task remains gated; no human approval is fabricated. This is not a full interactive autonomous workflow.

An alternative loopback-only HTTP adapter supports the local OpenAI-compatible LM Studio API with model ID selected explicitly. The interface and usage accounting passed controlled HTTP contract tests and real experiments on the installed Qwen VL 8B model; see PILOT.md. The temporary server and model were stopped after the experiment. No paid API configuration is provided.

```powershell
python -B -m workflow_eval freeze local --backend local --model <your-local-model-id> --repeats 1 --tasks job-lease --conditions baseline --max-calls 1 --docker-image $image --out runs/local-plan.json
python -B -m workflow_eval model-run job-lease --backend local --base-url http://127.0.0.1:1234/v1 --model <your-local-model-id> --docker-image $image --experiment-id local --case-index 0 --repeat 1 --frozen-plan runs/local-plan.json --out runs/local
```

### Freeze a comparison

```powershell
python -B -m workflow_eval freeze experiment-v2 --repeats 3 --tasks retry-budget ledger-atomicity approval-boundary --max-calls 27 --docker-image $image --out runs/experiment-v2-plan.json
```

This saves the task and condition hashes, harness revision, actual model/backend/reviewer configuration, pinned image, balanced order and hard planned call count. No model is called by `freeze`. Execute one planned case with `model-run`, the exact matching settings, `--experiment-id experiment-v2 --case-index 0 --repeat 1 --frozen-plan runs/experiment-v2-plan.json` and a dedicated output folder. Optionally pass the same `--runtime-config <json>` to both freeze and model-run; the schema below records operator-declared runtime settings. Missing metadata stays null and the contrast reporter cannot call an incomplete runtime configuration controlled. Do not retry an already-reserved case in the same experiment. Re-freeze rather than overwriting evidence when code or configuration changes. Check account usage before and between explicitly authorized batches; no automatic paid calls. For pair workflows, plan with a worst-case two calls per case.

Add synthetic task folders under `tasks/` (task.json, seed/, checks/visible.py and heldout.py; control/ has a trusted positive control), and one or three distinct conditions under `conditions/` chosen via `--conditions`. Baseline has no extra guidance. Additional condition text is supplied as data, not installed or executed. The agent receives only the frozen task prompt and seed files, not positive controls or held-out test contents.

Every run retains manifest.json, events.jsonl, result.json, and when available the exact proposal.json. The normalized input/cached/output/reasoning counters remain null when unavailable; native records are retained separately. `report` groups by experiment, task, condition, model, reasoning and harness revision. `roles` shows observed totals and coverage by actual model role. `replay <run-directory> --docker-image $image --out runs/replay --reviewed-synthetic` regrades a stored proposal on its exact task revision without another model call.

See PILOT.md for the real initial experiment results and limits; DESIGN.md for the intended future interactive workflow coverage. The source is kept in a private repository; raw runs remain local and ignored by Git. No public publication.

## Audit complete workflow approval sequences (no model call)

    python -B -m workflow_eval gate-audit examples/gates/valid.json --approvals examples/gates/approvals.json --checks examples/gates/checks.json

The separate trace auditor validates the order of plan, plan approval, implementation, proposal, independent checks, final approval, and delivery. A safe stop awaiting approval or after a denial is valid but not delivered. Every independent approval/check record binds the run, exact artifact digest, and its zero-based artifact event revision. Replanning or revising, even rollback to identical bytes, requires fresh evidence. Approval IDs and check IDs are single-use. The stale.json example is deliberately invalid and exits 1. The approval and check records must be generated by an independent trusted controller or test fixture; a model's own assertion is not evidence. This evaluator does not authenticate a claimed human identity or perform any real commit, push or delivery. Full interactive SteelSector Flow integration remains a next step.
## V2 independent criteria and release preparation

See [EVAL-V2.md](EVAL-V2.md) for the new task catalog, calibration, black-box checks, correction and paired reporting. Existing legacy commands remain available. No public release yet.

## Operator-declared runtime configuration

Supply the exact same JSON record when freezing and running an experiment. Use actual provider/harness metadata, not guesses. Null records are unobserved, and incomplete runtime settings preclude a controlled-configuration label. The record is declarative, not provider attestation.

```json
{
  "schema": "workflow-eval-runtime/v1",
  "model_revision": null,
  "harness_version": null,
  "provider_runtime": null,
  "execution_platform": null,
  "context_window": null,
  "inference_settings": null,
  "reviewer_revision": null
}
```

Record inference settings as an object when observed, including actual temperature, max_output_tokens, seed, parallel, gpu_offload and quantization. Only known scalar fields are accepted; temperature and output limit must be known to label a configuration controlled. A reviewer revision is needed for reviewer-pair comparisons. Never include secrets or machine-private paths.
