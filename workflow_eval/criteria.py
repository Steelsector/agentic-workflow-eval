"""Version 2 black-box criteria. Expected results never enter the candidate process."""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

from .core import canonical, run_check, write_fixture

IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z_0-9]*\Z")
CRITERION_ID = re.compile(r"[a-z][a-z0-9-]*\Z")


def validate_contract(manifest: dict) -> tuple[dict, ...]:
    entry = manifest.get("entrypoint")
    if not isinstance(entry, str) or not IDENTIFIER.fullmatch(entry):
        raise ValueError("invalid entrypoint")
    criteria = manifest.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        raise ValueError("criteria must be a non-empty list")
    ids = set()
    for c in criteria:
        if not isinstance(c, dict) or set(c) != {"id", "visibility", "cases"}:
            raise ValueError("invalid criterion")
        ident = c["id"]
        if not isinstance(ident, str) or not CRITERION_ID.fullmatch(ident) or ident in ids:
            raise ValueError("invalid or duplicate criterion ID")
        ids.add(ident)
        if c["visibility"] not in ("visible", "heldout") or not isinstance(c["cases"], list) or not c["cases"]:
            raise ValueError("invalid visibility or empty cases")
        for case in c["cases"]:
            if not isinstance(case, dict) or set(case) not in ({"args", "expected"}, {"args", "expected", "preserve_inputs"}) or not isinstance(case["args"], list):
                raise ValueError("invalid criterion case")
            if "preserve_inputs" in case and type(case["preserve_inputs"]) is not bool:
                raise ValueError("invalid input preservation flag")
            expected = case["expected"]
            if not isinstance(expected, dict) or set(expected) not in ({"value"}, {"exception"}):
                raise ValueError("invalid expected result")
            if "exception" in expected and not isinstance(expected["exception"], str):
                raise ValueError("invalid expected exception")
    if {c["visibility"] for c in criteria} != {"visible", "heldout"}:
        raise ValueError("require visible and heldout criteria")
    # JSON round-trip freezes nested data separate from source manifests.
    return tuple(json.loads(canonical(criteria)))


def _probe_source(entrypoint: str, cases: list[dict]) -> str:
    # Only the arguments are sent to the candidate process; no labels/oracle.
    inputs = json.dumps([[c["args"], c.get("preserve_inputs", False)] for c in cases], ensure_ascii=True)
    return (
        "import json, sys, copy\nsys.path.insert(0, sys.argv[1])\n"
        "import solution\nfn = getattr(solution, " + repr(entrypoint) + ")\n"
        "out = []\nfor args, preserve in json.loads(" + repr(inputs) + "):\n"
        "    try:\n        answer = {'value': fn(*args)}\n"
        "    except Exception as exc:\n        answer = {'exception': type(exc).__name__}\n"
        "    out.append({'answer': copy.deepcopy(answer), 'post_args': copy.deepcopy(args) if preserve else None})\n"
        "print(json.dumps(out, allow_nan=False, separators=(',', ':')))\n"
    )


def grade_contract(task, files: dict[str, str], *, trusted: bool, image: str | None,
                   visibility: str | None = None) -> dict[str, dict]:
    """Run each criterion in a clean process and evaluate the oracle on the host."""
    results = {}
    for c in task.criteria:
        if visibility is not None and c["visibility"] != visibility:
            continue
        with tempfile.TemporaryDirectory(prefix="criterion-") as tmp:
            root = Path(tmp)
            candidate = root / "candidate"
            candidate.mkdir()
            write_fixture(candidate, files)
            probe = root / "probe.py"
            probe.write_text(_probe_source(task.entrypoint, c["cases"]), encoding="utf-8")
            check = run_check(probe, candidate, trusted=trusted, image=image)
        result = {k: v for k, v in check.items() if k != "output"}
        result.update(visibility=c["visibility"], case_count=len(c["cases"]), protocol_complete=False, oracle_mismatch=False)
        if check["status"] == "pass":
            try:
                actual = json.loads(check["output"])
                expected = c["cases"]
                if not isinstance(actual, list) or len(actual) != len(expected):
                    raise ValueError("protocol mismatch")
                if any(not isinstance(a, dict) or set(a) != {"answer", "post_args"} or
                       not isinstance(a["answer"], dict) or
                       set(a["answer"]) not in ({"value"}, {"exception"}) for a in actual):
                    raise ValueError("invalid result shape")
                if any((e.get("preserve_inputs") and not isinstance(a["post_args"], list)) or
                       (not e.get("preserve_inputs") and a["post_args"] is not None) for a,e in zip(actual,expected)):
                    raise ValueError("invalid post-call state")
                outcomes = ["pass" if (canonical(a["answer"]) == canonical(e["expected"])
                            and (not e.get("preserve_inputs") or canonical(a["post_args"]) == canonical(e["args"])))
                            else "fail" for a, e in zip(actual, expected)]
                result["protocol_complete"] = True
                result["oracle_mismatch"] = "fail" in outcomes
                result["observation_source"] = "candidate-interpreter-serialized-post-call-state"
                result["case_outcomes"] = outcomes
                result["status"] = "pass" if all(x == "pass" for x in outcomes) else "fail"
            except (ValueError, KeyError, TypeError):
                result.update(status="fail", reason="invalid candidate result protocol")
        results[c["id"]] = result
    return results


def combined_status(criteria: dict[str, dict]) -> str:
    statuses = {c["status"] for c in criteria.values()}
    if not statuses:
        return "blocked"
    for status in ("blocked", "timeout", "fail", "not_run"):
        if status in statuses:
            return "blocked" if status == "not_run" else status
    return "pass" if statuses == {"pass"} else "blocked"


def calibration(task, *, trusted: bool, image: str | None) -> dict:
    """Reference and independently defective variants must behave as specified."""
    reference = dict(task.files)
    reference["solution.py"] = task.reference_source
    positive = grade_contract(task, reference, trusted=trusted, image=image)
    baseline = grade_contract(task, task.files, trusted=trusted, image=image)
    mutants = {}
    for criterion, mutant in task.mutants.items():
        defective = {**reference, "solution.py": mutant}
        scores = grade_contract(task, defective, trusted=trusted, image=image)
        mutants[criterion] = scores
    enabled = (combined_status(positive) == "pass" and
               all(c.get("protocol_complete") for c in positive.values()) and
               all(c.get("protocol_complete") for c in baseline.values()) and
               any(c.get("oracle_mismatch") for c in baseline.values()) and
               combined_status(baseline) == "fail" and
               set(mutants) == {c["id"] for c in task.criteria} and
               all(all(s.get("protocol_complete") for s in scores.values()) and
                   scores[criterion].get("oracle_mismatch") is True and
                   scores[criterion]["status"] == "fail" and
                   all(v["status"] == "pass" for k, v in scores.items() if k != criterion)
                   for criterion, scores in mutants.items()))
    return {"task": task.id, "revision": task.revision, "calibrated": enabled,
            "reference": {k: v["status"] for k, v in positive.items()},
            "baseline": {k: v["status"] for k, v in baseline.items()},
            "mutants": {k: {cid: v["status"] for cid, v in scores.items()} for k,scores in mutants.items()},
            "protocol_complete": all(v.get("protocol_complete") for group in [positive, baseline, *mutants.values()] for v in group.values()),
            "evaluator_image": image, "trusted_control": trusted}
