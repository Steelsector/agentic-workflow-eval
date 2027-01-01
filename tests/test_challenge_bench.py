from __future__ import annotations

import unittest

from challenge_bench.bench import IDS, fixture, calibrate


class ChallengeTierTests(unittest.TestCase):
    def test_all_challenges_have_three_independent_mutations_and_visible_seed(self):
        self.assertEqual(len(IDS),5)
        for id in IDS:
            task,ref,seed,checks,mutants,revision=fixture(id)
            self.assertEqual(len(task["criteria"]),3)
            self.assertEqual(set(checks),set(mutants))
            self.assertEqual(set(seed),set(ref))
            self.assertTrue(all(set(patch)<=set(task["allowed_paths"]) for patch in mutants.values()))
            self.assertEqual(sum(name.startswith("test_visible_") for name in seed),1)
            self.assertEqual(len(revision),64)

    def test_crash_and_replay_controls_real_sqlite(self):
        result=calibrate("transactional-event-checkpoint",trusted=True)
        self.assertTrue(result["calibrated"],result)
        self.assertEqual(result["reference"]["atomic-failure-retry"]["status"],"pass")
        self.assertTrue(result["isolated_mutants"]["atomic-failure-retry"]["atomic-failure-retry"]["oracle_mismatch"])
        self.assertEqual(result["isolated_mutants"]["atomic-failure-retry"]["replay-conflict-and-gap"]["status"],"pass")

    def test_expired_finish_isolated_negative_control(self):
        result=calibrate("fenced-expiring-leases",trusted=True)
        self.assertTrue(result["calibrated"],result)
        rows=result["isolated_mutants"]["fencing-stale-finish"]
        self.assertEqual(rows["fencing-stale-finish"]["status"],"fail")
        self.assertTrue(all(v["status"]=="pass" for k,v in rows.items() if k!="fencing-stale-finish"))


    def test_valid_json_wrong_shape_is_a_candidate_failure(self):
        from repo_bench.bench import grade
        task,ref,_,checks,_,_=fixture("fenced-expiring-leases")
        for value in ({},{"token":"not an integer"},[]):
            with self.subTest(value=value):
                cli=ref["cli.py"].replace("print(json.dumps(value))",f"if action=='claim' and value is not None: value={value!r}\nprint(json.dumps(value))")
                rows=grade(task,{**ref,"cli.py":cli},checks,trusted=True)
                for key in ("expiry-reclaim","fencing-stale-finish"):
                    row=rows[key]
                    self.assertEqual(row["status"],"fail")
                    self.assertTrue(row["protocol_complete"])
                    self.assertFalse(row["oracle_mismatch"])
        malformed=dict(checks,**{"expiry-reclaim":"raise KeyError('controller-only defect')"})
        self.assertEqual(grade(task,ref,malformed,trusted=True)["expiry-reclaim"]["status"],"invalid")



if __name__=="__main__":
    unittest.main()

