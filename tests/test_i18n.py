"""Locale parity: every locale has the same keys and no empty text."""

import json
import tempfile
import unittest
from pathlib import Path

from aktuari import config, i18n


class ParityTest(unittest.TestCase):
    def test_shipped_locales_match(self):
        cfg = config.load(config.DEFAULT_PATH)
        self.assertEqual(i18n.check(cfg["site"]["locales"]), [])

    def test_flatten(self):
        self.assertEqual(i18n.flatten({"a": {"b": "x"}, "c": "y"}), {"a.b": "x", "c": "y"})

    def test_missing_and_empty_reported(self):
        errors = i18n.parity_errors({"en": {"a": "A", "b": "B"}, "ms": {"a": " "}})
        self.assertIn("ms: missing key b", errors)
        self.assertIn("ms: empty or non-text value for a", errors)

    def test_unreadable_file_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "en.json").write_text(json.dumps({"a": "A"}), encoding="utf-8")
            Path(tmp, "ms.json").write_text("{", encoding="utf-8")
            errors = i18n.check(["en", "ms"], Path(tmp))
        self.assertTrue(errors[0].startswith("ms: cannot read locale file"), errors)


if __name__ == "__main__":
    unittest.main()
