"""tools/freeze_groups.py: the K7 lists are written into config with a narrow edit, and only once."""

from __future__ import annotations

import json
import unittest

from aktuari import config
from tools import freeze_groups

TAGS = ["memes", "defi"]
CHAINS = [{"slug": "ethereum", "name": "Ethereum"}]


class FreezeTest(unittest.TestCase):
    def setUp(self):
        self.text = config.config_path().read_text("utf-8")
        cfg = json.loads(self.text)
        if cfg["groups"]["tags"]["frozen"]:
            # The committed config is already frozen: unfreeze a copy to exercise the edit.
            for name in ("tags", "chains"):
                old = json.dumps(cfg["groups"][name]["list"], ensure_ascii=False)
                self.text = self.text.replace('"frozen": true,', '"frozen": false,', 1).replace(old, "[]", 1)
        self.assertFalse(json.loads(self.text)["groups"]["chains"]["frozen"])

    def test_freeze_changes_only_the_two_groups(self):
        after = freeze_groups.freeze(self.text, TAGS, CHAINS)
        cfg, before = json.loads(after), json.loads(self.text)
        self.assertEqual(cfg["groups"]["tags"]["list"], TAGS)
        self.assertEqual(cfg["groups"]["chains"]["list"], CHAINS)
        self.assertTrue(cfg["groups"]["tags"]["frozen"] and cfg["groups"]["chains"]["frozen"])
        for section in before:
            if section != "groups":
                self.assertEqual(cfg[section], before[section], section)
        changed = [a for a, b in zip(after.splitlines(), self.text.splitlines(), strict=True) if a != b]
        self.assertEqual(len(changed), 4)  # frozen + list for each group; layout kept

    def test_frozen_config_is_refused(self):
        after = freeze_groups.freeze(self.text, TAGS, CHAINS)
        with self.assertRaises(freeze_groups.FreezeError):
            freeze_groups.freeze(after, TAGS, CHAINS)


if __name__ == "__main__":
    unittest.main()
