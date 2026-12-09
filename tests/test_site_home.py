"""Home page: the product in a browser and a phone frame (light and dark shots with fixed sizes), at least six
sections, the latest-snapshot block and its summary file, questions in every locale, the demo commands and video,
and the design bans (no blur, no glass, no small-caps labels, no colour literals in the new sheets)."""

from __future__ import annotations

import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config, i18n
from aktuari.site import build, pages_home
from tests.test_site import small, small_catalogue
from tests.test_site_look import COLOUR_FUNCTION, HEX

STATES = ("muat", "ada", "kosong", "ralat")


def _build(cfg: dict, model: dict, out: Path, catalogue: dict | None = None) -> None:
    build.build(cfg, model, out, assets_document=catalogue)


class HomePageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        _build(cls.cfg, cls.model, cls.out, small_catalogue(cls.cfg))
        cls.codes = config.get(cls.cfg, "site.locales")
        default = config.get(cls.cfg, "site.default_locale")
        cls.homes = {c: (cls.out / ("" if c == default else c) / "index.html").read_text("utf-8") for c in cls.codes}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_two_device_frames_each_with_a_light_and_a_dark_shot(self):
        shots = config.get(self.cfg, "site.shots")
        folder = build.STATIC.parent / shots["dir"]
        for code, html in self.homes.items():
            self.assertEqual(html.count('<figure class="browser">'), 1, code)
            self.assertEqual(html.count('<figure class="phone">'), 1, code)
            images = re.findall(
                r'<img class="shot shot-(light|dark)" src="/([^"?]+)\?v=\w+" width="(\d+)" '
                r'height="(\d+)" alt="([^"]+)"',
                html,
            )
            self.assertEqual(sorted(i[0] for i in images), ["dark", "dark", "light", "light"], code)
            for _theme, src, width, height, _alt in images:
                path = build.STATIC.parent / src
                self.assertEqual(path.parent, folder)
                self.assertEqual(pages_home.webp_size(path), (int(width), int(height)))
                self.assertLessEqual(path.stat().st_size, shots["max_kb"] * 1024, src)
            self.assertIn(config.get(self.cfg, "site.shots.browser.path"), html)

    def test_at_least_six_sections_with_headings(self):
        for code, html in self.homes.items():
            self.assertEqual(html.count("<h1"), 1, code)
            self.assertGreaterEqual(html.count("<h2"), 6, code)

    def test_questions_come_from_config_and_every_locale(self):
        ids = config.get(self.cfg, "site.faq")
        self.assertGreaterEqual(len(ids), 5)
        for code in self.codes:
            strings = i18n.load(code)
            for key in ids:
                self.assertTrue(strings[f"home.faq.q_{key}"].strip(), f"{code} {key}")
                self.assertTrue(strings[f"home.faq.a_{key}"].strip(), f"{code} {key}")
            html = self.homes[code]
            self.assertEqual(html.count("<details><summary>"), len(ids), code)
            self.assertNotRegex(html, r"\{\w+\}", f"{code}: a placeholder was left unfilled")

    def test_latest_snapshot_block_and_its_summary_file(self):
        summary = json.loads((self.out / "data" / pages_home.SUMMARY).read_text("utf-8"))
        self.assertEqual(set(summary), {"snapshot", "counts"})
        self.assertEqual(summary["counts"]["inactive"], self.model["counts"]["by_status"]["inactive"])
        for code, html in self.homes.items():
            self.assertIn(f'data-hidup="/data/{pages_home.SUMMARY}"', html, code)
            for state in STATES:
                self.assertEqual(html.count(f'data-keadaan="{state}"'), 1, f"{code} {state}")
            for status in ("active", "inactive", "untracked"):
                self.assertRegex(html, rf'<a data-medan="counts\.{status}" class="num" href="[^"]+">[\d,]+</a>')

    def test_demo_lists_the_commands_and_shows_a_video_only_when_set(self):
        for command in config.get(self.cfg, "site.demo_commands"):
            self.assertIn(command.replace("&", "&amp;"), self.homes["en"])
        self.assertEqual(config.get(self.cfg, "site.video_url"), "")
        self.assertNotIn("<video", self.homes["en"])
        cfg = copy.deepcopy(self.cfg)
        cfg["site"]["video_url"] = "https://example.org/demo.mp4"
        with tempfile.TemporaryDirectory() as tmp:
            _build(cfg, self.model, Path(tmp) / "site")
            self.assertIn('<video class="video" controls', (Path(tmp) / "site" / "index.html").read_text("utf-8"))

    def test_language_redirect_keeps_the_query(self):
        # /ms/?keadaan=ralat for a reader who chose English must land on /?keadaan=ralat, not on a bare /.
        for code, html in self.homes.items():
            self.assertIn("location.replace(a[l]+location.search+location.hash)", html, code)

    def test_census_squares_count_every_listed_asset_by_status(self):
        # One square per percent of ALL listed assets (active, inactive, untracked), not of active + inactive only.
        by_status = self.model["census"]["overall"]["by_status"]
        total = sum(by_status.values())
        html = self.homes["en"]
        field = re.search(r'<div class="census-field"[^>]*>(.*?)</div>', html).group(1)
        self.assertEqual(field.count("<i"), pages_home.CENSUS_CELLS)
        for mark, status in (('class="a"', "active"), ('class="x"', "inactive")):
            expected = by_status[status] * pages_home.CENSUS_CELLS / total
            self.assertLessEqual(abs(field.count(mark) - expected), 1, status)
        self.assertGreater(field.count("<i></i>"), 0)

    def test_census_cells_add_up_by_largest_remainder(self):
        order = ("active", "inactive", "untracked")
        cells = pages_home.census_cells({"active": 7760, "inactive": 1751, "untracked": 29907}, order)
        self.assertEqual([cells.count(s) for s in order], [20, 4, 76])
        cells = pages_home.census_cells({"active": 1, "inactive": 1, "untracked": 1}, order)
        self.assertEqual(len(cells), pages_home.CENSUS_CELLS)

    def test_home_opens_with_the_active_count_as_its_headline_then_the_rest(self):
        whole = self.model["census"]["overall"]
        share = self.model["share"]["overall"]
        active, total = f"{whole['by_status']['active']:,}", f"{whole['n']:,}"
        rest = f"{whole['n'] - whole['by_status']['active']:,}"
        for code, html in self.homes.items():
            h1 = re.search(r'<h1 id="h-title">(.*?)</h1>', html, re.S).group(1)
            self.assertEqual(re.findall(r'<a class="num" href="[^"]+">([^<]+)</a>', h1), [active, total], code)
            title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
            self.assertIn(active, title, code)
            self.assertIn(total, title, code)
            self.assertNotIn("<a", title, code)
            lede = re.search(r'<p class="lede">(.*?)</p>', html, re.S).group(1)
            text = re.sub(r"<[^>]+>", "", lede)
            numbers = [rest] + [f"{whole['by_status'][s]:,}" for s in ("inactive", "untracked")]
            positions = [text.find(n) for n in numbers]
            self.assertNotIn(-1, positions, code)
            # The opening states the census only: the inactive share is a label artefact (ADR 0029), not in the lede.
            self.assertIn(f"{whole['share'] * 100:.1f}%", text, code)
            self.assertNotIn(f"{share['share'] * 100:.1f}%", text, code)
        self.assertIn(
            f"{active} of the {total} assets CoinMarketCap lists are active today",
            re.sub(r"<[^>]+>", "", self.homes["en"]),
        )

    def test_the_60_second_check_ends_with_the_live_call(self):
        catalogue = small_catalogue(self.cfg)
        statuses = config.get(self.cfg, "assets.page_statuses")
        proof = next(row[0] for row in catalogue["rows"] if row[catalogue["fields"].index("status")] in statuses)
        cfg = copy.deepcopy(self.cfg)
        cfg["site"]["live_proof_asset"] = proof
        with tempfile.TemporaryDirectory() as tmp:
            _build(cfg, self.model, Path(tmp) / "s", catalogue)
            homes = {
                c: (Path(tmp) / "s" / ("" if c == "en" else c) / "index.html").read_text("utf-8") for c in self.codes
            }
        for code, html in homes.items():
            path = re.search(r'<ol class="path">(.*?)</ol>', html, re.S).group(1)
            links = re.findall(r'<li><a href="([^"]+)">', path)
            self.assertEqual(len(links), len(pages_home.CHECK_STEPS), code)
            self.assertTrue(links[-1].endswith(f"/{proof}/#a-proof"), links[-1])
            intro = re.search(r'id="h-check".*?<p class="intro">(.*?)</p>', html, re.S).group(1)
            self.assertIn(str(path.count("<li")), intro, code)
        # Without a page for the proof asset (the sample catalogue's first id), the step is left out and counted out.
        path = re.search(r'<ol class="path">(.*?)</ol>', self.homes["en"], re.S).group(1)
        self.assertNotIn("#a-proof", path)

    def test_home_draws_the_census_by_year_as_stacked_bars(self):
        html = self.homes["en"]
        drawn = [r for r in self.model["census"]["years"] if r["share"] is not None]
        for kind in ("wide", "narrow"):
            svg = re.search(rf'<svg class="bars bars-{kind}".*?</svg>', html, re.S).group(0)
            self.assertEqual(svg.count("<g><title>"), len(drawn), kind)
            self.assertIn('class="bars-untracked"', svg, kind)
        for status in ("active", "inactive", "untracked"):
            self.assertIn(f"swatch-{status}", html)

    def test_cohorts_page_lists_untracked_and_the_active_share_per_year(self):
        section = self.model["census"]
        page = (self.out / "kohort" / "index.html").read_text("utf-8")
        table = re.search(r'<table class="groups census-table".*?</table>', page, re.S).group(0)
        self.assertIn("Untracked", table)
        # A column hidden on phones is hidden in the head and in every row alike.
        head, body = table.split("</thead>")
        self.assertEqual(head.count('class="opt"'), 1)
        self.assertEqual(body.count('class="opt"'), len(section["years"]))
        rows = re.findall(r"<tr><th scope=\"row\">(\d+)</th>(.*?)</tr>", table)
        self.assertEqual([int(y) for y, _ in rows], [r["year"] for r in section["years"]])
        for (_, cells), row in zip(rows, section["years"], strict=True):
            values = re.findall(r"<td[^>]*>([\d,]+)", cells)
            expected = [row["n"]] + [row["by_status"][s] for s in ("active", "inactive", "untracked")]
            self.assertEqual(values[:4], [f"{v:,}" for v in expected])
        # The era caption is computed from the model, not typed in.
        year = config.get(self.cfg, "census.era_year")
        before = sum(r["by_status"]["inactive"] for r in section["years"] if r["year"] < year)
        since = sum(r["by_status"]["untracked"] for r in section["years"] if r["year"] >= year)
        text = re.sub(r"<[^>]+>", "", page)
        self.assertIn(f"{before:,} of the {section['overall']['by_status']['inactive']:,} inactive", text)
        self.assertIn(f"{since:,} of the {section['overall']['by_status']['untracked']:,} untracked", text)

    def test_cohorts_page_bridges_to_the_fate_table(self):
        date = config.get(self.cfg, "census.fate_bridge_date")
        row = next(r for r in self.model["fate"]["rows"] if r["date"] == date)
        text = re.sub(r"<[^>]+>", "", (self.out / "kohort" / "index.html").read_text("utf-8"))
        self.assertIn(
            f"Of the top {row['n']} on {date}, {row['inactive']} are inactive today and "
            f"{row['untracked'] + row['unknown']} are untracked or no longer listed",
            text,
        )

    def test_design_bans_hold_in_every_stylesheet(self):
        for name in build.STYLESHEETS:
            css = (build.STATIC / name).read_text("utf-8")
            for banned in ("backdrop-filter", "filter: blur", "all-small-caps", "text-transform: uppercase"):
                self.assertNotIn(banned, css, f"{name}: {banned}")
        for name in ("home.css", "bands.css"):
            css = (build.STATIC / name).read_text("utf-8")
            self.assertEqual(HEX.findall(css) + COLOUR_FUNCTION.findall(css), [], name)

    def test_the_check_opens_with_the_demo_video_only_when_config_has_one(self):
        demo = {"url": "https://youtu.be/example", "seconds": 42}
        for value, shown in ((demo, True), (None, False), ({"url": "", "seconds": 42}, False)):
            cfg = copy.deepcopy(self.cfg)
            cfg.pop("demo_video", None)
            if value is not None:
                cfg["demo_video"] = value
            self.assertEqual(config.validate(cfg), [], value)
            with tempfile.TemporaryDirectory() as tmp:
                _build(cfg, self.model, Path(tmp) / "s")
                for code in self.codes:
                    html = (Path(tmp) / "s" / ("" if code == "en" else code) / "index.html").read_text("utf-8")
                    path = re.search(r'<ol class="path">(.*?)</ol>', html, re.S).group(1)
                    intro = re.search(r'id="h-check".*?<p class="intro">(.*?)</p>', html, re.S).group(1)
                    self.assertIn(str(path.count("<li")), intro, code)
                    if not shown:
                        self.assertNotIn('id="demo-video"', html, code)
                        continue
                    self.assertTrue(path.startswith('<li id="demo-video"><a href="https://youtu.be/example"'), code)
                    first = re.search(r'<li id="demo-video">(.*?)</li>', path, re.S).group(1)
                    self.assertIn('target="_blank" rel="noopener"', first)
                    words = i18n.load(code)["home.check_video"].replace("{seconds}", "42")
                    self.assertIn(words, first, code)

    def test_the_check_is_for_judges_and_links_the_deck_build_and_tests(self):
        items = config.get(self.cfg, "site.for_judges")
        self.assertTrue(any(i["url"].endswith("/docs/deck.pdf") for i in items))
        for code, html in self.homes.items():
            words = i18n.load(code)
            section = re.search(r'<section class="band" id="for-judges".*?</section>', html, re.S)
            self.assertIsNotNone(section, code)
            row = re.search(r'<p class="links judges">(.*?)</p>', section.group(0), re.S).group(1)
            self.assertEqual(row.count('target="_blank" rel="noopener"'), len(items), code)
            for item in items:
                self.assertIn(f'href="{item["url"]}"', row, code)
                self.assertIn(words["home." + item["key"]], row, code)
            self.assertEqual(row.count(words["home.judges_new_tab"]), len(items), code)

    def test_judge_links_drop_without_config_or_https(self):
        cfg = copy.deepcopy(self.cfg)
        for value in ([], [{"key": "judges_deck", "url": "http://example.com/deck.pdf"}]):
            cfg["site"]["for_judges"] = value
            with tempfile.TemporaryDirectory() as tmp:
                _build(cfg, self.model, Path(tmp) / "s")
                html = (Path(tmp) / "s" / "index.html").read_text("utf-8")
                self.assertIn('id="for-judges"', html)
                self.assertNotIn('class="links judges"', html, value)

    def test_config_rejects_a_bad_demo_video(self):
        for value in (
            {"url": "http://youtu.be/x", "seconds": 9},
            {"url": "https://youtu.be/x", "seconds": 0},
            {"url": "https://youtu.be/x"},
            {"url": "https://youtu.be/x", "seconds": True},
            "https://youtu.be/x",
        ):
            cfg = copy.deepcopy(self.cfg)
            cfg["demo_video"] = value
            self.assertTrue(config.validate(cfg), f"{value!r} accepted")

    def test_examples_under_the_search_link_ids_and_symbols_and_skip_unknown_ids(self):
        document = small_catalogue(self.cfg)
        fields = document["fields"]
        rows = [dict(zip(fields, r, strict=True)) for r in document["rows"]]
        paged = next(r for r in rows if r["status"] in config.get(self.cfg, "assets.page_statuses"))
        client = next(r for r in rows if r["status"] not in config.get(self.cfg, "assets.page_statuses"))
        shared = sum(r["symbol"].upper() == "SAMPLE" for r in rows)
        cases = (
            ([{"id": paged["id"]}, {"id": 987654321}, {"id": client["id"]}, {"symbol": "sample"}], 3),
            ([{"id": 987654321}], 0),
            ([], 0),
            (None, 0),
        )
        for examples, links in cases:
            cfg = copy.deepcopy(self.cfg)
            cfg.pop("home", None)
            if examples is not None:
                cfg["home"] = {"examples": examples}
            self.assertEqual(config.validate(cfg), [], examples)
            with tempfile.TemporaryDirectory() as tmp:
                _build(cfg, self.model, Path(tmp) / "s", document)
                for code in self.codes:
                    html = (Path(tmp) / "s" / ("" if code == "en" else code) / "index.html").read_text("utf-8")
                    if not links:
                        self.assertNotIn('id="examples"', html, (code, examples))
                        continue
                    hero = re.search(r'<section class="hero".*?</section>', html, re.S).group(0)
                    block = re.search(r'</form>\s*<nav class="examples" id="examples".*?</nav>', hero, re.S).group(0)
                    found = re.findall(r'<li><a href="([^"]+)">([^<]+)</a></li>', block)
                    self.assertEqual(len(found), links, code)
                    words = i18n.load(code)
                    self.assertIn(words["home.examples_label"], block)
                    self.assertTrue(found[0][0].endswith(f"/{paged['id']}/"), found[0])
                    self.assertEqual(found[0][1], paged["name"])
                    self.assertTrue(found[1][0].endswith(f"?id={client['id']}"), found[1])
                    self.assertTrue(found[2][0].endswith("?q=SAMPLE"), found[2])
                    label = words["home.example_symbol"].format(symbol="SAMPLE", n=f"{shared:,}")
                    self.assertEqual(found[2][1], label)
                    self.assertNotIn("987654321", block)

    def test_config_rejects_a_bad_examples_list(self):
        bad = ("PEPE", [{"id": 0}], [{"id": "1"}], [{"symbol": " "}], [{"id": 1, "symbol": "X"}], [{"id": True}])
        for value in bad:
            cfg = copy.deepcopy(self.cfg)
            cfg["home"] = {"examples": value}
            self.assertTrue(config.validate(cfg), f"{value!r} accepted")

    def test_config_rejects_a_bad_home_list(self):
        for dotted, value in (
            ("faq", []),
            ("faq", ["a", "a"]),
            ("video_url", "http://example.org/v.mp4"),
            ("demo_commands", []),
        ):
            cfg = copy.deepcopy(self.cfg)
            cfg["site"][dotted] = value
            self.assertTrue(config.validate(cfg), f"{dotted}={value!r} accepted")
        cfg = copy.deepcopy(self.cfg)
        cfg["site"]["shots"]["browser"]["viewport"] = [1440]
        self.assertTrue(config.validate(cfg))
        self.assertEqual(config.validate(self.cfg), [])


if __name__ == "__main__":
    unittest.main()
