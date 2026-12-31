# Next implementation phase

The current private prototype evaluates proposal-only real Codex/local adapters and complete workflow traces independently. It is not yet a full SteelSector Flow execution engine.

1. Connect the actual SteelSector Flow to the trace contract. Evaluate the original and a lean version on identical safe tasks with real planning and separately controlled approval events. For automated trials use explicit synthetic approval fixtures, labeled as such. Never treat a model's asserted approval as a trusted controller event. Never silently commit or push.
2. Add a disposable repository-level execution environment with no access to employer/customer source or credentials. Capture exact diffs, independently run visible/held-out checks, preserve failure/timeout evidence, and bind approval to reviewed revisions. Do not mount the user's home directory or credential stores into a model-controlled execution sandbox.
3. Build harder synthetic integration tasks and a genuinely held-out task set before comparing workflows. Evaluate whether the lean workflow maintains safety and correctness while reducing calls, tokens, latency, and human intervention.
4. Expand real model comparisons on fixed harness settings (e.g. local 27B and Astra Low) only after budget check. Keep provider-native counters and model IDs; do not compare raw tokens across tokenizers as equivalent costs.

The existing project has 4 tasks, 48 passing automated tests, 58 retained real proposals replayed exactly, private raw evidence and documented limitations. The code is stored in the private repository; raw experiment runs stay local. The desktop sidebar project must be registered by adding this exact existing folder.
