# Local model and harness benchmark evidence, 2027-01-01

This directory contains a deliberately minimized, public-ready copy of the measured results from nine frozen public synthetic cases and their three matched arms. Original complete raw runs, prompts and proposals remain local and excluded from Git. No private holdout task IDs or content, raw candidate edits, expected outputs, private credentials, or external provider transcripts are included.

## Recompute the real comparison without a model

From the repository root:

```bash
python -B -m workflow_eval contrast examples/evidence/v2-2027-01-01/8b-single examples/evidence/v2-2027-01-01/8b-repair \
  --left-plan examples/evidence/v2-2027-01-01/8b-single-plan.json \
  --right-plan examples/evidence/v2-2027-01-01/8b-repair-plan.json \
  --left-condition gate-clarity --right-condition gate-clarity --axis harness

python -B -m workflow_eval contrast examples/evidence/v2-2027-01-01/8b-single examples/evidence/v2-2027-01-01/27b-single \
  --left-plan examples/evidence/v2-2027-01-01/8b-single-plan.json \
  --right-plan examples/evidence/v2-2027-01-01/27b-single-plan.json \
  --left-condition gate-clarity --right-condition gate-clarity --axis model
```

The generated JSON is in [harness-contrast.json](harness-contrast.json) and [model-contrast.json](model-contrast.json). Both matched three of three planned pairs with zero rejected records, using the exact same task revisions and evaluator/harness revision. A measurement arm with all attempts blocked does not supply evidence of actual solution correctness.

## Runtime settings

- Hardware: Intel Core i9-14900HX, RTX 4060 Laptop GPU (8 GB).
- LM Studio loopback-only HTTP service with one loaded model at a time; restored stopped/unloaded after experiments.
- Context 4,096; generation temperature 0, max output tokens 2,048, one parallel prediction. Local adapter deadline 180 seconds.
- 8B: `huihui-ai/Huihui-Qwen3-VL-8B-Instruct-abliterated/ggml-model-Q4_K_M.gguf` (6.19 GB), load GPU offload ratio 0.8, model alias `workflow-eval-qwen3vl8b`.
- 27B: `huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF/Huihui-Qwen3.8-27B-abliterated-Q2_K.gguf` (11.80 GB), load GPU offload ratio 0.5, model alias `workflow-eval-qwen38-27b`. Installed model identifiers and quantisations verified via LM Studio. No file content hash or exact upstream model revision was captured, so byte-for-byte model reproducibility is not established.
- Three public task revisions: invoice-rounding, graph-order, matrix-product; one repetition per arm, condition gate-clarity. Actual plan JSON and task hashes are bundled. Runs are not counterbalanced across model load blocks. Different model quantisations/offload profiles mean duration comparisons describe these exact builds and settings, not an intrinsic parameter-size effect.

### Evidence interpretation

- Single 8B: 1/3 verified, 2/3 fail, three calls, 7.54 seconds mean.
- Repair 8B: 1/3 verified, 2/3 fail, four calls, 10.98 seconds mean. Matrix orientation changed from fail to pass, but held-out ragged/shape rejection still failed. The invoice heldout failure cannot be revealed to the repair agent.
- Single 27B: three blocked attempts (~180 seconds each); no returned proposal, no observed native usage. This is **not** zero model correctness or zero tokens. No automatically retried model requests.
- Durations include proposal and independent candidate grading, exclude preflight calibration, setup/download/model-load costs and any manual workflow review. No statistical significance or overall model/harness superiority claim. These are exploratory results, not a performance league table.

The benchmark suite remains a private release candidate pending owner review; these results and manifests are prepared for publication but have not been published.
