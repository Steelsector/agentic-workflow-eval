import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/"examples/evidence"
ARCHIVE=EVIDENCE/"controller-snapshot-2027-01-01-v1.zip"
ARCHIVE_SHA="e924c6cd61dd96d104ea50772515af720eef2f79b8f18127ee2f9f6d9536bb5e"


class FrozenEvidenceTests(unittest.TestCase):
    def test_exact_historical_controller_and_reports(self):
        self.assertEqual(hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),ARCHIVE_SHA)
        with tempfile.TemporaryDirectory() as td:
            # Canonicalize Windows 8.3 temp paths before the archived controller starts.
            checkout=Path(td).resolve()
            with zipfile.ZipFile(ARCHIVE) as archive:
                files=archive.namelist()
                self.assertEqual(len(files),282)
                self.assertEqual(len(set(files)),len(files))
                for name in files:
                    p=PurePosixPath(name)
                    self.assertFalse(p.is_absolute() or ".." in p.parts)
                    self.assertIn(p.parts[0],("workflow_eval","bench_api","repo_bench","challenge_bench","tasks","conditions"))
                archive.extractall(checkout)
            # Exercise an inherited import path that would resolve the current controller instead.
            env={**os.environ,"PYTHONPATH":str(ROOT),"PYTHONSAFEPATH":"1"}
            def invoke(module,*args):
                completed=subprocess.run([sys.executable,"-E","-S","-B","-m",module,*map(str,args)],cwd=checkout,
                    env=env,capture_output=True,text=True,encoding="utf-8",timeout=60)
                self.assertEqual(completed.returncode,0,completed.stderr or completed.stdout)
                return completed.stdout
            def run(module,*args):
                return json.loads(invoke(module,*args))
            challenge=EVIDENCE/"challenge-portable-2027-01-01"
            self.assertEqual(run("bench_api","validate",challenge/"submission.json")["results"],10)
            self.assertEqual(run("bench_api","validate",challenge/"portable-control-submission.json")["results"],4)
            self.assertEqual(run("bench_api.report",challenge/"submission.json"),json.loads((challenge/"comparison.json").read_text(encoding="utf-8")))
            repo=EVIDENCE/"repo-editing-2027-01-01"
            self.assertEqual(run("repo_bench.report",repo/"opencode-windows",repo/"codex-wsl"),json.loads((repo/"comparison.json").read_text(encoding="utf-8")))
            for module in ("bench_api.replay","bench_api.report"):
                invoke(module,"--help")
        # Current release never accepts an old controller binding.
        from bench_api import __main__ as api
        old=json.loads((challenge/"submission.json").read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):api.validate_submission(old)

    def test_current_regrade_and_control_evidence(self):
        from bench_api import __main__ as api
        from bench_api.report import report
        from workflow_eval.core import digest
        revised=EVIDENCE/"review-remediation-2027-01-01"
        controls=api.read(revised/"portable-control-submission.json")
        self.assertEqual(api.validate_submission(controls)["results"],4)
        self.assertEqual([r["status"] for r in controls["results"]],["pass","pass","pass","fail"])
        new=api.read(revised/"historical-regrade-submission.json")
        old=api.read(EVIDENCE/"challenge-portable-2027-01-01"/"submission.json")
        self.assertEqual(api.validate_submission(new)["results"],10)
        self.assertEqual(report(new),api.read(revised/"historical-regrade-comparison.json"))
        by_key={(r["configuration"]["model"],r["task"]):r for r in old["results"]}
        new_by_key={(r["configuration"]["model"],r["task"]):r for r in new["results"]}
        self.assertEqual(set(by_key),set(new_by_key))
        bindings=api.read(revised/"historical-regrade-bindings.json")
        self.assertEqual(bindings["model_calls"],0)
        self.assertEqual(len(bindings["bindings"]),10)
        for b in bindings["bindings"]:
            key=(b["model"],b["task"]);a,z=by_key[key],new_by_key[key]
            self.assertEqual(digest(a),b["old_result_digest"])
            self.assertEqual(digest(z),b["new_result_digest"])
            self.assertEqual(a["status"],z["status"])
            self.assertTrue(all(v is None for v in z["usage"].values()))
        for tier,filename in (("repository","repository-calibration.json"),("challenge","challenge-calibration.json")):
            records=api.read(revised/filename)
            self.assertEqual(len(records),5)
            for record in records: api.check_calibration(tier,record["task"],record)


if __name__=="__main__": unittest.main()
