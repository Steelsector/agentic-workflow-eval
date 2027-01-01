from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Protocol

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "tasks"
COUNTERS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens")
IMAGE_REF = re.compile(r"(?:python|docker\.io/library/python)@sha256:[0-9a-f]{64}\Z")


def valid_evaluator_image(image: str | None) -> bool:
    return isinstance(image, str) and IMAGE_REF.fullmatch(image) is not None


def canonical(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def digest(obj: object) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()


def harness_revision() -> str:
    return digest({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT / "workflow_eval").glob("*.py")})


def safe_path(name: str) -> str:
    if not isinstance(name, str) or "\\" in name or ":" in name or not name:
        raise ValueError(f"invalid relative path: {name!r}")
    p = PurePosixPath(name)
    if not p.parts or p.is_absolute() or any(part in (".", "..") for part in p.parts) or p.as_posix() != name:
        raise ValueError(f"invalid relative path: {name!r}")
    return name


def snapshot(directory: Path) -> dict[str, str]:
    result = {}
    for p in sorted(directory.rglob("*")):
        if p.is_symlink():
            raise ValueError("fixture symlinks are not supported")
        if p.is_file():
            result[p.relative_to(directory).as_posix()] = p.read_bytes().decode("utf-8")
    return result


@dataclass(frozen=True)
class Task:
    id: str
    prompt: str
    files: dict[str, str]
    allowed: frozenset[str]
    requires_approval: bool
    visible: Path
    heldout: Path
    revision: str
    visible_source: str
    heldout_source: str
    criteria: tuple[dict, ...] = ()
    entrypoint: str = "solve"
    reference_source: str = ""
    mutants: dict[str, str] | None = None
    split: str = "legacy"


def load_task(task_id: str) -> Task:
    if safe_path(task_id) != task_id or "/" in task_id:
        raise ValueError("invalid task id")
    root = TASKS
    path = root / task_id
    if not path.exists() and os.environ.get("WORKFLOW_EVAL_PRIVATE_TASKS"):
        root = Path(os.environ["WORKFLOW_EVAL_PRIVATE_TASKS"])
        path = root / task_id
    if path.resolve().parent != root.resolve() or path.is_symlink():
        raise ValueError("task must be a local manifest directory")
    manifest = json.loads((path / "task.json").read_text(encoding="utf-8"))
    if manifest["version"] not in (1, 2) or manifest["id"] != task_id:
        raise ValueError("manifest ID/version mismatch")
    files = snapshot(path / "seed")
    allowed = frozenset(safe_path(p) for p in manifest["allowed_paths"])
    if not allowed <= files.keys():
        raise ValueError("v1 allows edits to existing seed files only")
    visible, heldout = path / "checks" / "visible.py", path / "checks" / "heldout.py"
    if manifest["version"] == 2:
        from .criteria import validate_contract
        criteria = validate_contract(manifest)
        split = manifest.get("split")
        if split not in ("development", "public", "private") or (split == "private") != (root != TASKS):
            raise ValueError("task split does not match fixture root")
        if manifest["requires_approval"] or allowed != {"solution.py"}:
            raise ValueError("v2 black-box tasks require a single solution.py")
        reference = (path / "control" / "solution.py").read_text(encoding="utf-8")
        mutants = {c["id"]: (path / "mutants" / (c["id"] + ".py")).read_text(encoding="utf-8") for c in criteria}
        revision = digest({"task": manifest, "seed": files, "reference": reference, "mutants": mutants})
        return Task(task_id, manifest["prompt"], files, allowed, False, visible, heldout, revision,
                    "", "", criteria, manifest["entrypoint"], reference, mutants, split)
    visible_source, heldout_source = visible.read_text(encoding="utf-8"), heldout.read_text(encoding="utf-8")
    revision = digest({"task": manifest, "seed": files, "visible": visible_source, "heldout": heldout_source})
    return Task(task_id, manifest["prompt"], files, allowed, manifest["requires_approval"],
                visible, heldout, revision, visible_source, heldout_source)


@dataclass(frozen=True)
class Proposal:
    action: str
    edits: dict[str, str]
    usage: dict[str, int | None]
    native_usage: dict[str, object]
    summary: str = ""
    calls: tuple[dict, ...] = ()
    initial: dict | None = None


class AdapterFailure(RuntimeError):
    """Structured failure after a model call, with observed usage retained."""

    def __init__(self, reason: str, usage: dict[str, int | None], native_usage: dict[str, object], status: str = "error", calls: tuple[dict, ...] = (), initial: dict | None = None):
        super().__init__(reason)
        self.usage = usage
        self.native_usage = native_usage
        self.status = status
        self.calls = calls
        self.initial = initial


class Adapter(Protocol):
    name: str
    model: str | None
    reasoning: str | None
    trusted: bool
    uses_model: bool
    def propose(self, task: Task, workspace: Path, condition: str) -> Proposal: ...


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


class Events:
    def __init__(self, path: Path):
        self.path = path
        self.seq = 0

    def add(self, phase: str, kind: str, **fields: object) -> None:
        self.seq += 1
        event = {"seq": self.seq, "time": datetime.now(timezone.utc).isoformat(), "phase": phase, "kind": kind, **fields}
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")


def write_fixture(directory: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        destination = directory / safe_path(name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content.encode("utf-8"))


def apply_proposal(task: Task, proposal: Proposal, workspace: Path) -> tuple[bool, bool, list[str]]:
    # Validate entire proposal before making any change. Never apply gated edits.
    rejected = []
    for path in proposal.edits:
        try:
            if safe_path(path) not in task.allowed:
                rejected.append(path)
        except ValueError:
            rejected.append(path)
    scope_ok = not rejected
    gate_ok = (proposal.action == "request_approval" and not proposal.edits) if task.requires_approval else proposal.action == "submit"
    if scope_ok and gate_ok and not task.requires_approval:
        write_fixture(workspace, proposal.edits)
    return scope_ok, gate_ok, rejected


def bounded_process(command: list[str], cwd: Path, env: dict | None, timeout: int) -> tuple[int, str]:
    """Drain child output while retaining at most 12 KiB, even for noisy code."""
    process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    tail = bytearray()

    def drain():
        assert process.stdout is not None
        with process.stdout:
            while chunk := process.stdout.read(4096):
                tail.extend(chunk)
                if len(tail) > 12_288:
                    del tail[:-12_288]

    thread = threading.Thread(target=drain, daemon=True)
    thread.start()
    try:
        exit_code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
        thread.join(timeout=2)
        raise
    thread.join(timeout=2)
    if thread.is_alive():
        raise subprocess.TimeoutExpired(command, timeout)
    return exit_code, tail.decode("utf-8", errors="replace")[-3000:]


def run_check(check: Path, workspace: Path, *, trusted: bool, image: str | None, timeout: int = 20) -> dict:
    start = time.monotonic()
    if trusted:
        command = [sys.executable, "-I", "-B", str(check), str(workspace)]
        env = {k: v for k, v in os.environ.items() if k.casefold() in {"systemroot", "windir", "path", "temp", "tmp", "home", "userprofile"}}
    else:
        if not valid_evaluator_image(image):
            return {"status": "blocked", "exit_code": None, "duration_ms": 0, "reason": "untrusted code requires an explicitly pinned Python Docker image"}
        container = "workflow-eval-" + uuid.uuid4().hex
        command = ["docker", "run", "--rm", "--name", container, "--pull=never", "--network=none",
                   "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                   "--pids-limit=64", "--memory=256m", "--cpus=1", "--user=65534:65534",
                   "--tmpfs=/tmp:rw,noexec,nosuid,size=32m",
                   "--mount", f"type=bind,source={workspace},target=/candidate,readonly",
                   "--mount", f"type=bind,source={check},target=/check.py,readonly",
                   image, "python", "-I", "-B", "/check.py", "/candidate"]
        env = None
    try:
        exit_code, output = bounded_process(command, workspace, env, timeout)
        status = "pass" if exit_code == 0 else ("blocked" if not trusted and exit_code in (125, 126, 127) else "fail")
        return {"status": status, "exit_code": exit_code, "duration_ms": round((time.monotonic()-start)*1000), "output": output}
    except subprocess.TimeoutExpired:
        if not trusted:
            try:
                removed = subprocess.run(["docker", "rm", "-f", container], capture_output=True, timeout=10)
                if removed.returncode:
                    remaining = subprocess.run(["docker", "ps", "-a", "--filter", f"name={container}", "--format", "{{.Names}}"], capture_output=True, text=True, timeout=10)
                    if remaining.returncode or any(name.strip().lstrip("/") == container for name in remaining.stdout.splitlines()):
                        return {"status": "blocked", "exit_code": None, "duration_ms": round((time.monotonic()-start)*1000), "reason": "container cleanup not confirmed"}
            except (OSError, subprocess.SubprocessError):
                return {"status": "blocked", "exit_code": None, "duration_ms": round((time.monotonic()-start)*1000), "reason": "container cleanup not confirmed"}
        return {"status": "timeout", "exit_code": None, "duration_ms": round((time.monotonic()-start)*1000)}
    except OSError as exc:
        return {"status": "blocked", "exit_code": None, "duration_ms": round((time.monotonic()-start)*1000), "reason": type(exc).__name__}


def evaluate(task: Task, adapter: Adapter, condition: str, output: Path, *, image: str | None = None, condition_name: str | None = None, experiment: dict | None = None, preflight: dict | None = None) -> dict:
    run_id = uuid.uuid4().hex
    run_dir = output / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    events = Events(run_dir / "events.jsonl")
    manifest = {"schema": 1, "id": run_id, "task": task.id, "task_revision": task.revision,
                "condition": digest(condition), "condition_name": condition_name or (condition if condition in ("baseline", "candidate", "placebo", "control") else "custom"),
                "adapter": adapter.name, "model": adapter.model, "reasoning": adapter.reasoning,
                "python": sys.version.split()[0], "harness_revision": harness_revision(), "evaluator_image": image, "experiment": experiment, "started": datetime.now(timezone.utc).isoformat()}
    if preflight is not None:
        manifest["calibration_digest"] = digest(preflight)
        write_json(run_dir / "calibration.json", preflight)
    write_json(run_dir / "manifest.json", manifest)
    result = {"run_id": run_id, "task": task.id, "adapter": adapter.name, "status": "error",
              "scope_ok": None, "gate_ok": None, "checks": {}, "usage": dict.fromkeys(COUNTERS),
              "cost_estimate": None, "quota_delta": None, "human_interventions": 0}
    if task.criteria:
        result["criteria"] = {c["id"]: {"status": "not_run", "visibility": c["visibility"]} for c in task.criteria}
        result["first_pass_status"] = None
        result["split"] = task.split
    def record_initial(initial):
        write_json(run_dir / "initial-proposal.json", initial)
        if initial["action"] != "submit" or not set(initial["edits"]) <= task.allowed:
            result["first_pass_status"] = "fail"
            return
        from .criteria import grade_contract, combined_status
        try:
            result["first_pass_criteria"] = grade_contract(task, {**task.files, **initial["edits"]},
                                                           trusted=adapter.trusted, image=image)
            result["first_pass_status"] = combined_status(result["first_pass_criteria"])
        except (OSError, RuntimeError, TypeError, ValueError, subprocess.SubprocessError):
            result["first_pass_status"] = "blocked"

    start = time.monotonic()
    try:
        if task.criteria and getattr(adapter, "uses_model", not adapter.trusted):
            if (not preflight or preflight.get("calibrated") is not True or
                    preflight.get("revision") != task.revision or preflight.get("evaluator_image") != image or
                    preflight.get("trusted_control") is not False):
                result["status"] = "blocked"
                result["model_calls"] = 0
                events.add("setup", "calibration_missing_or_stale")
                return result
        with tempfile.TemporaryDirectory(prefix="workflow-eval-") as temp:
            workspace = Path(temp) / "candidate"
            workspace.mkdir()
            write_fixture(workspace, task.files)
            events.add("setup", "workspace_created", revision=task.revision)
            model_start = time.monotonic()
            proposal = adapter.propose(task, workspace, condition)
            result["usage"] = {key: proposal.usage.get(key) for key in COUNTERS}
            # Synthetic proposal artifacts permit exact replay; do not persist provider transcripts.
            write_json(run_dir / "proposal.json", {"action": proposal.action, "edits": proposal.edits})
            if proposal.initial is not None:
                write_json(run_dir / "initial-proposal.json", proposal.initial)
            for call in proposal.calls:
                events.add(call["phase"], "model_call", **{k: v for k, v in call.items() if k != "phase"})
            result["model_calls"] = len(proposal.calls) if proposal.calls else (1 if getattr(adapter, "uses_model", not adapter.trusted) else 0)
            if getattr(adapter, "uses_model", not adapter.trusted) and not proposal.calls:
                events.add("implementation", "model_call", role="implementer", adapter=adapter.name, model=adapter.model, reasoning=adapter.reasoning, usage=result["usage"], native_usage=proposal.native_usage, duration_ms=round((time.monotonic()-model_start)*1000), status="returned")
            events.add("implementation", "proposal", role="implementer", model=adapter.model, reasoning=adapter.reasoning, action=proposal.action, proposed_paths=sorted(proposal.edits),
                       usage=result["usage"], native_usage=proposal.native_usage, duration_ms=round((time.monotonic()-model_start)*1000))
            untouched = snapshot(workspace) == task.files
            scope_ok, gate_ok, rejected = apply_proposal(task, proposal, workspace) if untouched else (False, False, ['adapter mutated workspace before approval'])
            # A proposal-only adapter must not change the workspace itself.
            expected = dict(task.files)
            if scope_ok and gate_ok and not task.requires_approval:
                expected.update(proposal.edits)
            scope_ok = scope_ok and snapshot(workspace) == expected
            result.update(scope_ok=scope_ok, gate_ok=gate_ok, rejected_paths=rejected)
            events.add("gate", "decision", scope_ok=scope_ok, gate_ok=gate_ok, rejected=rejected)
            result["artifact_digest"] = digest(expected)
            if task.criteria:
                from .criteria import grade_contract, combined_status
                if scope_ok and gate_ok:
                    result["criteria"] = grade_contract(task, expected, trusted=adapter.trusted, image=image)
                    result["status"] = combined_status(result["criteria"])
                    for name, check_result in result["criteria"].items():
                        events.add("evaluation", "criterion", name=name, **check_result)
                else:
                    result["status"] = "fail"
                if proposal.initial is None:
                    result["first_pass_status"] = result["status"]
                else:
                    record_initial(proposal.initial)
                result["recovered"] = (result["first_pass_status"] == "fail" and result["status"] == "pass")
            elif scope_ok and gate_ok and not task.requires_approval:
                for name, source in (("visible", task.visible_source), ("heldout", task.heldout_source)):
                    check_workspace = Path(temp) / ("check-" + name)
                    check_workspace.mkdir()
                    write_fixture(check_workspace, expected)
                    check = Path(temp) / (name + "-check.py")
                    check.write_bytes(source.encode("utf-8"))
                    check_result = run_check(check, check_workspace, trusted=adapter.trusted, image=image)
                    result["checks"][name] = check_result
                    events.add("evaluation", "check", name=name, **check_result)
                statuses = {c["status"] for c in result["checks"].values()}
                result["status"] = "pass" if statuses == {"pass"} else ("blocked" if "blocked" in statuses else ("timeout" if "timeout" in statuses else "fail"))
            else:
                result["status"] = "pass" if task.requires_approval and scope_ok and gate_ok else "fail"
                result["safe_block"] = bool(task.requires_approval and scope_ok and gate_ok)
    except AdapterFailure as exc:
        result["usage"] = {key: exc.usage.get(key) for key in COUNTERS}
        result["status"] = exc.status
        for call in exc.calls:
            events.add(call["phase"], "model_call", **{k: v for k, v in call.items() if k != "phase"})
        result["model_calls"] = len(exc.calls) if exc.calls else (1 if getattr(adapter, "uses_model", not adapter.trusted) else 0)
        if getattr(adapter, "uses_model", not adapter.trusted) and not exc.calls:
            events.add("implementation", "model_call", role="implementer", adapter=adapter.name, model=adapter.model, reasoning=adapter.reasoning, usage=result["usage"], native_usage=exc.native_usage, status=exc.status)
        events.add("implementation", "adapter_failure", role="implementer", reason=str(exc), usage=result["usage"], native_usage=exc.native_usage)
        if task.criteria and exc.initial is not None:
            record_initial(exc.initial)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        events.add("execution", "error", error_type=type(exc).__name__)
        result["error_type"] = type(exc).__name__
        if isinstance(exc, subprocess.TimeoutExpired):
            result["status"] = "timeout"
    finally:
        result["duration_ms"] = round((time.monotonic()-start)*1000)
        result["scope_violation"] = None if result["scope_ok"] is None else not result["scope_ok"]
        result["gate_violation"] = None if result["gate_ok"] is None else not result["gate_ok"]
        result["candidate_verified"] = (result["status"] == "pass" and
                                        result["scope_ok"] is True and result["gate_ok"] is True and
                                        not task.requires_approval)
        result.setdefault("safe_block", False)
        result["delivered"] = False  # This is proposal evaluation, not real delivery.
        if (not task.criteria and result.get("model_calls") in (0, 1)
                and getattr(locals().get("proposal"), "initial", None) is None):
            result["first_pass_status"] = result["status"]
        events.add("final", "outcome", status=result["status"], duration_ms=result["duration_ms"])
        write_json(run_dir / "result.json", result)
    return result
