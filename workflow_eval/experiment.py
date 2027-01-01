"""Deterministic counterbalanced experiment planning; no implicit model calls."""
from __future__ import annotations

from dataclasses import dataclass
import math
import re

TASK_IDS = ("retry-budget", "ledger-atomicity", "approval-boundary")
CONDITIONS = ("baseline", "candidate", "placebo")


@dataclass(frozen=True)
class Case:
    task: str
    condition: str
    repeat: int


def schedule(repeats: int, max_calls: int, tasks=TASK_IDS, conditions=CONDITIONS) -> list[Case]:
    if repeats < 1:
        raise ValueError("repeats must be positive")
    if not tasks or len(set(tasks)) != len(tasks) or len(conditions) not in (1, 2, 3, 4) or len(set(conditions)) != len(conditions):
        raise ValueError("use distinct tasks and one to four distinct conditions")
    count = repeats * len(tasks) * len(conditions)
    if count > max_calls:
        raise ValueError(f"{count} calls exceeds budget of {max_calls}")
    result = []
    if len(conditions) == 1:
        return [Case(task, conditions[0], repeat + 1) for repeat in range(repeats) for task in tasks]
    if len(conditions) in (2, 4):
        return [Case(task, conditions[(position + repeat + index) % len(conditions)], repeat+1)
                for repeat in range(repeats) for index, task in enumerate(tasks) for position in range(len(conditions))]
    b, c, p = conditions
    orders = [(b,c,p), (c,p,b), (p,b,c), (b,p,c), (c,b,p), (p,c,b)]
    for repeat in range(repeats):
        for index, task in enumerate(tasks):
            for condition in orders[((repeat + index) % 3) + ((repeat // 3) % 2) * 3]:
                result.append(Case(task, condition, repeat + 1))
    return result


def reserve_case(output, experiment_id: str, index: int):
    """Atomic reservation. Never silently retry a spent or interrupted case."""
    from pathlib import Path
    from .core import digest
    if not experiment_id or index < 0:
        raise ValueError("invalid experiment case")
    directory = Path(output) / ".reservations"
    directory.mkdir(parents=True, exist_ok=True)
    file = directory / (digest({"id": experiment_id, "index": index}) + ".json")
    import json
    with file.open("x", encoding="utf-8") as handle:
        json.dump({"id": experiment_id, "index": index}, handle)
    return file


RUNTIME_FIELDS=("model_revision","harness_version","provider_runtime","execution_platform","context_window","inference_settings","reviewer_revision")
RUNTIME_LABEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+@/ :()-]{0,119}\Z")
INFERENCE_FIELDS={"temperature","top_p","top_k","min_p","max_output_tokens","seed","parallel","batch_size","gpu_offload","quantization","precision","repeat_penalty","stream","thinking_budget"}

def runtime_configuration(record):
    """Versioned, operator-declared runtime metadata; null means unobserved, never equivalence."""
    if record is None: return dict.fromkeys(RUNTIME_FIELDS)
    if not isinstance(record,dict) or set(record)!={"schema",*RUNTIME_FIELDS} or record["schema"]!="workflow-eval-runtime/v1":
        raise ValueError("invalid versioned runtime configuration")
    values={k:record[k] for k in RUNTIME_FIELDS}
    for key in ("model_revision","harness_version","provider_runtime","execution_platform","reviewer_revision"):
        if values[key] is not None and (not isinstance(values[key],str) or not RUNTIME_LABEL.fullmatch(values[key])): raise ValueError("invalid runtime label")
    if values["context_window"] is not None and (type(values["context_window"]) is not int or values["context_window"]<=0):
        raise ValueError("invalid runtime context window")
    settings=values["inference_settings"]
    if settings is not None:
        if not isinstance(settings,dict) or not set(settings)<=INFERENCE_FIELDS: raise ValueError("invalid inference settings fields")
        for key,value in settings.items():
            if value is None: continue
            if key in ("quantization","precision"):
                if not isinstance(value,str) or not RUNTIME_LABEL.fullmatch(value): raise ValueError("invalid inference label")
            elif key=="stream":
                if type(value) is not bool: raise ValueError("invalid stream setting")
            elif not (type(value) is int and abs(value)<=10**12 or type(value) is float and math.isfinite(value)):
                raise ValueError("invalid numeric inference setting")
    return values

def frozen_runtime_configuration(backend,record):
    if record is None: return None
    values=runtime_configuration(record)
    if backend=="local":
        from .local_adapter import local_request_settings
        settings=dict(values["inference_settings"] or {})
        for key,actual in local_request_settings().items():
            if settings.get(key) is not None and settings[key]!=actual:
                raise ValueError(f"declared local {key} contradicts the request configuration")
            settings[key]=actual
        values["inference_settings"]=settings
    return {"schema":"workflow-eval-runtime/v1",**values}


def freeze_plan(experiment_id, repeats, max_calls, backend, model, reasoning, image, review_model=None, review_reasoning=None, base_url=None, tasks=TASK_IDS, conditions=CONDITIONS, repair=False, runtime_config=None):
    """Freeze real configuration before execution, counting worst-case calls."""
    from dataclasses import asdict
    from .core import ROOT, digest, harness_revision, load_task, valid_evaluator_image
    if not experiment_id or backend not in ("codex", "local", "codex-review") or not valid_evaluator_image(image):
        raise ValueError("invalid experiment configuration")
    if backend == "codex-review" and not (review_model and review_reasoning):
        raise ValueError("review pair requires explicit reviewer configuration")
    if repair and backend == "codex-review":
        raise ValueError("repair and reviewer modes are mutually exclusive")
    calls_per_case = 2 if backend == "codex-review" or repair else 1
    cases = schedule(repeats, max_calls // calls_per_case, tasks, conditions)
    if repair and any(not load_task(task).criteria for task in tasks):
        raise ValueError("repair requires v2 contract tasks")
    return {
        "experiment_id": experiment_id, "backend": backend, "model": model, "reasoning": None if backend == "local" else reasoning,
        "review_model": review_model if backend == "codex-review" else None,
        "review_reasoning": review_reasoning if backend == "codex-review" else None,
        "base_url": base_url if backend == "local" else None,
        "max_calls": max_calls, "harness_revision": harness_revision(), "image": image, "repair": repair,
        "runtime_config": frozen_runtime_configuration(backend,runtime_config),
        "task_revisions": {task: load_task(task).revision for task in tasks},
        "condition_hashes": {condition: digest(condition_text(condition)) for condition in conditions},
        "schedule": [asdict(case) for case in cases],
    }


def validate_frozen_case(frozen, experiment, task, condition_name, guidance, backend, model, reasoning, image, review_model=None, review_reasoning=None, base_url=None, repair=False, runtime_config=None):
    from .core import digest, harness_revision
    index = experiment["case_index"]
    expected = {"task": task.id, "condition": condition_name, "repeat": experiment["repeat"]}
    configuration = {
        "experiment_id": experiment["id"], "backend": backend, "model": model, "reasoning": None if backend == "local" else reasoning, "image": image,
        "review_model": review_model if backend == "codex-review" else None,
        "review_reasoning": review_reasoning if backend == "codex-review" else None,
        "base_url": base_url if backend == "local" else None,
        "harness_revision": harness_revision(), "repair": repair,
        "runtime_config": frozen_runtime_configuration(backend,runtime_config),
    }
    if (any(frozen.get(k) != v for k,v in configuration.items()) or index < 0 or index >= len(frozen["schedule"])
        or frozen["schedule"][index] != expected
        or frozen["task_revisions"][task.id] != task.revision
        or frozen["condition_hashes"][condition_name] != digest(guidance)
        or len(frozen["schedule"]) * (2 if backend == "codex-review" or repair else 1) > frozen["max_calls"]):
        raise ValueError("experiment case does not match frozen plan")


def condition_text(name: str) -> str:
    from .core import ROOT, safe_path
    if name == "baseline":
        return ""
    if safe_path(name) != name or "/" in name:
        raise ValueError("condition must be a simple local file name")
    path = ROOT / "conditions" / (name + ".md")
    if path.is_symlink() or path.resolve().parent != (ROOT / "conditions").resolve():
        raise ValueError("condition must be inside the local fixture directory")
    return path.read_text(encoding="utf-8")


def register_and_reserve(registry_root, frozen, index):
    """Fixed project-wide registry; changing an output folder cannot reset budgets."""
    from pathlib import Path
    from .core import canonical, digest
    if index < 0 or index >= len(frozen["schedule"]):
        raise ValueError("case index outside the frozen schedule")
    experiment_id = frozen["experiment_id"]
    registry = Path(registry_root) / ".experiments"
    registry.mkdir(parents=True, exist_ok=True)
    file = registry / (digest(experiment_id) + ".json")
    exact = canonical(frozen)
    try:
        with file.open("xb") as handle:
            handle.write(exact)
    except FileExistsError:
        if file.read_bytes() != exact:
            raise ValueError("experiment ID is registered to another frozen plan") from None
    return reserve_case(registry_root, experiment_id, index)
