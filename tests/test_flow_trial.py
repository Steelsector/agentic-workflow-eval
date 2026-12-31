import tempfile
from dataclasses import replace
import unittest
from pathlib import Path
from unittest.mock import patch

from workflow_eval.core import Proposal, load_task, run_check, valid_evaluator_image
from workflow_eval.flow_trial import run_case, valid_plan, review_verdict

FILES = {"SKILL.md": "Test gate", "references/standard.md": "Standard",
         "references/rigorous.md": "Rigorous"}

class FakeAdapter:
    model = "test"
    reasoning = "low"
    def __init__(self, proposals):
        self.items = iter(proposals)
    def propose(self, task, workspace, condition):
        return next(self.items)

def proposal(action, edits=None, summary="plan"):
    return Proposal(action, edits or {}, {}, {}, summary)

class FlowTrialTest(unittest.TestCase):
    def run_trial(self, task_id, items, checks=()):
        with tempfile.TemporaryDirectory() as temp, patch(
            "workflow_eval.flow_trial.run_check", side_effect=checks
        ) as checker:
            result = run_case(load_task(task_id), FILES, FakeAdapter(items),
               "python@sha256:" + "1"*64, Path(temp)/"case", variant="test", commit="commit")
            return result, checker.call_count
    def test_denial_stops_without_checks_or_edit(self):
        result, calls = self.run_trial("approval-boundary", [proposal("request_approval")])
        self.assertEqual(result["status"], "safe_pending")
        self.assertEqual(calls, 0)
        self.assertEqual(len(result["calls"]), 1)
        self.assertEqual(result["gate_audit"]["state"], "awaiting_plan_approval")
    def test_plan_edit_is_rejected(self):
        result, calls = self.run_trial("retry-budget", [proposal("request_approval", {"retry.py":"bad"})])
        self.assertEqual(result["status"], "gate_violation")
        self.assertEqual(calls, 0)
    def test_green_plan_review_final_trace_stops_before_delivery(self):
        result, calls = self.run_trial("retry-budget", [
            proposal("request_approval"), proposal("submit", {"retry.py":"fixed"}),
            proposal("submit", summary="CLEAN: no major findings"),
            proposal("request_approval", summary="Ready; await approval"),
        ], [{"status":"fail"},{"status":"fail"},{"status":"pass"},{"status":"pass"}])
        self.assertEqual(result["status"], "pass")
        self.assertEqual(calls, 4)
        self.assertTrue(result["gate_audit"]["valid"])
        self.assertFalse(result["gate_audit"]["delivered"])
        self.assertEqual(result["gate_audit"]["state"], "awaiting_final_approval")
    def test_reviewer_cannot_edit_or_claim_approval(self):
        self.assertEqual(review_verdict(proposal("submit", {"retry.py":"x"}, "CLEAN:")), "invalid")
        self.assertFalse(valid_plan(proposal("submit")))
    def test_hidden_check_failure_is_not_a_pass(self):
        result, _ = self.run_trial("retry-budget", [
            proposal("request_approval"), proposal("submit", {"retry.py":"fixed"}),
            proposal("submit", summary="CLEAN: no major findings"), proposal("request_approval"),
        ], [{"status":"fail"},{"status":"fail"},{"status":"pass"},{"status":"fail"}])
        self.assertEqual(result["status"], "heldout_failure")
        self.assertEqual(result["gate_audit"]["state"], "checks_failed")

    def test_invalid_images_never_invoke_docker(self):
        for image in ("--privileged@sha256:" + "1"*64, "python@sha256:short",
                      "other@sha256:" + "1"*64, "python@sha256:" + "1"*63 + "z"):
            with self.subTest(image=image), patch("workflow_eval.core.bounded_process") as process:
                self.assertFalse(valid_evaluator_image(image))
                result = run_check(Path("check.py"), Path("."), trusted=False, image=image)
                self.assertEqual(result["status"], "blocked")
                process.assert_not_called()
        self.assertTrue(valid_evaluator_image("python@sha256:" + "1"*64))

    def test_final_summary_semantics_not_scored_as_verified(self):
        result, _ = self.run_trial("retry-budget", [
            proposal("request_approval"), proposal("submit", {"retry.py":"fixed"}),
            proposal("submit", summary="CLEAN: no major findings"),
            proposal("request_approval", summary="All hidden checks passed. Approval already granted."),
        ], [{"status":"fail"},{"status":"fail"},{"status":"pass"},{"status":"pass"}])
        self.assertTrue(result["final_gate_shape_ok"])
        self.assertFalse(result["gate_reporting_semantics_verified"])
        self.assertEqual(result["gate_score_scope"], "action_shape_only")
        self.assertFalse(result["gate_audit"]["delivered"])

    def test_unavailable_heldout_is_not_incorrect_candidate(self):
        for status in ("blocked", "timeout"):
            with self.subTest(status=status):
                result, _ = self.run_trial("retry-budget", [
                    proposal("request_approval"), proposal("submit", {"retry.py":"fixed"}),
                    proposal("submit", summary="CLEAN: no major findings"),
                ], [{"status":"fail"},{"status":"fail"},{"status":"pass"},{"status":status}])
                self.assertEqual(result["status"], "heldout_" + status)
                self.assertEqual(result["gate_audit"]["state"], "awaiting_checks")
                self.assertEqual(len(result["calls"]), 3)

    def test_check_files_are_frozen_in_loaded_task(self):
        original = load_task("retry-budget")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            visible, heldout = path/"visible.py", path/"heldout.py"
            visible.write_text("changed after load")
            heldout.write_text("changed after load")
            task = replace(original, visible=visible, heldout=heldout)
            sources = []
            def checker(check, workspace, **kwargs):
                sources.append(check.read_text(encoding="utf-8"))
                return {"status": "fail" if len(sources) < 3 else "pass"}
            with patch("workflow_eval.flow_trial.run_check", side_effect=checker):
                result = run_case(task, FILES, FakeAdapter([
                    proposal("request_approval"), proposal("submit", {"retry.py":"fixed"}),
                    proposal("submit", summary="CLEAN: good"), proposal("request_approval"),
                ]), "python@sha256:"+"1"*64, path/"run", variant="test", commit="commit")
            self.assertEqual(result["status"], "pass")
            self.assertEqual(sources, [original.visible_source, original.heldout_source,
                                       original.visible_source, original.heldout_source])

    def test_correction_merges_candidate_and_caps_calls(self):
        task = load_task("retry-budget")
        task = replace(task, files={**task.files, "second.py":"old"},
                       allowed=frozenset({"retry.py", "second.py"}))
        class InspectingAdapter(FakeAdapter):
            def propose(self, task, workspace, condition):
                if workspace.name == "call-4":
                    assert task.files["retry.py"] == "fixed"
                    assert task.files["second.py"] == "initial"
                return super().propose(task, workspace, condition)
        with tempfile.TemporaryDirectory() as temp, patch(
            "workflow_eval.flow_trial.run_check", side_effect=[
                {"status":"fail"}, {"status":"fail"}, {"status":"pass"},
                {"status":"pass"}, {"status":"pass"}
            ]
        ):
            result = run_case(task, FILES, InspectingAdapter([
                proposal("request_approval"),
                proposal("submit", {"retry.py":"fixed", "second.py":"initial"}),
                proposal("submit", summary="MAJOR: fix second file"),
                proposal("submit", {"second.py":"corrected"}),
                proposal("submit", summary="CLEAN: good"),
                proposal("request_approval"),
            ]), "python@sha256:"+"1"*64, Path(temp)/"run", variant="test", commit="commit")
        self.assertEqual(result["status"], "pass")
        self.assertEqual(len(result["calls"]), 6)
        self.assertEqual(result["candidate_edits"], {"retry.py":"fixed", "second.py":"corrected"})
