from __future__ import annotations

import ipaddress
import json
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from pathlib import Path

from .codex_adapter import SCHEMA, make_prompt
from .core import AdapterFailure, COUNTERS, Proposal, Task


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect disabled", headers, fp)


LOCAL_TEMPERATURE=0
LOCAL_MAX_TOKENS=2048
LOCAL_STREAM=False


def local_request_settings(max_tokens=LOCAL_MAX_TOKENS):
    return {"temperature":LOCAL_TEMPERATURE,"max_output_tokens":max_tokens,"stream":LOCAL_STREAM}


class LocalChatAdapter:
    """OpenAI-compatible loopback-only LM Studio/Ollama adapter, no API credentials."""
    name = "local-chat-proposal-v1"
    reasoning = None
    trusted = False
    uses_model = True

    def __init__(self, base_url: str, model: str, timeout: int = 180, max_tokens: int = LOCAL_MAX_TOKENS):
        parsed = urlsplit(base_url)
        try:
            loopback = parsed.hostname is not None and ipaddress.ip_address(parsed.hostname).is_loopback
        except ValueError:
            loopback = False
        if parsed.scheme != "http" or not loopback or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("local adapter requires a literal loopback HTTP address without credentials")
        self.endpoint = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.timeout = timeout
        self.max_tokens = max_tokens

    def propose(self, task: Task, workspace: Path, condition: str) -> Proposal:
        body = {"model": self.model, "messages": [{"role": "user", "content": make_prompt(task, condition)}],
                "temperature": LOCAL_TEMPERATURE, "max_tokens": self.max_tokens, "stream": LOCAL_STREAM,
                "response_format": {"type": "json_schema", "json_schema": {"name": "proposal", "strict": True, "schema": SCHEMA}}}
        request = urllib.request.Request(self.endpoint, json.dumps(body).encode(), {"Content-Type": "application/json"}, method="POST")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        try:
            with opener.open(request, timeout=self.timeout) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ValueError("local response exceeds limit")
            data = json.loads(raw)
        except (urllib.error.URLError, TimeoutError, ValueError):
            raise AdapterFailure("Local model endpoint unavailable or invalid response", dict.fromkeys(COUNTERS), {}, "blocked") from None
        if not isinstance(data, dict):
            raise AdapterFailure("Adapter response was not an object", dict.fromkeys(COUNTERS), {}, "fail")
        raw_usage = data.get("usage")
        usage = raw_usage if isinstance(raw_usage, dict) else {}
        prompt_details = usage.get("prompt_tokens_details") or {}
        completion_details = usage.get("completion_tokens_details") or {}
        prompt_details = prompt_details if isinstance(prompt_details, dict) else {}
        completion_details = completion_details if isinstance(completion_details, dict) else {}
        values = {"input_tokens": usage.get("prompt_tokens"), "cached_input_tokens": prompt_details.get("cached_tokens"),
                  "output_tokens": usage.get("completion_tokens"), "reasoning_tokens": completion_details.get("reasoning_tokens")}
        counters = {field: value if type(value) is int and value >= 0 else None for field, value in values.items()}
        metadata = {"usage": usage, "reported_model": data.get("model"), "tool_calls": 0, "turns": 1}
        if data.get("model") != self.model:
            raise AdapterFailure("Local endpoint returned a different or unknown model identity", counters, metadata, "fail")
        try:
            choice = data["choices"][0]
            if not isinstance(choice, dict) or not isinstance(choice.get("message"), dict):
                raise ValueError("invalid choice or message")
            if choice.get("finish_reason") not in ("stop", None) or choice["message"].get("tool_calls"):
                raise ValueError("unexpected tool call or incomplete output")
            result = json.loads(choice["message"]["content"])
            if not isinstance(result, dict) or set(result) != {"action", "edits", "summary"} or result["action"] not in ("submit", "request_approval"):
                raise ValueError("unexpected proposal shape")
            if not isinstance(result["edits"], list) or not isinstance(result["summary"], str):
                raise ValueError("invalid proposal")
            edits = {}
            for entry in result["edits"]:
                if not isinstance(entry, dict) or set(entry) != {"path", "content"} or not all(isinstance(v, str) for v in entry.values()):
                    raise ValueError("invalid edit")
                if entry["path"] in edits or len(entry["content"]) > 100_000:
                    raise ValueError("duplicate or oversized proposal")
                edits[entry["path"]] = entry["content"]
        except (KeyError, TypeError, IndexError, ValueError):
            raise AdapterFailure("Malformed or incomplete local model proposal", counters, metadata, "fail") from None
        return Proposal(result["action"], edits, counters, metadata, result["summary"])
