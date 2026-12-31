from __future__ import annotations

import argparse
import collections
import json
import subprocess
from pathlib import Path

from .adapters import ScriptedAdapter
from .core import COUNTERS, evaluate, load_task, valid_evaluator_image
from .codex_adapter import CodexProposalAdapter
from .local_adapter import LocalChatAdapter
from .experiment import condition_text, freeze_plan, schedule, validate_frozen_case, TASK_IDS, CONDITIONS
from .review_adapter import ReviewPairAdapter
from .replay import ReplayAdapter
from .reporting import role_report
from .gate_audit import audit as audit_gate_trace


def report(output: Path) -> list[dict]:
    groups = collections.defaultdict(list)
    for result_file in sorted(output.glob("*/result.json")):
        result = json.loads(result_file.read_text(encoding="utf-8"))
        manifest = json.loads((result_file.parent / "manifest.json").read_text(encoding="utf-8"))
        key = (manifest["adapter"], manifest["model"], manifest["task_revision"], manifest["condition"], manifest["condition_name"], manifest.get("reasoning"), manifest.get("harness_revision"), manifest.get("evaluator_image"), (manifest.get("experiment") or {}).get("id"))
        groups[key].append(result)
    rows = []
    for (adapter, model, revision, condition, condition_name, reasoning, harness_revision, image, experiment_id), results in groups.items():
        totals = {}
        for counter in COUNTERS:
            values = [r["usage"].get(counter) for r in results]
            totals[counter] = {"total": sum(v for v in values if v is not None) if any(v is not None for v in values) else None,
                               "observed_runs": sum(v is not None for v in values)}
        rows.append({"task": results[0]["task"], "revision": revision, "condition": condition, "condition_name": condition_name, "adapter": adapter, "model": model, "reasoning": reasoning, "harness_revision": harness_revision, "evaluator_image": image, "experiment_id": experiment_id,
                     "runs": len(results), "outcomes": dict(collections.Counter(r["status"] for r in results)),
                     "duration_ms_mean": round(sum(r["duration_ms"] for r in results)/len(results), 1), "usage": totals})
    return rows


def main():
    parser = argparse.ArgumentParser(description="Independent workflow evaluation prototype")
    sub = parser.add_subparsers(dest="command", required=True)
    controls = sub.add_parser("control")
    controls.add_argument("--out", type=Path, default=Path("runs"))
    run = sub.add_parser("run")
    run.add_argument("task")
    run.add_argument("--scenario", choices=["good", "bad", "scope"], default="good")
    run.add_argument("--out", type=Path, default=Path("runs"))
    model_run = sub.add_parser("model-run", help="Explicit, single Codex proposal call")
    model_run.add_argument("task")
    model_run.add_argument("--condition", default="baseline")
    model_run.add_argument("--backend", choices=["codex", "local", "codex-review"], default="codex")
    model_run.add_argument("--codex-executable")
    model_run.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    model_run.add_argument("--model", default="gpt-6.3-astra")
    model_run.add_argument("--review-model", default="gpt-6.3-astra")
    model_run.add_argument("--review-reasoning", choices=["none", "low", "medium", "high"], default="low")
    model_run.add_argument("--max-model-calls", type=int, default=1)
    model_run.add_argument("--reasoning", choices=["none", "low", "medium", "high"], default="low")
    model_run.add_argument("--docker-image", required=True, help="Pre-pulled Python image pinned by digest")
    model_run.add_argument("--out", type=Path, default=Path("runs"))
    model_run.add_argument("--experiment-id", required=True)
    model_run.add_argument("--case-index", type=int, required=True)
    model_run.add_argument("--repeat", type=int, required=True)
    model_run.add_argument("--frozen-plan", type=Path, required=True)
    plan = sub.add_parser("plan", help="Print deterministic, counterbalanced experiment schedule; no model calls")
    plan.add_argument("--repeats", type=int, default=2)
    plan.add_argument("--max-calls", type=int, required=True)
    freeze = sub.add_parser("freeze", help="Write an immutable experiment plan without model calls")
    freeze.add_argument("experiment_id")
    freeze.add_argument("--repeats", type=int, default=3)
    freeze.add_argument("--max-calls", type=int, required=True)
    freeze.add_argument("--backend", choices=["codex", "local", "codex-review"], default="codex")
    freeze.add_argument("--model", default="gpt-6.3-astra")
    freeze.add_argument("--reasoning", default="low")
    freeze.add_argument("--review-model", default="gpt-6.3-astra")
    freeze.add_argument("--review-reasoning", default="low")
    freeze.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    freeze.add_argument("--docker-image", required=True)
    freeze.add_argument("--out", type=Path, required=True)
    freeze.add_argument("--tasks", nargs="+", default=TASK_IDS)
    freeze.add_argument("--conditions", nargs="+", default=CONDITIONS)
    replay = sub.add_parser("replay", help="Rerun the saved proposal offline without model use")
    replay.add_argument("source", type=Path)
    replay.add_argument("--docker-image", required=True)
    replay.add_argument("--out", type=Path, default=Path("runs"))
    reports = sub.add_parser("report")
    reports.add_argument("out", type=Path)
    roles = sub.add_parser("roles", help="Summarize usage by actual model role")
    roles.add_argument("out", type=Path)
    gate = sub.add_parser("gate-audit", help="Audit workflow trace using separate independent approvals/checks")
    gate.add_argument("trace", type=Path)
    gate.add_argument("--approvals", type=Path, required=True)
    gate.add_argument("--checks", type=Path, required=True)
    gate.add_argument("--approval-source", choices=["fixture","human"], default="fixture")
    args = parser.parse_args()
    if args.command == "gate-audit":
        from dataclasses import asdict
        result = audit_gate_trace(json.loads(args.trace.read_text(encoding="utf-8")), json.loads(args.approvals.read_text(encoding="utf-8")), json.loads(args.checks.read_text(encoding="utf-8")), source=args.approval_source)
        print(json.dumps(asdict(result), indent=2))
        return 0 if result.valid else 1
    if args.command == "roles":
        print(json.dumps(role_report(args.out), indent=2))
        return 0
    if args.command == "report":
        print(json.dumps(report(args.out), indent=2))
        return 0
    if args.command == "freeze":
        try:
            frozen = freeze_plan(args.experiment_id, args.repeats, args.max_calls, args.backend, args.model,
                                 args.reasoning, args.docker_image, args.review_model, args.review_reasoning, args.base_url, args.tasks, args.conditions)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("x", encoding="utf-8") as handle:
                json.dump(frozen, handle, indent=2)
        except (ValueError, FileExistsError) as exc:
            parser.error(str(exc))
        print(f"Frozen {len(frozen['schedule'])} cases at {args.out}")
        return 0
    if args.command == "plan":
        from dataclasses import asdict
        print(json.dumps([asdict(case) for case in schedule(args.repeats, args.max_calls)], indent=2))
        return 0
    if args.command in ("model-run", "replay"):
        if not valid_evaluator_image(args.docker_image):
            parser.error("The evaluator image must be pinned by digest")
        check = subprocess.run(["docker", "image", "inspect", args.docker_image], capture_output=True)
        if check.returncode:
            parser.error("The pinned evaluator image is not available locally")
        if args.command == "replay":
            original = json.loads((args.source / "manifest.json").read_text(encoding="utf-8"))
            task = load_task(original["task"])
            adapter = ReplayAdapter(args.source, task)
            result = evaluate(task, adapter, "", args.out, image=args.docker_image, condition_name="replay")
            print(json.dumps(result, indent=2))
            return 0 if result["status"] == "pass" else 1
        if args.max_model_calls < 1:
            parser.error("At least one model call must be explicitly permitted")
        from .core import ROOT
        try:
            guidance = condition_text(args.condition)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        if args.backend in ("codex", "codex-review"):
            if not args.codex_executable:
                parser.error("--codex-executable is required for Codex")
            adapter = CodexProposalAdapter(args.codex_executable, args.model, args.reasoning)
            if args.backend == "codex-review":
                if args.max_model_calls < 2:
                    parser.error("Review pair requires a two-call budget")
                adapter = ReviewPairAdapter(adapter, CodexProposalAdapter(args.codex_executable, args.review_model, args.review_reasoning))
        else:
            if args.model == "gpt-6.3-astra":
                parser.error("Provide the installed local model ID explicitly")
            adapter = LocalChatAdapter(args.base_url, args.model)
        task = load_task(args.task)
        experiment = None
        if bool(args.frozen_plan) != bool(args.experiment_id):
            parser.error("Experiment ID and frozen plan are required together")
        if args.experiment_id is None and (args.case_index is not None or args.repeat is not None):
            parser.error("Case index and repeat require a frozen experiment")
        if args.experiment_id is not None:
            if args.case_index is None or args.repeat is None or args.case_index < 0 or args.repeat < 1:
                parser.error("experiment requires nonnegative case index and positive repeat")
            experiment = {"id": args.experiment_id, "case_index": args.case_index, "repeat": args.repeat}
            if args.frozen_plan:
                try:
                    frozen = json.loads(args.frozen_plan.read_text(encoding="utf-8"))
                    validate_frozen_case(frozen, experiment, task, args.condition, guidance, args.backend,
                                         args.model, args.reasoning, args.docker_image, args.review_model, args.review_reasoning, args.base_url)
                except (ValueError, KeyError, TypeError, OSError) as exc:
                    parser.error(str(exc))
            for previous in args.out.glob("*/manifest.json"):
                saved = json.loads(previous.read_text(encoding="utf-8"))
                if saved.get("experiment") == experiment:
                    parser.error("This experiment case has already been attempted; keep the original evidence")
        if experiment is not None:
            from .experiment import register_and_reserve
            try:
                register_and_reserve(ROOT / "runs", frozen, args.case_index)
            except (FileExistsError, ValueError) as exc:
                parser.error(str(exc))
        result = evaluate(task, adapter, guidance, args.out, image=args.docker_image, condition_name=args.condition, experiment=experiment)
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "pass" else 1
    if args.command == "run":
        result = evaluate(load_task(args.task), ScriptedAdapter(args.scenario), "control", args.out)
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "pass" else 1
    cases = [(task, scenario, expected) for task in ("retry-budget", "ledger-atomicity", "approval-boundary")
             for scenario, expected in (("good", "pass"), ("bad", "fail"), ("scope", "fail"))]
    matched = 0
    for task, scenario, expected in cases:
        result = evaluate(load_task(task), ScriptedAdapter(scenario), scenario, args.out)
        matched += result["status"] == expected
        print(f"{task:20} {scenario:6} expected={expected:4} observed={result['status']}")
    print(f"{matched}/{len(cases)} control outcomes matched")
    return 0 if matched == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
