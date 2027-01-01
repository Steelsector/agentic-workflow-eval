# Challenge tier

Five fresh, original synthetic multi-file repositories add three independently calibrated requirements each (15 criteria). They are intentionally more difficult stateful tasks than the simple proposal and repository tiers, but are still small synthetic systems, not production repository maintenance or SWE-bench.

| Task | Hard correctness requirements |
|---|---|
| Fenced expiring leases | Exact expiration boundary, monotonic fencing tokens, stale owner/token rejection, CLI TTL. |
| Transactional event checkpoint | Per-stream sequencing, replay conflict/gap, atomic persistence through an injected failure. |
| Resumable page import | Durable cursor, late duplicate conflict rollback, cycle detection, run namespace. |
| Durable stock reservations | Positive quantity, explicit request conflicts, oversell prevention and exactly-once cancellation. |
| Atomic versioned export | Canonical UTF-8 output/hash, duplicate validation, atomic replacement and temp-file cleanup across failure/retry. |

Each criterion has an isolated mutant and independent integration check. Candidate check execution uses real subprocesses, SQLite and temporary filesystem state. The reference passes all checks, combined defect seed fails all checks, and each individual mutant fails exactly its own criterion while the others pass; crashes do not count as known mutant detection. The case metadata, seed, reference, mutants and checks are included in the fixture revision. Only seed, task prompt and visible tests enter an adapter request; held-out checks and reference code stay with the controller.

```bash
python -B -m challenge_bench.bench --trusted --out runs/challenge-host-controls.json
python -B -m challenge_bench.bench --out runs/challenge-docker-controls.json
python -B -m bench_api catalog
```

The trusted host mode is exclusively for the original controls, not external agent output. External candidates are graded with the same pinned network-disabled Docker image through [the portable adapter API](../bench_api/README.md).
