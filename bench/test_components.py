#!/usr/bin/env python3
"""Unit tests for wraiter components, agents, and link target parsing (no model calls)."""
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import agents  # noqa: E402
import link_targets  # noqa: E402
import pipe  # noqa: E402
from components import limit, propose, read, reread, rounds, select  # noqa: E402


class TestAgents(unittest.TestCase):
    def test_detect_agy(self):
        with mock.patch.dict(os.environ, {"ANTIGRAVITY_AGENT": "1"}, clear=True):
            self.assertEqual(agents.detect(), "agy")
            self.assertEqual(agents.resolve("auto", None), ("agy", "gemini-4-neon-high"))
            self.assertEqual(agents.resolve("other", None), ("claude", "claude-opus-5-5"))

    def test_resolve_agy_tiers(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(agents.resolve("agy", "low"), ("agy", "gemini-4-hydrogen-high"))
            self.assertEqual(agents.resolve("agy", "medium"), ("agy", "gemini-4-carbon-high"))
            self.assertEqual(agents.resolve("agy", "high"), ("agy", "gemini-4-neon-high"))
        with mock.patch.dict(os.environ, {"WRAITER_MAX_MODEL": "max"}, clear=True):
            self.assertEqual(agents.resolve("agy", "max"), ("agy", "gemini-4-neon-xhigh"))

    def test_agy_model_effort_alignment(self):
        self.assertEqual(agents._agy_model_effort("gemini-4-neon-high", "medium"),
                         ("gemini-4-neon-medium", "medium"))
        self.assertEqual(agents._agy_model_effort("gemini-4-neon-high", "max"),
                         ("gemini-4-neon-xhigh", "xhigh"))
        self.assertEqual(agents._agy_model_effort("gemini-4-carbon-high", "xhigh"),
                         ("gemini-4-carbon-high", "high"))


class TestLinkTargets(unittest.TestCase):
    def test_root_relative_blob_regex(self):
        cases = [
            "../blob/abcdef1/foo/bar.nim#L12",
            "/owner/repo/blob/abcdef1234567/foo/bar.nim#L12-L20",
            "https://github.com/owner/repo/blob/abcdef1234567/foo/bar.nim#L5",
        ]
        for url in cases:
            m = link_targets.BLOB.search(url)
            self.assertIsNotNone(m, url)
            self.assertEqual(m.group(2), "foo/bar.nim")


class TestSelect(unittest.TestCase):
    def _record(self, kind="paragraph", section="Description", blocking=True):
        stumbles = [{"severity": "blocks" if blocking else "slows", "phrase": "x", "question": "?"}]
        return {
            "kind": kind,
            "place": {"n": 1, "section": section},
            "text": "hello",
            "reading": {"result": {"sentences": [{"stumbles": stumbles}]}},
        }

    def test_skip_kinds_and_sections(self):
        r_title = select.one(self._record(kind="title", section=""), {}, [], skip_kinds=("title",))
        self.assertNotIn("selected", r_title)

        r_changes = select.one(self._record(section="Changes"), {}, [], skip_sections=("changes",))
        self.assertNotIn("selected", r_changes)

        r_desc = select.one(self._record(section="Description"), {}, [],
                            skip_kinds=("title",), skip_sections=("Changes",))
        self.assertTrue(r_desc.get("selected"))


class TestLimitAndRounds(unittest.TestCase):
    def _base_record(self, text="hello [a](/o/r/blob/abcdef1/x.nim#L1)"):
        return {
            "kind": "paragraph",
            "place": {"n": 1, "section": "Description"},
            "text": text,
            "selected": True,
            "reading": {
                "where": "paragraph 1 (section Description)",
                "state_before": {"terms": {}, "facts": [], "open": [], "answered": []},
                "result": {"sentences": [{"stumbles": [{"severity": "blocks", "phrase": "a", "question": "?"}]}]},
            },
        }

    def test_unchanged_stops_without_reread(self):
        r = self._base_record()
        calls = {"propose": 0, "reread": 0}

        def fake_propose(rec, state, doc):
            calls["propose"] += 1
            rec["proposal"] = {"block": rec["text"], "changes": ["none"], "stumbles": []}
            return rec

        def fake_reread(rec, state, doc):
            if rec.get("limited") or rec.get("unchanged"):
                return rec
            calls["reread"] += 1
            return rec

        with mock.patch.dict(os.environ, {"WRAITER_ROUNDS": "3"}, clear=False):
            rounds.one(r, {}, [r], [fake_propose, limit.one, fake_reread])
        self.assertEqual(calls["propose"], 1)
        self.assertEqual(calls["reread"], 0)
        self.assertTrue(r.get("unchanged"))

    def test_limit_rejection_retries_with_feedback(self):
        r = self._base_record()
        seen_feedback = []

        def fake_propose(rec, state, doc):
            seen_feedback.append(rec.get("limit_feedback"))
            if len(seen_feedback) == 1:
                # Break the link target on round 0
                rec["proposal"] = {"block": "hello [a](/o/r/blob/abcdef1/y.nim#L1)", "changes": ["bad"], "stumbles": []}
            else:
                # Fix it on round 1 after receiving feedback
                rec["proposal"] = {"block": "clear [a](/o/r/blob/abcdef1/x.nim#L1)", "changes": ["ok"], "stumbles": []}
            return rec

        def fake_reread(rec, state, doc):
            if rec.get("limited") or rec.get("unchanged"):
                return rec
            rec["current"] = rec["proposal"]["block"]
            rec["reading"]["result"] = {"sentences": [{"stumbles": []}]}
            return rec

        with mock.patch.dict(os.environ, {"WRAITER_ROUNDS": "2"}, clear=False):
            rounds.one(r, {}, [r], [fake_propose, limit.one, fake_reread])
        self.assertEqual(seen_feedback[0], None)
        self.assertIn("changed a link target", seen_feedback[1])
        self.assertEqual(r["current"], "clear [a](/o/r/blob/abcdef1/x.nim#L1)")

    def test_forbid_regex_ignores_link_targets(self):
        r = self._base_record("see [item](/o/r/blob/abcdef1/x.nim#L1)")
        r["proposal"] = {"block": "see [item](/o/r/blob/abcdef1/x.nim#L1) now", "changes": [], "stumbles": []}
        with mock.patch.dict(os.environ, {"WRAITER_FORBID_REGEX": r"[:;]|#[0-9]"}, clear=False):
            limit.one(r, {}, [r])
            self.assertNotIn("limited", r)
            r["proposal"]["block"] = "see: [item](/o/r/blob/abcdef1/x.nim#L1)"
            limit.one(r, {}, [r])
            self.assertIn("forbidden pattern", r["limited"])

    def test_growth_limit(self):
        r = self._base_record("short block")
        r["proposal"] = {"block": "x" * 50, "changes": [], "stumbles": []}
        with mock.patch.dict(os.environ, {"WRAITER_MAX_GROWTH": "1.5"}, clear=False):
            limit.one(r, {}, [r])
            self.assertIn("limit 1.5x", r["limited"])


class TestPipeAndReadBefore(unittest.TestCase):
    def test_role_effort_override(self):
        captured = {}

        def fake_ask(system, prompt, model, effort, wd, agent):
            captured["effort"] = effort
            return {}

        with tempfile.TemporaryDirectory() as tmp:
            pipe.workdir.cache_clear()
            with mock.patch.dict(os.environ, {
                "TMPDIR": tmp, "WRAITER_AGENT": "agy",
                "WRAITER_EFFORT": "high", "WRAITER_WRITER_EFFORT": "medium",
            }, clear=True):
                with mock.patch.object(pipe, "ask_agent", side_effect=fake_ask):
                    pipe.ask("sys", "pr", "writer")
                    self.assertEqual(captured["effort"], "medium")
                    pipe.ask("sys", "pr", "reader")
                    self.assertEqual(captured["effort"], "high")
            pipe.workdir.cache_clear()

    def test_prior_view(self):
        self.assertEqual(read.prior_view(()), "")
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write("Glossary: lightpush sends messages.")
            path = f.name
        try:
            view = read.prior_view((path,))
            self.assertIn("Glossary: lightpush sends messages.", view)
            self.assertIn("Texts the reader already read", view)
        finally:
            os.unlink(path)

    def test_style_loader(self):
        self.assertEqual(propose._load_style(""), "")
        self.assertIn("No colons", propose._load_style("No colons"))


if __name__ == "__main__":
    unittest.main()
