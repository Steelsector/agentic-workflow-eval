# Review remediation: current v2 correctness verification — 1 January 2027

An independent GPT-6.3 Astra Medium static review identified seven P1 and eight P2 findings. This revision addresses the technical findings: independent failure attribution, explicit reviewed-synthetic admission, retirement of the direct host-native launcher, tighter manifest/result and runtime configuration binding, privacy-safe capture, deterministic SQLite contention and lease-expiry checks, first-pass preservation in v2 reviewer failures, accurate missing tool-event reporting, and reproducible evidence/CI checks. Licensing was deliberately deferred during technical review; the owner subsequently approved MIT for original project material (see [LICENSE](../../../LICENSE) and [NOTICE](../../../NOTICE.md)).

## Revised calibrated controls

All five repository tasks and all five challenge tasks calibrated successfully in the same pinned offline Docker image: 40 repository and 75 challenge criterion outcomes. A second independent review identified three narrow follow-ups now covered by regressions: valid JSON with an invalid candidate shape fails rather than becoming an infrastructure block; local request-controlled settings are derived from the adapter and contradictory declarations rejected; a SQLite claimant must match the persisted winner. The concurrency negative implementation contains no artificial sleep. The race check waits for both workers to be ready and for real SQLite write/lock intent, repeats separate contention rounds and checks persistent ownership. The lease criterion independently rejects finishes exactly at and after expiry without needing a replacement claim.

- [Repository calibration](repository-calibration.json)
- [Challenge calibration](challenge-calibration.json)
- [Portable controls](portable-control-submission.json): known references in all three tiers pass, known challenge seed fails. No model calls.
- [Known reference replay](reference-replay-example/): original request, calibration, response and result. [Matching replay verdict](reference-replay-summary.json).

## Retrospective correctness regrade, not new performance measurements

All ten retained original challenge proposal attempts were reconciled to their exact original request/result and re-adjudicated on the revised fixtures. For the nine graded candidates, the original editable source identity was preserved; the previously rejected out-of-scope proposal remained unexecuted. The editable seed files are unchanged for these challenge tasks; held-out/visible check source revisions changed. The new requests were **not** shown to models. No new model calls were made, no token/latency observations were attributed to regrading, and the original measurements remain unchanged.

| Original configured system | Original tasks passed | Revised checks passed / failed / not run | Revised tasks passed |
|---|---:|---:|---:|
| GPT-6.3 Astra Low | 5/5 | 15 / 0 / 0 | 5/5 |
| Local Qwen3-VL 8B | 0/5 | 2 / 10 / 3 | 0/5 |

All ten verdicts agree with the original pilot. There is still only one original attempt per system/task, not a pure model ranking or a new controlled experiment.

- [Regrade submissions](historical-regrade-submission.json), [matched report](historical-regrade-comparison.json), [original-to-current digest bindings](historical-regrade-bindings.json).
- [Original measured pilot](../challenge-portable-2027-01-01/README.md), [exact historical source](../HISTORICAL-CONTROLLER.md).

## Verify this revision without models

```bash
python -B -m bench_api validate examples/evidence/review-remediation-2027-01-01/portable-control-submission.json
python -B -m bench_api validate examples/evidence/review-remediation-2027-01-01/historical-regrade-submission.json
python -B -m bench_api.report examples/evidence/review-remediation-2027-01-01/historical-regrade-submission.json
python -B -m bench_api.replay --prepared examples/evidence/review-remediation-2027-01-01/reference-replay-example --response examples/evidence/review-remediation-2027-01-01/reference-replay-example/response.json --claimed examples/evidence/review-remediation-2027-01-01/reference-replay-example/result.json --reviewed-synthetic
```

Replay is for the inspected original synthetic reference, not automatic execution of third-party submission code. CI's unit suite checks archived and current report bindings and calibration structure without model calls. The Docker evaluator is not a hostile-code security boundary. These checks do not prove independent authorship, production readiness, or statistical significance.


## Independent review and reproducibility

Astra Medium initially reported 7 P1 / 8 P2 findings. Its second review narrowed the technical work to three follow-ups, which its final focused review then found resolved. Separately, the final test suite passed **114/114 on Windows and clean Linux**; the 66 original scripted controls matched. Pinned Docker calibrations reproduced all ten repository/challenge controls. The final Linux trusted-host challenge pass initially returned one invalid grader outcome for the known-correct transactional event stream criterion (not an oracle mismatch). Three isolated reference repeats then passed, and the separately recorded full trusted-host recheck passed 5/5. The initial result was retained and was not counted as a first-pass success. The cause was not established.

[Reproducibility record](reproducibility.json), [initial Linux challenge calibration](linux-trusted-challenge-initial.json), [repeated Linux challenge calibration](linux-trusted-challenge-repeat.json), [Linux repository calibration](linux-trusted-repository.json). All 217 original non-document evidence artifacts remain byte-identical; 254 frozen Git byte paths matched their filtered identities. This local evidence predates the [successful hosted CI run at commit `bcf34bc`](https://github.com/Steelsector/agentic-workflow-eval/actions/runs/53140506670), with all four Windows/Ubuntu Python 3.11/3.12 matrix jobs passing.
