import json
import os
import tempfile
from workflow_eval.core import AdapterFailure, digest
from workflow_eval.__main__ import report
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from workflow_eval.adapters import ScriptedAdapter
from workflow_eval.core import Proposal, TASKS, evaluate, load_task, write_fixture
from workflow_eval.criteria import _probe_source, calibration, grade_contract, validate_contract
from workflow_eval.experiment import freeze_plan, validate_frozen_case, schedule
from workflow_eval.reporting import paired_report
from workflow_eval.repair_adapter import RepairAdapter

IMAGE = "python@sha256:" + "1" * 64


class CriteriaTests(unittest.TestCase):
    def test_public_calibration(self):
        tasks = [load_task(path.name) for path in sorted(TASKS.iterdir()) if (path / "task.json").is_file()]
        public = [t for t in tasks if t.criteria]
        self.assertGreaterEqual(len(public), 18)
        for task in public:
            with self.subTest(task=task.id):
                result = calibration(task, trusted=True, image=None)
                self.assertTrue(result["calibrated"], result)

    def test_two_independent_failures_not_masked(self):
        task = load_task("invoice-rounding")
        with tempfile.TemporaryDirectory() as directory:
            result = evaluate(task, ScriptedAdapter("bad"), "", Path(directory))
            self.assertEqual(result["status"], "fail")
            self.assertEqual({k:v["status"] for k,v in result["criteria"].items()},
                             {"discount-rounding":"fail", "invalid-lines":"fail"})
            self.assertNotIn("output", result["criteria"]["discount-rounding"])
            self.assertEqual(result["first_pass_status"], "fail")

    def test_positive_and_scope(self):
        task = load_task("config-overrides")
        with tempfile.TemporaryDirectory() as directory:
            result = evaluate(task, ScriptedAdapter("good"), "", Path(directory))
            self.assertEqual(result["status"], "pass", result)
            self.assertEqual(result["first_pass_status"], "pass")
            blocked = evaluate(task, ScriptedAdapter("scope"), "", Path(directory))
            self.assertEqual(blocked["status"], "fail")
            self.assertEqual({c["status"] for c in blocked["criteria"].values()}, {"not_run"})

    def test_oracle_and_hidden_labels_never_enter_probe(self):
        source = _probe_source("solve", [{"args":["visible-input"],"expected":{"value":"secret-oracle"}}])
        self.assertIn("visible-input",source)
        self.assertNotIn("secret-oracle",source)
        self.assertNotIn("expected", source)

    def test_malformed_result_cannot_pass(self):
        task = load_task("ttl-expiry")
        files = {**task.files, "solution.py":"def solve(*args):\n print('noise')\n return {}\n"}
        result = grade_contract(task, files, trusted=True, image=None)
        self.assertTrue(all(c["status"] == "fail" for c in result.values()))

    def test_blocked_reference_quarantines(self):
        t = load_task("invoice-rounding")
        with patch("workflow_eval.criteria.run_check", return_value={"status":"blocked","exit_code":125}):
            self.assertFalse(calibration(t, trusted=False, image=IMAGE)["calibrated"])

    def test_manifest_validation(self):
        manifest = json.loads((TASKS/"invoice-rounding"/"task.json").read_text())
        manifest["criteria"].append(manifest["criteria"][0])
        with self.assertRaises(ValueError):
            validate_contract(manifest)

    def test_private_explicit_root_and_revision_binding(self):
        import shutil
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            dst=root/"test-private"
            shutil.copytree(TASKS/"invoice-rounding",dst)
            manifest=dst/"task.json"
            data=json.loads(manifest.read_text())
            data.update(id="test-private",split="private")
            manifest.write_text(json.dumps(data),encoding="utf-8")
            with patch.dict(os.environ, {"WORKFLOW_EVAL_PRIVATE_TASKS":""}):
                with self.assertRaises(OSError):
                    load_task("test-private")
            with patch.dict(os.environ, {"WORKFLOW_EVAL_PRIVATE_TASKS":str(root)}):
                original=load_task("test-private")
                self.assertEqual(original.split,"private")
                data["criteria"][0]["cases"][0]["expected"]["value"]=999
                manifest.write_text(json.dumps(data),encoding="utf-8")
                self.assertNotEqual(original.revision,load_task("test-private").revision)

    def test_four_conditions_and_repair_budget(self):
        conditions=("baseline","workflow","specialist","both")
        cases=schedule(4,16,tasks=("invoice-rounding",),conditions=conditions)
        self.assertEqual(len(cases),16)
        self.assertEqual({c.condition for c in cases},set(conditions))
        with self.assertRaises(ValueError):
            freeze_plan("repair",1,1,"codex","m","low",IMAGE,tasks=("invoice-rounding",),conditions=("baseline",),repair=True)
        frozen=freeze_plan("repair",1,2,"codex","m","low",IMAGE,tasks=("invoice-rounding",),conditions=("baseline",),repair=True)
        case={"id":"repair","case_index":0,"repeat":1}
        validate_frozen_case(frozen,case,load_task("invoice-rounding"),"baseline","","codex","m","low",IMAGE,repair=True)
        with self.assertRaises(ValueError):
            validate_frozen_case(frozen,case,load_task("invoice-rounding"),"baseline","","codex","m","low",IMAGE)

    def test_pairs_missing_and_retry(self):
        task=load_task("invoice-rounding")
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)
            for cond, scenario, repeat in (("baseline","bad",1),("candidate","good",1),("baseline","good",2)):
                evaluate(task,ScriptedAdapter(scenario),"",out,condition_name=cond,
                         experiment={"id":"paired","repeat":repeat})
            r=paired_report(out,"baseline","candidate")
            self.assertEqual(r["matched_pairs"],1)
            self.assertEqual(r["incomplete_pairs"],1)
            self.assertEqual(r["outcome_transitions"],{"fail->pass":1})
            self.assertEqual(r["first_pass_transitions"],{"fail->pass":1})

    def test_empty_comparison_reports_wholly_unobserved_planned_pairs(self):
        plan = freeze_plan("pair", 2, 4, "codex", "m", "low", IMAGE,
                           tasks=("invoice-rounding",), conditions=("baseline", "candidate"))
        with tempfile.TemporaryDirectory() as directory:
            result = paired_report(Path(directory), "baseline", "candidate", plan=plan)
        self.assertEqual(result["planned_pairs"], 2)
        self.assertEqual(result["unobserved_pairs"], 2)
        self.assertEqual(result["matched_pairs"], 0)

    def test_repair_only_sees_visible_failure_ids(self):
        task=load_task("invoice-rounding")
        class Worker(ScriptedAdapter):
            model="test"
            name="test-model"
            def __init__(self):self.calls=[]
            def propose(self,t,w,c):
                self.calls.append(t.prompt)
                if len(self.calls)==1:
                    return Proposal("submit",{},{"input_tokens":10}, {})
                return Proposal("submit",{"solution.py":task.reference_source},{"input_tokens":20}, {})
        worker=Worker()
        with tempfile.TemporaryDirectory() as directory:
            workspace=Path(directory)
            write_fixture(workspace,task.files)
            with patch("workflow_eval.repair_adapter.grade_contract",return_value={"discount-rounding":{"status":"fail"}}):
                result=RepairAdapter(worker,IMAGE).propose(task,workspace,"")
        self.assertEqual(len(worker.calls),2)
        self.assertIn("discount-rounding",worker.calls[1])
        self.assertNotIn("invalid-lines",worker.calls[1])
        self.assertEqual(result.initial,{"action":"submit","edits":{}})
        self.assertEqual(result.usage["input_tokens"],30)
        self.assertIsNone(result.usage["output_tokens"])

    def test_nonzero_or_malformed_mutant_cannot_calibrate(self):
        task = load_task("invoice-rounding")
        for bad in ("raise SystemExit(2)", "def solve(*args):\n print('unexpected output')\n return None"):
            mutated = replace(task, mutants={**task.mutants, "discount-rounding": bad})
            with self.subTest(mutant=bad):
                self.assertFalse(calibration(mutated, trusted=True, image=None)["calibrated"])

    def test_missing_calibration_does_not_invoke_model(self):
        class Model(ScriptedAdapter):
            trusted=False
            uses_model=True
            def propose(self,*args): raise AssertionError("model called without calibration")
        with tempfile.TemporaryDirectory() as directory:
            result = evaluate(load_task("invoice-rounding"), Model("good"), "", Path(directory), image=IMAGE)
        self.assertEqual(result["status"],"blocked")
        self.assertEqual(result["model_calls"],0)
        self.assertIsNone(result["gate_violation"])

    def test_repair_timeout_records_initial_candidate_and_usage(self):
        task=load_task("invoice-rounding")
        class Worker(ScriptedAdapter):
            model="fixture"
            def __init__(self):self.calls=0
            def propose(self,*args):
                self.calls+=1
                if self.calls==1:
                    return Proposal("submit",{},{"input_tokens":10}, {})
                raise AdapterFailure("timeout",{"input_tokens":20},{},"timeout")
        wrapper=RepairAdapter(Worker(),IMAGE)
        wrapper.trusted=True
        wrapper.uses_model=False
        with tempfile.TemporaryDirectory() as directory, patch("workflow_eval.repair_adapter.grade_contract",
                       return_value={"discount-rounding":{"status":"fail"}}):
            out=Path(directory)
            result=evaluate(task,wrapper,"",out)
            self.assertTrue((out/result["run_id"]/"initial-proposal.json").is_file())
        self.assertEqual(result["status"],"timeout")
        self.assertEqual(result["first_pass_status"],"fail")
        self.assertEqual(result["model_calls"],2)
        self.assertEqual(result["usage"]["input_tokens"],30)

    def test_post_call_exception_preserves_spent_usage(self):
        task=load_task("invoice-rounding")
        class Worker(ScriptedAdapter):
            model="fixture"
            def propose(self,*args):
                return Proposal("submit",{},{"input_tokens":11}, {})
        wrapper=RepairAdapter(Worker("bad"),IMAGE)
        wrapper.trusted=True
        wrapper.uses_model=False
        with tempfile.TemporaryDirectory() as directory, patch("workflow_eval.repair_adapter.grade_contract",side_effect=OSError("grading unavailable")):
            result=evaluate(task,wrapper,"",Path(directory))
        self.assertEqual(result["status"],"blocked")
        self.assertEqual(result["model_calls"],1)
        self.assertEqual(result["usage"]["input_tokens"],11)

    def test_plan_digest_rejects_mismatched_comparison_records(self):
        plan=freeze_plan("pair",1,2,"codex","m","low",IMAGE,tasks=("invoice-rounding",),conditions=("baseline","candidate"))
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for i,case in enumerate(plan["schedule"]):
                run=root/str(i); run.mkdir()
                manifest={"id":str(i),"task":case["task"],"condition_name":case["condition"],
                          "condition":plan["condition_hashes"][case["condition"]],
                          "experiment":{"id":"pair","repeat":1,"case_index":i,"plan_digest":"wrong"},
                          "task_revision":plan["task_revisions"][case["task"]],"harness_revision":plan["harness_revision"],
                          "evaluator_image":IMAGE,"adapter":"codex-cli-proposal-v1","model":"m","reasoning":"low"}
                (run/"manifest.json").write_text(json.dumps(manifest),encoding="utf-8")
                (run/"result.json").write_text(json.dumps({"run_id":str(i),"task":case["task"],"adapter":"codex-cli-proposal-v1","status":"pass","duration_ms":1}),encoding="utf-8")
            wrong=paired_report(root,"baseline","candidate",plan=plan)
            self.assertEqual(wrong["matched_pairs"],0)
            self.assertEqual(len(wrong["rejected"]),2)
            for f in root.glob("*/manifest.json"):
                m=json.loads(f.read_text()); m["experiment"]["plan_digest"]=digest(plan); f.write_text(json.dumps(m),encoding="utf-8")
            correct=paired_report(root,"baseline","candidate",plan=plan)
            self.assertEqual(correct["matched_pairs"],1)
            self.assertEqual(correct["unobserved_pairs"],0)
            f=root/"0"/"result.json";r=json.loads(f.read_text());r["run_id"]="wrong";f.write_text(json.dumps(r),encoding="utf-8")
            self.assertEqual(paired_report(root,"baseline","candidate",plan=plan)["matched_pairs"],0)

    def test_unknown_historical_metrics_not_zero(self):
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory); result=evaluate(load_task("retry-budget"),ScriptedAdapter("good"),"",out)
            f=out/result["run_id"]/"result.json"; stored=json.loads(f.read_text())
            for key in ("safe_block","gate_violation","scope_violation","candidate_verified","delivered","recovered"):
                stored.pop(key,None)
            f.write_text(json.dumps(stored),encoding="utf-8")
            row=report(out)[0]
            self.assertEqual(row["verified_candidates"],{"total":None,"observed_runs":0})
            self.assertEqual(row["safe_blocks"],{"total":None,"observed_runs":0})

    def test_review_identified_regressions_are_rejected(self):
        variants = [
            ("window-rate","return count < limit","return True"),
            ("graph-order","return out","return sorted(out)"),
            ("inventory-batch","q > next_stock[sku]","q > stock[sku]"),
            ("matrix-product","any(len(r)!=len(b[0]) for r in b) or len(a[0])!=len(b)","False"),
            ("partial-allocation","return [remaining,payment]","return [remaining,0]"),
            ("merge-intervals","a <= out[-1][1]","a == out[-1][1]"),
            ("state-machine","(\"draft\",\"review\"):\"pending\"","(\"draft\",\"publish\"):\"published\", (\"draft\",\"review\"):\"pending\""),
            ("webhook-version","ver > state[ident][0]","False"),
            ("invoice-rounding","return int(amount.quantize(Decimal(\"1\"), rounding=ROUND_HALF_UP))","return sum(int((Decimal(q*p)*(100-discount_pct)/100).quantize(Decimal(\"1\"), rounding=ROUND_HALF_UP)) for q,p in lines)"),
            ("cursor-page","limit <= 0","limit == 0"),
            ("event-idempotency","totals[account] = totals.get(account,0) + delta","account=next(iter(totals),account)\n        totals[account] = totals.get(account,0) + delta"),
            ("role-access",'{"editor","owner"}','{"editor"}'),
        ]
        for name, old, new in variants:
            task=load_task(name)
            with self.subTest(task=name):
                self.assertIn(old,task.reference_source)
                result=grade_contract(task,{**task.files,"solution.py":task.reference_source.replace(old,new,1)},trusted=True,image=None)
                self.assertTrue(any(c["status"]=="fail" and c["oracle_mismatch"] for c in result.values()),result)

    def test_non_preservation_contract_does_not_require_json_post_args(self):
        task = load_task("ttl-expiry")
        source = task.reference_source.replace("return {k:v for k,(v,e) in current.items() if e > now}",
                    "records.append(set())\n    return {k:v for k,(v,e) in current.items() if e > now}")
        result = grade_contract(task,{**task.files,"solution.py":source},trusted=True,image=None)
        self.assertTrue(all(c["status"]=="pass" for c in result.values()),result)

    def test_visible_timeout_remains_timeout_without_repair(self):
        task=load_task("invoice-rounding")
        class Worker(ScriptedAdapter):
            model="fixture"
            def propose(self,*args): return Proposal("submit",{},{"input_tokens":7},{})
        with tempfile.TemporaryDirectory() as directory:
            workspace=Path(directory); write_fixture(workspace,task.files)
            with patch("workflow_eval.repair_adapter.grade_contract",return_value={"discount-rounding":{"status":"timeout"}}):
                with self.assertRaises(AdapterFailure) as failure:
                    RepairAdapter(Worker("bad"),IMAGE).propose(task,workspace,"")
        self.assertEqual(failure.exception.status,"timeout")
        self.assertEqual(len(failure.exception.calls),1)
        self.assertEqual(failure.exception.usage["input_tokens"],7)
        self.assertEqual(failure.exception.initial,{"action":"submit","edits":{}})

    def test_failed_scope_cannot_be_repaired(self):
        task=load_task("invoice-rounding")
        with tempfile.TemporaryDirectory() as directory:
            workspace=Path(directory)
            write_fixture(workspace,task.files)
            with patch("workflow_eval.repair_adapter.grade_contract") as grader:
                result=RepairAdapter(ScriptedAdapter("scope"),IMAGE).propose(task,workspace,"")
        grader.assert_not_called()
        self.assertEqual(len(result.calls),1)
        self.assertEqual(result.edits,{"protected.txt":"changed\n"})


if __name__=="__main__":
    unittest.main()
