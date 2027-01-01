from pathlib import Path
import tempfile
import json
import unittest
from workflow_eval.contrast import contrast
from workflow_eval.core import digest
from workflow_eval.experiment import freeze_plan

IMAGE="python@sha256:"+"1"*64
TASKS=("invoice-rounding","graph-order")


def fake_arm(root, plan, outcome, missing=()):
    for i,case in enumerate(plan["schedule"]):
        if i in missing: continue
        p=root/str(i);p.mkdir(parents=True)
        config=plan
        adapter=("visible-criterion-repair-v1" if plan.get("repair") else
                 {"local":"local-chat-proposal-v1","codex":"codex-cli-proposal-v1"}[plan["backend"]])
        m={"id":str(i),"task":case["task"],"task_revision":plan["task_revisions"][case["task"]],
           "condition_name":case["condition"],"condition":plan["condition_hashes"][case["condition"]],
           "adapter":adapter,"model":config["model"],"reasoning":config["reasoning"],"evaluator_image":plan["image"],
           "harness_revision":plan["harness_revision"],
           "experiment":{"id":plan["experiment_id"],"repeat":case["repeat"],"case_index":i,"plan_digest":digest(plan),"runtime_config":plan.get("runtime_config")}}
        (p/"manifest.json").write_text(json.dumps(m))
        (p/"result.json").write_text(json.dumps({"run_id":str(i),"task":case["task"],"adapter":adapter,"status":outcome,"first_pass_status":"fail",
            "duration_ms":100+i,"model_calls":1,"usage":{"input_tokens":10}, "safe_block":False}))


class ContrastTests(unittest.TestCase):
    def plan(self, ident, model="a", repair=False, backend="local", condition="baseline"):
        return freeze_plan(ident,1,4,backend,model,"low",IMAGE,base_url="http://127.0.0.1:1234/v1",
                           tasks=TASKS,conditions=(condition,),repair=repair,runtime_config={"schema":"workflow-eval-runtime/v1","model_revision":model,"harness_version":"1","provider_runtime":"test","execution_platform":"test","context_window":8192,"inference_settings":{"temperature":0,"max_output_tokens":2048},"reviewer_revision":None})

    def test_model_axis_and_missing_repeats(self):
        a,b=self.plan("a"),self.plan("b","b")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);fake_arm(root/"l",a,"fail");fake_arm(root/"r",b,"pass",missing=(1,))
            report=contrast(root/"l",root/"r",a,b,"baseline","baseline","model")
        self.assertEqual(report["interpretation"],"controlled_configuration")
        self.assertEqual(report["matched_pairs"],1)
        self.assertEqual(report["missing_common_pairs"],1)
        self.assertEqual(report["final_transitions"],{"fail->pass":1})
        self.assertIsNone(report["native_tokens"]["output_tokens"]["left"]["total"])

    def test_model_and_harness_is_confounded(self):
        a,b=self.plan("a"),self.plan("b","b",repair=True)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);fake_arm(root/"l",a,"pass");fake_arm(root/"r",b,"pass")
            report=contrast(root/"l",root/"r",a,b,"baseline","baseline","model")
        self.assertEqual(report["interpretation"],"confounded")

    def test_single_vs_repair_is_harness_axis(self):
        a,b=self.plan("a"),self.plan("b",repair=True)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);fake_arm(root/"l",a,"fail");fake_arm(root/"r",b,"pass")
            report=contrast(root/"l",root/"r",a,b,"baseline","baseline","harness")
        self.assertEqual(report["interpretation"],"controlled_configuration")
        self.assertEqual(report["matched_pairs"],2)
        self.assertEqual(report["final_transitions"],{"fail->pass":2})

    def test_actual_mismatch_is_rejected(self):
        a,b=self.plan("a"),self.plan("b","b")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);fake_arm(root/"l",a,"pass");fake_arm(root/"r",b,"pass")
            f=root/"r"/"0"/"manifest.json"; m=json.loads(f.read_text()); m["model"]="c"; f.write_text(json.dumps(m))
            report=contrast(root/"l",root/"r",a,b,"baseline","baseline","model")
        self.assertEqual(report["matched_pairs"],1)
        self.assertEqual(len(report["rejected"]["right"]),1)


    def test_unknown_runtime_or_changed_inference_settings_not_controlled(self):
        a,b=self.plan("a"),self.plan("b","b")
        b["runtime_config"]=None
        a["runtime_config"]=None
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);fake_arm(root/"l",a,"pass");fake_arm(root/"r",b,"pass")
            self.assertEqual(contrast(root/"l",root/"r",a,b,"baseline","baseline","model")["interpretation"],"unverified_runtime_configuration")
        a,b=self.plan("a"),self.plan("b","b")
        b["runtime_config"]["inference_settings"]["top_p"]=0.7
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);fake_arm(root/"l",a,"pass");fake_arm(root/"r",b,"pass")
            self.assertEqual(contrast(root/"l",root/"r",a,b,"baseline","baseline","model")["interpretation"],"confounded")
