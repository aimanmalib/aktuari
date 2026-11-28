"""Link previews and icons: every page carries Open Graph and Twitter card tags, and the files they name exist."""

from __future__ import annotations

import hashlib
import struct
import tempfile
import unittest
from pathlib import Path

from aktuari import catalogue, config
from aktuari.site import build, pages, social
from tests.test_site import parse, small, small_catalogue
from tools import social_assets


def png(width: int, height: int) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", width, height) + b"\0" * 5


class IcoTest(unittest.TestCase):
    def test_packs_each_png_with_its_size_and_offset(self):
        images = [png(16, 16), png(256, 256)]
        data = social_assets.ico_from_pngs(images)
        self.assertEqual(struct.unpack("<HHH", data[:6]), (0, 1, 2))
        first = struct.unpack("<BBBBHHII", data[6:22])
        second = struct.unpack("<BBBBHHII", data[22:38])
        self.assertEqual(first[:2], (16, 16))
        self.assertEqual(second[:2], (0, 0))  # 256 px is written as 0
        self.assertEqual(data[first[7] : first[7] + first[6]], images[0])
        self.assertEqual(data[second[7] : second[7] + second[6]], images[1])

    def test_refuses_what_an_icon_cannot_hold(self):
        with self.assertRaises(ValueError):
            social_assets.ico_from_pngs([png(512, 512)])
        with self.assertRaises(ValueError):
            social_assets.ico_from_pngs([b"GIF89a" + b"\0" * 30])


class SocialTagsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.catalogue = small_catalogue(cls.cfg, first=20)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        cls.written = build.build(cls.cfg, model, cls.out, assets_document=cls.catalogue)
        cls.instances = pages.instances(model, catalogue.Assets(cls.catalogue, cls.cfg))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def meta(self, path: Path) -> dict[str, str]:
        tags = parse(path.read_text(encoding="utf-8")).tags
        return {a.get("property") or a.get("name"): a.get("content") for t, a in tags if t == "meta"}

    def test_every_page_has_a_preview_naming_itself(self):
        base = config.get(self.cfg, "site.url").rstrip("/")
        name = config.get(self.cfg, "social.image")
        digest = hashlib.sha256((config.ROOT / "aktuari" / "site" / name).read_bytes()).hexdigest()[:12]
        image = f"{base}/{name}?v={digest}"
        for path in self.written:
            meta = self.meta(path)
            relative = "/" + str(path.parent.relative_to(self.out)).removeprefix(".") + "/"
            self.assertEqual(meta["og:url"], base + relative.replace("//", "/"), path)
            self.assertEqual(meta["og:image"], image)
            self.assertEqual(meta["twitter:card"], config.get(self.cfg, "social.twitter_card"))
            self.assertTrue(meta["og:title"] and meta["og:title"] == meta["twitter:title"])
            self.assertTrue(meta["og:image:alt"])

    def test_each_language_names_its_locale(self):
        locales = {self.meta(path)["og:locale"] for path in self.written}
        self.assertEqual(locales, {"en_US", "ms_MY"})

    def test_named_files_exist_where_browsers_look(self):
        self.assertTrue((self.out / social.FAVICON_TARGET).read_bytes().startswith(b"\0\0\1\0"))
        self.assertTrue((self.out / social.ICON_TARGET).read_text(encoding="utf-8").startswith("<svg"))
        preview = (self.out / config.get(self.cfg, "social.image")).read_bytes()
        self.assertEqual(list(social_assets.png_size(preview)), config.get(self.cfg, "social.image_size"))

        self.assertLessEqual(len(preview), config.get(self.cfg, "social.image_max_kb") * 1024)

    def test_robots_gives_each_preview_bot_its_own_group_before_everyone(self):
        text = (self.out / social.ROBOTS_TARGET).read_text(encoding="utf-8")
        groups = [block.splitlines() for block in text.strip().split("\n\n")]
        bots = config.get(self.cfg, "site.preview_bots")
        self.assertEqual(groups[0], [f"User-agent: {bot}" for bot in bots] + ["Allow: /"])
        self.assertEqual(groups[-1], ["User-agent: *", "Allow: /"])
        self.assertNotIn("Disallow", text)

    def test_config_refuses_a_bot_that_would_break_robots(self):
        for bad in ([], ["Two words"], ["Bot: x"], [""]):
            cfg = config.load()
            cfg["site"]["preview_bots"] = bad
            self.assertTrue(any("preview_bots" in e for e in config.validate(cfg)), bad)


if __name__ == "__main__":
    unittest.main()
