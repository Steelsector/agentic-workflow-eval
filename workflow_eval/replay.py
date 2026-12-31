from __future__ import annotations

import json
from pathlib import Path

from .core import COUNTERS, Proposal, Task


class ReplayAdapter:
    """Regrade a prior proposal on the exact frozen task; no model call."""
    name = "replay-v1"
    model = None
    reasoning = None
    trusted = False
    uses_model = False

    def __init__(self, source: Path, task: Task):
        manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
        if manifest["task"] != task.id or manifest["task_revision"] != task.revision:
            raise ValueError("the task revision changed; replay refused")
        raw = json.loads((source / "proposal.json").read_text(encoding="utf-8"))
        if set(raw) != {"action", "edits"} or not isinstance(raw["edits"], dict) or not all(isinstance(k, str) and isinstance(v, str) for k,v in raw["edits"].items()):
            raise ValueError("invalid saved proposal")
        self.action = raw["action"]
        self.edits = raw["edits"]
        self.source_id = manifest["id"]

    def propose(self, task: Task, workspace: Path, condition: str) -> Proposal:
        return Proposal(self.action, self.edits, dict.fromkeys(COUNTERS), {"replayed_run": self.source_id})
