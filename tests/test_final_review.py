import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from workflow_eval.core import AdapterFailure, load_task, run_check
from workflow_eval.experiment import freeze_plan, register_and_reserve
from workflow_eval.local_adapter import LocalChatAdapter
from workflow_eval.reporting import role_report


class FinalReviewTests(unittest.TestCase):
    def test_project_level_reservation_and_plan_conflict(self):
        image = "python@sha256:" + "1"*64
        plan = freeze_plan("unique-id", 1, 9, "codex", "m", "low", image)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            register_and_reserve(root, plan, 0)
            with self.assertRaises(FileExistsError):
                register_and_reserve(root, plan, 0)
            changed = dict(plan, model="other")
            with self.assertRaises(ValueError):
                register_and_reserve(root, changed, 1)
            with self.assertRaises(ValueError):
                register_and_reserve(root, plan, 9)

    def test_local_wrong_model_rejected_but_usage_retained(self):
        adapter = LocalChatAdapter("http://127.0.0.1:1234/v1","expected")
        reply = Mock()
        reply.__enter__ = Mock(return_value=reply)
        reply.__exit__ = Mock(return_value=False)
        reply.read.return_value = json.dumps({"model":"other","usage":{"prompt_tokens":12}}).encode()
        opener = Mock()
        opener.open.return_value = reply
        with patch("workflow_eval.local_adapter.urllib.request.build_opener", return_value=opener), tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(AdapterFailure) as failure:
                adapter.propose(load_task("retry-budget"),Path(tmp),"")
            self.assertEqual(failure.exception.usage["input_tokens"],12)

    def test_interrupted_role_log_does_not_hide_other_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("missing","partial","complete"):
                run = root/name
                run.mkdir()
                (run/"manifest.json").write_text(json.dumps({"id":name,"adapter":"codex-cli-proposal-v1","condition_name":"baseline","model":"m","reasoning":"low"}))
                if name != "missing":
                    event = {"kind":"model_call","role":"implementer","usage":{"input_tokens":10}}
                    (run/"events.jsonl").write_bytes((json.dumps(event)+"\n").encode()+(b"\xe2" if name=="partial" else (json.dumps({"kind":"outcome"})+"\n").encode()))
            rows=role_report(root)
            actual=[row for row in rows if "usage" in row]
            self.assertEqual(actual[0]["usage"]["input_tokens"]["observed_total"],20)
            self.assertEqual(len([row for row in rows if row.get("kind")=="incomplete_run"]),2)

    def test_surviving_container_with_leading_slash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            failed=Mock(returncode=1)
            survived=Mock(returncode=0,stdout="/workflow-eval-fixture\n")
            with patch("workflow_eval.core.bounded_process",side_effect=subprocess.TimeoutExpired("docker",1)), patch("workflow_eval.core.subprocess.run",side_effect=[failed,survived]), patch("workflow_eval.core.uuid.uuid4",return_value=Mock(hex="fixture")):
                result=run_check(path/"check.py",path,trusted=False,image="python@sha256:"+"1"*64)
            self.assertEqual(result["status"],"blocked")
