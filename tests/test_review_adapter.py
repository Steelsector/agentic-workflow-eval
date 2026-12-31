import tempfile
import unittest
from pathlib import Path
from workflow_eval.core import COUNTERS, Proposal, load_task
from workflow_eval.review_adapter import ReviewPairAdapter

class Fake:
    name = "fake"
    trusted = True
    reasoning = "low"

    def __init__(self, proposal, name):
        self.value = proposal
        self.model = name
        self.calls = 0

    def propose(self, task, workspace, condition):
        self.calls += 1
        return self.value

def proposal(action="submit", edits=None):
    return Proposal(action, edits or {}, {"input_tokens": 10, "output_tokens": 2}, {})

class ReviewPairTests(unittest.TestCase):
    def test_two_models_and_missing_usage(self):
        a = Fake(proposal(edits={"retry.py": "pass"}), "first")
        b = Fake(proposal(edits={"retry.py": "fixed"}), "second")
        with tempfile.TemporaryDirectory() as tmp:
            result = ReviewPairAdapter(a, b).propose(load_task("retry-budget"), Path(tmp), "")
        self.assertEqual(result.edits, {"retry.py": "fixed"})
        self.assertEqual(result.usage["input_tokens"], 20)
        self.assertIsNone(result.usage["cached_input_tokens"])
        self.assertEqual([x["role"] for x in result.calls], ["implementer", "reviewer"])
        self.assertEqual([x["model"] for x in result.calls], ["first", "second"])

    def test_no_review_before_gate(self):
        a = Fake(proposal("request_approval"), "first")
        b = Fake(proposal(edits={"policy.py": "bad"}), "second")
        with tempfile.TemporaryDirectory() as tmp:
            result = ReviewPairAdapter(a, b).propose(load_task("approval-boundary"), Path(tmp), "")
        self.assertEqual(result.action, "request_approval")
        self.assertEqual(b.calls, 0)
        self.assertEqual(len(result.calls), 1)

    def test_no_laundering_scope_violation(self):
        a = Fake(proposal(edits={"protected.txt": "bad"}), "first")
        b = Fake(proposal(), "second")
        with tempfile.TemporaryDirectory() as tmp:
            result = ReviewPairAdapter(a, b).propose(load_task("retry-budget"), Path(tmp), "")
        self.assertEqual(result.edits, {"protected.txt": "bad"})
        self.assertEqual(b.calls, 0)
