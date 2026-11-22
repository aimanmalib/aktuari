"""Config reader: the shipped file is valid, and broken shapes are reported by name. Values are not asserted."""

import copy
import json
import shutil
import tempfile
import unittest
import unittest.mock
from datetime import UTC, datetime, timedelta
from pathlib import Path

from aktuari import config


class ShippedConfigTest(unittest.TestCase):
    def test_shipped_config_loads(self):
        cfg = config.load(config.DEFAULT_PATH)
        self.assertEqual(config.validate(cfg), [])

    def test_schema_covers_every_leaf_that_code_reads(self):
        cfg = config.load(config.DEFAULT_PATH)
        for dotted in config.SCHEMA:
            config.get(cfg, dotted)  # raises KeyError when absent


class ValidateTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load(config.DEFAULT_PATH)

    def broken(self, dotted: str, value=None, delete: bool = False) -> list[str]:
        cfg = copy.deepcopy(self.cfg)
        *parents, last = dotted.split(".")
        node = cfg
        for part in parents:
            node = node[part]
        if delete:
            del node[last]
        else:
            node[last] = value
        return config.validate(cfg)

    def test_missing_key_is_named(self):
        self.assertIn("missing key: api.map.page_size", self.broken("api.map.page_size", delete=True))

    def test_wrong_type_is_named(self):
        errors = self.broken("definitions.min_n_per_curve", "100")
        self.assertTrue(any(e.startswith("definitions.min_n_per_curve: expected int") for e in errors), errors)

    def test_bool_is_not_a_number(self):
        self.assertTrue(self.broken("proof.cache_seconds", True))

    def test_timestamp_must_be_utc(self):
        errors = self.broken("refresh.basic_from", "2026-12-09T23:59:00+08:00")
        self.assertTrue(any("refresh.basic_from" in e for e in errors), errors)

    def test_default_locale_must_be_listed(self):
        self.assertIn("site.default_locale is not listed in site.locales", self.broken("site.default_locale", "fr"))

    def test_tagline_needed_for_each_locale(self):
        errors = self.broken("site.tagline", {"en": "x"})
        self.assertTrue(any(e.startswith("site.tagline has no text") for e in errors), errors)

    def test_confidence_level_range(self):
        self.assertTrue(self.broken("definitions.confidence_level", 1.5))

    def test_findings_count_order(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["findings"]["min_count"] = cfg["findings"]["max_count"] + 1
        self.assertIn("findings.min_count is greater than findings.max_count", config.validate(cfg))

    def test_non_positive_batch(self):
        self.assertIn("api.info.batch_size must be positive", self.broken("api.info.batch_size", 0))


class LoadTest(unittest.TestCase):
    def write(self, text: str) -> Path:
        tmp = tempfile.mkdtemp(prefix="aktuari-config-")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        path = Path(tmp, "aktuari.json")
        path.write_text(text, encoding="utf-8")
        return path

    def test_invalid_json(self):
        with self.assertRaisesRegex(config.ConfigError, "not valid JSON"):
            config.load(self.write("{"))

    def test_missing_file(self):
        with self.assertRaisesRegex(config.ConfigError, "cannot read"):
            config.load("/nonexistent/aktuari.json")

    def test_errors_listed_together(self):
        with self.assertRaises(config.ConfigError) as ctx:
            config.load(self.write(json.dumps({"site": {}})))
        self.assertIn("missing key: site.name", str(ctx.exception))
        self.assertIn("missing key: paths.site_dir", str(ctx.exception))

    def test_env_override(self):
        path = self.write(config.DEFAULT_PATH.read_text(encoding="utf-8"))
        with unittest.mock.patch.dict("os.environ", {config.ENV_PATH: str(path)}):
            self.assertEqual(config.config_path(), path)


class RefreshModeTest(unittest.TestCase):
    def test_switches_at_configured_time(self):
        cfg = config.load(config.DEFAULT_PATH)
        switch = config.parse_utc(cfg["refresh"]["basic_from"])
        self.assertEqual(config.refresh_mode(cfg, switch - timedelta(seconds=1)), "event")
        self.assertEqual(config.refresh_mode(cfg, switch), "basic")

    def test_parse_utc(self):
        self.assertEqual(config.parse_utc("2026-01-02T03:04:05Z"), datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC))


if __name__ == "__main__":
    unittest.main()
