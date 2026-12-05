"""Regression checks for the site build. Run with python -X utf8 -m unittest -v."""
import copy
import json
import re
import unittest

import build
from sitegen import content as cms
from sitegen import markdown
from sitegen.images import Images


class SiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build.IMAGES = Images(build.ROOT)
        cls.data = build.load_site()
        cls.pages = build.site(cls.data)
        cls.html = "".join(cls.pages.values())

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

    def test_every_post_and_photo_is_published(self):
        for entry in self.data["posts"]:
            self.assertIn(f'{entry["kind"]}-{entry["code"]}', self.pages)
            for photo in entry["photos"]:
                self.assertIn(photo["src"], self.html, entry["code"])
        for name, photos in self.data["highlights"].items():
            for photo in photos:
                self.assertIn(photo["src"], self.html, name)

    def test_private_details_stay_out(self):
        self.assertIsNone(re.search(r"(?<![\w=])01[016789][-. ]?\d{3,4}[-. ]?\d{4}(?!\d)", self.html))
        self.assertNotIn("aiv-4/29", self.html)

    def test_titles_are_escaped(self):
        data = copy.deepcopy(self.data)
        target = next(item for item in data["posts"] if item["kind"] == "activity")
        target["title"] = "새 활동 <기록>"
        pages = build.site(data)
        self.assertIn("새 활동 &lt;기록&gt;", pages["activity"])
        self.assertNotIn("새 활동 <기록>", pages["activity"])

    def test_press_board_has_dates_and_thumbnails(self):
        press = self.pages["press"]
        for item in self.data["articles"]:
            self.assertIn(item["photo"]["src"], press)
            self.assertIn(item["date"].replace("-", "."), press)

    def test_blog_post_has_byline_and_toc(self):
        post = self.pages[self.data["blog"][0]["slug"]]
        self.assertIn('class="byline"', post)
        self.assertIn("<time", post)
        self.assertIn('href="#s1"', post)

    def test_projects_have_pages_and_home_feature(self):
        self.assertTrue(self.data["projects"])
        for project in self.data["projects"]:
            self.assertIn(f'project-{project["slug"]}', self.pages)
        self.assertIn('class="feature"', self.pages["index"])

    def test_post_links_back_to_its_project(self):
        linked = [entry for entry in self.data["posts"] if entry["project"]]
        for entry in linked:
            self.assertIn(f'href="project-{entry["project"]}.html"', self.pages[f'{entry["kind"]}-{entry["code"]}'])


    def test_photo_row_shares_keep_one_height(self):
        # shares set by hand crop each photo to the height the row has without them
        entry = next(item for item in cms.entries(build.ROOT, "activity") if item["body"] is not None)
        folder = entry["dir"]
        names = sorted(path.name for path in folder.glob("*.webp"))[:2]
        if len(names) < 2:
            self.skipTest("no post with two photos")
        entry = dict(entry, body=f"![]({names[0]}){{width=70%}}\n![]({names[1]}){{width=30%}}")
        html = build.render_body(entry)[0]
        ratios = [float(value) for value in re.findall(r'class="tile crop" style="aspect-ratio: ([\d.]+)"', html)]
        photos = [build.body_photo(entry, name) for name in names]
        total = sum(photo["w"] / photo["h"] for photo in photos)
        self.assertEqual(len(ratios), 2)
        self.assertAlmostEqual(ratios[0] / ratios[1], 70 / 30, places=2)
        self.assertAlmostEqual(ratios[0], 0.7 * total, places=2)

    def test_click_to_edit_targets_exist(self):
        # every data-edit on the site names a field the editor can find
        targets = set(re.findall(r'data-edit="([^"]+)"', self.html))
        self.assertIn("settings/pages#home.hero_title", targets)
        for target in targets:
            file, _, field = target.partition("#")
            path = build.ROOT / "content" / (f"{file}.json" if file.startswith("settings/") else f"{file}/index.md")
            self.assertTrue(path.is_file(), target)
            if file.startswith("settings/") and field:
                value = json.loads(path.read_text(encoding="utf-8"))
                for key in field.split("."):
                    value = value[int(key)] if isinstance(value, list) else value[key]


class MarkdownTest(unittest.TestCase):
    def render(self, text):
        return markdown.render(text, lambda src, alt, caption: f"[img {src}|{alt}|{caption}]")[0]

    def test_html_is_escaped(self):
        html = self.render('<script>alert(1)</script>\n\n<img src=x onerror="alert(1)">')
        self.assertNotIn("<script>", html)
        self.assertNotIn("<img", html)

    def test_photo_rows(self):
        layout = lambda src, alt, caption, **extra: f"[{src} {extra.get('width')} {bool(extra.get('row'))}]"
        text = '![a](x.webp "c")\n![b](y.webp){width=40%}\n\n![solo](z.webp){width=60%}\n\n![full](q.webp)'
        html = markdown.render(text, layout)[0]
        # lines without a blank line between them are one row; a lone share of a row is split from what is left
        self.assertIn('<div class="photo-row">[x.webp 60.0 True][y.webp 40.0 True]</div>', html)
        self.assertIn("[z.webp 60.0 False]", html)
        self.assertIn("[q.webp None False]", html)

    def test_only_safe_links(self):
        html = self.render("[a](javascript:alert(1)) [b](https://example.com) [c](activity.html)")
        self.assertNotIn('href="javascript', html)
        self.assertIn('href="https://example.com" target="_blank" rel="noopener"', html)
        self.assertIn('href="activity.html"', html)

    def test_blocks(self):
        html = self.render("## 제목\n\n첫 줄\n둘째 줄\n\n- 하나\n- **둘**\n\n1. 가\n2. 나\n\n> 인용\n\n![설명](a.webp \"캡션\")")
        self.assertIn("<h2>제목</h2>", html)
        self.assertIn("<p>첫 줄<br>둘째 줄</p>", html)
        self.assertIn("<ul><li>하나</li><li><strong>둘</strong></li></ul>", html)
        self.assertIn("<ol><li>가</li><li>나</li></ol>", html)
        self.assertIn("<blockquote><p>인용</p></blockquote>", html)
        self.assertIn("[img a.webp|설명|캡션]", html)

    def test_captioned_figure_from_editor(self):
        html = self.render('<figure><img src="photo.webp" alt="차량"><figcaption>주행 시험</figcaption></figure>')
        self.assertIn("[img photo.webp|차량|주행 시험]", html)

    def test_escaped_markers_stay_text(self):
        self.assertEqual(self.render(r"\- 항목 아님 \*별\*"), "<p>- 항목 아님 *별*</p>")

    def test_live_editor_output(self):
        # the admin editor escapes a lone ~ so "16~17일" is not read as strike-through
        self.assertEqual(self.render(r"5월 16\~17일, 60\~70cm"), "<p>5월 16~17일, 60~70cm</p>")
        self.assertEqual(build.editor_alt("주행 시험|0.50"), "주행 시험")
        self.assertEqual(build.editor_alt("1/2 스케일"), "1/2 스케일")


class SafetyTest(unittest.TestCase):
    def test_images_stay_inside_the_project(self):
        images = Images(build.ROOT)
        for path in ("../secret.jpg", "/etc/passwd", "content/../../x.webp"):
            with self.assertRaises(ValueError):
                images.photo(path)

    def test_admin_page_is_locked_down(self):
        page = (build.ROOT / "admin" / "index.html").read_text(encoding="utf-8")
        self.assertIn('name="robots" content="noindex', page)
        self.assertIn("Content-Security-Policy", page)
        self.assertIn("object-src 'none'", page)

    def test_admin_collections_point_at_real_folders(self):
        config = (build.ROOT / "admin" / "config.yml").read_text(encoding="utf-8")
        for folder in re.findall(r"^\s+folder: (content/\S+)", config, re.M):
            self.assertTrue((build.ROOT / folder).is_dir(), folder)
        for file in re.findall(r"^\s+file: (content/\S+)", config, re.M):
            self.assertTrue((build.ROOT / file).is_file(), file)
            json.loads((build.ROOT / file).read_text(encoding="utf-8"))

    def test_entry_front_matter_is_valid(self):
        for folder in list(cms.POST_FOLDERS) + ["blog", "projects"]:
            for entry in cms.entries(build.ROOT, folder):
                self.assertTrue(entry["meta"]["title"])


if __name__ == "__main__":
    unittest.main()
