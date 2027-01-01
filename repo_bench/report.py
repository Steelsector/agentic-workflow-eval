"""Recompute paired repository pilot results from sanitized manifests (no model calls)."""
from __future__ import annotations

import argparse
import collections
import json
import statistics
from pathlib import Path

from workflow_eval.core import COUNTERS, digest


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_arm(root, arm):
    plan=read(root/"plan.json")
    calibration=read(root/"calibration.json")
    calibrated={r["task"]:r for r in calibration if r["calibrated"] and not r["trusted_host"] and r["image"]==plan["image"]}
    expected={(c["task"],c["repeat"]):i for i,c in enumerate(plan["schedule"]) if c["arm"]==arm}
    runs={}; rejected=[]
    for path in sorted(root.glob("*/result.json")):
        result=read(path); manifest=read(path.parent/"manifest.json")
        if manifest.get("arm")!=arm: continue
        key=(manifest["task"],manifest["repeat"])
        cal=calibrated.get(key[0])
        if (key not in expected or manifest["index"]!=expected.get(key) or manifest["plan_digest"]!=digest(plan)
            or manifest["task_revision"]!=plan["fixture_revisions"].get(key[0]) or cal is None
            or manifest["calibration_digest"]!=digest(cal) or cal["revision"]!=manifest["task_revision"]
            or any(result.get(k)!=v for k,v in manifest.items())
            or manifest["model"]!=plan["model"] or manifest["reasoning"]!=plan["reasoning"]):
            rejected.append({"case":list(key),"reason":"unbound result"}); continue
        if key in runs:
            rejected.append({"case":list(key),"reason":"duplicate result"}); runs[key]=None; continue
        if result["status"]=="pass" and (not result["scope_ok"] or not result["changed_paths"] or not result["workspace_cleanup_ok"] or set(result.get("criteria",{}))!=set(cal.get("reference",{})) or len(result.get("criteria",{}))!=2 or any(v["status"]!="pass" or not v["protocol_complete"] for v in result["criteria"].values())):
            rejected.append({"case":list(key),"reason":"pass lacked verification"}); continue
        runs[key]=result
    return plan,expected,{k:v for k,v in runs.items() if v is not None},rejected


def summarize(results):
    vals=list(results)
    counts=collections.Counter(r["status"] for r in vals)
    tools=[r["tool_calls"] for r in vals if type(r.get("tool_calls")) is int]
    return {"sessions":len(vals),"verified":counts["pass"],"failed":counts["fail"],"blocked":counts["blocked"],"other":len(vals)-counts["pass"]-counts["fail"]-counts["blocked"],
            "native_tokens":{k:{"observed":len(known),"total":sum(known) if known else None} for k in COUNTERS for known in [[r.get("usage",{}).get(k) for r in vals if type(r.get("usage",{}).get(k)) is int]]},
            "native_tool_events":{"observed":len(tools),"total":sum(tools) if tools else None},
            "mean_duration_ms":statistics.mean(r["duration_ms_total"] for r in vals) if vals else None,
            "mean_verified_duration_ms":statistics.mean(passing) if (passing:=[r["duration_ms_total"] for r in vals if r["status"]=="pass"]) else None,
            "scope_violations":sum(r.get("scope_ok") is False for r in vals)}


def compare(opencode, codex):
    lp,le,lr,lj=load_arm(Path(opencode),"opencode")
    rp,re,rr,rj=load_arm(Path(codex),"codex")
    shared=("model","reasoning","image","fixture_revisions","runner_sha256","timeout_seconds")
    mismatches=[k for k in shared if lp.get(k)!=rp.get(k)]
    if mismatches: raise ValueError(f"unmatched core configuration: {mismatches}")
    planned=set(le)&set(re)
    pairs=[]
    for key in sorted(planned & lr.keys() & rr.keys()):
        l,r=lr[key],rr[key]
        fields=("status","usage","duration_ms_total","tool_calls","changed_paths","scope_ok")
        pairs.append({"task":key[0],"repeat":key[1],"task_revision":l["task_revision"],"opencode":{k:l[k] for k in fields},"codex":{k:r[k] for k in fields}})
    keys={(p["task"],p["repeat"]) for p in pairs}
    verified={k for k in keys if lr[k]["status"]==rr[k]["status"]=="pass"}
    return {"planned_matched_pairs":len(planned),"matched_pairs":len(pairs),"missing_pairs":len(planned-keys),
            "mutually_verified_pairs":len(verified),"mutually_verified_opencode":summarize(lr[k] for k in verified),"mutually_verified_codex":summarize(rr[k] for k in verified),
            "opencode":summarize(lr[k] for k in keys),"codex":summarize(rr[k] for k in keys),
            "all_opencode":summarize(lr.values()),"all_codex":summarize(rr.values()),
            "transitions":dict(collections.Counter(p["opencode"]["status"]+"->"+p["codex"]["status"] for p in pairs)),
            "rejected":{"opencode":lj,"codex":rj},"pairs":pairs,
            "limitations":["Native OpenCode Windows and Codex WSL Linux are separate runtime arms on the same laptop; platform and execution block differences confound strict causal attribution.",
                           "Native step/turn counts and cached-token semantics differ; no raw HTTP call count or proportional subscription-cost comparison.",
                           "Original small synthetic repositories, not production repository-scale tasks. Candidate edits externally graded; no unrestricted interactive tool execution."]}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("opencode",type=Path);parser.add_argument("codex",type=Path)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    result=compare(args.opencode,args.codex)
    data=json.dumps(result,indent=2)+"\n"
    if args.out: args.out.write_text(data,encoding="utf-8")
    print(data)
if __name__=="__main__": main()



