from __future__ import annotations

import collections
import unittest

from repo_bench.bench import ARMS, IDS, calibrated, fixture, pilot_plan


class RepositoryBenchmarkTests(unittest.TestCase):
    def test_schedule_has_three_matched_repetitions_per_task(self):
        plan = pilot_plan()
        self.assertEqual(len(plan["schedule"]), 30)
        counts = collections.Counter((x["task"], x["arm"], x["repeat"]) for x in plan["schedule"])
        self.assertEqual(len(counts), len(IDS) * len(ARMS) * 3)
        self.assertTrue(all(n == 1 for n in counts.values()))
        for i in range(0, 30, 2):
            a, b = plan["schedule"][i:i+2]
            self.assertEqual((a["task"], a["repeat"]), (b["task"], b["repeat"]))
            self.assertNotEqual(a["arm"], b["arm"])

    def test_fixture_has_two_independent_defects_and_only_visible_test(self):
        for task_id in IDS:
            task, reference, seed, checks, revision = fixture(task_id)
            self.assertEqual(set(reference), set(seed))
            self.assertEqual({name for name in seed if seed[name] != reference[name]}, set(task["allowed_paths"]))
            visible = next(c["id"] for c in task["criteria"] if c["visibility"] == "visible")
            self.assertEqual(seed["test_visible.py"], checks[visible])
            self.assertEqual(plan_revision := pilot_plan()["fixture_revisions"][task_id], revision)
            self.assertEqual(len(plan_revision), 64)

    def test_real_sqlite_transaction_reference_and_isolated_mutants(self):
        result = calibrated("atomic-stock-import", trusted=True)
        self.assertTrue(result["calibrated"], result)
        self.assertEqual(result["reference"]["rollback"]["status"], "pass")
        self.assertTrue(result["isolated_mutants"]["storage.py"]["rollback"]["oracle_mismatch"])

    def test_real_candidate_crash_classified_and_controller_error_distinct(self):
        from repo_bench.bench import grade
        from unittest.mock import patch
        task,ref,_,checks,_=fixture("atomic-stock-import")
        broken={**ref,"cli.py":"raise RuntimeError('synthetic candidate crash')"}
        rows=grade(task,broken,checks,trusted=True)
        self.assertTrue(all(v["status"]=="fail" for v in rows.values()),rows)
        self.assertTrue(any(v["protocol_complete"] and not v["oracle_mismatch"] for v in rows.values()),rows)
        with patch("repo_bench.bench.run_check",return_value={"status":"blocked","exit_code":None,"duration_ms":0,"reason":"Docker unavailable"}):
            self.assertTrue(all(v["status"]=="blocked" for v in grade(task,ref,checks).values()))

    def test_contention_control_without_sleep_and_retired_native_runner(self):
        from repo_bench.bench import run_case
        task,ref,seed,checks,_=fixture("sqlite-lease-race")
        self.assertNotIn("time.sleep",seed["storage.py"])
        result=calibrated("sqlite-lease-race",trusted=True)
        self.assertTrue(result["calibrated"],result)
        with self.assertRaises(ValueError):run_case(None,0,None,None)


    def test_worker_identity_mismatch_fails_only_concurrent_criterion(self):
        from repo_bench.bench import grade
        task,ref,_,checks,_=fixture("sqlite-lease-race")
        wrong=ref["storage.py"].replace("def claim(path,owner):","def claim(path,owner):\n    if owner in ('a','b'): owner = 'b' if owner=='a' else 'a'")
        rows=grade(task,{**ref,"storage.py":wrong},checks,trusted=True)
        self.assertEqual(rows["atomic-claim"]["status"],"fail")
        self.assertTrue(rows["atomic-claim"]["oracle_mismatch"])
        self.assertEqual(rows["owner-cli"]["status"],"pass")



if __name__ == "__main__":
    unittest.main()

