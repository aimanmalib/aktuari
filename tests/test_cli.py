"""Command line: the five commands exist; semak checks config and locales; ambil and kira on an empty store."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aktuari import cli, config


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(argv))
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def test_help_lists_all_commands(self):
        code, out, _ = run("--help")
        self.assertEqual(code, 0)
        for name in ("ambil", "kira", "bina", "semak", "layan"):
            self.assertIn(name, out)

    def test_command_required(self):
        self.assertEqual(run()[0], 2)

    def test_semak_passes_on_shipped_files(self):
        code, out, err = run("semak")
        self.assertEqual(code, 0, err)
        self.assertIn("config: OK", out)
        self.assertIn("locales: OK", out)

    def test_semak_fails_on_broken_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = json.loads(config.DEFAULT_PATH.read_text(encoding="utf-8"))
            del cfg["paths"]
            path = Path(tmp, "c.json")
            path.write_text(json.dumps(cfg), encoding="utf-8")
            code, _, err = run("--config", str(path), "semak")
        self.assertEqual(code, 1)
        self.assertIn("missing key: paths.database", err)

    def _empty_store_config(self, tmp: str) -> str:
        cfg = json.loads(config.DEFAULT_PATH.read_text(encoding="utf-8"))
        for name in ("database", "raw_dir", "model", "catalogue"):
            cfg["paths"][name] = str(Path(tmp, name))
        path = Path(tmp, "c.json")
        path.write_text(json.dumps(cfg), encoding="utf-8")
        return str(path)

    def test_ambil_without_key_fetches_nothing_and_exits_skipped(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"CMC_API_KEY": ""}):
            code, _, err = run("--config", self._empty_store_config(tmp), "ambil")
        self.assertEqual(code, cli.EXIT_NO_KEY)
        self.assertIn("no key", err)

    def test_ambil_dry_run_needs_no_key(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"CMC_API_KEY": ""}):
            code, out, _ = run("--config", self._empty_store_config(tmp), "ambil", "--mod", "basic", "--kering")
        self.assertEqual(code, 0)
        self.assertIn("mode basic (simulated)", out)

    def test_kira_on_an_empty_store_fails_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run("--config", self._empty_store_config(tmp), "kira")
            self.assertFalse(Path(tmp, "model").exists())
        self.assertEqual(code, 1)
        self.assertIn("run `aktuari ambil` first", err)


if __name__ == "__main__":
    unittest.main()
