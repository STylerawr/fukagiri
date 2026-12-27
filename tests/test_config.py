import json
import os

from helpers import HookTestCase
from fukagiri_lib import config


class ConfigTest(HookTestCase):
    def load(self):
        return config.load_config(self.project, self.env)

    def test_defaults_when_missing(self):
        cfg, warnings = self.load()
        self.assertEqual(cfg["mode"], "detect")
        self.assertEqual(cfg["target_dirs"], ["docs/reports", "docs/plans"])
        self.assertEqual(cfg["max_chars"], 80)
        self.assertTrue(cfg["trailing_spaces"])
        self.assertEqual(cfg["model"], "haiku")
        self.assertEqual(cfg["timeout_sec"], 60)
        self.assertEqual(cfg["log_retention_days"], 7)
        self.assertEqual(warnings, [])

    def test_valid_values(self):
        self.write_config({"mode": "fix", "max_chars": 60, "trailing_spaces": False,
                           "target_dirs": ["notes"], "model": "sonnet",
                           "timeout_sec": 5, "log_retention_days": 3})
        cfg, warnings = self.load()
        self.assertEqual(cfg["mode"], "fix")
        self.assertEqual(cfg["max_chars"], 60)
        self.assertFalse(cfg["trailing_spaces"])
        self.assertEqual(cfg["target_dirs"], ["notes"])
        self.assertEqual(cfg["model"], "sonnet")
        self.assertEqual(cfg["timeout_sec"], 5)
        self.assertEqual(cfg["log_retention_days"], 3)
        self.assertEqual(warnings, [])

    def test_invalid_values_fall_back_with_warning(self):
        self.write_config({"mode": "auto", "max_chars": 0, "trailing_spaces": "yes",
                           "target_dirs": "docs", "timeout_sec": -1,
                           "log_retention_days": True, "model": ""})
        cfg, warnings = self.load()
        self.assertEqual(cfg["mode"], "detect")
        self.assertEqual(cfg["max_chars"], 80)
        self.assertTrue(cfg["trailing_spaces"])
        self.assertEqual(cfg["target_dirs"], ["docs/reports", "docs/plans"])
        self.assertEqual(cfg["timeout_sec"], 60)
        self.assertEqual(cfg["log_retention_days"], 7)
        self.assertEqual(cfg["model"], "haiku")
        self.assertEqual(len(warnings), 7)

    def test_unknown_key_warns(self):
        self.write_config({"modee": "fix"})
        cfg, warnings = self.load()
        self.assertEqual(cfg["mode"], "detect")
        self.assertEqual(len(warnings), 1)

    def test_broken_json(self):
        self.write_config("{not json")
        cfg, warnings = self.load()
        self.assertEqual(cfg["mode"], "detect")
        self.assertEqual(len(warnings), 1)

    def test_not_an_object(self):
        self.write_config("[1, 2]")
        cfg, warnings = self.load()
        self.assertEqual(cfg["mode"], "detect")
        self.assertEqual(len(warnings), 1)

    def test_env_path(self):
        other = os.path.join(self.tmp, "other.json")
        with open(other, "w", encoding="utf-8") as f:
            json.dump({"mode": "fix"}, f)
        self.env["FUKAGIRI_CONFIG"] = other
        cfg, _ = self.load()
        self.assertEqual(cfg["mode"], "fix")

    def test_utf8_bom_config(self):
        path = os.path.join(self.project, ".claude", "fukagiri.json")
        with open(path, "w", encoding="utf-8-sig") as f:
            json.dump({"mode": "fix", "max_chars": 70}, f)
        cfg, warnings = self.load()
        self.assertEqual(cfg["mode"], "fix")
        self.assertEqual(cfg["max_chars"], 70)
        self.assertEqual(warnings, [])

