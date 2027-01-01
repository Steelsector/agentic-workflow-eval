"""Separate Linux Codex arm after native Windows sandbox infrastructure failure."""
from __future__ import annotations

import hashlib
from pathlib import Path
from . import bench

_base_plan = bench.pilot_plan

def linux_plan():
    plan = _base_plan()
    plan["experiment_id"] = "repo-editing-pilot-20270101-linux-codex"
    plan["schedule"] = [c for c in plan["schedule"] if c["arm"] == "codex"]
    plan["max_sessions"] = len(plan["schedule"])
    plan["platform"] = "WSL Ubuntu Linux, same laptop and pinned evaluator image"
    plan["order_note"] = "Separate platform arm after Windows Codex sandbox failure; not counterbalanced across platforms."
    plan["linux_wrapper_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return plan

if __name__ == "__main__":
    bench.pilot_plan = linux_plan
    raise SystemExit(bench.main())

