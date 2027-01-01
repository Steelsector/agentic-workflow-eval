from __future__ import annotations

import collections
import json
from pathlib import Path
from .core import COUNTERS, digest
from .contrast import adapter_matches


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

def paired_report(directory: Path, baseline: str, candidate: str, *, plan: dict | None = None) -> dict:
    """Compare complete matched pairs; never treat missing trials as failures."""
    if baseline == candidate:
        raise ValueError("comparison conditions must differ")
    pairs = collections.defaultdict(dict)
    rejected = []
    expected = None
    if plan is not None:
        schedule = collections.defaultdict(set)
        for case in plan["schedule"]:
            schedule[(plan["task_revisions"][case["task"]], case["repeat"])].add(case["condition"])
        expected = {key for key, names in schedule.items() if {baseline, candidate} <= names}
    for path in sorted(directory.glob("*/result.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        manifest = json.loads((path.parent / "manifest.json").read_text(encoding="utf-8"))
        condition = manifest["condition_name"]
        experiment = manifest.get("experiment") or {}
        if condition not in (baseline, candidate) or not experiment.get("id") or not experiment.get("repeat"):
            continue
        if any(result.get(key)!=manifest[other] for key,other in (("run_id","id"),("task","task"),("adapter","adapter"))):
            rejected.append({"run_id":manifest["id"],"reason":"result identity differs from manifest"});continue
        if plan is not None:
            index = experiment.get("case_index")
            planned_case = (plan["schedule"][index] if type(index) is int and
                            0 <= index < len(plan["schedule"]) else None)
        if plan is not None and (experiment.get("plan_digest") != digest(plan) or experiment["id"] != plan["experiment_id"] or
                planned_case != {"task": manifest["task"], "condition": condition, "repeat": experiment["repeat"]} or
                (manifest["task_revision"], experiment["repeat"]) not in expected or
                manifest["task_revision"] != plan["task_revisions"].get(manifest["task"]) or
                manifest["condition"] != plan["condition_hashes"].get(condition) or
                manifest.get("harness_revision") != plan["harness_revision"] or
                manifest.get("evaluator_image") != plan["image"] or
                experiment.get("runtime_config")!=plan.get("runtime_config") or not adapter_matches(manifest,plan)):
            rejected.append({"run_id": manifest["id"], "reason": "not in supplied frozen plan"})
            continue
        key = (experiment["id"], manifest["task_revision"], experiment["repeat"],
               manifest["adapter"], manifest["model"], manifest.get("reasoning"),
               manifest.get("harness_revision"), manifest.get("evaluator_image"), experiment.get("plan_digest"))
        pair = pairs[key]
        if condition in pair:
            rejected.append({"key": list(key), "reason": "duplicate condition"})
            pair["invalid"] = True
        pair[condition] = result
    counts = collections.Counter()
    first_pass = collections.Counter()
    incomplete = 0
    deltas = []
    for pair in pairs.values():
        if pair.get("invalid") or baseline not in pair or candidate not in pair:
            incomplete += 1
            continue
        a, b = pair[baseline], pair[candidate]
        counts[f"{a['status']}->{b['status']}"] += 1
        first_pass[f"{a.get('first_pass_status') or 'unknown'}->{b.get('first_pass_status') or 'unknown'}"] += 1
        deltas.append(b["duration_ms"] - a["duration_ms"])
    seen = {(key[1], key[2]) for key in pairs}
    return {"baseline": baseline, "candidate": candidate, "matched_pairs": sum(counts.values()),
            "planned_pairs": len(expected) if expected is not None else None,
            "unobserved_pairs": len(expected - seen) if expected is not None else None,
            "incomplete_pairs": incomplete, "outcome_transitions": dict(counts),
            "first_pass_transitions": dict(first_pass), "paired_duration_delta_ms": deltas,
            "rejected": rejected}
