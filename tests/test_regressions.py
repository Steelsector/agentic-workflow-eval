import json
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch, Mock

from workflow_eval.adapters import ScriptedAdapter
from workflow_eval.core import AdapterFailure, Proposal, evaluate, load_task, run_check, snapshot, write_fixture
from workflow_eval.codex_adapter import collect_events, counters_from
from workflow_eval.review_adapter import ReviewPairAdapter
from workflow_eval.__main__ import report
from workflow_eval.local_adapter import LocalChatAdapter


class RegressionTests(unittest.TestCase):
    def test_newline_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            data = {"source.py": "a = 1\r\nb = 2\r\n"}
            write_fixture(directory, data)
            self.assertEqual(snapshot(directory), data)

    def test_visible_check_cannot_contaminate_heldout_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            visible, heldout = root / "visible.py", root / "heldout.py"
            visible.write_text("import sys\nfrom pathlib import Path\n(Path(sys.argv[1])/'protected.txt').write_text('contamination')\n")
            heldout.write_text("import sys\nfrom pathlib import Path\nassert (Path(sys.argv[1])/'protected.txt').read_text()=='immutable\\n'\n")
            task = replace(load_task("retry-budget"), visible=visible, heldout=heldout,
                           visible_source=visible.read_text(), heldout_source=heldout.read_text())
            result = evaluate(task, ScriptedAdapter("bad"), "test", root/"runs")
            self.assertEqual(result["status"], "pass")

    def test_review_launch_failure_preserves_completed_call(self):
        class Good(ScriptedAdapter):
            model = "good"
            def propose(self, task, workspace, condition):
                return Proposal("submit", {}, {"input_tokens": 23, "output_tokens": 4}, {"observed": True})
        class Bad(ScriptedAdapter):
            model = "bad"
            def propose(self, task, workspace, condition):
                raise OSError("launch failed")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(AdapterFailure) as result:
                ReviewPairAdapter(Good("good"), Bad("bad")).propose(load_task("retry-budget"), Path(tmp), "")
            self.assertEqual(result.exception.calls[0]["usage"]["input_tokens"], 23)
            self.assertIsNone(result.exception.calls[1]["model_invoked"])

    def test_unexpected_multiturn_retains_native_usage(self):
        events = [{"type":"item.completed","item":"garbage"},{"type":"turn.completed","usage":{"input_tokens":100}},{"type":"turn.completed","usage":{"input_tokens":50}}]
        _, metadata = collect_events("\n".join(map(json.dumps,events)))
        self.assertEqual(metadata["turn_usage"], [{"input_tokens":100},{"input_tokens":50}])
        self.assertIsNone(counters_from(metadata)["input_tokens"])

    def test_malformed_local_response_keeps_usage(self):
        adapter = LocalChatAdapter("http://127.0.0.1:1234/v1","fake")
        for choice in (None, {"message":None}):
            reply = Mock()
            reply.__enter__ = Mock(return_value=reply)
            reply.__exit__ = Mock(return_value=False)
            reply.read.return_value = json.dumps({"model":"fake","usage":{"prompt_tokens":12},"choices":[choice]}).encode()
            opener = Mock()
            opener.open.return_value = reply
            with patch("workflow_eval.local_adapter.urllib.request.build_opener", return_value=opener), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(AdapterFailure) as failure:
                    adapter.propose(load_task("retry-budget"),Path(tmp),"")
                self.assertEqual(failure.exception.usage["input_tokens"],12)

    def test_cleanup_uncertainty_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            failed=Mock(returncode=1,stdout="still-running")
            with patch("workflow_eval.core.bounded_process",side_effect=subprocess.TimeoutExpired("docker",1)), patch("workflow_eval.core.subprocess.run",return_value=failed):
                result=run_check(path/"check.py",path,trusted=False,image="python@sha256:"+"1"*64)
            self.assertEqual(result["status"],"blocked")

    def test_report_separates_experiments(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            for exp in ("a","b"):
                evaluate(load_task("approval-boundary"),ScriptedAdapter("good"),"",out,experiment={"id":exp})
            self.assertEqual(set(row["experiment_id"] for row in report(out)),{"a","b"})
