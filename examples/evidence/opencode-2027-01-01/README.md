# OpenCode local harness diagnostic — 1 January 2027

A third-party coding-agent CLI can be compared on the same frozen public tasks without using a paid model or supplying any private data. This is a separate **proposal-only pilot**, not a standard OpenCode backend in `workflow_eval`, nor an evaluation of OpenCode's full interactive editing/tool workflow.

| Arm | Verified | Failed | Actual model requests | Native input / output tokens | Mean duration |
|---|---:|---:|---:|---:|---:|
| Direct LM Studio proposal, earlier matched arm | 1/3 | 2/3 | 3 | 1,017 / 490 | 7.54 s |
| OpenCode initial one-step configuration | 0/3 | 3/3 | 3 | 2,226 / 3 | 4.73 s |
| OpenCode configured proposal mode | 1/3 | 2/3 | 3 | 1,753 / 491 | 11.35 s |

The configured OpenCode arm verified the same graph-ordering task as the direct arm; invoice and matrix tasks failed in both. OpenCode used 72.4% more native input tokens and had 50.5% greater mean elapsed time in this tiny sample; output tokens were effectively unchanged. The initial setting returned no valid JSON proposals, so no candidate logic was graded in that arm. Its shorter duration is not a quality improvement.

## Runtime and evidence

- Actual OpenCode CLI **1.18.20**, from the official [Windows x64 release](https://github.com/anomalyco/opencode/releases/tag/v1.18.20), downloaded archive SHA-256 `057fe1bca56e71a133c1df7a0fa86573f0f9dcd84ee57dafaac053cda91a158b`.
- Same already-installed Qwen3-VL 8B Q4_K_M model as the [earlier direct arm](../v2-2027-01-01/README.md), same RTX 4060 laptop, LM Studio context 4,096, GPU offload 0.8, parallel 1, local-only endpoint. No model downloads or paid requests.
- Same three public task revisions, gate-clarity condition, frozen evaluator revision and pinned offline Docker image as the direct arm. All six OpenCode task preflights calibrated before calls. The results bind to their own frozen plans and record exact task revisions.
- OpenCode used a custom proposal-only agent with tool permissions denied, isolated settings, external plugins disabled, no sharing, and a loopback proxy allowing at most three model requests per case. The configured arm explicitly forwarded temperature 0 and max output tokens 2,048; the initial arm omitted temperature. Actual request counts, model identity, native counters, stop status and tool counts are retained in each case's measurement JSON.
- Initial arm set one step and returned only one native output token per case. The second arm removed that step limit and enforced the sampling parameters in the proxy, so the two changes are not causally isolated. The direct adapter used API JSON-schema constraints and non-streaming generation, whereas OpenCode used the schema in the prompt with streaming. The comparison measures these configured proposal harnesses end to end, not just model intelligence or native interactive tooling.
- Results are from one repetition per arm and are not counterbalanced. Both arms include all attempted cases. Durations exclude model loading and preflight; no statistical significance or overall superiority claim.

## Inspect the evidence

- [Matched report](comparison.json) with per-task transitions and exact arithmetic.
- [Initial frozen plan](one-step-initial/plan.json) and three result/manifest/measurement records.
- [Configured frozen plan](configured/plan.json) and three result/manifest/measurement records.
- [Earlier direct frozen plan](../v2-2027-01-01/8b-single-plan.json) and corresponding records under `../v2-2027-01-01/8b-single/`.

The public-ready records exclude raw requests, proposals, provider transcripts, private holdouts and local machine paths. The loopback experimental runner and complete originals remain in the ignored local run directories, not a released adapter. No repository was published.
