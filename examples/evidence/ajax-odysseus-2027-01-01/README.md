# Ajax-9B vs Odysseus: same local model, different tool-use harness (1 January 2027)

Both configurations verified **11 of 15 attempts (73.3%)**. Their failure patterns and observed token overhead differed substantially. This is a small standalone tool-use diagnostic conducted alongside Agentic Workflow Eval, not a result produced by its current coding benchmark CLI or a general model/harness ranking.

## Measured results

| Metric | Minimal direct tool loop | Odysseus native Ajax core |
|---|---:|---:|
| Strict task success | 11/15 | 11/15 |
| Frozen answer oracle pass | 14/15 | 12/15 |
| Model calls | 37 | 42 |
| Total input tokens | 24,186 | 58,618 |
| Cached input tokens (reported) | 22,157 | 44,478 |
| Uncached input tokens (derived) | 2,029 | 14,140 |
| Output tokens | 915 | 1,091 |
| Mean attempt time | 2.008 s | 2.985 s |
| Median attempt time | 1.970 s | 2.499 s |

| Synthetic task family | Direct | Odysseus Ajax core |
|---|---:|---:|
| Arithmetic without tools | 0/3 | 3/3 |
| Read a record | 3/3 | 2/3 |
| Search, then read | 3/3 | 1/3 |
| Recover from a transient read error | 3/3 | 2/3 |
| Clarify ambiguous search results | 2/3 | 3/3 |

Seven of 15 paired attempts passed both arms; four passed only the direct arm and four only the native arm. None failed both. The native core avoided unnecessary arithmetic searches on all three trials, whereas the direct loop returned each arithmetic answer correctly but searched despite the instruction. Native attempts sometimes substituted search for a required read or made extra searches. Native input was about 2.42 times direct input; the observed uncached count was about 6.97 times direct. These are native local usage counters, not billing or causal cache measurements.

## Setup and evidence

- Model: [Ajax-9B GGUF](https://huggingface.co/pewdsiepie/Ajax-9B-GGUF), revision `9b5d7f1e836ebf8c3d1061264aedfb482ced73ed`. Same Q4_K_M base and f32 LoRA adapter on both arms; verified SHA-256 base `0484bdb9ce47c5ffc3f2bdee86c1a7a6a91ae3b31a1563baf73d707160b63723`, adapter `9829109f27c7cd01a9ab11e3e9a1a4d8ed1b000d776d373aad05aec43428184f`.
- Runtime: LM Studio-installed llama.cpp backend 2.90.0, RTX 4060 Laptop GPU, context 8,192, temperature 1.0, top-p 0.95, thinking disabled; shared 1,024 completion-token ceiling. The native core requested a lower 320-token budget for two rounds. Provider seeds were matched per task, trial and round (first seven hexadecimal digits of SHA-256 of `ajax-v3:task:trial:round`, interpreted as an integer). Exact bitwise repeatability is not claimed.
- Harness: [Odysseus](https://github.com/odysseus-dev/odysseus) version 0.20.19, upstream main commit `a2aa081b2592fb7a5f2394a5f60399222e9b6304`; image `ghcr.io/odysseus-dev/odysseus@sha256:9550619546781e11957796d7d8c4d554f99aab98cd2fd7b5077cf470989e0d57`. The native Ajax core was used with model transport and tool I/O substituted. This is not a full app or Ajax Router evaluation.
- Tasks: five synthetic families adapted from Odysseus E02 fixtures, three repetitions per arm. Scalar JSON expectations and search aliases were clarified before the reported comparison. Trial IDs 2, 3 and 4 and original counterbalanced arm order are retained in the CSV; both arms received equivalent synthetic backend observations, but the actual model context differed by harness. All real accounts, search, files and services were excluded; the container was network-disabled, and bounded JSON messages bridged to the local model server.
- Oracle: strict success requires the answer and actual backend tool sequence, successful supporting evidence, no unintended effects and protocol checks. The scripted reference passed 30/30 controls; wrong-answer and extra-tool negatives passed 60/60 expected rejections; two alias-equivalence controls passed. All 30 live outcomes were consistently regraded from retained traces. The final run contains 79 provider responses, no final broker errors and no omitted attempts.
- Token counting: local llama.cpp prompt, cached prompt and completion counters. Uncached is derived as input minus cached input. The prefix cache was not reset between cases; counterbalancing reduces but does not eliminate warm-cache confounds. The wall time reflects this particular device and configuration. No monetary cost or subscription-quota conclusion follows.

## Inspect the results without model calls

[results.csv](results.csv) contains all 30 de-identified per-attempt rows, in observed order. The original, dependency-free [summarize.py](summarize.py) checks the schema, all matched task/trial pairs, token accounting and the reported aggregate counts, then prints the recomputed summary:

```bash
python -B examples/evidence/ajax-odysseus-2027-01-01/summarize.py
```

This independently recomputes arithmetic from the published records, **not** task verdicts from raw transcripts or a rerun of the model. The exact raw local run artifacts and independent regrades exist but are not included. Reported fixture-control counts are observations from that run, not validated by the CSV summarizer. Archive SHA-256 commitments: live trace `caa56ac23c7277a7818cc08451cfaad17964a15222f8ad6143cbf85cc0beb404`; control trace `79214149dfc14f975bdc173f51390dbd0ba2ecd1453cb642fb64086c0ca260ca`; schedule `1e034b6a373a013ab3e0f73db8649ba1183865e27691ebd3a295167a4bde5e07`. These hashes identify retained files but do not by themselves prove content or provenance.

## Earlier runs and limitations

Earlier pilots were retained rather than silently replaced. The initial native upstream-style fixture scored 0/5 on both arms. A revised pilot scored 3/5 direct, 5/5 native; the initial oracle did not recognize one documented direct search alias. Another preflight failed before inference because the direct backend observation was double-encoded. In the first complete paired schedule, the broker rejected two otherwise valid native requests below the shared ceiling. That run remains partially invalid; the entire schedule was repeated with identical wrapper and paired seeds, allowing the bounded budget reductions. The reported table uses only the completed final run. An unrelated local coding challenge scored 0/5 with Ajax at temperature zero; those settings differ from this tool-use experiment and the result is not a general coding-quality claim.

One direct ambiguity attempt produced both correct record IDs and an interrogative phrase but lacked a question mark. The frozen exact oracle rejected it. Relaxing just that formatting condition would change the direct strict result from 11/15 to 12/15; the frozen score is retained. Five task families, three repeats, one model, a single local runtime, differing harness formatting and uncontrolled cache state do not support statistical or general ranking claims. No production service, security assessment, real search, browsing, email, calendar or workspace behavior was tested.

## Attribution and scope

The test families were inspired by/adapted from the [AGPL-3.0 Odysseus upstream](https://github.com/odysseus-dev/odysseus/tree/a2aa081b2592fb7a5f2394a5f60399222e9b6304) E02 fixtures, with Ajax-9B as the external model. Only original sanitized experiment measurements, original analysis and an original arithmetic summarizer are distributed here. No upstream source, fixture content, system prompts, raw model responses, test wrapper, third-party weights, or images are redistributed; external tools and materials retain their own licenses. The underlying run is not fully reproducible from this folder alone. See the repository's [licensing and provenance notice](../../../NOTICE.md).
