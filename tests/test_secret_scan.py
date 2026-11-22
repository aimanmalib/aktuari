"""Sabotage test for the secret scan: a CoinMarketCap-shaped key staged in a throwaway repo must block the commit."""

import os
import shutil
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "scripts" / "hooks" / "pre-commit"
GITLEAKS = shutil.which("gitleaks")
# The CI gate sets this so a missing scanner fails instead of skipping.
REQUIRED = os.environ.get("AKTUARI_REQUIRE_GITLEAKS") == "1"


def clean_env() -> dict[str, str]:
    """Hooks export GIT_DIR and friends pointing at the real repository; never let a test inherit them."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def fake_key() -> str:
    # Built at run time so no key-shaped string is ever stored in this repository.
    return str(uuid.uuid4())


@unittest.skipUnless(GITLEAKS or REQUIRED, "gitleaks not installed")
class PreCommitHookTest(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(GITLEAKS, "gitleaks is required for the secret scan test")
        self.tmp = Path(tempfile.mkdtemp(prefix="aktuari-scan-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.git("init", "-q")
        shutil.copy(ROOT / ".gitleaks.toml", self.tmp / ".gitleaks.toml")
        shutil.copy(ROOT / ".gitignore", self.tmp / ".gitignore")
        self.git("add", ".gitleaks.toml", ".gitignore")

    def git(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=self.tmp, env=clean_env(), check=True, capture_output=True, text=True)

    def hook(self) -> subprocess.CompletedProcess:
        return subprocess.run(["bash", str(HOOK)], cwd=self.tmp, env=clean_env(), capture_output=True, text=True)

    def stage(self, name: str, text: str) -> None:
        (self.tmp / name).write_text(text, encoding="utf-8")
        self.git("add", name)

    def test_clean_change_passes(self):
        self.stage("notes.txt", "CMC_API_KEY is read from the environment.\n")
        result = self.hook()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_env_style_key_is_blocked(self):
        key = fake_key()
        self.stage("settings.env.txt", f"CMC_API_KEY={key}\n")
        result = self.hook()
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(key, result.stdout + result.stderr, "the scanner output must redact the key")

    def test_header_key_in_code_is_blocked(self):
        self.stage("client.py", f'HEADERS = {{"X-CMC_PRO_API_KEY": "{fake_key()}"}}\n')
        self.assertNotEqual(self.hook().returncode, 0)


class IgnoreRulesTest(unittest.TestCase):
    def test_env_and_raw_data_are_ignored(self):
        text = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        for pattern in (".env*", "!.env.example", "/data/"):
            self.assertIn(pattern, text)


if __name__ == "__main__":
    unittest.main()
