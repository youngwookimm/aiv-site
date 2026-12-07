"""Build the AIV website into public/.

Content is edited on the admin page (admin/, built from admin-src/) and stored in content/:
one folder per post with index.md and its photos, and site-wide lists in
content/settings/*.json. Page layout and design live in this file and assets/.
Photos are converted with Pillow (sitegen/images.py).

Elements that show content carry data-edit="<file>#<field>" attributes (see edit());
the admin page uses them to let editors click text and photos on the real page.
"""
import json
import os
import posixpath
import re
import shutil
from datetime import date
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from sitegen import content as cms, markdown
from sitegen.content import ContentError, day, text
from sitegen.images import Images, webp_size

ROOT = Path(__file__).resolve().parent
INSTAGRAM = "https://www.instagram.com/aiv_sejong/"
GITHUB = "https://github.com/Sejong-AIV"
DEPARTMENT = "https://air.sejong.ac.kr/"
EMAIL = "sejong.aiv@gmail.com"
# Public address of the deployed site, e.g. "https://sejong-aiv.github.io/aiv-site/".
# Link previews (KakaoTalk etc.) and sitemap.xml need it; leave empty until the site is deployed.
SITE_URL = os.environ.get("SITE_URL", "")  # the Pages workflow sets this from the deployed address
SITE_NAME = "세종대학교 AIV"
ADDRESS = "서울특별시 광진구 능동로 209 세종대학교 대양AI센터"
PLACE_QUERY = quote("세종대학교 대양AI센터")
THUMB_EDGE = 900

# Top menu: key, label, sub pages (slug, label). The first sub page is the menu target.
NAV = [
    ("about", "소개", [("about", "AIV 소개"), ("history", "연혁"), ("people", "부원"), ("equipment", "보유 장비"), ("rules", "회칙")]),
    ("activity", "활동", [("activity", "활동 기록"), ("generations", "기수별 기록"), ("projects", "프로젝트"), ("schedule", "활동 일정")]),
    ("news", "소식", [("news", "동아리 소식"), ("press", "언론 보도"), ("videos", "영상")]),
    ("library", "기술 자료", [("library", "기술 블로그"), ("seminars", "세미나 자료")]),
    ("recruit", "모집", [("recruit", "모집 안내"), ("recruit-history", "지난 모집"), ("faq", "자주 묻는 질문")]),
    ("contact", "연락처", []),
]


# ---------------------------------------------------------------- utilities
def safe_url(url):
    if url != url.strip() or urlsplit(url).scheme not in ("", "https", "http", "mailto") or url.startswith(("/", "\\")):
        raise ValueError(f"Use an HTTPS URL or a site-relative path: {url}")
    if any(ord(char) < 32 or char == "\\" for char in url):
        raise ValueError(f"Invalid URL: {url}")
    return escape(url, quote=True)


def external(url):
    return urlsplit(url).scheme in ("http", "https")


def link(url, label, style="", raw=False):
    attribute = f' class="{style}"' if style else ""
    target = ' target="_blank" rel="noopener"' if external(url) else ""
    return f'<a href="{safe_url(url)}"{attribute}{target}>{label if raw else escape(label)}</a>'


def empty(message):
    return f'<p class="empty">{escape(message)}</p>'


def edit(target, kind=""):
    """Attribute telling the admin page which content field an element shows.

    target is "<file>#<field path>" such as "settings/pages#home.hero_title" or
    "activity/<slug>#title"; without "#field" it names the whole file. kind is
    text (default), multiline, image, entry (opens the post editor), list or item
    (open the settings form at that list or item).
    """
    return f' data-edit="{escape(target, quote=True)}"' + (f' data-edit-kind="{kind}"' if kind else "")


def day_text(value, short=False):
    day = date.fromisoformat(value)
    return f"{day:%m.%d}" if short else f"{day:%Y.%m.%d}"


def time_label(value):
    if not value:
        return ""
    return f'<time datetime="{date.fromisoformat(value).isoformat()}">{day_text(value)}</time>'


def date_range(item):
    first, last = item.get("date"), item.get("end")
    if last and (not first or date.fromisoformat(last) < date.fromisoformat(first)):
        raise ValueError(f"Invalid date range: {item['title']}")
    if not first:
        return str(item.get("year", ""))
    if last and last != first:
        same_year = first[:4] == last[:4]
        end = day_text(last, short=same_year)
        return f'<time datetime="{first}">{day_text(first)}</time> ~ <time datetime="{last}">{end}</time>'
    return time_label(first)


def item_year(item):
    return date.fromisoformat(item["date"]).year if item.get("date") else int(item["year"])


def dated(entries):
    return sorted(entries, key=lambda item: (item.get("date") or f"{item.get('year', 0)}-00-00", item.get("end") or ""), reverse=True)


def icon(name):
    paths = {
        "instagram": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.4" cy="6.6" r=".9" fill="currentColor" stroke="none"/>',
        "github": '<path fill="currentColor" stroke="none" d="M12 .5a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.37-3.88-1.37-.53-1.33-1.28-1.69-1.28-1.69-1.05-.71.08-.7.08-.7 1.15.08 1.76 1.19 1.76 1.19 1.03 1.76 2.7 1.25 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.68 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.83 1.19 3.09 0 4.41-2.69 5.38-5.26 5.67.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .5Z"/>',
        "school": '<path d="M2 9.5 12 4l10 5.5-10 5.5L2 9.5Z"/><path d="M6 12v4.6c0 .9 2.7 2.9 6 2.9s6-2 6-2.9V12"/><path d="M22 9.5V15"/>',
        "mail": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m4 7 8 6 8-6"/>',
        "pin": '<path d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21Z"/><circle cx="12" cy="9.5" r="2.5"/>',
        "train": '<rect x="5" y="3" width="14" height="14" rx="3"/><path d="M5 11h14M9 21l1.5-4M15 21l-1.5-4"/><circle cx="9" cy="14" r=".8" fill="currentColor"/><circle cx="15" cy="14" r=".8" fill="currentColor"/>',
        "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
        "back": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
        "external": '<path d="M14 4h6v6M20 4l-9 9"/><path d="M19 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h4"/>',
        "play": '<path fill="currentColor" stroke="none" d="M8 5.5v13a1 1 0 0 0 1.5.86l10.6-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5Z"/>',
        "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
        "close": '<path d="M6 6l12 12M18 6 6 18"/>',
        "link": '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1"/>',
    }
    return (
        '<svg class="icon" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" '
        f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{paths[name]}</svg>'
    )


# ------------------------------------------------------------------- images
# Set by build(): photos from content/ are converted into media/ (see sitegen/images.py).
IMAGES = Images(ROOT)


def thumb_size(photo):
    scale = min(1, THUMB_EDGE / max(photo["w"], photo["h"]))
    return round(photo["w"] * scale), round(photo["h"] * scale)


def ver(path):
    """Append a version tag from the file's size and time so browsers fetch replaced files."""
    stamp = IMAGES.stamp(path)
    if not stamp:
        try:
            stat = (ROOT / path).stat()
        except OSError:
            return path
        stamp = f"{(stat.st_mtime_ns // 1_000_000 ^ stat.st_size) % 36**6:x}"
    return f"{path}?v={stamp}"


def image(photo, alt="", sizes="100vw", cls="", lazy=True, large=False):
    base = photo["src"]
    attributes = f' class="{cls}"' if cls else ""
    loading = ' loading="lazy" decoding="async"' if lazy else ' fetchpriority="high"'
    if photo.get("single"):
        return (
            f'<img src="{safe_url(ver(base + ".webp"))}" width="{photo["w"]}" height="{photo["h"]}" '
            f'alt="{escape(alt, quote=True)}"{attributes}{loading}>'
        )
    width, height = thumb_size(photo)
    srcset = f'{ver(base + "-s.webp")} {width}w, {ver(base + ".webp")} {photo["w"]}w'
    src = ver(f"{base}.webp" if large else f"{base}-s.webp")
    return (
        f'<img src="{safe_url(src)}" srcset="{escape(srcset, quote=True)}" sizes="{sizes}" '
        f'width="{photo["w"]}" height="{photo["h"]}" alt="{escape(alt, quote=True)}"{attributes}{loading}>'
    )


def gallery(photos, name, label, columns="masonry"):
    if not photos:
        return ""
    tiles = []
    for number, photo in enumerate(photos, start=1):
        alt = f"{label} 사진 {number}"
        tiles.append(
            f'<a class="tile" href="{safe_url(ver(photo["src"] + ".webp"))}" data-gallery="{name}" '
            f'data-w="{photo["w"]}" data-h="{photo["h"]}">'
            f'{image(photo, alt, "(max-width: 40rem) 50vw, (max-width: 70rem) 33vw, 22rem")}</a>'
        )
    return f'<div class="gallery {columns}" role="list">' + "".join(
        tile.replace('<a class="tile"', '<a role="listitem" class="tile"', 1) for tile in tiles
    ) + "</div>"


# ------------------------------------------------------------- page chrome
def nav_markup(current):
    items, mobile = [], []
    for key, label, subs in NAV:
        target = (subs[0][0] if subs else key) + ".html"
        mark = ' aria-current="true"' if current == key else ""
        sub_links = "".join(f'<li><a href="{slug}.html">{escape(name)}</a></li>' for slug, name in subs)
        sub = f'<ul class="gnb-sub">{sub_links}</ul>' if subs else ""
        items.append(
            f'<li class="gnb-item" data-key="{key}"><a class="gnb-link" href="{target}"{mark}>{escape(label)}</a>{sub}</li>'
        )
        mobile_subs = f'<ul>{sub_links}</ul>' if subs else ""
        mobile.append(f'<li><a class="m-top" href="{target}">{escape(label)}</a>{mobile_subs}</li>')
    return "".join(items), "".join(mobile)


def footer():
    links = [
        (INSTAGRAM, "instagram", "인스타그램", "@aiv_sejong"),
        (GITHUB, "github", "GitHub", "Sejong-AIV"),
        (DEPARTMENT, "school", "AI로봇학과", "세종대학교"),
        ("mailto:" + EMAIL, "mail", "이메일", EMAIL),
    ]
    cards = "".join(
        f'<li><a class="social" href="{safe_url(url)}"' + (' target="_blank" rel="noopener"' if external(url) else "")
        + f'><span class="social-icon">{icon(name)}</span><span class="social-text"><strong>{label}</strong>'
        f'<span>{escape(detail)}</span></span></a></li>'
        for url, name, label, detail in links
    )
    return f"""
<footer class="site-footer">
  <div class="wrap">
    <div class="footer-top">
      <div class="footer-brand">
        <img src="{ver("assets/logo1_blue.svg")}" alt="AIV" width="2074" height="868">
        <p>세종대학교 AI로봇학과 자율주행 동아리</p>
      </div>
      <ul class="footer-links" aria-label="바로가기">{cards}</ul>
    </div>
    <div class="footer-bottom">
      <img class="signature" src="{ver("assets/sejong_signature_kr_en.svg")}" alt="세종대학교" width="204" height="40">
      <address>{ADDRESS}</address>
      <p>© {date.today().year} Sejong University AIV<span class="footer-sep" aria-hidden="true">·</span><a class="admin-link" href="admin/" rel="nofollow">관리자</a></p>
    </div>
  </div>
</footer>"""


def absolute(path):
    return SITE_URL.rstrip("/") + "/" + path if SITE_URL else path


def social_meta(title, description, slug):
    page_url = absolute("" if slug == "index" else slug + ".html")
    tags = [
        ("property", "og:type", "website"),
        ("property", "og:site_name", SITE_NAME),
        ("property", "og:title", title),
        ("property", "og:description", description),
        ("property", "og:image", absolute("og-image.jpg")),
        ("property", "og:image:width", "1200"),
        ("property", "og:image:height", "630"),
        ("property", "og:locale", "ko_KR"),
        ("name", "twitter:card", "summary_large_image"),
    ]
    if SITE_URL:
        tags.append(("property", "og:url", page_url))
    lines = [f'  <meta {kind}="{key}" content="{escape(value, quote=True)}">' for kind, key, value in tags]
    if SITE_URL:
        lines.append(f'  <link rel="canonical" href="{escape(page_url, quote=True)}">')
    return "\n".join(lines)


def shell(title, body, section=None, home=False, description=None, slug="index"):
    menu, mobile = nav_markup(section)
    page_title = "세종대학교 AIV" if home else f"{title} | 세종대학교 AIV"
    description = description or "세종대학교 AI로봇학과 자율주행 동아리 AIV의 프로젝트와 활동을 소개합니다."
    header_class = "site-header" if home else "site-header is-solid is-static"
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="description" content="{escape(description, quote=True)}">
  <meta name="theme-color" content="#ffffff">
  <title>{escape(page_title)}</title>
{social_meta(page_title, description, slug)}
  <link rel="icon" href="{ver("assets/favicon.svg")}" type="image/svg+xml">
  <link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
  <link rel="stylesheet" href="{ver("assets/site.css")}">
  <script defer src="{ver("assets/site.js")}"></script>
</head>
<body class="{'is-home' if home else 'is-sub'}">
<a class="skip" href="#main">본문으로 이동</a>
<header class="{header_class}">
  <div class="header-inner">
    <a href="index.html" class="brand" aria-label="AIV 홈"><img src="{ver("assets/logo1_blue.svg")}" alt="" width="2074" height="868"></a>
    <nav class="gnb" aria-label="주 메뉴"><ul class="gnb-list">{menu}</ul></nav>
    <div class="header-tools">
      <a class="tool" href="{INSTAGRAM}" target="_blank" rel="noopener" aria-label="AIV 인스타그램">{icon("instagram")}</a>
      <button type="button" class="tool menu-toggle" aria-controls="mobile-menu" aria-expanded="false" aria-label="메뉴 열기">{icon("menu")}</button>
    </div>
  </div>
  <div class="gnb-panel" aria-hidden="true"></div>
</header>
<div class="mobile-menu" id="mobile-menu" hidden>
  <nav aria-label="모바일 메뉴"><ul>{mobile}</ul></nav>
</div>
<main id="main" tabindex="-1">{body}</main>
{footer()}
</body>
</html>
"""


def page_head(title, section, current, lead="", lead_edit=""):
    subs = next(subs for key, _, subs in NAV if key == section)
    tabs = ""
    if len(subs) > 1:
        tabs = '<nav class="tabs" aria-label="하위 메뉴"><div class="tabs-track">' + "".join(
            f'<a href="{slug}.html"' + (' aria-current="page"' if slug == current else "") + f">{escape(name)}</a>"
            for slug, name in subs
        ) + "</div></nav>"
    lead_html = f'<p class="page-lead"{edit(lead_edit, "multiline") if lead_edit else ""}>{escape(lead)}</p>' if lead else ""
    return f'<section class="page-head"><div class="wrap"><h1>{escape(title)}</h1>{lead_html}{tabs}</div></section>'


def detail_head(title, back_url, back_label, meta="", target=""):
    return (
        f'<section class="detail-head"><div class="wrap narrow">'
        f'<a class="back" href="{safe_url(back_url)}">{icon("back")}<span>{escape(back_label)}</span></a>'
        f'<h1{edit(target + "#title") if target else ""}>{escape(title)}</h1>' + (f'<p class="meta">{meta}</p>' if meta else "") + "</div></section>"
    )


# ------------------------------------------------------------------ content
def body_photo(entry, src, warn=True):
    """The photo a post body names, or None for outside links and missing files."""
    if urlsplit(src).scheme or src.startswith("//"):
        return None
    path = src.lstrip("/") if src.startswith("/") else cms.entry_file(entry, src.removeprefix("./"), ROOT)
    try:
        return IMAGES.photo(path)
    except ValueError as error:
        if warn:
            print(f"경고: {entry['file'].relative_to(ROOT)}: {error}")
        return None


def body_figure(entry, src, alt, caption, width=None, row=None):
    """A photo placed inside a post body. Only files from this site are shown.

    In a row of photos (row: the sources of all of them) each one takes a share of
    the width: its own aspect ratio, which gives every photo the same height, or the
    share set in the editor, in which case the photo is cropped to the height the row
    would have had, so the row stays one clean band. A lone photo with a width is
    that much of the column, centred."""
    photo = body_photo(entry, src)
    if not photo:
        return ""
    label = caption or alt
    crop = ""
    if row:
        grow = width if width else photo["w"] / photo["h"]
        layout = f' style="--grow: {grow:.4g}"'
        if width:
            others = [body_photo(entry, other, warn=False) for other in row]
            total = sum(item["w"] / item["h"] for item in others if item)
            crop = f' style="aspect-ratio: {width / 100 * total:.4g}"' if total else ""
    else:
        layout = f' style="--width: {width:.4g}%"' if width else ""
    sizes = "(max-width: 48rem) 50vw, 23rem" if row else "(max-width: 48rem) 100vw, 46rem"
    return (
        f'<figure class="media-frame{" sized" if width and not row else ""}"{layout}><a class="tile{" crop" if crop else ""}"{crop} href="{safe_url(ver(photo["src"] + ".webp"))}" data-gallery="body" '
        f'data-w="{photo["w"]}" data-h="{photo["h"]}">{image(photo, alt, sizes)}</a>'
        + (f"<figcaption>{escape(label)}</figcaption>" if label else "") + "</figure>"
    )


def editor_alt(alt):
    """Alt text without the size ratio the post editor may add ("text|0.50" or "0.50")."""
    return re.sub(r"(^|\|)\d+\.\d{2}$", "", alt).strip()


def render_body(entry, heading_ids=False):
    return markdown.render(
        entry["body"], lambda src, alt, caption, **layout: body_figure(entry, src, editor_alt(alt), caption, **layout), heading_ids
    )


def entry_photo(entry, name):
    """Photo named in an entry field, or None (with a warning) when the file is missing."""
    path = cms.entry_file(entry, text(name).removeprefix("./"), ROOT)
    if not path:
        return None
    try:
        return IMAGES.photo(path)
    except ValueError as error:
        print(f"경고: {entry['file'].relative_to(ROOT)}: {error}")
        return None


def setting_photo(path, where):
    if not text(path):
        return None
    try:
        return IMAGES.photo(text(path))
    except ValueError as error:
        print(f"경고: {where}: {error}")
        return None


def coordinates_figure():
    # Same numbers as the post: vehicle at (10, 5), cone 2 m ahead.
    def point(x, y):
        return 60 + (x - 6) * 34, 300 - (y - 2) * 34

    grid = "".join(
        f'<line x1="{point(x, 2)[0]}" y1="{point(x, 2)[1]}" x2="{point(x, 9)[0]}" y2="{point(x, 9)[1]}"/>' for x in range(6, 15)
    ) + "".join(
        f'<line x1="{point(6, y)[0]}" y1="{point(6, y)[1]}" x2="{point(14, y)[0]}" y2="{point(14, y)[1]}"/>' for y in range(2, 10)
    )
    car = point(10, 5)
    north = point(10, 7)
    east = point(12, 5)

    def cone(position, label, anchor):
        x, y = position
        return (
            f'<path d="M{x} {y - 11} L{x + 8} {y + 7} L{x - 8} {y + 7} Z" class="cone"/>'
            f'<text x="{x + anchor}" y="{y - 14}" text-anchor="{"start" if anchor > 0 else "end"}">{label}</text>'
        )

    return f"""
<figure class="figure-diagram">
  <svg viewBox="0 0 640 340" role="img" aria-labelledby="fig-coord-title">
    <title id="fig-coord-title">지도 좌표 위의 차량과 라바콘. 차량이 북쪽을 보면 라바콘은 (10, 7), 동쪽을 보면 (12, 5)에 표시됩니다.</title>
    <g class="grid">{grid}</g>
    <line class="axis" x1="{point(6, 2)[0]}" y1="{point(6, 2)[1]}" x2="{point(14.4, 2)[0]}" y2="{point(14.4, 2)[1]}"/>
    <line class="axis" x1="{point(6, 2)[0]}" y1="{point(6, 2)[1]}" x2="{point(6, 9.4)[0]}" y2="{point(6, 9.4)[1]}"/>
    <text class="axis-label" x="{point(14.4, 2)[0] + 8}" y="{point(14.4, 2)[1] + 5}">동(x)</text>
    <text class="axis-label" x="{point(6, 9.4)[0] - 6}" y="{point(6, 9.4)[1] - 8}" text-anchor="middle">북(y)</text>
    <line class="ray north" x1="{car[0]}" y1="{car[1]}" x2="{north[0]}" y2="{north[1] + 12}"/>
    <line class="ray east" x1="{car[0]}" y1="{car[1]}" x2="{east[0] - 12}" y2="{east[1]}"/>
    <rect class="car" x="{car[0] - 13}" y="{car[1] - 9}" width="26" height="18" rx="5"/>
    <text x="{car[0] - 18}" y="{car[1] + 28}" text-anchor="middle">차량 (10, 5)</text>
    {cone(north, "북쪽을 볼 때 (10, 7)", 14)}
    {cone(east, "동쪽을 볼 때 (12, 5)", 14)}
  </svg>
  <figcaption>같은 위치에서 차량이 보는 방향만 바꿨을 때, 차량 앞 2m 라바콘이 지도에 찍히는 위치</figcaption>
</figure>"""


def recruitment_content(info, entry):
    """Current call for members. entry is the linked recruit post (for its poster), or None."""
    if not info or not info.get("title"):
        return empty("모집 일정과 지원 절차는 확정되는 대로 안내합니다.")
    first, last = date.fromisoformat(info["start"]), date.fromisoformat(info["end"])
    if first > last:
        raise ContentError("모집 안내: 접수 시작일이 마감일보다 늦습니다")
    poster = ""
    if entry and entry["photos"]:
        photo = entry["photos"][0]
        poster = (
            f'<a class="recruit-poster tile" href="{safe_url(ver(photo["src"] + ".webp"))}" data-gallery="poster" '
            f'data-w="{photo["w"]}" data-h="{photo["h"]}"{edit(entry["target"], "entry")}>'
            + image(photo, f'{info["title"]} 포스터', "(max-width: 56rem) 100vw, 26rem") + "</a>"
        )
    steps = "".join(
        f'<li><span class="step-num">{number}</span><strong{edit(f"settings/recruitment#steps.{number - 1}.title")}>{escape(step["title"])}</strong>'
        f'<span{edit(f"settings/recruitment#steps.{number - 1}.when")}>{escape(step["when"])}</span></li>'
        for number, step in enumerate(info.get("steps", []), start=1)
    )
    teams = " · ".join(escape(team) for team in info.get("teams", []))
    apply = (
        f'<p id="apply" data-start="{first.isoformat()}" data-end="{last.isoformat()}" hidden>'
        f'{link(info["url"], "지원서 작성하기", "btn btn-primary")}</p>'
        if info.get("url") else ""
    )
    original = f'<a class="text-arrow" href="recruit-{entry["code"]}.html">공고 전문 보기 {icon("arrow")}</a>' if entry else ""
    upcoming = (
        f'<div class="next-recruit" data-end="{last.isoformat()}"><p{edit("settings/recruitment#next", "multiline")}>{escape(info["next"])}</p>'
        f'<a class="text-arrow" href="{INSTAGRAM}" target="_blank" rel="noopener">인스타그램에서 소식 받기 {icon("arrow")}</a></div>'
        if info.get("next") else ""
    )
    return f"""
    <div class="recruit-layout">
      {poster}
      <div class="recruit-info">
        <h2{edit("settings/recruitment#title")}>{escape(info["title"])}</h2>
        <p class="recruit-status" data-start="{first.isoformat()}" data-end="{last.isoformat()}"{edit("settings/recruitment", "list")}>서류 접수 {day_text(info["start"])} ~ {day_text(info["end"])}</p>
        {upcoming}
        <dl class="facts">
          <dt>모집 대상</dt><dd{edit("settings/recruitment#eligibility", "multiline")}>{escape(info["eligibility"])}</dd>
          <dt>모집 분야</dt><dd{edit("settings/recruitment", "list")}>{teams}</dd>
          <dt>지원 방법</dt><dd>1차 구글 폼 서류 지원, 2차 대면 면접</dd>
        </dl>
        <ol class="steps">{steps}</ol>
        {apply}
        {original}
      </div>
    </div>"""


def youtube_id(url):
    """Video id of a YouTube watch/short/embed link, or ""."""
    parts = urlsplit(url)
    if parts.netloc.endswith("youtu.be"):
        candidate = parts.path.strip("/")
    elif "youtube.com" in parts.netloc:
        query = dict(pair.split("=", 1) for pair in parts.query.split("&") if "=" in pair)
        candidate = query.get("v") or parts.path.rstrip("/").rsplit("/", 1)[-1]
    else:
        return ""
    return candidate if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", candidate or "") else ""


def project_feature(project):
    """Wide card linking to a project page (home and project list)."""
    photo = project["cover"] or project["poster"]
    meta = " · ".join(part for part in (project["competition"], project["period"]) if part)
    return f"""
        <a class="feature" href="project-{project["slug"]}.html"{edit(project["target"], "entry")}>
          <div class="feature-media">{image(photo, "", "(max-width: 56rem) 100vw, 55vw") if photo else ""}</div>
          <div class="feature-copy">
            {f'<p class="feature-meta">{escape(meta)}</p>' if meta else ""}
            <h3{edit(project["target"] + "#title")}>{escape(project["title"])}</h3>
            <p{edit(project["target"] + "#summary", "multiline")}>{escape(project["summary"])}</p>
            <span class="text-arrow">프로젝트 자세히 보기 {icon("arrow")}</span>
          </div>
        </a>"""


def project_video(project):
    if project["youtube"] and youtube_id(project["youtube"]):
        vid = youtube_id(project["youtube"])
        return (
            f'<figure class="media-frame video-frame"><div class="embed">'
            f'<iframe src="https://www.youtube-nocookie.com/embed/{vid}" title="{escape(project["title"], quote=True)} 영상" loading="lazy" '
            f'allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen" referrerpolicy="strict-origin-when-cross-origin"></iframe>'
            f"</div></figure>"
        )
    if project["video"]:
        poster = f' poster="{safe_url(ver(project["poster"]["src"] + ".webp"))}"' if project["poster"] else ""
        return (
            f'<figure class="media-frame video-frame"><video controls preload="none" playsinline{poster} aria-label="{escape(project["title"], quote=True)} 주행 영상">'
            f'<source src="{safe_url(project["video"])}" type="video/mp4"><a href="{safe_url(project["video"])}">영상 열기</a></video></figure>'
        )
    return ""


# ------------------------------------------------------------------- cards
def post_card(entry, url, photo, kind_label="", size="(max-width: 40rem) 100vw, (max-width: 70rem) 50vw, 26rem"):
    when = date_range(entry)
    place = f'<span class="place">{escape(entry["place"])}</span>' if entry.get("place") else ""
    label = f"<span>{escape(kind_label)}</span>" if kind_label else ""
    year = f' data-year="{item_year(entry)}"'
    return (
        f'<li class="card"{year}><a href="{safe_url(url)}"{edit(entry["target"], "entry")}>'
        f'<div class="card-media">{image(photo, "", size) if photo else ""}</div>'
        f'<div class="card-body"><p class="card-meta">{when}{label}{place}</p>'
        f'<h3{edit(entry["target"] + "#title")}>{escape(entry["title"])}</h3>'
        + (f'<p class="card-text"{edit(entry["target"] + "#summary", "multiline")}>{escape(entry["summary"])}</p>' if entry.get("summary") else "")
        + "</div></a></li>"
    )


def press_card(item, video=False):
    photo = item.get("photo")
    play = f'<span class="play">{icon("play")}</span>' if video else ""
    source = escape(item.get("channel") if video else item.get("outlet", ""))
    return (
        f'<li class="card press-card"><a href="{safe_url(item["url"])}" target="_blank" rel="noopener"{edit(item["target"], "item")}>'
        f'<div class="card-media{" video" if video else ""}">{image(photo, "", "(max-width: 40rem) 100vw, 26rem") if photo else ""}{play}</div>'
        f'<div class="card-body"><p class="card-meta"><span>{source}</span>{time_label(item.get("date"))}</p>'
        f'<h3>{escape(item["title"])}</h3>'
        f'<span class="card-link">{"영상 보기" if video else "기사 원문"} {icon("external")}</span></div></a></li>'
    )


# -------------------------------------------------------------------- site
# Instagram post kinds: list page each detail page links back to, and its top menu
POST_KINDS = ("activity", "news", "seminar", "recruit")
POST_BACK = {
    "activity": ("activity.html", "활동 기록", "activity"),
    "news": ("news.html", "동아리 소식", "news"),
    "seminar": ("seminars.html", "세미나 자료", "library"),
    "recruit": ("recruit-history.html", "지난 모집", "recruit"),
}


def load_post(entry, kind):
    """An activity/news/seminar/recruit post folder as the dict the page templates use."""
    meta, where = entry["meta"], entry["file"].relative_to(ROOT)
    photos = [photo for photo in (entry_photo(entry, name) for name in meta.get("photos") or []) if photo]
    cover = entry_photo(entry, meta.get("cover")) or (photos[0] if photos else None)
    body, _ = render_body(entry)
    instagram = text(meta.get("instagram"))
    if instagram:
        safe_url(instagram)
    return {
        "code": entry["slug"], "kind": kind, "title": text(meta["title"]),
        "date": day(meta.get("date"), where), "end": day(meta.get("end"), where, required=False),
        "place": text(meta.get("place")), "summary": text(meta.get("summary")), "part": text(meta.get("part")),
        "photos": photos, "coverPhoto": cover, "body": body, "instagram": instagram,
        "project": text(meta.get("project")), "target": f'{entry["dir"].parent.name}/{entry["slug"]}',
    }


def load_project(entry):
    meta, where = entry["meta"], entry["file"].relative_to(ROOT)
    body, headings = render_body(entry, heading_ids=True)
    video = text(meta.get("video"))
    youtube = text(meta.get("youtube"))
    if youtube:
        safe_url(youtube)
    return {
        "slug": entry["slug"], "title": text(meta["title"]), "competition": text(meta.get("competition")),
        "period": text(meta.get("period")), "vehicle": text(meta.get("vehicle")), "result": text(meta.get("result")),
        "parts": [text(part) for part in meta.get("parts") or [] if text(part)],
        "summary": text(meta.get("summary")), "cover": entry_photo(entry, meta.get("cover")),
        "gallery": [photo for photo in (entry_photo(entry, name) for name in meta.get("gallery") or []) if photo],
        "featured": bool(meta.get("featured")), "order": int(meta.get("order") or 100),
        "video": IMAGES.file(cms.entry_file(entry, video.removeprefix("./"), ROOT)) if video else "",
        "poster": entry_photo(entry, meta.get("video_poster")), "youtube": youtube,
        "activities": [text(code) for code in meta.get("activities") or [] if text(code)],
        "links": [{"title": text(item.get("title")), "url": text(item.get("url")), "source": text(item.get("source"))}
                  for item in meta.get("links") or [] if text(item.get("title")) and text(item.get("url"))],
        "body": body, "headings": headings, "where": where, "target": f'projects/{entry["slug"]}',
    }


def load_highlights():
    """Instagram highlight photos per generation folder (assets/media/highlights/aiv-N)."""
    found = {}
    for folder in sorted((ROOT / "assets" / "media" / "highlights").iterdir()):
        files = [path for path in folder.glob("*.webp") if not path.stem.endswith("-s")]
        files.sort(key=lambda path: int(re.sub(r"\D", "", path.stem) or 0))
        found[folder.name.upper()] = [IMAGES.photo(path.relative_to(ROOT).as_posix()) for path in files]
    return found


def load_site():
    """Everything the admin page edits, read from content/."""
    posts = [load_post(entry, kind) for folder, kind in cms.POST_FOLDERS.items() for entry in cms.entries(ROOT, folder)]
    blog = []
    for entry in cms.entries(ROOT, "blog"):
        meta, where = entry["meta"], entry["file"].relative_to(ROOT)
        body, headings = render_body(entry, heading_ids=True)
        blog.append({
            "slug": entry["slug"], "title": text(meta["title"]), "date": day(meta.get("date"), where),
            "author": text(meta.get("author")) or "AIV 기술 블로그", "part": text(meta.get("part")),
            "summary": text(meta.get("summary")), "figure": text(meta.get("figure")), "note": text(meta.get("note")),
            "body": body, "headings": headings, "length": markdown.plain_length(entry["body"]),
            "target": f'blog/{entry["slug"]}',
        })
    projects = sorted((load_project(entry) for entry in cms.entries(ROOT, "projects")), key=lambda item: (item["order"], item["title"]))
    setting = lambda name, default=None: cms.settings(ROOT, name, default)  # noqa: E731

    slides = []
    for number, slide in enumerate(setting("hero")["slides"], start=1):
        focus = (min(100, max(0, float(slide.get("focus_x", 50)))) / 100, min(100, max(0, float(slide.get("focus_y", 50)))) / 100)
        photo = IMAGES.hero(text(slide["image"]), focus, number)
        slides.append({**photo, "alt": text(slide.get("alt"))})

    history = []
    for index, item in enumerate(setting("history")["items"]):
        where = f'연혁 "{item.get("title")}"'
        entry = {"title": text(item["title"]), "date": day(item.get("date"), where, required=False),
                 "end": day(item.get("end"), where, required=False), "award": bool(item.get("award")),
                 "target": f"settings/history#items.{index}"}
        if not entry["date"]:
            entry["year"] = int(item.get("year") or 0)
            if not entry["year"]:
                raise ContentError(f"{where}: 날짜나 연도가 필요합니다")
        if text(item.get("post")):
            entry["url"] = f'activity-{text(item["post"])}.html'
        elif text(item.get("link")):
            entry["url"] = text(item["link"])
        history.append(entry)

    def press_items(items, where, field):
        return [{**item, "title": text(item["title"]), "date": day(item.get("date"), where, required=False),
                 "photo": setting_photo(item.get("image"), where), "target": f"settings/press#{field}.{index}"}
                for index, item in enumerate(items)]

    press = setting("press")
    highlights = load_highlights()
    generations = []
    for index, item in enumerate(setting("generations")["items"]):
        folder = text(item.get("folder")) or f'AIV-{item["number"]}'
        extra = [setting_photo(path, f'{item["number"]}기 사진') for path in item.get("photos") or []]
        highlights[folder] = highlights.get(folder, []) + [photo for photo in extra if photo]
        generations.append({**item, "folder": folder, "target": f"settings/generations#items.{index}"})
    equipment = [{**item, "photo": setting_photo(item.get("photo"), "장비 " + text(item.get("title"))), "target": f"settings/equipment#items.{index}"}
                 for index, item in enumerate(setting("equipment")["items"])]
    members = [{**item, "photo": setting_photo(item.get("photo"), "부원 " + text(item.get("name"))), "target": f"settings/members#items.{index}"}
               for index, item in enumerate(setting("members")["items"])]
    pages = setting("pages")
    for key in ("awards_image", "join_image"):
        pages["home"][key + "_photo"] = setting_photo(pages["home"].get(key), "홈 사진")
    pages["about"]["image_photo"] = setting_photo(pages["about"].get("image"), "소개 사진")
    rules = setting("rules", {})
    return {
        "posts": posts, "blog": blog, "projects": projects, "hero": slides, "history": history,
        "recruitment": setting("recruitment", {}), "faq": setting("faq")["items"],
        "generations": generations, "highlights": highlights,
        "equipment": equipment, "members": members,
        "articles": press_items(press.get("articles", []), "언론 보도", "articles"), "videos": press_items(press.get("videos", []), "영상", "videos"),
        "events": setting("events", {"items": []})["items"], "seminars": setting("seminar-files", {"items": []})["items"],
        "rules": rules if text(rules.get("url")) else None, "pages": pages,
    }


class SiteBuilder:
    """Renders every page of the site into self.pages (slug -> HTML), one method per top menu."""

    def __init__(self, data):
        self.data = data
        self.pages = {}
        self.entries = data["posts"]
        self.by_kind = {kind: dated([entry for entry in self.entries if entry["kind"] == kind]) for kind in POST_KINDS}
        self.activities = self.by_kind["activity"]
        self.history = data["history"]
        for item in self.history:
            date_range(item)
            if item.get("url"):
                safe_url(item["url"])
        self.articles = dated(data["articles"])
        self.videos = dated(data["videos"])
        self.projects_by_slug = {project["slug"]: project for project in data["projects"]}

    def render(self):
        self.post_pages()
        self.home()
        self.about()
        self.activity()
        self.news()
        self.library()
        self.recruit()
        self.contact()
        return self.pages

    def page(self, slug, title, body, section=None, home=False, description=None):
        if slug in self.pages:
            raise ValueError(f"Duplicate page: {slug}")
        self.pages[slug] = shell(title, body, section=section, home=home, description=description, slug=slug)

    @staticmethod
    def wrap(inner, cls="page-body"):
        return f'<div class="wrap {cls}">{inner}</div>'

    @staticmethod
    def entry_url(entry):
        return f'{entry["kind"]}-{entry["code"]}.html'

    def post_pages(self):
        """Detail page for every Instagram based post (activity, news, seminar, recruit)."""
        page, wrap, entry_url, by_kind = self.page, self.wrap, self.entry_url, self.by_kind
        for kind, items in by_kind.items():
            for index, entry in enumerate(items):
                back_url, back_label, section = POST_BACK[kind]
                meta = date_range(entry) + (f'<span>{escape(entry["place"])}</span>' if entry.get("place") else "")
                caption = entry["body"]
                project = self.projects_by_slug.get(entry["project"])
                related = (
                    f'<p><a class="text-arrow" href="project-{project["slug"]}.html">관련 프로젝트: {escape(project["title"])} {icon("arrow")}</a></p>'
                    if project else ""
                )
                if kind == "seminar":
                    slides = "".join(
                        f'<figure class="slide"><a class="tile" href="{safe_url(ver(photo["src"] + ".webp"))}" data-gallery="slides" '
                        f'data-w="{photo["w"]}" data-h="{photo["h"]}">'
                        + image(photo, f'{entry["title"]} 발표 자료 {number}쪽', "(max-width: 48rem) 100vw, 46rem", large=True)
                        + f'</a><figcaption>{number} / {len(entry["photos"])}</figcaption></figure>'
                        for number, photo in enumerate(entry["photos"], start=1)
                    )
                    media_html = f'<div class="slides">{slides}</div>'
                else:
                    media_html = gallery(entry["photos"], "post", entry["title"])
                if media_html:
                    media_html = f'<div{edit(entry["target"], "entry")}>{media_html}</div>'
                neighbours = ""
                newer = items[index - 1] if index > 0 else None
                older = items[index + 1] if index + 1 < len(items) else None
                if newer or older:
                    neighbours = '<nav class="post-nav" aria-label="이전 글과 다음 글">' + (
                        f'<a class="prev" href="{entry_url(older)}"><span>이전</span><strong>{escape(older["title"])}</strong></a>' if older else "<span></span>"
                    ) + (
                        f'<a class="next" href="{entry_url(newer)}"><span>다음</span><strong>{escape(newer["title"])}</strong></a>' if newer else ""
                    ) + "</nav>"
                summary = f'<p class="detail-lead"{edit(entry["target"] + "#summary", "multiline")}>{escape(entry["summary"])}</p>' if entry.get("summary") else ""
                original = (
                    f'<p class="source-link">{link(entry["instagram"], icon("instagram") + "<span>인스타그램 원문 보기</span>", "chip-link", raw=True)}</p>'
                    if entry.get("instagram") else ""
                )
                body = detail_head(entry["title"], back_url, back_label, meta, entry["target"]) + wrap(
                    f'<div class="narrow prose">{summary}<div{edit(entry["target"], "entry")}>{caption}</div>{related}{original}</div>{media_html}{neighbours}',
                    "detail-body",
                )
                page(entry_url(entry)[:-5], entry["title"], body, section=section, description=entry.get("summary"))

    def home(self):
        """Home page: hero, intro, featured project, awards, recent posts, press, join banner."""
        page, entry_url, activities, history, articles = self.page, self.entry_url, self.activities, self.history, self.articles
        copy = self.data["pages"]["home"]
        here = "settings/pages#home."
        slides = self.data["hero"]
        if not slides:
            raise ContentError("대문 사진이 한 장도 없습니다 (content/settings/hero.json)")
        hero_slides = "".join(
            f'<figure class="hero-slide{" is-active" if number == 0 else ""}" data-slide="{number}">'
            f'<picture><source media="(max-width: 47.99rem)" srcset="{ver(slide["src"] + "-m.webp")}">'
            f'<img src="{ver(slide["src"] + ".webp")}" width="{slide["w"]}" height="{slide["h"]}" alt="{escape(slide["alt"], quote=True)}"'
            + (' fetchpriority="high"' if number == 0 else ' loading="lazy" decoding="async"')
            + "></picture></figure>"
            for number, slide in enumerate(slides)
        )
        dots = "".join(
            f'<button type="button" class="hero-dot{" is-active" if number == 0 else ""}" data-go="{number}" aria-label="{number + 1}번째 사진 보기"><span></span></button>'
            for number in range(len(slides))
        )
        hero = f"""
        <section class="hero" aria-label="AIV 대표 사진"{edit("settings/hero#slides", "list")}>
          <div class="hero-slides">{hero_slides}</div>
          <div class="hero-shade" aria-hidden="true"></div>
          <div class="wrap hero-copy">
            <h1{edit(here + "hero_title")}>{escape(copy["hero_title"])}</h1>
            <p{edit(here + "hero_text", "multiline")}>{escape(copy["hero_text"])}</p>
            <div class="actions"><a class="btn btn-light" href="projects.html">프로젝트 보기</a><a class="link-light" href="recruit.html">모집 안내 {icon("arrow")}</a></div>
          </div>
          <div class="wrap hero-controls">
            <div class="hero-dots">{dots}</div>
            <button type="button" class="hero-pause" aria-pressed="false" aria-label="자동 넘김 멈추기"><span class="pause-bars" aria-hidden="true"></span></button>
          </div>
        </section>"""
        parts_row = "".join(
            f'<li><strong>{escape(part["name"])}</strong><span class="part-ko">{escape(part["korean"])}</span>'
            f'<p{edit(f"settings/pages#parts.{index}.text", "multiline")}>{escape(part["text"])}</p></li>'
            for index, part in enumerate(self.data["pages"]["parts"][:4])
        )
        intro = f"""
        <section class="home-intro">
          <div class="wrap">
            <div class="intro-top">
              <h2 class="statement"{edit(here + "intro_title", "multiline")}>{escape(copy["intro_title"])}</h2>
              <div class="intro-copy">
                <p{edit(here + "intro_text", "multiline")}>{escape(copy["intro_text"])}</p>
                <a class="text-arrow" href="about.html">AIV 소개 {icon("arrow")}</a>
              </div>
            </div>
            <ul class="parts-row">{parts_row}</ul>
          </div>
        </section>"""
        awards = [item for item in dated(history) if item.get("award")][:5]
        award_rows = "".join(
            f'<li><span class="award-year">{item_year(item)}</span>'
            + (link(item["url"], item["title"]) if item.get("url") else f"<span>{escape(item['title'])}</span>")
            + "</li>"
            for item in awards
        )
        award_photo = copy.get("awards_image_photo")
        achievements = f"""
        <section class="band-dark">
          <div class="wrap achievements">
            <div class="achievements-copy">
              <h2{edit(here + "awards_title")}>{escape(copy["awards_title"])}</h2>
              <ul class="award-list"{edit("settings/history#items", "list")}>{award_rows}</ul>
              <a class="text-arrow light" href="history.html">전체 연혁 보기 {icon("arrow")}</a>
            </div>
            <div class="achievements-media"{edit(here + "awards_image", "image")}>{image(award_photo, copy["awards_alt"], "(max-width: 56rem) 100vw, 40vw") if award_photo else ""}</div>
          </div>
        </section>"""
        recent_cards = "".join(
            post_card(entry, entry_url(entry), entry["coverPhoto"]) for entry in activities[:5]
        )
        recent = f"""
        <section class="section">
          <div class="wrap">
            <div class="section-head"><h2>최근 활동</h2><a class="text-arrow" href="activity.html">활동 기록 전체 {icon("arrow")}</a></div>
            <ul class="cards cards-feature">{recent_cards}</ul>
          </div>
        </section>"""
        features = self.featured_projects()
        featured = f"""
        <section class="section section-wash">
          <div class="wrap">
            <div class="section-head"><h2>대표 프로젝트</h2><a class="text-arrow" href="projects.html">프로젝트 전체 {icon("arrow")}</a></div>
            <ul class="project-list project-pair">{"".join(f"<li>{card}</li>" for card in features)}</ul>
          </div>
        </section>""" if features else ""
        press_section = f"""
        <section class="section">
          <div class="wrap">
            <div class="section-head"><h2>언론에 소개된 AIV</h2><a class="text-arrow" href="press.html">언론 보도 전체 {icon("arrow")}</a></div>
            <ul class="cards cards-3">{"".join(press_card(item) for item in articles[:3])}</ul>
          </div>
        </section>"""
        join_photo = copy.get("join_image_photo")
        join = f"""
        <section class="join"{edit(here + "join_image", "image")}>
          <div class="join-media">{image(join_photo, "", "100vw") if join_photo else ""}</div>
          <div class="wrap join-copy">
            <h2{edit(here + "join_title")}>{escape(copy["join_title"])}</h2>
            <p{edit(here + "join_text", "multiline")}>{escape(copy["join_text"])}</p>
            <a class="btn btn-light" href="recruit.html">모집 안내 보기</a>
          </div>
        </section>"""
        page("index", "홈", hero + intro + featured + achievements + recent + press_section + join, home=True)

    def featured_projects(self, limit=2):
        """Cards of the featured projects for the home page (the first project when none is marked)."""
        projects = self.data["projects"]
        chosen = [item for item in projects if item["featured"]][:limit] or projects[:1]
        return [project_feature(project) for project in chosen]

    def about(self):
        """About menu: introduction, history, people, equipment, rules."""
        data, page, wrap, history = self.data, self.page, self.wrap, self.history
        copy = data["pages"]["about"]
        here = "settings/pages#about."
        team_photo = copy.get("image_photo")
        parts = "".join(
            f'<li><strong>{escape(part["name"])}</strong><span>{escape(part["korean"])}</span>'
            f'<p{edit(f"settings/pages#parts.{index}.text", "multiline")}>{escape(part["text"])}</p></li>'
            for index, part in enumerate(data["pages"]["parts"])
        )
        activities = "".join(
            f'<li><h3{edit(f"{here}activities.{index}.title")}>{escape(item["title"])}</h3>'
            f'<p{edit(f"{here}activities.{index}.text", "multiline")}>{escape(item["text"])}</p>'
            f'<a class="text-arrow" href="{target}">{label} {icon("arrow")}</a></li>'
            for index, (item, (target, label)) in enumerate(zip(
                copy["activities"], [("activity.html", "활동 기록"), ("seminars.html", "세미나 자료"), ("library.html", "기술 블로그")]
            ))
        )
        careers = "".join(f'<li{edit(f"{here}careers.{index}")}>{escape(item)}</li>' for index, item in enumerate(copy["careers"]))
        advisors = [person for person in data["members"] if person["role"] == "advisor"]
        advisor_text = ", ".join(f'{person["department"]} {person["name"]} 교수' for person in advisors)
        about = page_head("AIV 소개", "about", "about") + wrap(f"""
          <div class="split">
            <div class="split-copy">
              <h2{edit(here + "title")}>{escape(copy["title"])}</h2>
              <p{edit(here + "text", "multiline")}>{escape(copy["text"])}</p>
              <p{edit("settings/members#items", "list")}>{escape(advisor_text)}의 지도를 받으며, 대회 출전과 정기 세미나, 기술 자료 공유를 중심으로 활동합니다.</p>
            </div>
            <figure class="split-media"{edit(here + "image", "image")}>{image(team_photo, copy["image_alt"], "(max-width: 56rem) 100vw, 45vw") if team_photo else ""}</figure>
          </div>
          <section class="block">
            <h2>이렇게 활동합니다</h2>
            <ul class="trio">{activities}</ul>
          </section>
          <section class="block">
            <h2>다섯 개 파트가 한 대의 차를 움직입니다</h2>
            <ul class="part-grid">{parts}</ul>
          </section>
          <section class="block">
            <h2>졸업 후 진로</h2>
            <ul class="plain-list">{careers}</ul>
          </section>""")
        page("about", "AIV 소개", about, section="about")

        years = sorted({item_year(item) for item in history}, reverse=True)
        timeline = "".join(
            f'<section class="year-block"><h2 class="year">{year}</h2><ol class="timeline">'
            + "".join(
                f'<li class="{"is-award" if item.get("award") else ""}"{edit(item["target"], "item")}><span class="when">{date_range(item) if item.get("date") else "연중"}</span>'
                + (f'<span class="what">{link(item["url"], item["title"])}</span>' if item.get("url") else f'<span class="what">{escape(item["title"])}</span>')
                + "</li>"
                for item in dated([entry for entry in history if item_year(entry) == year])
            )
            + "</ol></section>"
            for year in years
        )
        page("history", "연혁", page_head("연혁", "about", "history") + wrap(f'<div class="history">{timeline}</div>'), section="about")

        def member_group(role, generation=None):
            people = [person for person in data["members"] if person["role"] == role]
            if generation is not None:
                people = [person for person in people if text(person.get("generation")) == generation]
            if not people:
                return empty("공개된 프로필이 없습니다.")
            cards = []
            for person in people:
                identifier = f"{role}-{data['members'].index(person)}"
                name = escape(person["name"])
                details = (("generation", "기수"), ("part", "파트"), ("department", "학과"), ("interests", "관심 분야"), ("bio", "소개"))
                photo = safe_url(ver(person["photo"]["src"] + "-s.webp") if person.get("photo") else "assets/profile.svg")
                portrait = "" if role == "alumni" else f'<img loading="lazy" width="120" height="160" src="{photo}" alt="">'
                if generation is not None:  # the group heading already says 3기/4기: part and department on their own lines
                    summary = "".join(f"<span>{escape(str(person[key]))}</span>" for key in ("part", "department") if person.get(key))
                else:
                    summary = escape(" · ".join(str(person[key]) for key, _ in details[:3] if person.get(key)))
                title = " 교수" if role == "advisor" else ""
                meta = f'<span class="person-meta">{summary}</span>' if summary and role != "alumni" else ""
                fields = "".join(f"<dt>{label}</dt><dd>{escape(str(person[key]))}</dd>" for key, label in details if person.get(key))
                cards.append(f"""
                <li{edit(person["target"], "item")}>
                  <button type="button" class="person" aria-haspopup="dialog" data-dialog="{identifier}">
                    {portrait}<strong>{name}{title}</strong>{meta}
                  </button>
                  <dialog id="{identifier}" class="sheet" aria-labelledby="{identifier}-name">
                    <h2 id="{identifier}-name">{name}{title}</h2>
                    {f'<dl class="facts">{fields}</dl>' if fields else ''}
                    <form method="dialog"><button type="submit" class="btn btn-primary" autofocus>닫기</button></form>
                  </dialog>
                </li>""")
            return f'<ul class="people{" alumni" if role == "alumni" else ""}">{"".join(cards)}</ul>'

        def active_members():
            """Active members, one list per generation (3기, 4기, ...) when generations are filled in."""
            generations = sorted(
                {text(person.get("generation")) for person in data["members"] if person["role"] == "member"},
                key=lambda value: (not value, int(re.sub(r"\D", "", value) or 0)),
            )
            if not any(generations):
                return member_group("member")
            return "".join(
                f'<h3 class="people-group">{escape(generation or "기수 미정")}</h3>{member_group("member", generation)}'
                for generation in generations
            )

        people = "".join(
            f'<section class="block"><h2>{label}</h2>{active_members() if role == "member" else member_group(role)}</section>'
            for role, label in (("advisor", "지도교수"), ("member", "활동 부원"), ("alumni", "졸업생"))
        )
        page("people", "부원", page_head("부원", "about", "people") + wrap(people), section="about")

        groups = []
        for group in dict.fromkeys(item["group"] for item in data["equipment"]):
            items = [item for item in data["equipment"] if item["group"] == group]
            if group == "차량 플랫폼":
                cards = "".join(
                    f'<li class="platform"><div class="platform-media"{edit(item["target"] + ".photo", "image")}>'
                    + (image(item["photo"], text(item.get("alt")), "(max-width: 48rem) 100vw, 30vw") if item.get("photo") else "")
                    + f'</div><h3{edit(item["target"] + ".title")}>{escape(item["title"])}</h3>'
                    f'<p{edit(item["target"] + ".purpose", "multiline")}>{escape(item["purpose"])}</p></li>'
                    for item in items
                )
                groups.append(f'<section class="block"><h2>{escape(group)}</h2><ul class="platforms">{cards}</ul></section>')
            else:
                rows = "".join(
                    f'<dt{edit(item["target"] + ".title")}>{escape(item["title"])}</dt>'
                    f'<dd{edit(item["target"] + ".purpose", "multiline")}>{escape(item["purpose"])}</dd>'
                    for item in items
                )
                groups.append(f'<section class="block"><h2>{escape(group)}</h2><dl class="spec-list">{rows}</dl></section>')
        page("equipment", "보유 장비", page_head("보유 장비", "about", "equipment") + wrap("".join(groups)), section="about")

        rules = (
            f'<p>{link(data["rules"]["url"], data["rules"]["title"])}</p>' if data["rules"] else
            '<div class="empty-state"><h2>회칙을 준비하고 있습니다</h2><p>회칙이 확정되는 대로 이곳에 공개합니다.</p></div>'
        )
        page("rules", "회칙", page_head("회칙", "about", "rules") + wrap(rules), section="about")

    def activity(self):
        """Activity menu: activity log, generations, projects, calendar."""
        data, page, wrap, entry_url, activities, history = self.data, self.page, self.wrap, self.entry_url, self.activities, self.history
        activity_years = sorted({item_year(entry) for entry in activities}, reverse=True)
        filters = '<div class="segmented" role="group" aria-label="연도 선택" data-filter="activity-cards" hidden>' + "".join(
            f'<button type="button" data-value="{value}" aria-pressed="{"true" if value == "all" else "false"}">{label}</button>'
            for value, label in [("all", "전체")] + [(str(year), f"{year}") for year in activity_years]
        ) + "</div>"
        activity_cards = "".join(post_card(entry, entry_url(entry), entry["coverPhoto"]) for entry in activities)
        page(
            "activity", "활동 기록",
            page_head("활동 기록", "activity", "activity") + wrap(filters + f'<ul class="cards cards-3" id="activity-cards">{activity_cards}</ul>'),
            section="activity",
        )

        generations = data["generations"]
        generation_cards = "".join(
            f'<li class="gen-card"><a href="generation-{gen["number"]}.html">'
            f'<div class="gen-stack">'
            + "".join(image(photo, "", "12rem") for photo in data["highlights"][gen["folder"]][:3])
            + f'</div><div class="gen-copy"><h2>{gen["number"]}기<span>{gen["year"]}</span></h2>'
            f'<p{edit(gen["target"] + ".summary", "multiline")}>{escape(gen["summary"])}</p><span class="text-arrow">사진 {len(data["highlights"][gen["folder"]])}장 보기 {icon("arrow")}</span></div></a></li>'
            for gen in generations
        )
        page(
            "generations", "기수별 기록",
            page_head("기수별 기록", "activity", "generations", self.data["pages"]["leads"]["generations"], "settings/pages#leads.generations")
            + wrap(f'<ul class="gen-list">{generation_cards}</ul>'),
            section="activity",
        )
        for gen in generations:
            photos = data["highlights"][gen["folder"]]
            switch = '<nav class="segmented as-links" aria-label="기수 선택">' + "".join(
                f'<a href="generation-{other["number"]}.html"' + (' aria-current="page"' if other is gen else "") + f'>{other["number"]}기</a>'
                for other in generations
            ) + "</nav>"
            body = page_head(f'{gen["number"]}기 기록', "activity", "generations") + wrap(
                f'<div class="gen-intro">{switch}<p>{escape(gen["summary"])} 사진 {len(photos)}장</p></div>'
                + gallery(photos, f'gen{gen["number"]}', f'{gen["number"]}기 기록', "masonry stories")
            )
            page(f'generation-{gen["number"]}', f'{gen["number"]}기 기록', body, section="activity")

        self.project_pages()

        calendar_items = [item for item in history if item.get("date")] + data["events"]
        for item in calendar_items:
            date_range(item)
        schedule_json = json.dumps(
            [{key: item[key] for key in ("date", "end", "title", "url") if item.get(key)} for item in calendar_items],
            ensure_ascii=False,
        ).replace("<", r"<")
        recent_events = "".join(
            f'<li><span class="when">{date_range(item)}</span>'
            + (link(item["url"], item["title"]) if item.get("url") else f"<span>{escape(item['title'])}</span>") + "</li>"
            for item in dated(calendar_items)[:6]
        )
        calendar = f"""
        <div class="schedule">
          <div class="calendar" hidden>
            <div class="month-controls"><button type="button" id="prev" aria-label="이전 달">{icon("back")}</button><strong id="month" aria-live="polite"></strong><button type="button" id="next" aria-label="다음 달">{icon("arrow")}</button></div>
            <table>
              <caption class="sr-only" id="month-caption"></caption>
              <thead><tr>{"".join(f'<th scope="col">{day}</th>' for day in "일월화수목금토")}</tr></thead>
              <tbody id="month-days"></tbody>
            </table>
            <ul class="schedule-list" id="month-events"></ul>
            <p id="month-empty" class="empty" hidden>이달에 등록된 일정이 없습니다.</p>
          </div>
          <aside class="recent-events"><h2>최근 일정</h2><ul class="event-list">{recent_events}</ul></aside>
        </div>
        <noscript><p>달력을 보려면 브라우저에서 JavaScript를 켜 주세요.</p></noscript>
        <script type="application/json" id="events">{schedule_json}</script>"""
        page("schedule", "활동 일정", page_head("활동 일정", "activity", "schedule") + wrap(calendar), section="activity")

    def project_pages(self):
        """Project list and one page per project (content/projects)."""
        page, wrap, entry_url = self.page, self.wrap, self.entry_url
        projects = self.data["projects"]
        activities = {entry["code"]: entry for entry in self.activities}
        cards = "".join(f"<li>{project_feature(project).replace('<h3>', '<h2>').replace('</h3>', '</h2>')}</li>" for project in projects)
        page("projects", "프로젝트", page_head("프로젝트", "activity", "projects", self.data["pages"]["leads"]["projects"], "settings/pages#leads.projects") + wrap(
            f'<ul class="project-list">{cards}</ul>' if cards else empty("등록된 프로젝트가 없습니다.")
        ), section="activity")
        for project in projects:
            target = project["target"]
            facts = "".join(
                f'<dt>{label}</dt><dd{edit(f"{target}#{field}") if field else edit(target, "entry")}>{escape(value)}</dd>'
                for label, field, value in (("대회", "competition", project["competition"]), ("기간", "period", project["period"]),
                                            ("차량", "vehicle", project["vehicle"]), ("결과", "result", project["result"]),
                                            ("참여 파트", "", " · ".join(project["parts"])))
                if value
            )
            related = [activities[code] for code in project["activities"] if code in activities]
            related_html = (
                '<section class="project-related"><h2>관련 활동 기록</h2><ul class="cards cards-3">'
                + "".join(post_card(entry, entry_url(entry), entry["coverPhoto"]) for entry in related) + "</ul></section>"
                if related else ""
            )
            links_html = (
                '<section class="project-related"><h2>관련 기사·자료</h2><ul class="rows project-links">'
                + "".join(f'<li>{link(item["url"], item["title"])}' + (f'<span>{escape(item["source"])}</span>' if item["source"] else "") + "</li>"
                          for item in project["links"]) + "</ul></section>"
                if project["links"] else ""
            )
            video = project_video(project)
            cover = ""
            if project["cover"] and not video:
                photo = project["cover"]
                cover = f'<figure class="media-frame project-cover">{image(photo, "", "(max-width: 48rem) 100vw, 46rem", lazy=False)}</figure>'
            meta = " · ".join(part for part in (project["competition"], project["period"]) if part)
            body = detail_head(project["title"], "projects.html", "프로젝트", escape(meta), target) + wrap(f"""
            <article class="project">
              <div class="narrow">
                {f'<p class="detail-lead"{edit(target + "#summary", "multiline")}>{escape(project["summary"])}</p>' if project["summary"] else ""}
                {f'<dl class="project-facts">{facts}</dl>' if facts else ""}
                <div{edit(target, "entry")}>{video or cover}</div>
              </div>
              <div class="narrow prose"{edit(target, "entry")}>{project["body"]}</div>
              <div{edit(target, "entry")}>{gallery(project["gallery"], "project", project["title"])}</div>
              {related_html}
              {links_html}
            </article>""", "detail-body")
            page(f'project-{project["slug"]}', project["title"], body, section="activity", description=project["summary"])

    def news(self):
        """News menu: club news, press articles, videos."""
        page, wrap, entry_url, by_kind, articles, videos = self.page, self.wrap, self.entry_url, self.by_kind, self.articles, self.videos
        news_cards = "".join(post_card(entry, entry_url(entry), entry["coverPhoto"]) for entry in by_kind["news"])
        page("news", "동아리 소식", page_head("동아리 소식", "news", "news") + wrap(
            f'<ul class="cards cards-3">{news_cards}</ul>' if news_cards else empty("등록된 동아리 소식이 없습니다.")
        ), section="news")
        page("press", "언론 보도", page_head("언론 보도", "news", "press") + wrap(
            f'<ul class="cards cards-2">{"".join(press_card(item) for item in articles)}</ul>'
        ), section="news")
        page("videos", "영상", page_head("영상", "news", "videos", self.data["pages"]["leads"]["videos"], "settings/pages#leads.videos") + wrap(
            f'<ul class="cards cards-2">{"".join(press_card(item, video=True) for item in videos)}</ul>'
        ), section="news")

    def library(self):
        """Library menu: tech blog posts and seminar decks."""
        data, page, wrap, entry_url, by_kind = self.data, self.page, self.wrap, self.entry_url, self.by_kind
        blog_entries = []
        for item in data["blog"]:
            slug = item["slug"]
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
                raise ValueError(f"Invalid post slug: {slug}")
            blog_entries.append(item)
        blog_entries = dated(blog_entries)
        for index, item in enumerate(blog_entries):
            article, headings = item["body"], item["headings"]
            if item["figure"] == "coordinates":
                # drawn in code: placed before the second section of the coordinates post
                article = article.replace('<h2 id="s2">', coordinates_figure() + '<h2 id="s2">', 1)
            minutes = max(1, round(item["length"] / 500))
            toc = "".join(f'<li><a href="#{anchor}">{label}</a></li>' for anchor, label in headings)
            author = escape(item["author"])
            byline = (
                f'<div class="byline"><span class="avatar"><img src="{ver("assets/logo-mark.svg")}" alt="" width="2048" height="1191"></span>'
                f'<span class="byline-text"><strong>{author}</strong><span>'
                + (f'{escape(item["part"])} · ' if item.get("part") else "")
                + f'{time_label(item.get("date"))} · {minutes}분 분량</span></span>'
                f'<button type="button" class="copy-link" data-copy>{icon("link")}<span class="label">링크 복사</span></button></div>'
            )
            body = f"""
            <article class="post">
              <header class="post-head wrap narrow">
                <a class="back" href="library.html">{icon("back")}<span>기술 블로그</span></a>
                <h1{edit(item["target"] + "#title")}>{escape(item["title"])}</h1>
                {byline}
              </header>
              <div class="wrap post-layout">
                <div class="post-body prose"{edit(item["target"], "entry")}>{article}</div>
                {f'<aside class="post-toc"><h2>목차</h2><ol>{toc}</ol></aside>' if toc else ""}
              </div>
              <footer class="wrap narrow post-foot">
                {f'<p>{escape(item["note"])}</p>' if item["note"] else ""}
                <a class="btn btn-ghost" href="library.html">목록으로</a>
              </footer>
            </article>"""
            page(item["slug"], item["title"], body, section="library", description=item.get("summary"))
        blog_cards = "".join(
            f'<li class="blog-card"><a href="{item["slug"]}.html"{edit(item["target"], "entry")}>'
            f'<div class="blog-cover" aria-hidden="true"><span>{escape(item.get("part", "AIV"))}</span></div>'
            f'<div class="card-body"><p class="card-meta"><span>{escape(item.get("author", "AIV"))}</span>{time_label(item.get("date"))}</p>'
            f'<h2{edit(item["target"] + "#title")}>{escape(item["title"])}</h2>'
            f'<p class="card-text"{edit(item["target"] + "#summary", "multiline")}>{escape(item.get("summary", ""))}</p></div></a></li>'
            for item in blog_entries
        )
        page("library", "기술 블로그", page_head("기술 블로그", "library", "library", "부원들이 공부하고 실험한 내용을 글로 정리합니다.") + wrap(
            f'<ul class="blog-list">{blog_cards}</ul>' if blog_cards else empty("등록된 글이 없습니다.")
        ), section="library")
        seminar_cards = "".join(
            post_card({**entry, "place": entry.get("part")}, entry_url(entry), entry["coverPhoto"], f'{len(entry["photos"])}쪽')
            for entry in by_kind["seminar"]
        )
        extra = "".join(
            f'<li>{link(item["url"], item["title"])}{time_label(item.get("date"))}</li>' for item in data["seminars"]
        )
        seminars = page_head("세미나 자료", "library", "seminars") + wrap(f"""
          <div class="seminar-intro">
            <p{edit("settings/pages#leads.seminars", "multiline")}>{escape(data["pages"]["leads"]["seminars"])}</p>
          </div>
          <h2 class="list-title">AIV 웨비나</h2>
          <ul class="cards cards-3">{seminar_cards}</ul>
          {f'<h2 class="list-title">발표 파일</h2><ul class="rows"{edit("settings/seminar-files#items", "list")}>{extra}</ul>' if extra else ''}
          <h2 class="list-title">외부 기술 세미나</h2>
          <ul class="event-list">
            <li><span class="when">{time_label("2025-02-20")}</span><span>MathWorks 2차 기술 세미나, RoadRunner 활용 전략과 자율주행 대회를 위한 기술적 접근</span></li>
            <li><span class="when">{time_label("2024-09-06")}</span><a href="activity-C_kB839Bqv-.html">MathWorks 기술 세미나, 자율주행 개발 워크플로우</a></li>
          </ul>""")
        page("seminars", "세미나 자료", seminars, section="library")

    def recruit(self):
        """Recruit menu: current call, past calls, FAQ."""
        data, page, wrap, entry_url, by_kind = self.data, self.page, self.wrap, self.entry_url, self.by_kind
        info = data["recruitment"]
        poster_entry = next((entry for entry in by_kind["recruit"] if entry["code"] == text(info.get("post"))), None)
        page("recruit", "모집 안내", page_head("모집 안내", "recruit", "recruit") + wrap(
            recruitment_content(info, poster_entry)
        ), section="recruit")
        recruit_cards = "".join(
            f'<li class="poster-card"><a href="{entry_url(entry)}"{edit(entry["target"], "entry")}><div class="poster-media">'
            + (image(entry["coverPhoto"], "", "(max-width: 40rem) 50vw, 18rem") if entry["coverPhoto"] else "")
            + f'</div><p class="card-meta">{time_label(entry["date"])}</p><h2>{escape(entry["title"])}</h2></a></li>'
            for entry in by_kind["recruit"]
        )
        page("recruit-history", "지난 모집", page_head("지난 모집", "recruit", "recruit-history") + wrap(
            f'<ul class="poster-grid">{recruit_cards}</ul>'
        ), section="recruit")
        faqs = "".join(
            f'<details class="faq"><summary><span{edit(f"settings/faq#items.{index}.question")}>{escape(item["question"])}</span>'
            f'<span class="faq-mark" aria-hidden="true"></span></summary><p{edit(f"settings/faq#items.{index}.answer", "multiline")}>{escape(item["answer"])}</p></details>'
            for index, item in enumerate(data["faq"])
        )
        page("faq", "자주 묻는 질문", page_head("자주 묻는 질문", "recruit", "faq") + wrap(
            f'<div class="faq-list narrow-left">{faqs}</div>' if faqs else empty("등록된 질문이 없습니다.")
        ), section="recruit")

    def contact(self):
        """Contact page with address, links and map."""
        page, wrap = self.page, self.wrap
        map_url = f"https://www.google.com/maps?q={PLACE_QUERY}&output=embed"
        contact = page_head("연락처", "contact", "contact") + wrap(f"""
          <div class="contact">
            <ul class="contact-list">
              <li><h2>주소</h2><div><p>{ADDRESS}</p>
                <p class="inline-links">{link(f"https://map.kakao.com/?q={PLACE_QUERY}", "카카오맵")}{link(f"https://map.naver.com/p/search/{PLACE_QUERY}", "네이버 지도")}</p></div></li>
              <li><h2>대중교통</h2><div><p>지하철 7호선 어린이대공원역(세종대), 5·7호선 군자역에서 걸어올 수 있습니다.</p></div></li>
              <li><h2>이메일</h2><div><p>{link("mailto:" + EMAIL, EMAIL)}</p></div></li>
              <li><h2>인스타그램</h2><div><p>{link(INSTAGRAM, "@aiv_sejong")}</p></div></li>
            </ul>
            <div class="map"><iframe title="세종대학교 대양AI센터 지도" src="{escape(map_url, quote=True)}" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe></div>
          </div>""")
        page("contact", "연락처", contact, section="contact")


def site(data):
    return SiteBuilder(data).render()


# ------------------------------------------------------------- validation
class PageLinks(HTMLParser):
    def __init__(self, document):
        super().__init__()
        self.ids = set()
        self.urls = []
        self.feed(document)

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "id":
                if value in self.ids:
                    raise ValueError(f"Duplicate id: {value}")
                self.ids.add(value)
            if name in ("href", "src", "poster") and value:
                self.urls.append(value)
            if name == "srcset" and value:
                self.urls.extend(candidate.split()[0] for candidate in value.split(","))


def validate_links(published, pages, events):
    """Every site-relative href/src must point at a published file (and existing #anchor)."""
    parsed = {slug + ".html": PageLinks(page) for slug, page in pages.items()}
    parsed["schedule.html"].urls.extend(item["url"] for item in events if item.get("url"))
    for filename, document in parsed.items():
        for url in document.urls:
            parts = urlsplit(url)
            if parts.scheme or parts.netloc:
                continue
            target = posixpath.normpath(unquote(parts.path)) if parts.path else filename
            if parts.path.endswith("/"):  # a folder address ("admin/") is served by its index.html
                target = posixpath.join(target, "index.html")
            if target.startswith("..") or target not in published:
                raise ValueError(f"{filename}: missing target {url}")
            if parts.fragment and target in parsed and unquote(parts.fragment) not in parsed[target].ids:
                raise ValueError(f"{filename}: missing anchor {url}")


def admin_config():
    """admin/config.yml with the deployed address added, so preview links open the live pages."""
    config = (ROOT / "admin" / "config.yml").read_text(encoding="utf-8")
    if SITE_URL:
        config = config.replace("\nlogo:", f"\nsite_url: {SITE_URL}\n\nlogo:", 1)
    return config


def build(output):
    """Write the site into output, copying only files that changed since the last build."""
    global IMAGES
    IMAGES = Images(ROOT)
    data = load_site()
    pages = site(data)

    texts = {slug + ".html": document for slug, document in pages.items()}
    texts[".nojekyll"] = ""
    texts["build.json"] = json.dumps({"commit": os.environ.get("GITHUB_SHA", "")})
    texts["admin/config.yml"] = admin_config()
    if SITE_URL:
        today = date.today().isoformat()
        urls = "".join(
            f"<url><loc>{escape(absolute('' if slug == 'index' else slug + '.html'))}</loc><lastmod>{today}</lastmod></url>"
            for slug in pages
        )
        texts["sitemap.xml"] = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'
        texts["robots.txt"] = f"User-agent: *\nDisallow: /admin/\nAllow: /\nSitemap: {absolute('sitemap.xml')}\n"
    files = {}
    for folder in ("assets", "admin"):
        for file in (ROOT / folder).rglob("*"):
            if file.is_file():
                files[file.relative_to(ROOT).as_posix()] = file
    files.update(IMAGES.outputs)
    for name in texts:
        files.pop(name, None)
    validate_links(set(files) | set(texts), pages, data["events"] + data["history"])

    output.mkdir(exist_ok=True, parents=True)
    if output.is_symlink() or output.resolve().parent != output.parent.resolve():
        raise ValueError("Build output must be a real directory")
    existing = list(output.rglob("*"))
    for path in existing:
        if path.is_symlink() or not path.resolve().is_relative_to(output.resolve()):
            raise ValueError(f"Invalid path in build output: {path}")
    for name, source in files.items():
        target = output / name
        if target.exists():
            old, new = target.stat(), source.stat()
            if old.st_size == new.st_size and old.st_mtime_ns == new.st_mtime_ns:
                continue
        target.parent.mkdir(exist_ok=True, parents=True)
        temporary = target.with_name(target.name + ".part")
        shutil.copy2(source, temporary)
        os.replace(temporary, target)
    # pages last, so a visitor never gets a page whose images are not there yet
    for name, document in sorted(texts.items(), key=lambda item: item[0].endswith(".html")):
        target = output / name
        if not target.exists() or target.read_text(encoding="utf-8") != document:
            target.parent.mkdir(exist_ok=True, parents=True)
            # written beside and swapped in, so the preview server never hands out a half-written
            # (or, after a failed write, empty) file such as admin/config.yml
            temporary = target.with_name(target.name + ".part")
            temporary.write_text(document, encoding="utf-8")
            os.replace(temporary, target)
    keep = set(files) | set(texts)
    for path in sorted(existing, key=lambda path: len(path.parts), reverse=True):
        if path.is_file() and path.relative_to(output).as_posix() not in keep:
            path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()


if __name__ == "__main__":
    build(ROOT / "public")
