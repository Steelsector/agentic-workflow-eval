import unittest
import tempfile
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path
from workflow_eval.experiment import schedule, reserve_case, freeze_plan, validate_frozen_case
from workflow_eval.core import load_task

IMAGE = "python@sha256:" + "1"*64

class ExperimentTests(unittest.TestCase):
    def test_balanced_pairs_and_order(self):
        cases = schedule(6, 54)
        self.assertEqual(len(cases), 54)
        self.assertEqual(set(Counter((c.task, c.condition) for c in cases).values()), {6})
        for task in set(c.task for c in cases):
            selected = [c.condition for c in cases if c.task == task]
            orders = [tuple(selected[i:i+3]) for i in range(0, 18, 3)]
            self.assertEqual(len(set(orders)), 6)
            for position in range(3):
                self.assertEqual(len(set(order[position] for order in orders[:3])), 3)

    def test_single_condition_smoke_is_frozen(self):
        plan = freeze_plan("single", 1, 1, "codex", "m", "low", IMAGE, tasks=("retry-budget",), conditions=("baseline",))
        self.assertEqual(len(plan["schedule"]),1)
        self.assertEqual(plan["max_calls"],1)

    def test_budget_fails_before_calls(self):
        with self.assertRaises(ValueError):
            schedule(2, 17)
        with self.assertRaises(ValueError):
            schedule(0, 99)
        with self.assertRaises(ValueError):
            freeze_plan("test", 2, 35, "codex-review", "m", "low", IMAGE, "r", "low")

    def test_concurrent_reservations(self):
        with tempfile.TemporaryDirectory() as output:
            def attempt(_):
                try:
                    reserve_case(Path(output), "experiment", 0)
                    return True
                except FileExistsError:
                    return False
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(sum(pool.map(attempt, range(2))), 1)

    def test_frozen_plan_rejects_altered_backend_and_role(self):
        frozen = freeze_plan("exp", 1, 18, "codex-review", "m", "low", IMAGE, "r", "low")
        case = {"id": "exp", "case_index": 0, "repeat": 1}
        task = load_task("retry-budget")
        validate_frozen_case(frozen, case, task, "baseline", "", "codex-review", "m", "low", IMAGE, "r", "low")
        for backend, reviewer, reasoning in (("codex", None, None), ("codex-review", "other", "low"), ("codex-review", "r", "high")):
            with self.subTest(backend=backend, reviewer=reviewer, reasoning=reasoning), self.assertRaises(ValueError):
                validate_frozen_case(frozen, case, task, "baseline", "", backend, "m", "low", IMAGE, reviewer, reasoning)
