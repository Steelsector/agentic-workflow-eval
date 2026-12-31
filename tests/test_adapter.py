import json
import unittest
from workflow_eval.codex_adapter import parse_response, make_prompt
from workflow_eval.core import load_task

def events(action="submit", edits=None, tool=False):
    data = [{"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps({"action": action, "edits": edits or [], "summary": "done"})}},
            {"type": "turn.completed", "usage": {"input_tokens": 40, "cached_input_tokens": 0, "output_tokens": 10}}]
    if tool:
        data.insert(0, {"type": "item.completed", "item": {"type": "command_execution"}})
    return "\n".join(map(json.dumps, data))

class AdapterTests(unittest.TestCase):
    def test_usage_and_final(self):
        proposal, meta = parse_response(events(edits=[{"path": "retry.py", "content": "pass"}]))
        self.assertEqual(proposal["edits"], {"retry.py": "pass"})
        self.assertEqual(meta["usage"]["cached_input_tokens"], 0)
        self.assertEqual(meta["tool_calls"], 0)
        self.assertNotIn("reasoning_tokens", meta["usage"])

    def test_duplicate_entries_rejected(self):
        edit = {"path": "a", "content": "b"}
        with self.assertRaises(ValueError):
            parse_response(events(edits=[edit, edit]))

    def test_tool_use_rejected(self):
        with self.assertRaises(ValueError):
            parse_response(events(tool=True))

    def test_incomplete_stream_rejected(self):
        with self.assertRaises(ValueError):
            parse_response('{"type":"turn.started"}')

    def test_prompt_has_no_heldout_or_control(self):
        task = load_task("retry-budget")
        prompt = make_prompt(task, "custom skill")
        self.assertIn("custom skill", prompt)
        self.assertIn(task.files["retry.py"].splitlines()[0], prompt)
        self.assertNotIn("must preserve final error", prompt)
        self.assertNotIn("heldout.py", prompt)
