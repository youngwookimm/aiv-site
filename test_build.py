"""Regression checks for the site build. Run with python -X utf8 -m unittest -v."""
import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

import build


def load(name):
    return json.loads((build.ROOT / name).read_text(encoding="utf-8"))


class SiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load("content.json")
        cls.press = load("press.json")
        cls.media_index = load("data/media.json")
        cls.media = build.Media(cls.media_index)
        cls.pages = build.site(cls.data, cls.press, cls.media)

    def test_every_menu_entry_has_its_own_page(self):
        for key, _, children in build.NAV:
            self.assertIn(key, self.pages)
            for slug, label in children:
                self.assertIn(slug, self.pages, label)
                if len(children) > 1:
                    self.assertIn('aria-current="page"', self.pages[slug])

    def test_contact_is_a_single_word_top_menu(self):
        top = [label for _, label, _ in build.NAV]
        self.assertIn("연락처", top)

    def test_home_hero_rotates_several_photos(self):
        slides = re.findall(r'class="hero-slide[ "]', self.pages["index"])
        self.assertGreaterEqual(len(slides), 3)
        self.assertNotIn("is-solid", self.pages["index"].split("</header>")[0].split("<header")[1].split(">")[0])

    def test_every_crawled_photo_is_published(self):
        html = "".join(self.pages.values())
        for code, entry in self.media_index["posts"].items():
            for photo in entry["photos"]:
                self.assertIn(photo["src"], html, code)
        for name, photos in self.media_index["highlights"].items():
            for photo in photos:
                self.assertIn(photo["src"], html, name)

    def test_private_details_stay_out(self):
        html = "".join(self.pages.values())
        self.assertIsNone(re.search(r"(?<![\w=])01[016789][-. ]?\d{3,4}[-. ]?\d{4}(?!\d)", html))
        self.assertNotIn("AIV-4/29", json.dumps(self.media_index))

    def test_titles_are_escaped(self):
        data = copy.deepcopy(self.data)
        target = next(item for item in data["posts"] if item["kind"] == "activity")
        target["title"] = "새 활동 <기록>"
        pages = build.site(data, self.press, self.media)
        self.assertIn("새 활동 &lt;기록&gt;", pages["activity"])
        self.assertNotIn("새 활동 <기록>", pages["activity"])

    def test_unknown_post_is_rejected(self):
        data = copy.deepcopy(self.data)
        data["posts"].append({"code": "Missing_Code", "kind": "news", "title": "없음", "date": "2026-12-01"})
        with self.assertRaisesRegex(ValueError, "Missing_Code"):
            build.site(data, self.press, self.media)

    def test_press_board_has_dates_and_thumbnails(self):
        press = self.pages["press"]
        for item in self.press["articles"]:
            self.assertIn(item["image"], press)
            self.assertIn(item["date"].replace("-", "."), press)

    def test_blog_post_has_byline(self):
        post = self.pages[self.data["blog"][0]["slug"]]
        self.assertIn('class="byline"', post)
        self.assertIn("<time", post)


class BuildTest(unittest.TestCase):
    def test_build_writes_site_and_checks_links(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "public"
            build.build(output)
            self.assertTrue((output / ".nojekyll").exists())
            self.assertTrue((output / "index.html").is_file())
            self.assertTrue((output / "contact.html").is_file())
            pages = {path.stem: path.read_text(encoding="utf-8") for path in output.glob("*.html")}
            with self.assertRaisesRegex(ValueError, "missing target nope.html"):
                build.validate_links(output, pages, [{"url": "nope.html"}])

            stale = output / "old-page.html"
            stale.write_text("old", encoding="utf-8")
            build.build(output)
            self.assertFalse(stale.exists())


if __name__ == "__main__":
    unittest.main()
