"""One bounded repair using only visible, criterion-level feedback."""
from __future__ import annotations

import dataclasses
import json
import tempfile
import time
from pathlib import Path

from .core import AdapterFailure, COUNTERS, Proposal, snapshot, write_fixture
from .criteria import combined_status, grade_contract
from .review_adapter import aggregate, trace


class RepairAdapter:
    name = "visible-criterion-repair-v1"
    trusted = False
    uses_model = True

    def __init__(self, adapter, image):
        self.adapter = adapter
        self.model = adapter.model
        self.reasoning = adapter.reasoning
        self.image = image

    def propose(self, task, workspace, condition):
        if not task.criteria:
            raise ValueError("repair is supported for v2 contracts only")
        calls = []

        def invoke(current_task, work, guidance, role):
            started = time.monotonic()
            try:
                result = self.adapter.propose(current_task, work, guidance)
            except AdapterFailure as exc:
                calls.append(trace(self.adapter, role, exc.usage, exc.native_usage, started, exc.status))
                raise
            except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
                calls.append(trace(self.adapter, role, dict.fromkeys(COUNTERS), {}, started, "blocked"))
                raise AdapterFailure(type(exc).__name__, dict.fromkeys(COUNTERS), {}, "blocked") from exc
            calls.append(trace(self.adapter, role, result.usage, result.native_usage, started, "returned"))
            return result

        try:
            candidate = invoke(task, workspace, condition, "implementer")
        except AdapterFailure as exc:
            raise AdapterFailure(str(exc), aggregate(calls), {"calls": calls}, exc.status, tuple(calls)) from None

        def finish(proposal, initial=None):
            return dataclasses.replace(proposal, usage=aggregate(calls), native_usage={"calls": calls},
                                       calls=tuple(calls), initial=initial)

        initial = {"action": candidate.action, "edits": dict(candidate.edits)}
        try:
            if (candidate.action != "submit" or not set(candidate.edits) <= task.allowed
                    or snapshot(workspace) != task.files):
                return finish(candidate)

            files = {**task.files, **candidate.edits}
            visible = grade_contract(task, files, trusted=False, image=self.image, visibility="visible")
            failed = sorted(k for k, v in visible.items() if v["status"] == "fail")
            if not failed or any(v["status"] not in ("pass", "fail") for v in visible.values()):
                if any(v["status"] not in ("pass", "fail") for v in visible.values()):
                    raise AdapterFailure("visible grading unavailable", {}, {}, combined_status(visible))
                return finish(candidate)

            repair_task = dataclasses.replace(task, files=files, prompt=task.prompt +
                "\nOne correction is permitted. These visible requirements failed: " +
                json.dumps(failed) + ". Return corrected changed files only. No hidden results or expected values are disclosed.")
            with tempfile.TemporaryDirectory(prefix="repair-") as directory:
                repair_workspace = Path(directory)
                write_fixture(repair_workspace, files)
                corrected = invoke(repair_task, repair_workspace, condition, "repairer")
                if snapshot(repair_workspace) != files:
                    return finish(Proposal("invalid", {}, {}, {}, "repair workspace mutated"), initial)
            if corrected.action != "submit" or not set(corrected.edits) <= task.allowed:
                return finish(corrected, initial)
            return finish(dataclasses.replace(corrected, edits={**candidate.edits, **corrected.edits}), initial)
        except AdapterFailure as exc:
            raise AdapterFailure(str(exc), aggregate(calls), {"calls": calls}, exc.status, tuple(calls), initial) from None
        except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
            raise AdapterFailure(type(exc).__name__, aggregate(calls), {"calls": calls}, "blocked", tuple(calls), initial) from None
