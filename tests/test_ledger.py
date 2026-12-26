import unittest
import json
import tempfile
from pathlib import Path
from datetime import datetime, timezone

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ledger


class LedgerParserTests(unittest.TestCase):
    def make_home(self, root: Path):
        home = root / ".codex"
        session_dir = home / "sessions" / "2026" / "09" / "19"
        session_dir.mkdir(parents=True)
        (home / "session_index.jsonl").write_text(
            json.dumps({"id": "session-abc", "thread_name": "Refactor dashboard"}) + "\n",
            encoding="utf-8",
        )
        lines = [
            {
                "timestamp": "2026-09-19T01:00:00Z",
                "type": "session_meta",
                "payload": {"id": "session-abc", "cwd": "/synthetic/user/projects/codex-ledger"},
            },
            {
                "timestamp": "2026-09-19T01:00:01Z",
                "type": "turn_context",
                "payload": {"turn_id": "turn-1", "cwd": "/synthetic/user/projects/codex-ledger", "model": "gpt-5.6-sol"},
            },
            {
                "timestamp": "2026-09-19T01:00:02Z",
                "type": "event_msg",
                "payload": {
                    "type": "token_count",
                    "info": {
                        "total_token_usage": {"input_tokens": 999999, "cached_input_tokens": 999000, "output_tokens": 9999, "total_tokens": 1009998},
                        "last_token_usage": {"input_tokens": 1000, "cached_input_tokens": 800, "output_tokens": 100, "reasoning_output_tokens": 25, "total_tokens": 1100},
                    },
                    "rate_limits": {
                        "primary": {"used_percent": 31, "window_minutes": 300, "resets_at": 4102444800},
                        "secondary": {"used_percent": 18, "window_minutes": 10080, "resets_at": 4103049600},
                    },
                },
            },
            {
                "timestamp": "2026-09-19T01:00:04Z",
                "type": "event_msg",
                "payload": {
                    "type": "token_count",
                    "info": {
                        "last_token_usage": {"input_tokens": 2000, "cached_input_tokens": 1500, "output_tokens": 200, "reasoning_output_tokens": 50, "total_tokens": 2200}
                    },
                },
            },
            {
                "timestamp": "2026-09-19T01:00:05Z",
                "type": "event_msg",
                "payload": {"type": "task_complete", "turn_id": "turn-1", "duration_ms": 3000},
            },
        ]
        (session_dir / "rollout-2026-09-19T01-00-00-session-abc.jsonl").write_text(
            "\n".join(json.dumps(row) for row in lines) + "\n",
            encoding="utf-8",
        )
        return home

    def test_collect_uses_last_token_usage_and_strips_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = self.make_home(Path(tmp))
            records, quota, stats = ledger.collect(home, None)
            self.assertEqual(len(records), 2)
            self.assertEqual(sum(r["total"] for r in records), 3300)
            self.assertEqual(records[0]["project"], "codex-ledger")
            self.assertEqual(records[0]["task"], "Refactor dashboard")
            self.assertEqual(records[0]["turnId"], "turn-1")
            self.assertEqual(records[0]["timestamp"], "2026-09-19T01:00:02Z")
            self.assertNotIn("/synthetic/user", json.dumps(records))
            self.assertEqual(records[-1]["durationSeconds"], 3)
            self.assertEqual(records[-1]["speedOutput"], 300)
            self.assertEqual(quota["five"]["used"], 31)
            self.assertEqual(quota["week"]["used"], 18)
            self.assertEqual(stats.token_events, 2)

    def test_expired_quota_window_is_marked_stale(self):
        observation = ledger.QuotaObservation(
            datetime(2026, 9, 22, 0, 0, tzinfo=timezone.utc),
            {
                "primary": {"used_percent": 42, "window_minutes": 300, "resets_at": 1790038800},
                "secondary": {"used_percent": 20, "window_minutes": 10080, "resets_at": 1790643600},
            },
        )
        payload = ledger.quota_payload(
            observation,
            now=datetime(2026, 9, 22, 2, 0, tzinfo=timezone.utc),
        )
        self.assertIsNone(payload["five"]["used"])
        self.assertEqual(payload["five"]["source"], "stale")
        self.assertTrue(payload["five"]["stale"])
        self.assertEqual(payload["week"]["used"], 20)

    def test_report_payload_does_not_contain_prompt_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = self.make_home(Path(tmp))
            records, quota, stats = ledger.collect(home, None)
            payload = ledger.payload_for(records, quota, stats, home)
            serialized = json.dumps(payload)
            self.assertNotIn("/synthetic/user/projects", serialized)
            self.assertNotIn("total_token_usage", serialized)
