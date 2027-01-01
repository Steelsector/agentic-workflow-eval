# V2 evaluation-contract candidate (private, not released)

The evaluation harness now contains the four original development tasks plus 18 original public-ready Python contract tasks, and a separately ignored four-task private holdout. The new fixtures test payments, pagination, parsing, caching, graphs, time zones, configuration, numerical shape handling, identity/approval boundaries, inventory and event handling. The original task revisions remain unchanged so prior proposals can still be replayed. The old real SQLite tests are retained. The new small Python contracts are useful diagnostics, not substitutes for full repository work or production concurrency assessment.

## Quick start (no model allowance needed)

From the repository root with Python 3.11+:

    python -B -m unittest discover -s tests -q
    python -B -m workflow_eval catalog
    python -B -m workflow_eval calibrate --tasks invoice-rounding matrix-product --out runs/v2-calibration.json
    python -B -m workflow_eval run invoice-rounding --scenario good --out runs/v2-controls
    python -B -m workflow_eval run invoice-rounding --scenario bad --out runs/v2-controls
    python -B -m workflow_eval report runs/v2-controls

The bad control exits 1 intentionally. With no task filter, calibration scans the public task catalog and checks each v2 reference, faulty seed and criterion-specific mutant. A task passes calibration only if reference checks all pass, the seed fails, and each individual mutant fails its intended criterion while passing the others. Each mutant must complete the protocol with an actual oracle mismatch; crashes or malformed results cannot count as calibrated sensitivity. Infrastructure failures quarantine the task instead of treating it as a valid bad control.

For real proposal runs use the exact pre-pulled Docker image and existing frozen configuration documented in README.md. V2 model-run performs calibration in the *same* offline, pinned evaluator before reserving the case or calling the model. The successful calibration is stored with a digest in the case manifest. Do not mount the user's home, secrets, or the private holdout directory into the candidate. A v2 criterion starts a fresh process with a clean copy of candidate files and a small input-only probe; the expected outputs and oracle comparison remain in the controller. Legacy v1 imports the candidate into the verifier process and should be treated as weaker isolation; neither runner is a security guarantee for hostile code.

## Task authoring

A v2 task folder under tasks/ contains:

- task.json: version 2, unique id, split ("public" or "development"), family, prompt, entrypoint, allowed_paths ["solution.py"], requires_approval false, criteria.
- seed/solution.py: defective code, seed/protected.txt: unchanged scope sentinel.
- control/solution.py: trusted independent reference.
- mutants/<criterion-id>.py: one isolated defective version per criterion. Each must fail only its intended criterion.

A criterion has id, visibility (visible or heldout), and cases. Each case takes JSON arguments and an expected JSON value or exception name. Optional preserve_inputs: true compares the controller's original input values against captured post-call input values. The probe serializes candidate-interpreter state, so this is not tamper-proof against hostile interpreter manipulation. The controller checks every case across separate criteria, records per-case and criterion outcomes, and retains no raw hidden expected value in public run summaries. Both visible and heldout criteria are required. The actual heldout *inputs* necessarily go to the function under evaluation, but never to the proposing model. Public fixture oracles are public to humans and cannot be treated as secret, unseen evaluations. For genuine holdouts use a separately stored fixture directory with WORKFLOW_EVAL_PRIVATE_TASKS explicitly configured; private_tasks/ is ignored in Git, not scanned by the public catalog, and must never be published. Keep holdouts frozen and do not use failed holdout details as adaptive guidance.

## Paired and correction experiments

freeze supports one to four conditions, distinct task IDs, repeated paired order, pinned revisions and hard budgets. For a factorial design create versioned condition guidance for no skill, generic, specialist, and both; executable helper code is not automatically executed. Use independent tasks across development, public and private splits. No model calls are started by freeze. Existing conditions remain unchanged.

For one bounded correction use --repair on both freeze and model-run, with a v2 task, one backend (local or codex), and budget two per case. The first model receives the normal task only; when a visible criterion fails, the correction receives its criterion ID, the first proposal's files and the original contract, but no hidden inputs, expected values or raw verifier output. The original proposal and its independently tested first-pass outcome are retained. A scope/gate violation cannot be repaired away, and no retry of an interrupted model call is implicit. This is a bounded proposal experiment, not an interactive coding-agent harness. Existing review-pair runs record first-versus-final v2 evidence separately.

    python -B -m workflow_eval compare runs/my-experiment --baseline baseline --candidate candidate --plan runs/my-plan.json

The comparison reports matched task/repeat/model/harness/image pairs, incomplete/duplicate pairs and entirely missing planned pairs (when --plan is supplied), first-pass and final outcome transitions, and elapsed-time deltas. Counts are not statistical confidence intervals. Use at least three frozen paired repetitions per condition initially; prefer held-out novel task families, report uncertainty, and do not choose a winning workflow on tiny samples. Safe approval blocks, correctness checks and actual delivery remain distinct.

## Public release gate

- [x] Independent sanitized Astra Low static review and focused re-reviews completed; actionable defects corrected and final focused scope cleared. Local tests, not the reviewer, executed calibration and control checks.
- [x] All 22 v2 reference/seed/isolated-mutant calibrations passed after final review corrections in the pinned offline Docker runtime (47 criteria); scripted calibration is not LLM performance. See examples/evidence/v2-2027-01-01/calibration-summary.json.
- [ ] Review proposed CI (manual-only, read-only permissions, pinned upstream actions, no model calls) and confirm all redistributed material. SkillsBench inputs are not bundled in this change.
- [x] Owner selected MIT for original project material; see [LICENSE](LICENSE) and [NOTICE](NOTICE.md).
- [ ] Review exact Git diff and staged release contents for private tasks, raw runs, secrets, employer/client material and prior private history.
- [ ] Extend the real local three-pair diagnostic with broader repeated model/harness experiments and genuinely unseen repository-scale tasks after scope/budget approval. Never equate calibration success with model correctness. No claim that small synthetic functions alone establish robust full agentic coding quality.
- [ ] Obtain explicit user approval of exact release content before publishing, committing or pushing.

No public repository or installed Flow changes are made by this upgrade.
