"""Convert the raw Instagram archive into web images and a caption index.

Run from the project folder after adding new folders to instagram-archive/ or
instagram-highlights/:

    python -X utf8 tools/import_media.py

Outputs
- assets/media/<group>/<name>.webp      full image (long edge <= 2000px)
- assets/media/<group>/<name>-s.webp    grid thumbnail (long edge <= 900px)
- assets/hero/hero-<n>.webp / -m.webp   home slides (16:9 and 4:5 crops)
- assets/og-image.jpg                    link preview card made from slide 1
- data/media.json                       sizes and cleaned captions for build.py

Videos are skipped. Files are only re-encoded when the source is newer.
Hero slides and extra photos come from sources/ (see media.json).
Requires Pillow.
"""
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "assets" / "media"
HERO = ROOT / "assets" / "hero"
INDEX = ROOT / "data" / "media.json"
FULL_EDGE, THUMB_EDGE, MIN_EDGE = 2000, 900, 1080
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}

EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍⃣←-⇿⌀-⏿]"
)
PHONE = re.compile(r"\(?\s*(?:Tel\s*:\s*)?0\d{1,2}-\d{3,4}-\d{4}\s*(?:\([^)]*\))?\)?")
FORM = re.compile(r"https?://(?:forms\.gle|docs\.google\.com/forms)\S*")


def clean_caption(text):
    lines = []
    for line in text.splitlines():
        line = FORM.sub("", PHONE.sub("", EMOJI.sub("", line))).rstrip()
        line = re.sub(r"\(\s*지원 구글 폼\s*:\s*\)", "", line)
        line = re.sub(r"\[?1차 구글폼 접수 링크[^\]]*\]?", "", line)
        line = re.sub(r"^\s*(?:🔗\s*)?지원 링크\s*$", "", line)
        line = re.sub(r"\(\s*\)", "", line)
        line = re.sub(r"^\s*\*?\s*회장\s+[가-힣]{2,4}\s*:?\s*$", "", line)
        if re.fullmatch(r"\s*(?:[.·]|Tel\s*:?)\s*", line):
            line = ""
        lines.append(line.strip(" \t"))
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def read_post(folder):
    source = (folder / "post.md").read_text(encoding="utf-8")
    url = re.search(r"\((https://www\.instagram\.com/p/[^)]+)\)", source)
    when = re.search(r"게시 시각 (\d{4}-\d{2}-\d{2})", source)
    body = re.search(r"## 본문\s*\n(.*?)\n## 사진", source, re.S)
    return {
        "url": url.group(1) if url else "",
        "posted": when.group(1) if when else folder.name[:10],
        "caption": clean_caption(body.group(1)) if body else "",
    }


def oriented(path, rotation):
    image = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if rotation == "cw":
        image = image.rotate(-90, expand=True)
    elif rotation == "ccw":
        image = image.rotate(90, expand=True)
    return image


def fit(image, edge, sharpen=True):
    width, height = image.size
    scale = edge / max(width, height)
    if scale >= 1:
        return image
    resized = image.resize((round(width * scale), round(height * scale)), Image.Resampling.LANCZOS)
    return resized.filter(ImageFilter.UnsharpMask(radius=0.8, percent=45, threshold=2)) if sharpen else resized


def upscale_small(image):
    """Small sources are enlarged once with Lanczos and a light unsharp mask."""
    if max(image.size) >= MIN_EDGE:
        return image
    scale = MIN_EDGE / max(image.size)
    enlarged = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
    return enlarged.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=3))


def export(source, target, rotation, force=False):
    full = target.with_suffix(".webp")
    thumb = target.with_name(target.name + "-s.webp")
    if not force and full.exists() and thumb.exists() and full.stat().st_mtime >= source.stat().st_mtime:
        with Image.open(full) as done:
            return done.size
    image = upscale_small(oriented(source, rotation))
    big = fit(image, FULL_EDGE)
    target.parent.mkdir(parents=True, exist_ok=True)
    big.save(full, "WEBP", quality=90, method=6)
    fit(image, THUMB_EDGE).save(thumb, "WEBP", quality=84, method=6)
    return big.size


def import_archive(config, force=False):
    index = {"posts": {}, "highlights": {}}
    skip = set(config.get("exclude", {}))
    rotations = config.get("rotate", {})

    for folder in sorted((ROOT / "instagram-archive").iterdir()):
        if not (folder / "post.md").exists():
            continue
        code = folder.name.split("_", 1)[1]
        entry = {**read_post(folder), "folder": folder.name, "photos": []}
        # photos that never made it to Instagram (e.g. the recruitment poster) go in front of the post's own
        for extra in config.get("prepend", {}).get(code, []):
            source = ROOT / extra["source"]
            target = MEDIA / "posts" / code / extra["name"]
            width, height = export(source, target, None, force)
            entry["photos"].append({"src": f"assets/media/posts/{code}/{extra['name']}", "w": width, "h": height})
        for path in sorted(folder.iterdir(), key=lambda item: item.name):
            relative = path.relative_to(ROOT).as_posix()
            if path.suffix.lower() not in IMAGE_TYPES or relative in skip:
                continue
            target = MEDIA / "posts" / code / path.stem
            width, height = export(path, target, rotations.get(relative), force)
            entry["photos"].append({"src": f"assets/media/posts/{code}/{path.stem}", "w": width, "h": height})
        index["posts"][code] = entry
        print(f"post {code}: {len(entry['photos'])} photos")

    for folder in sorted((ROOT / "instagram-highlights").iterdir()):
        if not folder.is_dir():
            continue
        photos = []
        files = [path for path in folder.iterdir() if path.suffix.lower() in IMAGE_TYPES]
        for path in sorted(files, key=lambda item: int(re.sub(r"\D", "", item.stem) or 0)):
            relative = path.relative_to(ROOT).as_posix()
            if relative in skip:
                continue
            target = MEDIA / "highlights" / folder.name.lower() / path.stem
            width, height = export(path, target, rotations.get(relative), force)
            photos.append({"src": f"assets/media/highlights/{folder.name.lower()}/{path.stem}", "w": width, "h": height})
        index["highlights"][folder.name] = photos
        print(f"highlight {folder.name}: {len(photos)} photos")
    # standalone photos placed directly by build.py, keyed by their published path
    for base, source in config.get("photos", {}).items():
        export(ROOT / source, ROOT / base, None, force)
        print(f"photo {base}")
    return index


def crop_to(image, ratio, focus):
    width, height = image.size
    if width / height > ratio:
        new_width = round(height * ratio)
        left = min(max(0, round(focus[0] * width - new_width / 2)), width - new_width)
        return image.crop((left, 0, left + new_width, height))
    new_height = round(width / ratio)
    top = min(max(0, round(focus[1] * height - new_height / 2)), height - new_height)
    return image.crop((0, top, width, top + new_height))


def resize_exact(image, width, height):
    upscale = image.width < width
    resized = image.resize((width, height), Image.Resampling.LANCZOS)
    amount = 55 if upscale else 35
    return resized.filter(ImageFilter.UnsharpMask(radius=1.0 if upscale else 0.7, percent=amount, threshold=2))


def build_hero(config):
    HERO.mkdir(parents=True, exist_ok=True)
    slides = []
    for number, slide in enumerate(config.get("hero", []), start=1):
        source = ROOT / slide["source"]
        image = ImageOps.exif_transpose(Image.open(source)).convert("RGB")
        if slide.get("box"):
            # optional pre-crop (fractions x0, y0, x1, y1) to move the subject clear of the headline
            x0, y0, x1, y1 = slide["box"]
            image = image.crop((round(x0 * image.width), round(y0 * image.height), round(x1 * image.width), round(y1 * image.height)))
        focus = slide.get("focus", (0.5, 0.5))
        wide = crop_to(image, 16 / 9, focus)
        if number == 1:
            # link preview card for KakaoTalk and other messengers (they expect JPEG or PNG)
            resize_exact(wide, 1200, 675).crop((0, 22, 1200, 652)).save(
                ROOT / "assets" / "og-image.jpg", "JPEG", quality=88, optimize=True, progressive=True
            )
        target_width = max(2400, min(wide.width, 3200))
        resize_exact(wide, target_width, round(target_width * 9 / 16)).save(
            HERO / f"hero-{number}.webp", "WEBP", quality=90, method=6
        )
        tall = crop_to(image, 4 / 5, focus)
        resize_exact(tall, 1080, 1350).save(HERO / f"hero-{number}-m.webp", "WEBP", quality=88, method=6)
        slides.append({"src": f"assets/hero/hero-{number}", "alt": slide["alt"], "w": target_width, "h": round(target_width * 9 / 16)})
        print(f"hero {number}: {slide['source']}")
    return slides


def main():
    config = json.loads((ROOT / "media.json").read_text(encoding="utf-8"))
    force = "--force" in sys.argv
    index = import_archive(config, force)
    if "--skip-hero" not in sys.argv:
        index["hero"] = build_hero(config)
    elif INDEX.exists():
        index["hero"] = json.loads(INDEX.read_text(encoding="utf-8")).get("hero", [])
    INDEX.parent.mkdir(exist_ok=True)
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
