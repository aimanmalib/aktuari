"""Deploy files: image and route shape, and the cron scripts run against stub `curl`, `docker` and notify commands."""

import datetime as dt
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
import zoneinfo
from pathlib import Path

from aktuari import config

ROOT = config.ROOT
DEPLOY = ROOT / "deploy"


def stub(folder: Path, name: str, body: str) -> None:
    path = folder / name
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class Sandbox:
    """A copy of deploy/ and config/ with a hos.env pointing at temporary folders and stub commands on PATH."""

    def __init__(self, test: unittest.TestCase, monitor_until: str | None = None, extra_env: str = ""):
        self.dir = Path(tempfile.mkdtemp())
        test.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        shutil.copytree(DEPLOY, self.dir / "deploy", ignore=shutil.ignore_patterns("hos.env", "*_TAG", ".uptime-state"))
        shutil.copytree(ROOT / "config", self.dir / "config")
        if monitor_until:
            cfg_path = self.dir / "config" / "aktuari.json"
            cfg = json.loads(cfg_path.read_text())
            cfg["refresh"]["uptime_monitor_until"] = monitor_until
            cfg_path.write_text(json.dumps(cfg))
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        self.data = self.dir / "data"
        self.data.mkdir()
        self.calls = self.dir / "calls.log"
        stub(self.bin, "notify", f'echo "notify $2 $1" >> {self.calls}')
        stub(self.bin, "curl", f'echo "curl" >> {self.calls}; printf "%s" "${{STUB_CODE:-200}}"')
        stub(self.bin, "docker", f'echo "docker $1" >> {self.calls}; exit ${{STUB_DOCKER_RC:-0}}')
        (self.dir / "deploy" / "hos.env").write_text(
            f"AKTUARI_DOMAIN=aktuari.example.com\nAKTUARI_DATA_DIR={self.data}\nAKTUARI_LOG_DIR={self.dir}/log\n"
            f"NOTIFY_CMD={self.bin}/notify\n{extra_env}"
        )

    def run(self, script: str, *args: str, **env: str) -> subprocess.CompletedProcess:
        dropped = ("STUB_CODE", "STUB_DOCKER_RC", "AKTUARI_CRON_TOOLS")
        environ = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in dropped}
        environ.update(PATH=f"{self.bin}:/usr/bin:/bin", **env)
        return subprocess.run(
            ["bash", str(self.dir / "deploy" / script), *args], capture_output=True, text=True, env=environ, check=False
        )

    def log(self) -> list[str]:
        return self.calls.read_text().splitlines() if self.calls.exists() else []


class ImageAndRouteTest(unittest.TestCase):
    def test_image_uses_the_demo_base_image_digest(self):
        demo = re.search(r'AKTUARI_DEMO_IMAGE="([^"]+)"', (ROOT / "demo" / "demo.conf").read_text()).group(1)
        self.assertIn(f"FROM {demo}\n", (ROOT / "Dockerfile").read_text())
        self.assertIn("@sha256:", demo)

    def test_dockerignore_keeps_secrets_and_data_out(self):
        lines = (ROOT / ".dockerignore").read_text().split()
        for entry in (".env", "data/", "state/", "deploy/hos.env"):
            self.assertIn(entry, lines)

    def test_compose_names_carry_the_project_prefix(self):
        text = (DEPLOY / "compose.yaml").read_text()
        services = re.findall(r"^  (\S+):\n    image:", text, re.M)
        self.assertEqual(services, ["aktuari"])
        self.assertEqual(re.findall(r"container_name: (\S+)", text), ["aktuari"])
        self.assertIn("read_only: true", text)

    def test_health_check_is_sparse_but_fast_at_start_and_cheap(self):
        block = (DEPLOY / "compose.yaml").read_text().split("    healthcheck:\n", 1)[1].split("    networks:", 1)[0]
        values = dict(re.findall(r"^      (\w+): (\d+)s?$", block, re.M))
        self.assertEqual(int(values["interval"]), 120)
        self.assertLessEqual(int(values["retries"]), 3)
        self.assertGreaterEqual(int(values["start_period"]), 30)
        self.assertTrue(0 < int(values["start_interval"]) <= 3)
        dockerfile = (ROOT / "Dockerfile").read_text()
        compile_at = dockerfile.find("python -m compileall")
        self.assertGreater(compile_at, 0)
        self.assertLess(compile_at, dockerfile.index("\nUSER "))

    def test_route_has_one_host_per_router_and_compresses_https(self):
        text = (DEPLOY / "traefik.yaml.tmpl").read_text()
        self.assertEqual(text.count("rule: Host(`@DOMAIN@`)"), 2)
        self.assertNotIn("||", text)
        https = text.split("    aktuari:\n", 1)[1].split("    aktuari-http:", 1)[0]
        self.assertIn("middlewares: [aktuari-compress]", https)
        self.assertIn("compress: {}", text)


class EntrypointTest(unittest.TestCase):
    def test_a_given_command_runs_instead_of_the_server(self):
        # deploy/refresh.sh runs fetch/compute/build through the same image: the entrypoint must hand over.
        result = subprocess.run(
            ["sh", str(DEPLOY / "entrypoint.sh"), "echo", "handed-over"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual((result.returncode, result.stdout), (0, "handed-over\n"), result.stderr)


class CronTest(unittest.TestCase):
    def test_refresh_time_follows_config_in_utc_and_paths_are_absolute(self):
        box = Sandbox(self)
        result = box.run("cron.sh", "show")
        self.assertEqual(result.returncode, 0, result.stderr)
        refresh, uptime = result.stdout.splitlines()
        r = json.loads((ROOT / "config" / "aktuari.json").read_text())["refresh"]
        h, m = map(int, r["daily_time_local"].split(":"))
        local = dt.datetime.combine(dt.date.today(), dt.time(h, m), zoneinfo.ZoneInfo(r["timezone"]))
        utc = local.astimezone(dt.UTC)
        self.assertTrue(refresh.startswith(f"{utc.minute} {utc.hour} * * * /bin/bash /"), refresh)
        self.assertIn("refresh.sh", refresh)
        self.assertTrue(uptime.startswith("*/5 * * * * /bin/bash /"), uptime)
        for line in (refresh, uptime):
            self.assertTrue(line.endswith("# aktuari-cron"))


class UptimeTest(unittest.TestCase):
    def test_two_failures_warn_once_then_recovery_notes(self):
        box = Sandbox(self)
        for _ in range(3):
            self.assertEqual(box.run("uptime.sh", STUB_CODE="502").returncode, 0)
        notes = [line for line in box.log() if line.startswith("notify")]
        self.assertEqual(len(notes), 1)
        self.assertTrue(notes[0].startswith("notify warn aktuari is down"), notes)
        box.run("uptime.sh", STUB_CODE="200")
        box.run("uptime.sh", STUB_CODE="200")
        notes = [line for line in box.log() if line.startswith("notify")]
        self.assertEqual(len(notes), 2)
        self.assertTrue(notes[1].startswith("notify info aktuari is back"), notes)

    def test_one_failure_is_not_reported(self):
        box = Sandbox(self)
        first = box.run("uptime.sh", STUB_CODE="000")
        self.assertEqual(first.stderr, "")
        box.run("uptime.sh", STUB_CODE="200")
        self.assertFalse([line for line in box.log() if line.startswith("notify")])

    def test_stops_after_the_monitor_end_date(self):
        box = Sandbox(self, monitor_until="2000-01-01T00:00:00Z")
        self.assertEqual(box.run("uptime.sh", STUB_CODE="502").returncode, 0)
        self.assertEqual(box.log(), [])


class RefreshTest(unittest.TestCase):
    def test_without_a_key_it_skips_without_docker(self):
        box = Sandbox(self)
        (box.dir / "deploy" / "CURRENT_TAG").write_text("abc\n")
        result = box.run("refresh.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("no API key", result.stdout)
        self.assertEqual(box.log(), [])

    def test_a_step_not_built_yet_skips_quietly(self):
        box = Sandbox(self)
        (box.dir / "deploy" / "CURRENT_TAG").write_text("abc\n")
        (box.dir / ".env").write_text("CMC_API_KEY=not-a-real-key\n")
        result = box.run("refresh.sh", STUB_DOCKER_RC="2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(box.log(), ["docker run"])

    def test_a_failed_fetch_warns_and_keeps_the_site(self):
        box = Sandbox(self)
        (box.dir / "deploy" / "CURRENT_TAG").write_text("abc\n")
        (box.dir / ".env").write_text("CMC_API_KEY=not-a-real-key\n")
        (box.data / "site").mkdir()
        result = box.run("refresh.sh", STUB_DOCKER_RC="1")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(box.log()[0], "docker run")
        self.assertTrue(box.log()[1].startswith("notify warn aktuari daily refresh"), box.log())
        self.assertTrue((box.data / "site").is_dir())
        self.assertNotIn("not-a-real-key", result.stdout + result.stderr + box.calls.read_text())


# Stand-ins for the host's locked crontab tools, following their contract: they edit CRON_FAIL, back up the original
# to CRON_SANDARAN before each write and exit 0 changed, 3 no change, 2 refused (crontab left unchanged).
TOOL_COMMON = """#!/usr/bin/python3
import os, sys, time
from pathlib import Path
path = Path(os.environ["CRON_FAIL"])
try:
    text = path.read_text() if path.exists() else ""
except OSError as error:
    sys.exit(print(f"cannot read {path}: {error}", file=sys.stderr) or 2)
def write(new):
    backups = Path(os.environ["CRON_SANDARAN"])
    backups.mkdir(parents=True, exist_ok=True)
    (backups / f"crontab-{time.time_ns()}").write_text(text)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(new)
    os.replace(tmp, path)
tag, lines = sys.argv[1], text.splitlines()
"""
TOOL_STUBS = {
    "cron-buang-tag": TOOL_COMMON
    + """if not any(tag in line for line in lines):
    sys.exit(3)
write("".join(line + "\\n" for line in lines if tag not in line))
""",
    "cron-tambah-baris": TOOL_COMMON
    + """if any(tag in line for line in lines):
    sys.exit(3)
write("".join(line + "\\n" for line in lines + sys.argv[2:]))
""",
}
MARK = "# aktuari-cron"
OTHERS = "0 1 * * * /bin/true # other-a\n30 2 * * * /bin/echo hi # other-b\n"
OLD_LINE = f"15 3 * * * /bin/bash /old/deploy/refresh.sh {MARK}\n"


class CronEditTest(unittest.TestCase):
    """install/remove go through cron-buang-tag and cron-tambah-baris on a fake crontab file, never `crontab -`.

    AKTUARI_TEST_CRON_TOOLS names the folder of the real tools; without it the stand-ins above are used.
    """

    def setUp(self):
        code = [line for line in (DEPLOY / "cron.sh").read_text().splitlines() if not line.lstrip().startswith("#")]
        problems = self.pipe_problems(code)
        if problems:
            self.fail("deploy/cron.sh still edits the crontab directly: " + "; ".join(problems))
        self.box = Sandbox(self, extra_env="AKTUARI_CRON_TOOLS=@TOOLS@\n")
        tools = os.environ.get("AKTUARI_TEST_CRON_TOOLS") or str(self.box.bin)
        for name, body in TOOL_STUBS.items():
            (self.box.bin / name).write_text(body)
            (self.box.bin / name).chmod(0o755)
        hos = self.box.dir / "deploy" / "hos.env"
        hos.write_text(hos.read_text().replace("@TOOLS@", tools))
        stub(self.box.bin, "crontab", f'echo "crontab $*" >> {self.box.calls}; exit 99')
        self.fake = self.box.dir / "crontab.txt"
        self.backups = self.box.dir / "backups"

    @staticmethod
    def pipe_problems(code: list[str]) -> list[str]:
        problems = []
        if any(re.search(r"\|\s*crontab\s+-(\s|$)", line) for line in code):
            problems.append("a `| crontab -` pipe is left")
        for tool in ("cron-buang-tag", "cron-tambah-baris"):
            if not any(tool in line for line in code):
                problems.append(f"{tool} is not called")
        return problems

    def run_cron(self, *args: str, fake: Path | None = None) -> subprocess.CompletedProcess:
        result = self.box.run(
            "cron.sh",
            *args,
            CRON_FAIL=str(fake or self.fake),
            CRON_BIN=str(self.box.bin / "crontab"),
            CRON_KUNCI=str(self.box.dir / "lock"),
            CRON_SANDARAN=str(self.backups),
            HOME=str(self.box.dir),
        )
        self.assertFalse([line for line in self.box.log() if line.startswith("crontab")], "crontab itself was called")
        return result

    def show(self) -> list[str]:
        return self.run_cron("show").stdout.splitlines()

    def test_0_old_crontab_pipe_is_gone(self):
        code = [line for line in (DEPLOY / "cron.sh").read_text().splitlines() if not line.lstrip().startswith("#")]
        self.assertEqual(self.pipe_problems(code), [])

    def test_1_install_replaces_only_its_own_lines(self):
        self.fake.write_text(OTHERS.splitlines(keepends=True)[0] + OLD_LINE + OTHERS.splitlines(keepends=True)[1])
        result = self.run_cron("install")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = self.fake.read_text().splitlines()
        self.assertEqual([line for line in lines if MARK in line], self.show())
        self.assertEqual(len(self.show()), 2)
        self.assertEqual([line for line in lines if MARK not in line], OTHERS.splitlines())
        self.assertEqual(result.stdout.splitlines(), self.show())

    def test_2_install_again_writes_nothing(self):
        self.fake.write_text(OTHERS + OLD_LINE)
        self.assertEqual(self.run_cron("install").returncode, 0)
        before, backups = self.fake.read_bytes(), sorted(self.backups.iterdir())
        result = self.run_cron("install")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.fake.read_bytes(), before)
        self.assertEqual(sorted(self.backups.iterdir()), backups)

    def test_3_remove_keeps_other_lines_and_can_repeat(self):
        self.fake.write_text(OTHERS + OLD_LINE)
        self.assertEqual(self.run_cron("install").returncode, 0)
        for _ in range(2):
            result = self.run_cron("remove")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.fake.read_text(), OTHERS)

    def test_4_a_failed_read_is_refused(self):
        unreadable = self.box.dir / "not-a-file"
        unreadable.mkdir()
        for action in ("install", "remove"):
            result = self.run_cron(action, fake=unreadable)
            self.assertNotEqual(result.returncode, 0, action)
            self.assertEqual(list(unreadable.iterdir()), [])

    def test_5_without_the_tools_folder_nothing_is_touched(self):
        hos = self.box.dir / "deploy" / "hos.env"
        hos.write_text("".join(line for line in hos.read_text().splitlines(True) if "AKTUARI_CRON_TOOLS" not in line))
        self.fake.write_text(OTHERS + OLD_LINE)
        for action in ("install", "remove"):
            result = self.run_cron(action)
            self.assertEqual(result.returncode, 2, action)
            self.assertIn("AKTUARI_CRON_TOOLS", result.stderr)
            self.assertEqual(self.fake.read_text(), OTHERS + OLD_LINE)
        self.assertEqual(len(self.show()), 2)

    def test_6_the_original_is_backed_up_before_a_write(self):
        original = OTHERS + OLD_LINE
        self.fake.write_text(original)
        self.assertEqual(self.run_cron("install").returncode, 0)
        self.assertIn(original, [path.read_text() for path in self.backups.iterdir()])


if __name__ == "__main__":
    unittest.main()
