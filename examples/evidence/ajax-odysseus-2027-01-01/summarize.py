"""Recompute the original sanitized matched tool-use metrics, without model calls."""
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import mean, median

ARM_NAMES = ("direct", "odysseus")
TASK_NAMES = ("no_tool", "lookup", "chain", "recovery", "incomplete")
TRIALS = (2, 3, 4)
COUNTERS = ("model_calls", "input_tokens", "cached_input_tokens",
            "uncached_input_tokens", "output_tokens")

def summary(path: Path) -> dict:
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    expected = {(arm, task, str(trial)) for arm in ARM_NAMES
                for task in TASK_NAMES for trial in TRIALS}
    keys = [(r["arm"], r["task"], r["trial"]) for r in rows]
    if len(rows) != len(expected) or set(keys) != expected:
        raise ValueError("Missing or duplicate matched attempt")
    groups = {}
    outcomes = {}
    for arm in ARM_NAMES:
        group = [r for r in rows if r["arm"] == arm]
        for r in group:
            if any(r[k] not in ("True", "False")
                   for k in ("strict_pass", "answer_oracle_pass")):
                raise ValueError("Invalid boolean")
            if r["strict_pass"] == "True" and r["answer_oracle_pass"] != "True":
                raise ValueError("Strict pass requires answer pass")
            if any(int(r[k]) < 0 for k in COUNTERS) or int(r["model_calls"]) < 1:
                raise ValueError("Invalid token or call count")
            if int(r["cached_input_tokens"]) + int(r["uncached_input_tokens"]) != int(r["input_tokens"]):
                raise ValueError("Input token accounting mismatch")
            if not 0 <= float(r["elapsed_seconds"]) < float("inf"):
                raise ValueError("Invalid elapsed time")
            outcomes[(arm, r["task"], r["trial"])] = r["strict_pass"] == "True"
        groups[arm] = {
            "attempts": len(group),
            "strict_pass": sum(r["strict_pass"] == "True" for r in group),
            "answer_oracle_pass": sum(r["answer_oracle_pass"] == "True" for r in group),
            **{k: sum(int(r[k]) for r in group) for k in COUNTERS},
            "mean_seconds": round(mean(float(r["elapsed_seconds"]) for r in group), 3),
            "median_seconds": round(median(float(r["elapsed_seconds"]) for r in group), 3),
            "task_passes": {t: sum(r["task"] == t and r["strict_pass"] == "True"
                                  for r in group) for t in TASK_NAMES},
        }
    paired = Counter()
    for task in TASK_NAMES:
        for trial in TRIALS:
            direct, native = (outcomes[(a, task, str(trial))] for a in ARM_NAMES)
            paired["both_pass" if direct and native else "direct_only" if direct
                   else "odysseus_only" if native else "both_fail"] += 1
    return {"groups": groups, "paired_outcomes": {k: paired[k] for k in
            ("both_pass", "direct_only", "odysseus_only", "both_fail")}}

if __name__ == "__main__":
    folder = Path(__file__).resolve().parent
    actual = summary(folder / "results.csv")
    committed = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    if actual != committed:
        raise SystemExit("Published summary does not match the CSV")
    print(json.dumps(actual, indent=2))
