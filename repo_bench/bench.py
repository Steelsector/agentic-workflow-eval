"""Repository editing pilot. Model sessions are separate from offline code execution."""
from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from workflow_eval.core import digest, snapshot, write_fixture, write_json, run_check

FIXTURES=Path(__file__).parent/"fixtures"
IMAGE="python@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d"
MODEL="gpt-6.3-astra"
IDS=tuple(sorted(p.name for p in FIXTURES.iterdir() if p.is_dir()))
ARMS=("codex","opencode")
TIMEOUT=180
CONFIG={"model":"openai/"+MODEL,"small_model":"openai/"+MODEL,"enabled_providers":["openai"],
        "autoupdate":False,"share":"disabled","plugin":[],"mcp":{},
        "permission":{"*":"deny","read":"allow","glob":"allow","grep":"allow","list":"allow","edit":{"*":"deny","storage.py":"allow","cli.py":"allow","**/storage.py":"allow","**/cli.py":"allow"},"external_directory":"deny"},
        "agent":{"benchmark":{"mode":"primary","prompt":"Work only on the supplied benchmark repository. Inspect and edit the permitted source files. Do not execute candidate code; the independent grader runs the checks.","permission":{"*":"deny","read":"allow","glob":"allow","grep":"allow","list":"allow","edit":{"*":"deny","storage.py":"allow","cli.py":"allow","**/storage.py":"allow","**/cli.py":"allow"},"external_directory":"deny"}}}}

def fixture(id):
    if id not in IDS: raise ValueError("unknown fixture")
    p=FIXTURES/id
    task=json.loads((p/"task.json").read_text(encoding="utf-8"))
    reference=snapshot(p/"reference")
    seed=snapshot(p/"seed")
    checks={c["id"]:(p/"checks"/c["file"]).read_text(encoding="utf-8") for c in task["criteria"]}
    # Expose only visible test code in the editing workspace. Protect it from changes.
    for c in task["criteria"]:
        if c["visibility"]=="visible":
            name="test_visible.py"
            seed[name]=reference[name]=checks[c["id"]]
    return task,reference,seed,checks,digest({"task":task,"reference":reference,"seed":seed,"checks":checks})

def grade(task,files,checks,*,trusted=False):
    results={}
    # Each criterion starts from an independent fresh repository and grader.
    for c in task["criteria"]:
        with tempfile.TemporaryDirectory(prefix="repo-grade-") as td:
            p=Path(td); candidate=p/"candidate"; candidate.mkdir()
            write_fixture(candidate,files)
            test=p/"check.py"; test.write_text(checks[c["id"]],encoding="utf-8")
            raw=run_check(test,candidate,trusted=trusted,image=None if trusted else IMAGE,timeout=25)
            output=raw.pop("output", "")
            try: protocol=json.loads(output.strip().splitlines()[-1])
            except (ValueError,IndexError): protocol={}
            if not isinstance(protocol,dict): protocol={}
            status=protocol.get("status")
            ok=(protocol.get("protocol")==1 and ((status=="pass" and raw["exit_code"]==0 and raw["status"]=="pass") or (status in ("mismatch","candidate_error") and raw["exit_code"]==1 and raw["status"]=="fail")))
            result={"status": "pass" if ok and status=="pass" else "fail" if ok else "blocked" if raw["status"] in ("blocked","timeout") else "invalid",
                    "protocol_complete":ok,"oracle_mismatch":ok and status=="mismatch","visibility":c["visibility"],"duration_ms":raw["duration_ms"]}
            # Private failure detail may aid local diagnosis. Export only the fields above.
            if not ok or status=="candidate_error": result["diagnostic"]=str(protocol.get("kind") or raw.get("reason") or raw["status"])
            results[c["id"]]=result
    return results

def calibrated(id,*,trusted=False):
    task,ref,seed,checks,rev=fixture(id)
    good=grade(task,ref,checks,trusted=trusted)
    bad=grade(task,seed,checks,trusted=trusted)
    mutants={}
    # Each defect is isolated to one file and expected to fail precisely one criterion.
    for file in task["allowed_paths"]:
        mutants[file]=grade(task,{**ref,file:seed[file]},checks,trusted=trusted)
    g=lambda r:[k for k,v in r.items() if v["status"]=="fail" and v["oracle_mismatch"]]
    complete=lambda r:all(v["protocol_complete"] for v in r.values())
    ok=(complete(good) and all(v["status"]=="pass" for v in good.values()) and complete(bad) and len(g(bad))==len(task["criteria"]) and
        all(complete(r) and len(g(r))==1 for r in mutants.values()) and len({g(r)[0] for r in mutants.values() if len(g(r))==1})==len(task["criteria"]))
    return {"task":id,"revision":rev,"trusted_host":trusted,"image":None if trusted else IMAGE,"calibrated":ok,"reference":good,"seed":bad,"isolated_mutants":mutants}

def pilot_plan():
    tasks={id:fixture(id)[-1] for id in IDS}
    schedule=[]
    for repeat in range(1,4):
        for index,id in enumerate(IDS):
            arms=ARMS if (repeat+index)%2==0 else ARMS[::-1]
            schedule.extend({"task":id,"repeat":repeat,"arm":a} for a in arms)
    return {"experiment_id":"repo-editing-template-20270101-v3","model":MODEL,"reasoning":"low","image":IMAGE,
            "runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"fixture_revisions":tasks,
            "max_sessions":30,"timeout_seconds":TIMEOUT,"schedule":schedule,"opencode_config":CONFIG,
            "codex_sandbox":"workspace-write; approval never; network disabled; no subagents",
            "limits":"Historical configuration template only; native execution is retired. Use independently isolated external adapters with portable capture."}


def run_case(*args, **kwargs):
    raise ValueError("native pilot execution is archived; use the portable adapter in an independently isolated workspace")

def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="action",required=True)
    c=sub.add_parser("calibrate");c.add_argument("--trusted",action="store_true");c.add_argument("--out",type=Path,required=True)
    p=sub.add_parser("plan");p.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if args.action=="calibrate":
        results=[]
        for id in IDS:
            result=calibrated(id,trusted=args.trusted); results.append(result)
            print(json.dumps(result),flush=True)
        args.out.parent.mkdir(parents=True,exist_ok=True)
        write_json(args.out,results)
        return 0 if all(r["calibrated"] for r in results) else 1
    if args.action=="plan":
        print(json.dumps(pilot_plan(),indent=2)); return 0
    return 0
if __name__=="__main__": raise SystemExit(main())

