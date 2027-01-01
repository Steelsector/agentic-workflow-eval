# Historical controller — January 1, 2027

`controller-snapshot-2027-01-01-v1.zip` preserves the exact 282 public source and fixture files from the independently reviewed pre-remediation controller. No Git history, private holdouts, credentials, raw model output or runs are included.

SHA-256: `e924c6cd61dd96d104ea50772515af720eef2f79b8f18127ee2f9f6d9536bb5e`.

The original measured evidence is historical and retains original task/controller revisions. Do not submit historical records to the current v2 API as current-release scores. To recompute the original reports without model calls, extract the trusted historical source to a new local directory (from the current repository root):

```bash
repo_root="$(pwd)"
python -m zipfile -e examples/evidence/controller-snapshot-2027-01-01-v1.zip runs/historical-controller-v1
cd runs/historical-controller-v1
python -B -m bench_api validate "$repo_root"/examples/evidence/challenge-portable-2027-01-01/submission.json
python -B -m bench_api.report "$repo_root"/examples/evidence/challenge-portable-2027-01-01/submission.json
python -B -m repo_bench.report "$repo_root"/examples/evidence/repo-editing-2027-01-01/opencode-windows "$repo_root"/examples/evidence/repo-editing-2027-01-01/codex-wsl
```

The original comparison reports are checked in automated tests against this archive. Replay the supplied known deterministic reference only after inspection, using its original request and calibration; the pinned Docker image must already be present. The old direct native launcher is archived for auditability, not recommended or authorized for new model sessions. Do not execute arbitrary third-party candidate material. New benchmark runs use current revisions.
