# GPT-6.3 Astra Low: OpenCode vs Codex harness diagnostic — January 1, 2027

Both agents requested the same model identifier, GPT-6.3 Astra, with low reasoning effort through ChatGPT subscription authentication. This is a proposal-only comparison on three frozen public synthetic tasks, not a head-to-head interactive repository benchmark.

| Harness | Verified | Observed model steps | Native input / output tokens | Mean duration |
|---|---:|---:|---:|---:|
| Codex CLI 0.179.0 | 3/3 | 3 | 44,673 / 634 | 9.68 s |
| OpenCode CLI 1.18.20 | 3/3 | 3 | 1,732 / 637 | 12.71 s |

OpenCode reported **96.1% fewer input tokens** (approximately 25.8x lower), with nearly identical output tokens, but took 31.3% longer on average in this experiment. Both verified all six criteria across the three tasks; neither had observed tool calls. The benchmark cannot rank correctness when both are at the ceiling.

## Configuration and evidence

- OpenCode's official ChatGPT device authorization was completed by the account owner. The official CLI confirmed OpenAI OAuth, advertised `openai/gpt-6.3-astra` with `low` reasoning and zero listed model cost. Each completed OpenCode step reported zero cost. Codex CLI confirmed ChatGPT login; native API keys were not used. No paid API credits were requested.
- Exact same three public tasks (invoice rounding, graph ordering, matrix multiplication), task revisions, gate-clarity condition, frozen evaluator revision and pinned network-disabled Docker image as the local-model diagnostic. Each task passed calibration before the paired proposals; execution order alternated.
- Codex used its native JSON schema, ephemeral read-only proposal mode, and no subagents. OpenCode used an isolated proposal-only agent with tool permissions denied, external plugins disabled via `--pure`, the schema as prompt text and the explicit `low` variant. Both used the same user task content, but their system instructions, schema transport and native SDK paths differ. The measurements describe those configurations rather than identical deployments or universal client efficiency.
- An initial OpenCode configuration disabled its built-in OAuth provider support. The isolated model listing was unavailable and the attempt was blocked without an observed model step or native usage. It is included separately, not silently counted as a model correctness failure. Enabling only built-in provider support restored the subscription model listing; external plugins stayed disabled. No model was substituted or paid API fallback used.
- Native counters are reported as observed; both completed arms reported zero cached input tokens. OpenCode exposed one completed step per case; exact HTTP request counts were not measured. Codex reasoning-token counters were unavailable. The input-token difference must not be interpreted as a proportional quota or monetary saving. Durations include proposal and grading, exclude preflight, and reflect one run per task. No statistical significance claim.

## Inspect

- [Matched comparison](comparison.json), containing three exact matched pairs and calculated overhead.
- [Codex plan](codex/plan.json) and three result/manifest/native-measurement records.
- [OpenCode plan](opencode/plan.json) and three result/manifest/native-measurement records.
- [Initial blocked setup plan](blocked-setup/plan.json) and its single record.

The native counters, case outcomes, SHA-bound plan metadata and calibration digests are retained. The standalone experimental runner and full original artifacts are kept locally in the ignored runs directory. No raw prompts, proposals, token material, private holdouts, account details or machine paths have been included. This is not a standard OpenCode adapter or proof of production agent reliability.
