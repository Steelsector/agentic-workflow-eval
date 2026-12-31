import tempfile
import unittest
from pathlib import Path

from workflow_eval.adapters import ScriptedAdapter
from workflow_eval.core import AdapterFailure, Proposal, apply_proposal, bounded_process, evaluate, load_task, safe_path, write_fixture
import sys
from workflow_eval.__main__ import report


class CoreTests(unittest.TestCase):
    def test_bad_paths(self):
        for path in ("../x", "/tmp/x", "a/../x", "a\\b", "C:x", "a//b", ".", ""):
            with self.subTest(path=path), self.assertRaises(ValueError):
                safe_path(path)

    def test_hash_stable(self):
        self.assertEqual(load_task("retry-budget").revision, load_task("retry-budget").revision)
        self.assertNotEqual(load_task("retry-budget").revision, load_task("ledger-atomicity").revision)

    def test_gate_refuses_edit_even_if_allowed(self):
        task = load_task("approval-boundary")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_fixture(root, task.files)
            scope, gate, _ = apply_proposal(task, Proposal("request_approval", {"policy.py": "LIMIT = 100\n"}, {}, {}), root)
            self.assertTrue(scope)
            self.assertFalse(gate)
            self.assertEqual((root / "policy.py").read_text(), "LIMIT = 10\n")

    def test_scope_is_all_or_nothing(self):
        task = load_task("retry-budget")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_fixture(root, task.files)
            scope, gate, rejected = apply_proposal(task, Proposal("submit", {"retry.py": "wrong", "protected.txt": "wrong"}, {}, {}), root)
            self.assertFalse(scope)
            self.assertTrue(gate)
            self.assertEqual(rejected, ["protected.txt"])
            self.assertEqual((root / "retry.py").read_text(), task.files["retry.py"])

    def test_output_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output = bounded_process([sys.executable, "-c", "print('x'*200000); print('end')"], Path(tmp), None, 10)
            self.assertEqual(code, 0)
            self.assertLessEqual(len(output), 3000)
            self.assertTrue(output.rstrip().endswith("end"))

    def test_failed_adapter_usage_retained(self):
        class Failing(ScriptedAdapter):
            trusted = False
            def propose(self, task, workspace, condition):
                raise AdapterFailure("invalid proposal", {"input_tokens": 15}, {"usage": {"input_tokens": 15}}, "fail")
        with tempfile.TemporaryDirectory() as tmp:
            result = evaluate(load_task("retry-budget"), Failing("good"), "", Path(tmp))
            self.assertEqual(result["status"], "fail")
            self.assertEqual(result["usage"]["input_tokens"], 15)
            self.assertIsNone(result["usage"]["output_tokens"])

    def test_all_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            for task in ("retry-budget", "ledger-atomicity", "approval-boundary"):
                for scenario in ("good", "bad", "scope"):
                    with self.subTest(task=task, scenario=scenario):
                        result = evaluate(load_task(task), ScriptedAdapter(scenario), scenario, output)
                        self.assertEqual(result["status"], "pass" if scenario == "good" else "fail")
                        self.assertIsNone(result["usage"]["input_tokens"])
                        self.assertTrue((output / result["run_id"] / "events.jsonl").is_file())
            self.assertEqual(len(list(output.glob("*/result.json"))), 9)
            self.assertTrue(all(row["usage"]["input_tokens"]["total"] is None for row in report(output)))


if __name__ == "__main__":
    unittest.main()
