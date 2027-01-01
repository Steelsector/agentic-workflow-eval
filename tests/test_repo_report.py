from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from repo_bench.report import compare
from workflow_eval.core import digest


class PairedRepositoryReportTests(unittest.TestCase):
    def make_arm(self, root, arm, duplicate=False):
        root.mkdir()
        plan={"image":"demo","model":"m","reasoning":"low","runner_sha256":"r","timeout_seconds":180,
              "fixture_revisions":{"fixture":"revision"},"schedule":[{"task":"fixture","repeat":1,"arm":arm}]}
        cal={"task":"fixture","revision":"revision","image":"demo","calibrated":True,"trusted_host":False,"reference":{"visible":{},"heldout":{}}}
        (root/"plan.json").write_text(json.dumps(plan))
        (root/"calibration.json").write_text(json.dumps([cal]))
        manifest={"task":"fixture","repeat":1,"arm":arm,"index":0,"plan_digest":digest(plan),"task_revision":"revision",
                  "calibration_digest":digest(cal),"model":"m","reasoning":"low"}
        result={**manifest,"status":"pass","scope_ok":True,"changed_paths":["cli.py"],"workspace_cleanup_ok":True,
                "criteria":{"visible":{"status":"pass","protocol_complete":True},"heldout":{"status":"pass","protocol_complete":True}},
                "usage":{"input_tokens":10,"cached_input_tokens":None,"output_tokens":5},"duration_ms_total":100,"tool_calls":1}
        for name in (("x","y") if duplicate else ("x",)):
            case=root/name; case.mkdir()
            (case/"manifest.json").write_text(json.dumps(manifest))
            (case/"result.json").write_text(json.dumps(result))

    def test_exact_pair_and_unknown_cache_counter(self):
        with tempfile.TemporaryDirectory() as td:
            a,b=Path(td)/"a",Path(td)/"b"
            self.make_arm(a,"opencode"); self.make_arm(b,"codex")
            report=compare(a,b)
            self.assertEqual(report["matched_pairs"],1)
            self.assertEqual(report["transitions"],{"pass->pass":1})
            self.assertIsNone(report["opencode"]["native_tokens"]["cached_input_tokens"]["total"])

    def test_duplicate_case_excluded_not_double_counted(self):
        with tempfile.TemporaryDirectory() as td:
            a,b=Path(td)/"a",Path(td)/"b"
            self.make_arm(a,"opencode",duplicate=True); self.make_arm(b,"codex")
            report=compare(a,b)
            self.assertEqual(report["matched_pairs"],0)
            self.assertEqual(report["missing_pairs"],1)
            self.assertEqual(report["rejected"]["opencode"][0]["reason"],"duplicate result")

    def test_missing_native_tool_events_stay_unknown(self):
        from repo_bench.report import summarize
        item={"status":"blocked","usage":{},"tool_calls":None,"duration_ms_total":1,"scope_ok":None}
        self.assertEqual(summarize([item])["native_tool_events"],{"observed":0,"total":None})
        self.assertEqual(summarize([item,dict(item,tool_calls=2)])["native_tool_events"],{"observed":1,"total":2})



if __name__=="__main__":
    unittest.main()


