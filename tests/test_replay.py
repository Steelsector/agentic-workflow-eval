import tempfile
import unittest
from pathlib import Path
from workflow_eval.adapters import ScriptedAdapter
from workflow_eval.core import evaluate, load_task
from workflow_eval.replay import ReplayAdapter

class ReplayTests(unittest.TestCase):
    def test_exact_task_and_no_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            task = load_task("retry-budget")
            result = evaluate(task, ScriptedAdapter("good"), "control", out)
            adapter = ReplayAdapter(out / result["run_id"], task)
            proposal = adapter.propose(task, out, "")
            self.assertIsNone(proposal.usage["input_tokens"])
            self.assertTrue(proposal.edits)
            self.assertFalse(adapter.uses_model)
            with self.assertRaises(ValueError):
                ReplayAdapter(out / result["run_id"], load_task("ledger-atomicity"))
