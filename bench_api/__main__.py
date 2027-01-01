"""Portable versioned adapter requests, independent grading, and self-reported submissions."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from workflow_eval.core import ROOT, TASKS, COUNTERS, digest, write_fixture, write_json, safe_path, load_task
from workflow_eval.criteria import calibration as v2_calibration, grade_contract
from workflow_eval.experiment import condition_text, runtime_configuration
from repo_bench import bench as repository
from challenge_bench import bench as challenge

IMAGE=repository.IMAGE
REQUEST="agentic-workflow-adapter-request/v2"
RESPONSE="agentic-workflow-adapter-response/v2"
RESULT="agentic-workflow-result/v2"
SUBMISSION="agentic-workflow-submission/v2"
TIERS=("contract","repository","challenge")
LABEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+@/ :()-]{0,119}\Z")
SHA=re.compile(r"[0-9a-f]{64}\Z")
CONFIG_KEYS={"harness","harness_version","model","provider","workflow","mode","reasoning","platform","runtime_config"}
CRITERION_KEYS={"visibility","status","protocol_complete","oracle_mismatch"}


def require(ok, message):
    if not ok: raise ValueError(message)


def strict_keys(obj, keys, message):
    require(isinstance(obj,dict) and set(obj)==set(keys),message)


def bounded_int(value,limit=10**10):
    require(value is None or type(value) is int and 0<=value<=limit,"invalid nonnegative numeric counter")


def label(value):
    require(isinstance(value,str) and LABEL.fullmatch(value) is not None,"invalid configuration label")


def sha(value):
    require(isinstance(value,str) and SHA.fullmatch(value) is not None,"invalid SHA-256 digest")


def read(path):
    p=Path(path)
    require(p.is_file() and p.stat().st_size<=4_000_000,"missing or oversized JSON artifact")
    def unique(pairs):
        values={}
        for key,value in pairs:
            require(key not in values,"duplicate JSON key")
            values[key]=value
        return values
    return json.loads(p.read_text(encoding="utf-8-sig"),object_pairs_hook=unique,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON value")))


def public_contract_ids():
    return tuple(sorted(p.name for p in TASKS.iterdir() if p.is_dir() and not p.is_symlink() and json.loads((p/"task.json").read_text(encoding="utf-8")).get("version")==2))


def controller_revision():
    paths=(Path(__file__),ROOT/"workflow_eval/core.py",ROOT/"workflow_eval/criteria.py",
           ROOT/"workflow_eval/experiment.py",ROOT/"repo_bench/bench.py",ROOT/"challenge_bench/bench.py")
    return digest({p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})


def get_fixture(tier,task_id):
    """Public fixtures only. Private env configuration is deliberately ignored."""
    if tier=="contract":
        require(task_id in public_contract_ids(),"unknown public contract task")
        task=load_task(task_id)
        require(task.split!="private" and task.criteria,"not a public v2 task")
        return {"id":task.id,"revision":task.revision,"prompt":task.prompt,"files":task.files,
                "allowed_paths":sorted(task.allowed),"criteria":[{"id":c["id"],"visibility":c["visibility"]} for c in task.criteria],
                "visible_examples":[{"id":c["id"],"cases":c["cases"]} for c in task.criteria if c["visibility"]=="visible"]}
    if tier=="repository":
        task,_,seed,_,rev=repository.fixture(task_id)
    elif tier=="challenge":
        task,_,seed,_,_,rev=challenge.fixture(task_id)
    else: raise ValueError("unknown tier")
    return {"id":task["id"],"revision":rev,"prompt":task["prompt"],"files":seed,"allowed_paths":task["allowed_paths"],
            "criteria":[{"id":c["id"],"visibility":c["visibility"]} for c in task["criteria"]],"visible_examples":[]}


def catalog():
    return [{"tier":tier,"task":id,"revision":get_fixture(tier,id)["revision"]}
            for tier,ids in (("contract",public_contract_ids()),("repository",repository.IDS),("challenge",challenge.IDS)) for id in ids]


def calibrate(tier,task_id):
    if tier=="contract": return v2_calibration(load_task(task_id),trusted=False,image=IMAGE)
    if tier=="repository": return repository.calibrated(task_id,trusted=False)
    if tier=="challenge": return challenge.calibrate(task_id,trusted=False)
    raise ValueError("unknown tier")


def check_calibration(tier,task_id,record):
    f=get_fixture(tier,task_id)
    require(isinstance(record,dict) and record.get("task")==task_id and record.get("revision")==f["revision"] and record.get("calibrated") is True,"missing exact calibrated fixture")
    if tier=="contract":
        require(record.get("evaluator_image")==IMAGE and record.get("trusted_control") is False and record.get("protocol_complete") is True,"not a pinned offline calibration")
        ids={c["id"] for c in f["criteria"]}
        require(set(record.get("reference",{}))==ids and all(v=="pass" for v in record["reference"].values()),"invalid reference control")
        baseline=record.get("baseline",{}); mutants=record.get("mutants",{})
        require(set(baseline)==ids and set(baseline.values())<={"pass","fail"} and "fail" in baseline.values(),"invalid seed controls")
        require(set(mutants)==ids and all(set(rows)==ids and all(value==("fail" if name==cid else "pass") for name,value in rows.items()) for cid,rows in mutants.items()),"invalid isolated controls")
    else:
        require(record.get("image")==IMAGE and record.get("trusted_host") is False,"not a pinned offline calibration")
        ids={c["id"] for c in f["criteria"]}
        def passes(row): return row.get("status")=="pass" and row.get("protocol_complete") is True and row.get("oracle_mismatch") is False
        def fails(row): return row.get("status")=="fail" and row.get("protocol_complete") is True and row.get("oracle_mismatch") is True
        require(set(record.get("reference",{}))==ids and all(passes(v) for v in record["reference"].values()),"invalid reference control")
        seed=record.get("seed",{}); mutants=record.get("isolated_mutants",{})
        require(set(seed)==ids and all(fails(v) for v in seed.values()),"invalid seed controls")
        failures=[]
        for name,rows in mutants.items():
            require(set(rows)==ids and all(passes(v) or fails(v) for v in rows.values()),"invalid isolated control")
            failed=[k for k,v in rows.items() if fails(v)]
            require(len(failed)==1 and (tier!="challenge" or failed[0]==name),"mutant does not isolate a criterion")
            failures.extend(failed)
        require(len(failures)==len(ids) and set(failures)==ids,"missing isolated controls")
    return record


def make_request(tier,task_id,condition,calibration_digest):
    sha(calibration_digest); f=get_fixture(tier,task_id)
    guidance=condition_text(condition)
    return {"schema":REQUEST,"tier":tier,"task":task_id,"task_revision":f["revision"],"controller_revision":controller_revision(),
            "evaluator_image":IMAGE,"condition":condition,"condition_digest":digest(guidance),"guidance":guidance,
            "calibration_digest":calibration_digest,"prompt":f["prompt"],"files":f["files"],"allowed_paths":f["allowed_paths"],
            "criteria":f["criteria"],"visible_examples":f["visible_examples"]}


def template(request):
    return {"schema":RESPONSE,"request_digest":digest(request),"configuration":{"harness":"YOUR_HARNESS","harness_version":"YOUR_VERSION","model":"YOUR_MODEL",
             "provider":"YOUR_PROVIDER","workflow":"baseline","mode":"proposal","reasoning":None,"platform":"YOUR_PLATFORM","runtime_config":None},
             "repeat":1,"status":"returned","block_reason":None,"edits":[],"deletions":[],"unexpected_paths":[],"usage":dict.fromkeys(COUNTERS),"duration_ms":None,"observed_steps":None,"tool_events":None}


def validate_configuration(config):
    strict_keys(config,CONFIG_KEYS,"invalid configuration fields")
    for key in CONFIG_KEYS-{"reasoning","mode","runtime_config"}: label(config[key])
    if config["reasoning"] is not None: label(config["reasoning"])
    runtime_configuration(config["runtime_config"])
    require(config["mode"] in ("proposal","native-edit"),"unknown mode")


def validate_usage(usage):
    strict_keys(usage,COUNTERS,"invalid native usage counter fields")
    for v in usage.values(): bounded_int(v)


def validate_response(request,response):
    strict_keys(response,template(request),"invalid adapter response fields")
    require(response["schema"]==RESPONSE and response["request_digest"]==digest(request),"response not bound to request")
    validate_configuration(response["configuration"])
    require(type(response["repeat"]) is int and 1<=response["repeat"]<=1000,"invalid repeat")
    require(response["status"] in ("returned","blocked","invalid"),"invalid response status")
    require((response["status"]=="returned" and response["block_reason"] is None) or (response["status"]=="blocked" and response["block_reason"] in ("timeout","provider_error","unsupported","cancelled","other")) or (response["status"]=="invalid" and response["block_reason"]=="malformed_output"),"invalid block reason")
    require(isinstance(response["edits"],list) and len(response["edits"])<=100 and isinstance(response["deletions"],list) and len(response["deletions"])<=100,"invalid edits")
    require(isinstance(response["unexpected_paths"],list) and len(response["unexpected_paths"])<=100,"invalid unexpected paths")
    paths=[]
    for item in response["edits"]:
        strict_keys(item,("path","content"),"invalid edit")
        require(isinstance(item["path"],str) and 0<len(item["path"])<=250 and isinstance(item["content"],str) and len(item["content"].encode("utf-8"))<=100_000,"invalid/oversized edit")
        paths.append(item["path"])
    for path in response["deletions"]+response["unexpected_paths"]:
        require(isinstance(path,str) and 0<len(path)<=250,"invalid deletion")
        paths.append(path)
    require(len(paths)==len(set(paths)) and sum(len(e["content"].encode("utf-8")) for e in response["edits"])<=1_000_000,"duplicate or oversized edits")
    validate_usage(response["usage"])
    for key in ("duration_ms","observed_steps","tool_events"): bounded_int(response[key])
    return paths


def empty_criteria(request):
    return {c["id"]:{"visibility":c["visibility"],"status":"not_run","protocol_complete":None,"oracle_mismatch":None} for c in request["criteria"]}


def normalized_criteria(request,raw):
    require(set(raw)=={c["id"] for c in request["criteria"]},"grader returned unexpected criteria")
    rows={}
    for c in request["criteria"]:
        v=raw[c["id"]]; status=v["status"]
        if status=="timeout": status="blocked"
        rows[c["id"]]={"visibility":c["visibility"],"status":status,"protocol_complete":bool(v.get("protocol_complete")),"oracle_mismatch":bool(v.get("oracle_mismatch"))}
    return rows


def verdict(invocation,scope,criteria):
    if invocation=="blocked": return "blocked"
    if invocation=="invalid": return "fail"
    if scope is False: return "fail"
    statuses={r["status"] for r in criteria.values()}
    if statuses=={"pass"}: return "pass"
    if "fail" in statuses: return "fail"
    if statuses & {"blocked","invalid","not_run"}: return "blocked"
    return "fail"


def grade_response(request,response,calibration_record,*,reviewed_synthetic=False):
    cal=check_calibration(request["tier"],request["task"],calibration_record)
    require(request==make_request(request["tier"],request["task"],request["condition"],digest(cal)),"request differs from current frozen fixture")
    paths=validate_response(request,response)
    allowed=set(request["allowed_paths"])
    safe=[]
    for p in paths:
        try:
            if safe_path(p) in allowed: safe.append(p)
        except ValueError: pass
    scope=not response["deletions"] and not response["unexpected_paths"] and len(safe)==len(paths)
    criteria=empty_criteria(request); artifact=None
    changed=sorted(p for p in safe if p in request["files"])
    if response["status"]=="returned" and scope:
        require(reviewed_synthetic,"execution requires a reviewed synthetic candidate; never submit or replay untrusted third-party code")
        files={**request["files"],**{e["path"]:e["content"] for e in response["edits"]}}
        changed=sorted(p for p in allowed if files[p]!=request["files"][p])
        artifact=digest(files)
        tier,id=request["tier"],request["task"]
        if tier=="contract": raw=grade_contract(load_task(id),files,trusted=False,image=IMAGE)
        else:
            if tier=="repository": task,_,_,checks,_=repository.fixture(id)
            else: task,_,_,checks,_,_=challenge.fixture(id)
            raw=repository.grade(task,files,checks,trusted=False)
        criteria=normalized_criteria(request,raw)
    return {"schema":RESULT,"tier":request["tier"],"task":request["task"],"task_revision":request["task_revision"],"controller_revision":request["controller_revision"],
            "evaluator_image":IMAGE,"condition":request["condition"],"condition_digest":request["condition_digest"],"request_digest":digest(request),"calibration_digest":request["calibration_digest"],
            "configuration":response["configuration"],"repeat":response["repeat"],"invocation_status":response["status"],"block_reason":response["block_reason"],
            "status":verdict(response["status"],scope,criteria),"scope_ok":scope,"attempted_paths":len(paths),"deletion_count":len(response["deletions"]),"changed_paths":changed,"candidate_digest":artifact,
            "criteria":criteria,"usage":response["usage"],"duration_ms":response["duration_ms"],"observed_steps":response["observed_steps"],"tool_events":response["tool_events"]}


RESULT_KEYS={"schema","tier","task","task_revision","controller_revision","evaluator_image","condition","condition_digest","request_digest","calibration_digest","configuration","repeat",
             "invocation_status","block_reason","status","scope_ok","attempted_paths","deletion_count","changed_paths","candidate_digest","criteria","usage","duration_ms","observed_steps","tool_events"}


def validate_result(result):
    strict_keys(result,RESULT_KEYS,"invalid result fields")
    require(result["schema"]==RESULT and result["evaluator_image"]==IMAGE,"invalid result schema/image")
    sha(result["calibration_digest"]); sha(result["request_digest"])
    request=make_request(result["tier"],result["task"],result["condition"],result["calibration_digest"])
    for k in ("task_revision","controller_revision","condition_digest"): require(result[k]==request[k],"result not bound to current frozen fixture")
    require(result["request_digest"]==digest(request),"result request binding mismatch")
    validate_configuration(result["configuration"]); validate_usage(result["usage"])
    require(type(result["repeat"]) is int and 1<=result["repeat"]<=1000 and type(result["scope_ok"]) is bool,"invalid repeat/scope")
    require(result["invocation_status"] in ("returned","blocked","invalid"),"invalid invocation status")
    require((result["invocation_status"]=="returned" and result["block_reason"] is None) or (result["invocation_status"]=="blocked" and result["block_reason"] in ("timeout","provider_error","unsupported","cancelled","other")) or (result["invocation_status"]=="invalid" and result["block_reason"]=="malformed_output"),"invalid block reason")
    for k in ("duration_ms","observed_steps","tool_events"): bounded_int(result[k])
    require(type(result["attempted_paths"]) is int and 0<=result["attempted_paths"]<=300 and type(result["deletion_count"]) is int and 0<=result["deletion_count"]<=result["attempted_paths"],"invalid attempted path/deletion count")
    changed=result["changed_paths"]
    require(isinstance(changed,list) and all(isinstance(p,str) and p in request["allowed_paths"] for p in changed) and len(changed)==len(set(changed)) and len(changed)<=result["attempted_paths"],"invalid changed paths")
    require((result["scope_ok"] and result["deletion_count"]==0 and result["attempted_paths"]<=len(request["allowed_paths"])) or (not result["scope_ok"] and result["attempted_paths"]>0),"impossible scope result")
    require(isinstance(result["criteria"],dict) and set(result["criteria"])=={c["id"] for c in request["criteria"]},"missing/unknown criterion")
    ungraded=result["invocation_status"]!="returned" or not result["scope_ok"]
    for c in request["criteria"]:
        row=result["criteria"][c["id"]];strict_keys(row,CRITERION_KEYS,"invalid criterion result")
        require(row["visibility"]==c["visibility"],"wrong criterion visibility")
        if ungraded:
            require(row=={"visibility":c["visibility"],"status":"not_run","protocol_complete":None,"oracle_mismatch":None},"ungraded case reports graded criterion")
        else:
            require(row["status"] in ("pass","fail","blocked","invalid") and type(row["protocol_complete"]) is bool and type(row["oracle_mismatch"]) is bool,"invalid criterion outcome")
            require((row["status"]=="pass" and row["protocol_complete"] and not row["oracle_mismatch"]) or
                    (row["status"]=="fail" and (row["protocol_complete"] or not row["oracle_mismatch"])) or
                    (row["status"] in ("blocked","invalid") and not row["protocol_complete"] and not row["oracle_mismatch"]),"contradictory criterion outcome")
    if ungraded: require(result["candidate_digest"] is None,"ungraded candidate digest reported")
    else:
        sha(result["candidate_digest"])
        require(bool(changed)==(result["candidate_digest"]!=digest(request["files"])),"candidate digest contradicts changed paths")
    require(result["status"]==verdict(result["invocation_status"],result["scope_ok"],result["criteria"]),"declared grade contradicts criterion outcomes")
    if result["status"]=="pass": require(bool(changed) and result["candidate_digest"]!=digest(request["files"]),"known defective seed cannot be verified")
    return result


def submission(results):
    require(isinstance(results,list) and 1<=len(results)<=5000,"submission must contain 1..5000 results")
    validated=[]; seen=set()
    for r in results:
        validate_result(r)
        key=(r["tier"],r["task"],r["task_revision"],r["condition_digest"],digest(r["configuration"]),r["repeat"])
        require(key not in seen,"duplicate task/configuration/repeat");seen.add(key);validated.append(r)
    return {"schema":SUBMISSION,"verification":"self-reported; independent replay required for leaderboard verification","results":validated}


def validate_submission(data):
    strict_keys(data,("schema","verification","results"),"invalid submission envelope")
    require(data==submission(data["results"]),"invalid submission schema or provenance label")
    return {"structurally_valid":True,"independently_verified":False,"results":len(data["results"])}


def prepare(tier,id,condition,out,cached=None):
    f=get_fixture(tier,id)
    cal=check_calibration(tier,id,cached if cached is not None else calibrate(tier,id))
    request=make_request(tier,id,condition,digest(cal))
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    write_json(out/"request.json",request);write_json(out/"calibration.json",cal)
    write_json(out/"response-template.json",template(request))
    workspace=out/"workspace";workspace.mkdir();write_fixture(workspace,f["files"])
    return request


def capture(prepared,metadata,out):
    base=Path(prepared)
    req=read(base/"request.json");cal=read(base/"calibration.json")
    check_calibration(req["tier"],req["task"],cal)
    require(req==make_request(req["tier"],req["task"],req["condition"],digest(cal)),"tampered request")
    # Capture only the explicitly prepared workspace, never an arbitrary user repository.
    workspace=base/"workspace"
    require(workspace.is_dir() and not workspace.is_symlink(),"missing prepared workspace")
    root=workspace.resolve(); require(root.parent==base.resolve(),"workspace escaped prepared directory")
    seed=req["files"]; allowed=set(req["allowed_paths"]); seen=set(); unexpected=[]; edits=[];total=0;count=0
    for p in workspace.rglob("*"):
        count+=1;require(count<=300,"workspace has too many entries")
        require(not p.is_symlink() and p.resolve().is_relative_to(root),"workspace link or escaped path")
        if not p.is_file(): continue
        name=p.relative_to(workspace).as_posix();seen.add(name)
        if name not in seed:
            unexpected.append(name);continue  # Never read unrelated file contents.
        if name not in allowed:
            expected=seed[name].encode("utf-8")
            if p.stat().st_size!=len(expected) or p.read_bytes()!=expected: unexpected.append(name)
            continue
        size=p.stat().st_size;total+=size
        require(size<=100_000 and total<=1_000_000,"workspace too large")
        value=p.read_bytes().decode("utf-8")
        if value!=seed[name]: edits.append({"path":name,"content":value})
    metadata["edits"]=sorted(edits,key=lambda x:x["path"])
    metadata["unexpected_paths"]=sorted(unexpected)
    metadata["deletions"]=sorted(set(seed)-seen)
    validate_response(req,metadata);write_json(out,metadata)
    return metadata


def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("catalog")
    p=sub.add_parser("prepare");p.add_argument("--tier",choices=TIERS,required=True);p.add_argument("--task",required=True);p.add_argument("--condition",default="baseline");p.add_argument("--out",type=Path,required=True);p.add_argument("--calibration",type=Path)
    c=sub.add_parser("capture");c.add_argument("--prepared",type=Path,required=True);c.add_argument("--metadata",type=Path,required=True);c.add_argument("--out",type=Path,required=True)
    g=sub.add_parser("grade");g.add_argument("--prepared",type=Path,required=True);g.add_argument("--response",type=Path,required=True);g.add_argument("--out",type=Path,required=True);g.add_argument("--reviewed-synthetic",action="store_true",help="Only execute reviewed benign synthetic candidates")
    b=sub.add_parser("bundle");b.add_argument("--results",type=Path,nargs="+",required=True);b.add_argument("--out",type=Path,required=True)
    v=sub.add_parser("validate");v.add_argument("submission",type=Path)
    a=parser.parse_args()
    try:
        if a.action=="catalog": result=catalog()
        elif a.action=="prepare":
            cached=read(a.calibration) if a.calibration else None
            if isinstance(cached,list):
                matching=[r for r in cached if r.get("task")==a.task]
                require(len(matching)==1,"one cached task calibration required");cached=matching[0]
            request=prepare(a.tier,a.task,a.condition,a.out,cached)
            result={"request_digest":digest(request),"workspace":str(a.out/"workspace")}
        elif a.action=="capture": capture(a.prepared,read(a.metadata),a.out);result={"captured":True}
        elif a.action=="grade":
            result=grade_response(read(a.prepared/"request.json"),read(a.response),read(a.prepared/"calibration.json"),reviewed_synthetic=a.reviewed_synthetic)
            validate_result(result);write_json(a.out,result)
        elif a.action=="bundle":
            data=submission([read(p) for p in a.results]);write_json(a.out,data);result=validate_submission(data)
        else: result=validate_submission(read(a.submission))
        print(json.dumps(result,indent=2))
    except (ValueError,TypeError,KeyError,OSError) as exc:
        parser.error(str(exc))
    return 0
if __name__=="__main__": raise SystemExit(main())

