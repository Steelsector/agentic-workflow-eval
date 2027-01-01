# Challenge tier and portable adapter pilot — January 1, 2027

Five fresh original multi-file stateful challenges add 15 independent integration criteria. Calibration in the pinned offline Docker image verified all five references, all combined defective seeds, and all 15 isolated mutants: 75 criterion control outcomes. Each mutant failed precisely its intended criterion while passing the other two. Trusted host controls also passed on Windows and a clean Linux copy.

## Measured difficulty separation

The direct proposal-only systems received the exact same five frozen task requests and gate-clarity condition with the same JSON-schema output contract, then the same independent grader adjudicated their proposed edits. One repetition per arm.

| Actual configured system | Verified | Criteria passed / failed / not run | Scope violations | Native input / output tokens | Mean proposal duration |
|---|---:|---:|---:|---:|---:|
| GPT-6.3 Astra Low, Codex CLI 0.179.0 | 5/5 | 15 / 0 / 0 | 0 | 81,073 / 3,684 | 19.12 s |
| Local Qwen3-VL 8B Q4_K_M, direct LM Studio | 0/5 | 2 / 10 / 3 | 1 | 7,097 / 2,985 | 25.78 s |

The local 8B made valid proposals in all five cases, but failed four graded tasks and attempted an out-of-scope edit on the stock-reservation task; that candidate was rejected before grading. The lease task fixed the visible TTL contract but missed both independent held-out lease/fencing requirements. The event-checkpoint task correctly addressed replay conflicts but missed the stream routing and crash rollback requirements. No blocked direct attempts, no missing planned pairs. Qwen's cached-input counters were unavailable; Astra's reported zero. Proposal durations exclude the independent grading and model load.

This is strong evidence that the new *configured systems* separate small local and stronger subscription models on these fresh synthetic tasks. It is not a pure model-size causal experiment: model deployments, provider/harness, reasoning and quantization differ, and runs were grouped by model load. One repetition does not establish a general ranking; the GPT arm is still at the correctness ceiling. Future challenge tiers should use broader unseen repository tasks, additional repetition and carefully matched adapter configurations.

- GPT requested `gpt-6.3-astra` with low reasoning through actual Codex CLI subscription login, read-only proposal mode, native JSON schema; no paid API credentials.
- Local used the already-installed `huihui-qwen3-vl-8b-instruct-abliterated` Q4_K_M build, loopback-only LM Studio, 8,192 context, GPU offload 0.8, parallel 1, temperature 0 and 2,048 output cap. The same RTX 4060 laptop was used, no downloads or paid calls. Model unloaded and service stopped after the run.
- Before the direct pilot, an OpenCode GPT proposal-only run emitted text but reached the 180-second deadline with no completed step; the second stalled request was interrupted. Those attempts are [recorded separately](opencode-incomplete-pilot.json), not presented as failed model correctness or silently retried under the same plan. The direct plan was frozen independently.

## Independent portable result evidence

**Historical v1 evidence:** use the [exact archived controller](../HISTORICAL-CONTROLLER.md) for all commands below. The current v2 controller deliberately rejects old revision bindings. The original results have not been re-scored as current-revision performance.

The [submission](submission.json) contains all ten actual direct-pilot results and validates against exact fixture/controller revisions, request digests, calibration digests, independent criterion outcomes, scope and configuration. It is self-reported rather than externally attested. [Matched report](comparison.json), [frozen plan](plan.json), and all individual sanitized native counters and plan bindings are retained. The [actual replay summary](actual-replay-summary.json) records separately regraded GPT-pass and local-fail candidates on fenced leases, matching both original results with their exact candidate digest.

A separate [control submission](portable-control-submission.json) demonstrates the API on all three public tiers: known-good v2 contract and repository references verified, while the challenge seed failed and its known-good repaired reference passed. No model calls were used for those controls. To reproduce the reference grade using the actual supplied synthetic response and calibration:

```bash
python -B -m bench_api.replay \
  --prepared "$repo_root"/examples/evidence/challenge-portable-2027-01-01/reference-replay-example \
  --response "$repo_root"/examples/evidence/challenge-portable-2027-01-01/reference-replay-example/response.json \
  --claimed "$repo_root"/examples/evidence/challenge-portable-2027-01-01/reference-replay-example/result.json
```

This verifies candidate correctness, not model authorship, token counts or a subscription's usage.

## Recompute without model allowance

```bash
python -B -m bench_api validate "$repo_root"/examples/evidence/challenge-portable-2027-01-01/submission.json
python -B -m bench_api.report "$repo_root"/examples/evidence/challenge-portable-2027-01-01/submission.json
python -B -m challenge_bench.bench --trusted --out "$repo_root"/runs/reproduced-challenge-controls.json
```

See [the portable adapter and submission contract](../../../bench_api/README.md) and [challenge task details](../../../challenge_bench/README.md). The actual generated model responses are not bundled; only the deterministic public reference response is included so readers can exercise replay without paying for a model. Original raw model output stays ignored locally. No private holdout or account credentials are included.

The byte-frozen fixture and hashed runner paths are protected from Git newline normalization; the local audit verified all 254 frozen source/fixture text files had identical raw and Git-filtered hashes. The repository remains private pending release review.
