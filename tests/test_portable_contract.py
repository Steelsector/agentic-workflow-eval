from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bench_api import __main__ as api
from challenge_bench.bench import IDS, fixture
from workflow_eval.core import digest


class PortableProtocolTests(unittest.TestCase):
    def setUp(self):
        self.task_id="fenced-expiring-leases"
        self.f=api.get_fixture("challenge",self.task_id)
        def row(status):
            return {"status":status,"protocol_complete":True,"oracle_mismatch":status=="fail"}
        ids=[c["id"] for c in self.f["criteria"]]
        self.cal={"task":self.task_id,"revision":self.f["revision"],"image":api.IMAGE,"trusted_host":False,"calibrated":True,
                  "reference":{id:row("pass") for id in ids},"seed":{id:row("fail") for id in ids},
                  "isolated_mutants":{id:{k:row("fail" if k==id else "pass") for k in ids} for id in ids}}
        self.req=api.make_request("challenge",self.task_id,"baseline",digest(self.cal))
        self.response=api.template(self.req)
        self.response["configuration"]={"harness":"test-adapter","harness_version":"1","model":"test-model","provider":"test","workflow":"baseline","mode":"proposal","reasoning":None,"platform":"test","runtime_config":None}

    def test_public_catalog_and_request_do_not_include_heldout_or_reference(self):
        self.assertIn(self.task_id,IDS)
        listed=api.catalog()
        self.assertEqual(len([x for x in listed if x["tier"]=="challenge"]),5)
        self.assertEqual(len([x for x in listed if x["tier"]=="repository"]),5)
        self.assertEqual(len([x for x in listed if x["tier"]=="contract"]),18)
        self.assertNotIn("reference",self.req)
        self.assertNotIn("mutants",self.req)
        self.assertTrue(any("test_visible" in p for p in self.req["files"]))
        self.assertFalse(any("test_heldout" in p for p in self.req["files"]))
        with self.assertRaises(ValueError):api.get_fixture("contract","unknown-private-task")

    def test_calibration_rejects_nonisolating_mutant(self):
        bad=copy.deepcopy(self.cal)
        for group in bad["isolated_mutants"].values():group[next(iter(group))]={"status":"pass","protocol_complete":True,"oracle_mismatch":False}
        with self.assertRaises(ValueError): api.check_calibration("challenge",self.task_id,bad)

    def test_out_of_scope_paths_not_executed_and_not_exported(self):
        self.response["edits"]=[{"path":"../private.txt","content":"not written"}]
        with patch.object(api.repository,"grade",side_effect=AssertionError("must not execute out of scope")):
            result=api.grade_response(self.req,self.response,self.cal)
        self.assertEqual(result["status"],"fail")
        self.assertFalse(result["scope_ok"])
        self.assertIsNone(result["candidate_digest"])
        self.assertNotIn("../private.txt",json.dumps(result))
        self.assertEqual(api.validate_result(result),result)

    def test_blocked_result_does_not_invent_zero_or_graded_pass(self):
        self.response.update(status="blocked",block_reason="timeout")
        with patch.object(api.repository,"grade",side_effect=AssertionError("blocked cannot grade")):
            result=api.grade_response(self.req,self.response,self.cal)
        self.assertEqual(result["status"],"blocked")
        self.assertTrue(all(c["status"]=="not_run" for c in result["criteria"].values()))
        self.assertTrue(all(v is None for v in result["usage"].values()))
        envelope=api.submission([result])
        self.assertEqual(api.validate_submission(envelope)["independently_verified"],False)
        with self.assertRaises(ValueError):api.submission([result,result])
        tampered=copy.deepcopy(result);tampered["status"]="pass"
        with self.assertRaises(ValueError):api.validate_result(tampered)

    def test_grading_result_binding_and_seed_pass_rejected(self):
        rows={c["id"]:{"visibility":c["visibility"],"status":"pass","protocol_complete":True,"oracle_mismatch":False} for c in self.req["criteria"]}
        with patch.object(api.repository,"grade",return_value=rows):
            result=api.grade_response(self.req,self.response,self.cal,reviewed_synthetic=True)
        with self.assertRaises(ValueError):api.validate_result(result)
        self.response["edits"]=[{"path":"cli.py","content":"# changed\n"}]
        with patch.object(api.repository,"grade",return_value=rows):
            result=api.grade_response(self.req,self.response,self.cal,reviewed_synthetic=True)
        self.assertEqual(api.validate_result(result)["status"],"pass")
        tampered=copy.deepcopy(result);tampered["request_digest"]="0"*64
        with self.assertRaises(ValueError):api.validate_result(tampered)

    def test_response_rejects_duplicates_unknown_fields_and_bad_counters(self):
        self.response["edits"]=[{"path":"cli.py","content":"x"},{"path":"cli.py","content":"y"}]
        with self.assertRaises(ValueError):api.validate_response(self.req,self.response)
        self.response["edits"]=[];self.response["usage"]["input_tokens"]=-1
        with self.assertRaises(ValueError):api.validate_response(self.req,self.response)
        self.response["usage"]["input_tokens"]=None;self.response["extra"]="unknown"
        with self.assertRaises(ValueError):api.validate_response(self.req,self.response)

    def test_capture_is_bounded_and_reports_deleted_file(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"prepared"
            req=api.prepare("challenge",self.task_id,"baseline",out,self.cal)
            metadata=api.template(req);metadata["configuration"]=dict(self.response["configuration"],mode="native-edit")
            (out/"workspace"/"cli.py").unlink()
            response=api.capture(out,metadata,out/"response.json")
            self.assertEqual(response["deletions"],["cli.py"])
            (out/"workspace"/"extra.txt").write_bytes(b"private-sentinel\xff"*10_000)
            response=api.capture(out,metadata,out/"response.json")
            self.assertEqual(response["unexpected_paths"],["extra.txt"])
            self.assertNotIn("private-sentinel",(out/"response.json").read_text(encoding="utf-8"))
            (out/"workspace"/"storage.py").write_bytes(b"x"*100_001)
            with self.assertRaises(ValueError):api.capture(out,metadata,out/"response.json")

    def test_report_matches_only_shared_task_repetitions(self):
        from bench_api.report import report
        a=copy.deepcopy(self.response);a.update(status="blocked",block_reason="timeout")
        r1=api.grade_response(self.req,a,self.cal)
        b=copy.deepcopy(a);b["configuration"]["model"]="second-model"
        r2=api.grade_response(self.req,b,self.cal)
        b["repeat"]=2
        r3=api.grade_response(self.req,b,self.cal)
        comparison=report(api.submission([r1,r2,r3]))["comparison"]
        self.assertEqual(comparison["matched_pairs"],1)
        self.assertEqual(comparison["left_only"]+comparison["right_only"],1)
        self.assertEqual(comparison["transitions"],{"blocked->blocked":1})

    def test_replay_never_attests_model_usage(self):
        from bench_api.replay import verify
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"prepared"; req=api.prepare("challenge",self.task_id,"baseline",out,self.cal)
            response=api.template(req);response["configuration"]=self.response["configuration"]
            response["edits"]=[{"path":"cli.py","content":"# changed\n"}]
            rows={c["id"]:{"visibility":c["visibility"],"status":"pass","protocol_complete":True,"oracle_mismatch":False} for c in req["criteria"]}
            api.write_json(out/"response.json",response)
            with patch.object(api.repository,"grade",return_value=rows):
                claimed=api.grade_response(req,response,self.cal,reviewed_synthetic=True);api.write_json(out/"result.json",claimed)
                result=verify(out,out/"response.json",out/"result.json",reviewed_synthetic=True)
                self.assertTrue(result["independently_regraded_candidate"])
                self.assertFalse(result["model_usage_or_authorship_verified"])
                claimed["candidate_digest"]="1"*64;api.write_json(out/"result.json",claimed)
                self.assertFalse(verify(out,out/"response.json",out/"result.json",reviewed_synthetic=True)["matches_claimed_result"])
    def test_candidate_execution_failure_is_not_infrastructure_block(self):
        rows={c["id"]:{"status":"fail","protocol_complete":False,"oracle_mismatch":False} for c in self.req["criteria"]}
        self.response["edits"]=[{"path":"cli.py","content":"# changed"}]
        with patch.object(api.repository,"grade",return_value=rows) as grader:
            with self.assertRaises(ValueError): api.grade_response(self.req,self.response,self.cal)
            grader.assert_not_called()
            result=api.grade_response(self.req,self.response,self.cal,reviewed_synthetic=True)
        self.assertEqual(api.validate_result(result)["status"],"fail")
        bad=copy.deepcopy(result);bad["candidate_digest"]=digest(self.req["files"])
        with self.assertRaises(ValueError): api.validate_result(bad)
        self.response["edits"]=[]
        with patch.object(api.repository,"grade",return_value=rows):
            result=api.grade_response(self.req,self.response,self.cal,reviewed_synthetic=True)
        bad=copy.deepcopy(result);bad["candidate_digest"]="1"*64
        with self.assertRaises(ValueError): api.validate_result(bad)

    def test_read_rejects_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"bad.json";p.write_text('{"a":1,"a":2}')
            with self.assertRaises(ValueError):api.read(p)


if __name__=="__main__":
    unittest.main()

