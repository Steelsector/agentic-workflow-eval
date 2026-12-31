from __future__ import annotations

import collections
import json
from pathlib import Path
from .core import COUNTERS


def role_report(directory: Path) -> list[dict]:
    """Group observed per-call usage, separating experiments and model/role."""
    groups = collections.defaultdict(list)
    incomplete = []
    for manifest_path in sorted(directory.glob("*/manifest.json")):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        events_path = manifest_path.parent / "events.jsonl"
        events = []
        reason = None
        try:
            lines = events_path.read_bytes().splitlines()
        except OSError:
            lines = []
            reason = "missing or unreadable event log"
        for line in lines:
            try:
                event = json.loads(line.decode("utf-8"))
                if not isinstance(event, dict):
                    raise ValueError("invalid event")
                events.append(event)
            except (UnicodeError, ValueError):
                reason = "incomplete event log"
                break
        if reason is None and (not events or events[-1].get("kind") != "outcome"):
            reason = "no terminal outcome"
        if reason is not None:
            incomplete.append({"kind": "incomplete_run", "run_id": manifest["id"], "reason": reason})
        calls = [e for e in events if e["kind"] == "model_call"]
        # Early v1 one-call evidence has the same usage on its proposal event.
        if not calls and manifest.get("adapter") == "codex-cli-proposal-v1":
            calls = [e for e in events if e["kind"] in ("proposal", "adapter_failure")]
        for call in calls:
            key = ((manifest.get("experiment") or {}).get("id"), manifest["adapter"], manifest["condition_name"],
                   call["role"], call.get("model", manifest["model"]), call.get("reasoning", manifest.get("reasoning")))
            groups[key].append(call)
    rows = []
    for (experiment, adapter, condition, role, model, reasoning), calls in groups.items():
        usage = {}
        for counter in COUNTERS:
            observed = [e["usage"][counter] for e in calls if e.get("usage",{}).get(counter) is not None]
            usage[counter] = {"observed_total": sum(observed) if observed else None, "observed_calls": len(observed)}
        rows.append({"experiment_id": experiment, "adapter": adapter, "condition": condition, "role": role,
                     "model": model, "reasoning": reasoning, "attempted_calls": len(calls), "usage": usage})
    return rows + incomplete
