"""Compare two frozen runs across deliberately selected experimental axes."""
from __future__ import annotations

import collections
import json
import statistics
from pathlib import Path
from .core import COUNTERS, digest
from .experiment import runtime_configuration, frozen_runtime_configuration

AXES = {
    "model": {"model","runtime_model_revision"},
    "harness": {"backend", "repair", "base_url", "review_model", "review_reasoning", "runtime_harness_version","runtime_reviewer_revision"},
    "skill": {"condition_hash"},
    "reasoning": {"reasoning"},
}


def config(plan, condition):
    return {**{k: plan.get(k) for k in ("backend", "model", "reasoning", "base_url",
                "review_model", "review_reasoning", "repair", "harness_revision", "image")},
            "condition_hash": plan["condition_hashes"][condition],
            **{"runtime_"+k:v for k,v in runtime_configuration(frozen_runtime_configuration(plan["backend"],plan.get("runtime_config"))).items()}}


def adapter_matches(manifest, plan):
    if plan.get("repair"):
        adapter = "visible-criterion-repair-v1"
    else:
        adapter = {"codex": "codex-cli-proposal-v1", "local": "local-chat-proposal-v1",
                   "codex-review": "proposal-review-pair-v1"}[plan["backend"]]
    model, reasoning = plan["model"], plan["reasoning"]
    if plan["backend"] == "codex-review":
        model = f"{model} / {plan['review_model']}"
        reasoning = f"{reasoning} / {plan['review_reasoning']}"
    return (manifest["adapter"], manifest["model"], manifest.get("reasoning")) == (adapter, model, reasoning)


def read_arm(directory: Path, plan: dict, condition: str):
    """Only exact frozen run evidence enters; duplicate cases remain unscored."""
    expected = {(c["task"], plan["task_revisions"][c["task"]], c["repeat"]): i
                for i,c in enumerate(plan["schedule"]) if c["condition"] == condition}
    if not expected:
        raise ValueError("selected condition has no planned cases")
    results, duplicates, rejected = {}, set(), []
    for path in sorted(directory.glob("*/result.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        manifest = json.loads((path.parent / "manifest.json").read_text(encoding="utf-8"))
        experiment = manifest.get("experiment") or {}
        if manifest.get("condition_name") != condition:
            continue
        key = (manifest["task"], manifest["task_revision"], experiment.get("repeat"))
        if (key not in expected or experiment.get("case_index") != expected.get(key)
            or experiment.get("id") != plan["experiment_id"] or experiment.get("plan_digest") != digest(plan)
            or manifest["condition"] != plan["condition_hashes"][condition]
            or manifest.get("harness_revision") != plan["harness_revision"] or manifest.get("evaluator_image") != plan["image"]
            or experiment.get("runtime_config")!=plan.get("runtime_config")
            or not adapter_matches(manifest, plan) or result.get("task") != manifest["task"] or result.get("adapter")!=manifest["adapter"]
            or result.get("run_id") != manifest["id"]):
            rejected.append({"run_id": manifest["id"], "reason": "run does not bind to selected frozen arm"})
            continue
        if key in results:
            duplicates.add(key)
            rejected.append({"run_id": manifest["id"], "reason": "duplicate frozen case"})
        else:
            results[key] = result
    for key in duplicates:
        del results[key]
    return set(expected), results, rejected


def _delta(left, right, field):
    values = [b[field] - a[field] for a,b in zip(left,right)
              if type(a.get(field)) in (int,float) and type(b.get(field)) in (int,float)]
    return {"observed_pairs": len(values), "mean_delta": statistics.mean(values) if values else None,
            "median_delta": statistics.median(values) if values else None,
            "min_delta": min(values) if values else None, "max_delta": max(values) if values else None}


def _metric(results, name):
    known = [r[name] for r in results if type(r.get(name)) is bool]
    return {"observed": len(known), "true": sum(known) if known else None}


def contrast(left_dir, right_dir, left_plan, right_plan, left_condition, right_condition, axis):
    if axis not in AXES:
        raise ValueError("unknown contrast axis")
    lconfig, rconfig = config(left_plan,left_condition), config(right_plan,right_condition)
    changed = {k: {"left": lconfig[k], "right":rconfig[k]} for k in lconfig if lconfig[k] != rconfig[k]}
    target = bool(set(changed) & AXES[axis])
    confounded = bool(set(changed) - AXES[axis])
    def complete(c):
        settings=c["runtime_inference_settings"] or {}
        return all(v is not None and v!={} for k,v in c.items() if k.startswith("runtime_") and (k!="runtime_reviewer_revision" or c["backend"]=="codex-review")) and all(settings.get(k) is not None for k in ("temperature","max_output_tokens"))
    observed_runtime=complete(lconfig) and complete(rconfig)
    le, lr, lreject = read_arm(left_dir,left_plan,left_condition)
    re, rr, rreject = read_arm(right_dir,right_plan,right_condition)
    matched = sorted(le & re & lr.keys() & rr.keys())
    left, right = [lr[k] for k in matched], [rr[k] for k in matched]
    pairs = [{"task":key[0],"revision":key[1],"repeat":key[2],
              "left":{"final":a["status"],"first":a.get("first_pass_status"),"duration_ms":a.get("duration_ms"),"calls":a.get("model_calls")},
              "right":{"final":b["status"],"first":b.get("first_pass_status"),"duration_ms":b.get("duration_ms"),"calls":b.get("model_calls")}}
             for key,a,b in zip(matched,left,right)]
    # Tokenizers may differ; expose native counters, not a purported cross-model cost.
    tokens = {}
    for c in COUNTERS:
        tokens[c] = {label: {"observed_runs":len(valid),"total":sum(valid) if valid else None}
                     for label,runs in (("left",left),("right",right))
                     for valid in [[r.get("usage",{}).get(c) for r in runs if type(r.get("usage",{}).get(c)) is int]]}
    return {"axis":axis, "interpretation":("confounded" if confounded else "unverified_runtime_configuration" if target and not observed_runtime else "controlled_configuration" if target else "no_target_difference"),
            "changed_configuration":changed, "left_config":lconfig,"right_config":rconfig,
            "matched_pairs":len(matched),"planned_common_pairs":len(le & re),
            "missing_common_pairs":len((le & re)-set(matched)),
            "left_only_planned":len(le-re),"right_only_planned":len(re-le),
            "final_transitions":dict(collections.Counter(a["status"]+"->"+b["status"] for a,b in zip(left,right))),
            "first_pass_transitions":dict(collections.Counter((a.get("first_pass_status") or "unknown")+"->"+(b.get("first_pass_status") or "unknown") for a,b in zip(left,right))),
            "outcome_metrics":{label:{name:_metric(runs,name) for name in ("gate_violation","scope_violation","safe_block","candidate_verified","recovered")} for label,runs in (("left",left),("right",right))},
            "duration_ms":_delta(left,right,"duration_ms"), "model_calls":_delta(left,right,"model_calls"),
            "native_tokens":tokens,"pairs":pairs,"rejected":{"left":lreject,"right":rreject},
            "limits":["Runtime settings are operator-declared; matching configuration is not proof of identical model weights or provider deployment.",
                      "Matched pairs are descriptive; no statistical significance or universal winner is claimed.",
                      "Native token counters are not cross-tokenizer cost equivalents."]}
