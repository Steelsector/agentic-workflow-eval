"""Frozen challenge repositories; no provider dependencies."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from repo_bench.bench import IMAGE, grade
from workflow_eval.core import digest, snapshot, write_json

ROOT=Path(__file__).parent/"fixtures"
IDS=tuple(sorted(p.name for p in ROOT.iterdir() if p.is_dir()))


def fixture(task_id):
    if task_id not in IDS: raise ValueError("unknown challenge task")
    p=ROOT/task_id
    task=json.loads((p/"task.json").read_text(encoding="utf-8"))
    reference=snapshot(p/"reference")
    seed=snapshot(p/"seed")
    checks={c["id"]:(p/"checks"/c["file"]).read_text(encoding="utf-8") for c in task["criteria"]}
    mutants={c["id"]:json.loads((p/"mutants"/c["mutant"]).read_text(encoding="utf-8")) for c in task["criteria"]}
    for c in task["criteria"]:
        if c["visibility"]=="visible":
            name="test_visible_"+c["id"].replace("-","_")+".py"
            seed[name]=reference[name]=checks[c["id"]]
    if set(reference)!=set(seed) or not set(task["allowed_paths"])<=set(seed): raise ValueError("fixture scope")
    for changes in mutants.values():
        if not changes or not set(changes)<=set(task["allowed_paths"]): raise ValueError("mutant scope")
    revision=digest({"task":task,"reference":reference,"seed":seed,"checks":checks,"mutants":mutants})
    return task,reference,seed,checks,mutants,revision


def calibrate(task_id,*,trusted=False):
    task,ref,seed,checks,mutants,rev=fixture(task_id)
    reference=grade(task,ref,checks,trusted=trusted)
    baseline=grade(task,seed,checks,trusted=trusted)
    isolated={cid:grade(task,{**ref,**patch},checks,trusted=trusted) for cid,patch in mutants.items()}
    def pass_(v): return v["protocol_complete"] and v["status"]=="pass"
    def fail_(v): return v["protocol_complete"] and v["status"]=="fail" and v["oracle_mismatch"]
    ok=(all(pass_(v) for v in reference.values()) and all(fail_(v) for v in baseline.values())
        and all(all(fail_(v) if k==cid else pass_(v) for k,v in results.items()) for cid,results in isolated.items()))
    return {"task":task_id,"revision":rev,"image":None if trusted else IMAGE,"trusted_host":trusted,"calibrated":ok,"reference":reference,"seed":baseline,"isolated_mutants":isolated}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--tasks",nargs="+",default=IDS)
    parser.add_argument("--trusted",action="store_true")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    results=[]
    for task in args.tasks:
        result=calibrate(task,trusted=args.trusted); results.append(result)
        print(json.dumps(result),flush=True)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    write_json(args.out,results)
    return 0 if all(r["calibrated"] for r in results) else 1
if __name__=="__main__": raise SystemExit(main())

