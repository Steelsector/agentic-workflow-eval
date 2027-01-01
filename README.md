# Agentic Workflow Eval — LLM Agent Evaluation & Coding Agent Benchmark

**A reproducible, model- and harness-independent evaluation framework for AI coding agents, agentic workflows, prompt engineering and agent skills.** Measure whether a model or workflow actually solves a task, respects its scope and human approval gates, and uses its available budget efficiently. Think *pytest for agentic engineering*, not a leaderboard that rewards convincing prose.

Run the same frozen tasks with different LLMs, coding-agent harnesses, workflow prompts, specialist skills or review/repair strategies. Compare first-pass correctness, recovery, scope and approval violations, observed tokens, latency and resource usage. Independent checks and deliberately broken controls keep outcomes grounded in evidence.

**Status:** MIT-licensed research prototype and early release candidate. The current benchmark includes 22 public-ready original synthetic proposal tasks, five multi-file repository editing fixtures, five fresh challenge repositories and a separate private holdout. This is a proposal-oriented Python benchmark and workflow trace auditor, not a full interactive coding-agent platform or a replacement for repository-scale benchmarks such as SWE-bench.

## Why Agentic Workflow Eval?

| Question | How the evaluation answers it |
|---|---|
| Which LLM is better for the same coding tasks? | Freeze the same tasks and prompt, change the model, compare matched repetitions. |
| Does an agent harness help? | Hold model/settings fixed and compare single proposal, independent review or bounded repair. |
| Does a skill or longer prompt improve performance? | Compare matched baseline, candidate, placebo and specialist conditions. |
| Is the evaluation reliable? | Reference/seed/isolated-mutant calibration; criterion-level results rather than one aggregate assertion. |
| Can it correctly stop at approval gates? | Verify scope and trusted approval/check evidence against the exact artifact revision. |
| What does improvement cost? | Preserve native per-role token counters, attempted calls, elapsed time and missing data. |

The default unit tests and scripted controls consume **no LLM calls**. Actual model runs require a frozen experiment with explicit budgets; local OpenAI-compatible endpoints and the Codex subscription CLI are supported. No paid API configuration is required.

## Quick start

Requirements: Python 3.11+ for the standard-library harness; Docker when grading reviewed benign synthetic model proposals under the pinned evaluator. Clone or open the source checkout, then:

```bash
python -B -m unittest discover -s tests -q
python -B -m workflow_eval catalog
python -B -m workflow_eval control --out runs/controls
python -B -m workflow_eval calibrate --tasks invoice-rounding matrix-product
python -B -m workflow_eval report runs/controls
```

The catalog lists task IDs and exact revisions. For each task the controls demonstrate a good solution, an intentionally defective seed and an out-of-scope proposal. Calibration also proves an intentionally defective version fails its own criterion without failing unrelated criteria. Use only locally authored/trusted control fixtures when executing on the host.

## Evidence, not marketing

**Initial v2 calibration on 1 January 2027:** 84 automated tests passed; all 66 good/bad/scope controls matched their expected outcomes. All 22 v2 tasks (18 public-ready, 4 private holdout) passed reference, flawed-seed and isolated-mutant calibration in the pinned offline Docker runtime, covering 47 independent criteria. [Read the sanitized calibration summary](examples/evidence/v2-2027-01-01/calibration-summary.json). These scripted checks validate the evaluation fixtures and runner, not LLM performance.

These are measured historical pilot results verified against local run artifacts. Different experiments use different frozen revisions; these are **not a global model ranking**.

| Actual experiment | Passing tasks | Calls | Mean end-to-end time |
|---|---:|---:|---:|
| GPT-6.3 Astra Low, single proposal (concurrency) | 2/2 | 2 | 8.0 s |
| GPT-6.3 Astra Low, implementer + reviewer (same concurrency task) | 2/2 | 4 | 14.1 s |
| Local Qwen3-VL 8B, initial condition pilot | 0/27 | 27 | 6.5 s |
| Local Qwen3-VL 8B, explicit gate guidance (post-hoc four-task diagnostic) | 3/4 | 4 | 7.9 s |

The concurrency comparison used the same actual model and synthetic database race task; the extra reviewer roughly doubled observed input tokens (29,668 → 59,624 across two cases) and increased elapsed time, with no demonstrated quality benefit in this tiny sample. More difficult tasks can behave differently. The local model's initial failures were largely invalid gate decisions; explicit gate guidance helped in a separate, non-matched follow-up. Do not treat different model, harness, task and condition experiments as controlled causal comparisons.

58 retained real proposals from the original pilot were replayed with matching acceptance decisions and no additional model calls. See [PILOT.md](PILOT.md) for the frozen setup, per-condition observed usage and experimental limitations. The [v2 evaluation guide](EVAL-V2.md) describes the newer public-ready tasks, calibration and repair protocol.

### Current v2 model and harness comparison (1 January 2027)

We ran three identical public task revisions (invoice rounding, graph ordering and matrix multiplication) through the same local LM Studio proposal adapter with the same `gate-clarity` condition, 4,096 context, temperature 0 and 2,048 output-token cap. One repetition per arm. Every candidate was evaluated in the pinned, network-disabled Docker runtime.

| Model build and harness | Verified | Failed | Blocked | Model calls | Native input / output tokens | Mean duration |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3-VL 8B Q4_K_M: single proposal | 1 | 2 | 0 | 3 | 1,017 / 490 | 7.54 s |
| Qwen3-VL 8B Q4_K_M: one permitted repair | 1 | 2 | 0 | 4 | 1,376 / 661 | 10.98 s |
| Qwen3.8 27B Q2_K: single proposal | 0 | 0 | 3 | 3 | unknown / unknown | 180.06 s |

**What the benchmark detected:** the smaller model passed graph ordering, but missed a held-out invoice requirement. On the matrix task, visible-feedback repair corrected matrix orientation; the independent held-out validation still rejected its shape handling. The extra call improved an individual requirement without producing a verified task. The larger local model reached the adapter deadline on every attempted case, so its correctness was **not evaluated**. Quantization, architecture and GPU offload differ between the two installed model builds; latency reflects this laptop and configuration, not an intrinsic comparison of model speed.

This is a three-pair diagnostic with no missing planned case, not a population-wide ranking. Results include all attempts, not just successes or successful completions. [Inspect the sanitized actual runs, frozen plans and generated contrast reports](examples/evidence/v2-2027-01-01/README.md). Run those reports again using the commands there without spending model allowance.


### OpenCode vs direct local inference (same Qwen3-VL 8B)

An actual OpenCode 1.18.20 CLI proposal-only pilot used the same three task revisions, LM Studio model and offline evaluator. The configured OpenCode arm and the earlier direct adapter each verified 1/3 tasks (graph ordering), failed 2/3, and made three actual model requests.

| Harness | Verified | Native input / output tokens | Mean duration |
|---|---:|---:|---:|
| Direct LM Studio adapter | 1/3 | 1,017 / 490 | 7.54 s |
| OpenCode 1.18.20, configured proposal mode | 1/3 | 1,753 / 491 | 11.35 s |

OpenCode used 72.4% more input tokens and took 50.5% longer on average in this small pilot, with no demonstrated task-quality improvement. An initial one-step configuration returned empty proposals on all three cases; this unsuccessful arm is retained. The direct adapter uses JSON-schema constrained generation while the OpenCode pilot uses a schema in the prompt, so the result describes the configured harnesses, not a universal ranking or the full interactive OpenCode agent. [Inspect frozen plans, all six OpenCode attempts and the matched report](examples/evidence/opencode-2027-01-01/README.md).

### Codex vs OpenCode using the same GPT-6.3 Astra Low subscription model

We ran the same three frozen coding tasks through actual Codex CLI 0.179.0 and OpenCode CLI 1.18.20, both authenticated through ChatGPT and requesting GPT-6.3 Astra at low reasoning effort. No paid API credentials or private task data were used.

| Harness | Verified | Native input / output tokens | Mean duration |
|---|---:|---:|---:|
| Codex CLI, proposal mode | 3/3 | 44,673 / 634 | 9.68 s |
| OpenCode CLI, proposal mode | 3/3 | 1,732 / 637 | 12.71 s |

Both passed all six independent criteria with no tool events. OpenCode reported **96.1% fewer input tokens** while taking 31.3% longer on average. These are native counters for the configured proposal-only harnesses, not proportional subscription-quota savings. Codex uses native schema constraints; OpenCode receives the schema in the prompt with a custom proposal agent. This small, ceiling-level diagnostic does not establish a model-quality or interactive coding-agent winner. [Inspect the six completed attempts, frozen plans, initial blocked configuration and matched report](examples/evidence/gpt63-opencode-codex-2027-01-01/README.md).

### Local tool-use diagnostic: Ajax-9B vs Odysseus (same model)

Both the minimal direct tool loop and Odysseus native Ajax core verified **11/15 attempts** on five synthetic tool-use families, three repetitions per arm. The native core avoided all unnecessary searches on no-tool arithmetic; the direct loop performed better on search-then-read tasks (3/3 vs 1/3). Native input totals were 24,186 vs 58,618 (direct vs native). These matched local observations illustrate why task-level correctness, tool behavior and token overhead matter even when aggregate scores tie.

This separate diagnostic is not a run of the current coding benchmark CLI, not a full Odysseus app evaluation, and not a causal ranking or cost claim. [Inspect the method, all 30 sanitized attempts, reproducible aggregate arithmetic and limitations](examples/evidence/ajax-odysseus-2027-01-01/README.md).

### Native repository editing: 30 sessions, real SQLite and CLI integration checks

The repository tier adds five original multi-file Python/SQLite tasks: concurrent job claiming, atomic imports, outbox idempotency, durable retries and stable cursor pagination. Each has two independent defects and criteria. Both native agents actually edited fresh source workspaces; an external pinned offline Docker grader executed the candidates. Each task was attempted three times per arm using GPT-6.3 Astra Low subscription authentication.

| Native editing harness | Verified | Graded incorrect | Blocked | Native input / cached input* | Mean time (all attempts) |
|---|---:|---:|---:|---:|---:|
| OpenCode 1.18.20 (Windows) | 14/15 | 0 | 1 | 45,580 / 52,800 | 33.32 s |
| Codex 0.179.0 (WSL Linux) | 15/15 | 0 | 0 | 617,320 / 485,282 | 13.51 s |

All 29 graded candidates passed both criteria (58 criterion outcomes), with zero out-of-scope edits across 30 attempts. On the 14 mutually successful pairs, OpenCode averaged 22.45 s and Codex 13.62 s. OpenCode's single timeout was retained and not graded or retried. *Native input and cache-read counters have different semantics; do not infer relative subscription cost. Windows Codex sandbox provisioning failed, so its native Linux sandbox was used instead. The platform and order confound means these results are descriptive, not a clean causal ranking.*

The five new repository fixtures passed Windows and Linux host calibration plus the pinned offline Docker calibration on each host: ten independent criteria, forty reference/seed/isolated-mutant check outcomes per calibration. The final 89-test suite passed on Windows and a clean, cache-free Linux source copy (Python 3.12.3); Linux also reproduced the original 66 controls and all five repository calibrations. [Reproducibility record](examples/evidence/repo-editing-2027-01-01/reproducibility.json). The earlier 89-test evidence predates the [passing hosted CI run on the current controller](https://github.com/Steelsector/agentic-workflow-eval/actions/runs/53140506670). The [full matched report, frozen plans, correctness records and worked fail-to-repair example](examples/evidence/repo-editing-2027-01-01/README.md) can be inspected without model calls.

### Harder challenge tier: verified model discrimination

Five fresh original stateful repository challenges cover fenced leases, transactional event checkpoints, resumable import, durable stock reservations and atomic versioned exports. All 15 independent criteria were calibrated through known-good references, combined failing seeds and isolated mutants in the pinned offline evaluator.

| Configured proposal-only system | Verified | Passed / failed / ungraded criteria | Scope violations | Native input / output tokens |
|---|---:|---:|---:|---:|
| GPT-6.3 Astra Low (Codex CLI) | 5/5 | 15 / 0 / 0 | 0 | 81,073 / 3,684 |
| Local Qwen3-VL 8B Q4_K_M (LM Studio) | 0/5 | 2 / 10 / 3 | 1 | 7,097 / 2,985 |

This fresh tier provides actual evidence of difficulty separation: the local model fixed the visible lease TTL but missed stale-token fencing, and one attempted out-of-scope edit was denied before grading. All five matched pairs are present. The same request, output schema and evaluator were used, while provider, model build, harness, reasoning and runtime limits differ; this is a configured-system diagnostic, not a pure causal model comparison or universal leaderboard. An initial OpenCode larger-proposal timeout and interrupted attempt are preserved separately. [Inspect the frozen plans, ten outcomes, validated submission and independent replay summary](examples/evidence/challenge-portable-2027-01-01/README.md).

### Portable adapter API and results submissions

The versioned [JSON adapter contract](bench_api/README.md) allows any model or custom coding harness to prepare a public task, submit an in-scope proposal or capture native edits, receive an independently graded result, and bundle/validate/report its results. It supports the 18 public v2 tasks plus five repository and five challenge tasks; four legacy tasks remain available through the existing CLI. Private holdouts never enter the public API.

```bash
python -B -m bench_api catalog
python -B -m bench_api prepare --tier challenge --task fenced-expiring-leases --out runs/my-adapter
# Run your chosen agent in an independently isolated workspace, inspect the synthetic response, then grade it.
python -B -m bench_api grade --prepared runs/my-adapter --response runs/my-adapter/response.json --out runs/my-adapter/result.json --reviewed-synthetic
python -B -m bench_api bundle --results runs/my-adapter/result.json --out runs/submission.json
python -B -m bench_api validate runs/submission.json
python -B -m bench_api.report runs/submission.json
```

Submissions are structurally validated and self-reported, not automatically a verified leaderboard. The separate replay command independently regrades a voluntarily supplied synthetic response, never proving model authorship or usage. A real portable control workflow verified all three tiers, and two actual challenge candidates reproduced their original verdicts without additional model calls. The historical 101-test suite passed on Windows and clean Linux, with 66 original scripted controls and all five repository and five challenge calibrations reproduced. The 254 frozen fixture/source Git byte identities were checked to preserve revisions across platforms. [Reproducibility record](examples/evidence/challenge-portable-2027-01-01/reproducibility.json). [Portable historical evidence and replay demo](examples/evidence/challenge-portable-2027-01-01/README.md). Those original results retain their original revisions. The current v2 adapter protocol uses strengthened checks, explicit reviewed-synthetic admission and tighter evidence validation; see [historical controller archive](examples/evidence/HISTORICAL-CONTROLLER.md) to reproduce the original results.

## Compare LLMs, harnesses and skills with matched experiments

Freeze separate arms with the same tasks and repeats and deliberately vary just one factor. For example, with a pre-pulled pinned Python image digest and a running local model endpoint (use the platform-appropriate environment variable syntax):

```bash
IMAGE=python@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d
# If not already present: docker pull "$IMAGE"
python -B -m workflow_eval freeze model-a --backend local \
  --model YOUR_MODEL_A --tasks invoice-rounding graph-order matrix-product \
  --conditions gate-clarity --repeats 3 --max-calls 9 \
  --docker-image "$IMAGE" --out runs/model-a-plan.json

python -B -m workflow_eval freeze model-b --backend local \
  --model YOUR_MODEL_B --tasks invoice-rounding graph-order matrix-product \
  --conditions gate-clarity --repeats 3 --max-calls 9 \
  --docker-image "$IMAGE" --out runs/model-b-plan.json
```

No model calls are made by `freeze`. Execute one planned case at a time with the same configuration, IDs, repeat number and image:

```bash
python -B -m workflow_eval model-run invoice-rounding \
  --backend local --model YOUR_MODEL_A --condition gate-clarity \
  --docker-image "$IMAGE" --experiment-id model-a \
  --case-index 0 --repeat 1 --frozen-plan runs/model-a-plan.json \
  --out runs/model-a
```

After executing both plans, contrast them:

```bash
python -B -m workflow_eval contrast runs/model-a runs/model-b \
  --left-plan runs/model-a-plan.json --right-plan runs/model-b-plan.json \
  --left-condition gate-clarity --right-condition gate-clarity --axis model
```

Use `--axis harness` to compare a single proposal vs `--repair` on the same model (freeze and run the repaired arm with a two-call cap per case); use `--axis skill` for two prompt/skill conditions or `--axis reasoning` for effort experiments. The report flags changed non-target variables as confounded, not a model or harness win. It excludes invalid, duplicate, or missing pairs rather than inventing outcomes.

There is also `compare` for two conditions within one frozen experiment, and `roles` for per-model/role native usage. See [advanced usage](USAGE.md) and [v2 task authoring](EVAL-V2.md).

## Features

- **Coding agent benchmarks:** synthetic software engineering tasks, native multi-file repository edits, real SQLite transaction/concurrency regressions and explicit approval-boundary cases.
- **LLM model evaluation:** exact model identity and harness configuration, balanced repeated experiments, output verification and side-by-side results.
- **Agent harness evaluation:** single proposal, implementation plus independent review, one visible-feedback repair, and trace auditing of plan/final approval gates.
- **Agent skill testing and prompt evaluation:** baseline, candidate, placebo, specialist and combined conditions; benchmark a skill without assuming more context is better.
- **Trustworthy graders:** stable requirement IDs, isolated candidate processes, controller-side comparisons, known-good references and independently defective mutants. No hidden target values inside v2 candidate probes.
- **Reproducibility:** pinned task and harness revisions, evaluator image, run manifest, immutable experiment reservation, per-phase evidence and replay of saved proposals without new model calls.
- **Efficiency and governance:** explicit budgets, observed tokens and latency, safe stops, scope violations, validated approvals and delivery status tracked separately.

## Benchmark design and extensions

A task defines its prompt, scope, seed, independent visible and held-out criteria and reference/mutant controls. V2 contracts accept JSON input and compare against expected values or exceptions outside the candidate process. Calibration is mandatory before real v2 CLI model requests. Public fixtures are transparent; genuinely private held-out tasks should be maintained separately and never used to tune a workflow. The Docker evaluator runs reviewed benign synthetic candidates without network access or credentials and with bounded resources. Integration checks share the contained runtime with candidate subprocesses; this is not adversarial verification or hostile-code isolation. Never automatically execute community submissions. Native editing requires an independently isolated external harness; the historical host-native launcher is retired.

To contribute a task, see [EVAL-V2.md](EVAL-V2.md): include a precise contract, independently verifiable criteria, positive control, failing seed, criterion-specific mutants and an honestly licensed synthetic fixture. To integrate an additional harness, implement the proposal adapter interface, record provider/model/effort and per-call usage, and do not claim interactive agent capabilities that the adapter does not support.

## Post-review correctness verification

The revised portable v2 API preserves historical results, distinguishes candidate failures from grader outages, requires inspected benign synthetic candidates, and validates runtime and result bindings. All five repository and five challenge calibrations passed the pinned offline Docker evaluator. The same ten retained challenge attempts were retrospectively regraded (zero new model calls): all ten verdicts matched, including GPT-6.3 Astra Low 5/5 and local Qwen 8B 0/5. This is post-hoc verification of retained edits, not another model-performance run or proof of a universal ranking. The final local suite passed **114/114 tests on Windows and clean Linux**, and [hosted CI passed all four Windows/Ubuntu Python 3.11/3.12 jobs at commit `bcf34bc`](https://github.com/Steelsector/agentic-workflow-eval/actions/runs/53140506670); the [reproducibility record](examples/evidence/review-remediation-2027-01-01/reproducibility.json) includes a retained invalid Linux check and its separate successful repeat. [Revised evidence, controls, exact digest bindings and replay](examples/evidence/review-remediation-2027-01-01/README.md).

## Documentation

- [Quick-start and original adapter usage](USAGE.md)
- [Task authoring, calibration and v2 release checklist](EVAL-V2.md)
- [Measured pilot evidence](PILOT.md)
- [Evaluation architecture](DESIGN.md)
- [Contributor guide](CONTRIBUTING.md)
- [SteelSector Flow experiment methodology](FLOW-COMPARISON.md)
- [Development roadmap](NEXT.md)

## Limitations and responsible evaluation

A passing fixture suite is not proof of real-world agent reliability. The public-ready tasks are compact synthetic Python diagnostics; more repository-level tasks, independent holdouts, repeated experiments and varied agent integrations are needed before broad conclusions. A correct safety stop is not a successful implementation or real delivery. Native token counts from different tokenizers/providers are not directly equivalent cost measurements. Missing counters are null, not zero.

No production data, employer/client source, secrets, private holdouts or raw model transcripts belong in a public release. Original project material is licensed under [MIT](LICENSE); see [licensing and provenance](NOTICE.md). Third-party rights remain with their owners. No source, evidence or private data should be redistributed without verified rights.
