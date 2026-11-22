"""Command line skeleton: the five commands exist; semak checks config and locales."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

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

    def test_unbuilt_commands_say_so(self):
        for name in ("ambil", "kira", "bina", "layan"):
            code, _, err = run(name)
            self.assertEqual(code, cli.EXIT_NOT_BUILT)
            self.assertIn("not built yet", err)


if __name__ == "__main__":
    unittest.main()
