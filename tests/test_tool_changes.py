"""Mid-conversation tool changes and cache TTL. No network: the client is fake.

Run from the repo root:  python3 -m unittest discover tests
"""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import graft


class FakeStream:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def __iter__(self): return iter(())
    def get_final_message(self):
        return SimpleNamespace(
            content=[{"type": "thinking", "thinking": "", "signature": "sig"},
                     {"type": "text", "text": "ok"}],
            stop_reason="end_turn",
            usage=SimpleNamespace(input_tokens=1, output_tokens=1))


class FakeClient:
    def __init__(self):
        self.requests, self.fail, self.messages = [], False, self
    def stream(self, **kwargs):
        self.requests.append(copy.deepcopy(kwargs))
        if self.fail:
            raise RuntimeError("simulated API error")
        return FakeStream()


class ToolChangeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        original = graft.CONVERSATIONS_DIR
        self.addCleanup(setattr, graft, "CONVERSATIONS_DIR", original)
        graft.CONVERSATIONS_DIR = Path(tmp.name)
        self.dir = tmp.name
        self.s = self.session("claude-opus-5-6")

    def session(self, model):
        s = graft.GraftSession({"default_model": model, "thinking_mode": "adaptive"})
        s.client = FakeClient()
        self.quiet(s.new_conversation)
        self.quiet(s.handle_command, f"/tools {self.dir}")
        return s

    def quiet(self, fn, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return fn(*args)

    def cmd(self, line): self.quiet(self.s.handle_command, line)
    def send(self, text="hi"):
        self.quiet(self.s.send_message, text)
        return self.s.client.requests[-1]
    def active(self):
        c = self.s.conversation
        return set(graft.replay_tools(c.base_tools, c.messages))

    def assert_append_only(self):
        """Each request must keep `tools` and extend the previous messages."""
        def strip(msgs):
            msgs = copy.deepcopy(msgs)
            for m in msgs:
                if isinstance(m["content"], str):  # shorthand for one text block
                    m["content"] = [{"type": "text", "text": m["content"]}]
                for b in m["content"]:
                    b.pop("cache_control", None)
            return msgs
        reqs = self.s.client.requests
        for a, b in zip(reqs, reqs[1:]):
            self.assertEqual(a.get("tools"), b.get("tools"))
            before = strip(a["messages"])
            self.assertEqual(before, strip(b["messages"])[:len(before)])

    def test_web_on_then_off_is_append_only(self):
        self.assertNotIn("extra_headers", self.send())
        self.cmd("/web on")
        r = self.send()
        self.assertEqual([m["role"] for m in r["messages"]], ["user", "assistant", "user", "system"])
        self.assertEqual(r["extra_headers"], {"anthropic-beta": graft.INLINE_TOOLS_BETA})
        self.assertIn("web_search", self.active())
        self.send()
        self.assertEqual(sum(m["role"] == "system" for m in self.s.conversation.messages), 1)
        self.cmd("/web off")
        self.send()
        self.assertNotIn("web_search", self.active())
        self.assert_append_only()

    def test_failed_send_rolls_back_and_retries(self):
        self.send()
        before = copy.deepcopy(self.s.conversation.messages)
        self.cmd("/web on")
        self.s.client.fail = True
        self.send()
        self.assertEqual(self.s.conversation.messages, before)
        self.s.client.fail = False
        self.assertEqual(self.send()["messages"][-1]["role"], "system")

    def test_tools_set_before_first_message_go_in_tools(self):
        self.cmd("/web on")
        r = self.send()
        self.assertIn("web_search", [t["name"] for t in r["tools"]])
        self.assertNotIn("extra_headers", r)

    def test_save_load_and_older_files(self):
        self.send()
        self.cmd("/save t")
        path = Path(self.dir) / "t.json"
        data = json.loads(path.read_text())
        self.assertTrue(data["base_tools"])
        del data["base_tools"]  # as saved by an older graft
        path.write_text(json.dumps(data))
        self.cmd("/load t")
        self.cmd("/web on")
        self.assertEqual(self.send()["messages"][-1]["role"], "system")
        self.assert_append_only()

    def test_older_model_edits_tools_directly(self):
        self.s = self.session("claude-opus-4-6")
        self.send()
        self.cmd("/web on")
        r = self.send()
        self.assertIn("web_search", [t["name"] for t in r["tools"]])
        self.assertNotIn("system", [m["role"] for m in r["messages"]])

    def test_switching_to_older_model_drops_tool_messages(self):
        self.send(); self.cmd("/web on"); self.send()
        self.cmd("/model claude-opus-4-6")
        r = self.send()
        self.assertNotIn("system", [m["role"] for m in r["messages"]])
        self.assertIn("web_search", [t["name"] for t in r["tools"]])

    def test_model_support(self):
        for m in ("claude-opus-5-6", "claude-opus-4-8", "claude-fable-5-2",
                  "claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-6"):
            self.assertTrue(graft.supports_tool_changes(m), m)
        for m in ("claude-opus-4-7", "claude-sonnet-5", "claude-sonnet-5-20260630",
                  "claude-opus-4-5-20251101", "claude-haiku-4-5-20251001", "claude-3-opus-20240229"):
            self.assertFalse(graft.supports_tool_changes(m), m)

    def test_cache_1h_ttl_is_a_string(self):
        self.cmd("/cache 1h")
        self.send(); r = self.send()
        marks = [b["cache_control"] for m in r["messages"] for b in m["content"] if "cache_control" in b]
        self.assertEqual(marks, [{"type": "ephemeral", "ttl": "1h"}])


if __name__ == "__main__":
    unittest.main()
