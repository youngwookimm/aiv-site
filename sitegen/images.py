"""Web images for the build.

Photos uploaded through the admin page live next to their entry in content/.
For each one the build publishes
- media/<path>.webp     full image, long edge <= 2000px (a small WebP is copied as is)
- media/<path>-s.webp   grid thumbnail, long edge <= 900px
Hero slides get a 16:9 desktop crop and a 4:5 mobile crop around a focus point,
and slide 1 also becomes the link preview card (og-image.jpg).

Results are cached in .cache/media under a hash of the source file, so they are
reused on any machine (GitHub Actions keeps the folder between runs).
Files under assets/ are already web ready and are used as they are.
Requires Pillow (pip install pillow).
"""
import hashlib
import shutil
from pathlib import Path

FULL_EDGE, THUMB_EDGE = 2000, 900
RASTER = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def webp_size(path):
    data = path.read_bytes()[:40]
    if data[12:16] == b"VP8X":
        return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
    if data[12:16] == b"VP8 ":
        return int.from_bytes(data[26:28], "little") & 0x3FFF, int.from_bytes(data[28:30], "little") & 0x3FFF
    if data[12:16] == b"VP8L":
        bits = int.from_bytes(data[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    raise ValueError(f"Unknown WebP layout: {path}")


def _pillow():
    try:
        from PIL import Image, ImageFilter, ImageOps
    except ImportError as error:  # pragma: no cover - depends on the machine
        raise SystemExit("사진 변환에 Pillow가 필요합니다. 'pip install pillow'를 실행한 뒤 다시 빌드하세요.") from error
    Image.MAX_IMAGE_PIXELS = 80_000_000  # refuse decompression bombs, allow 50MP camera photos
    return Image, ImageFilter, ImageOps


def _digest(source):
    return hashlib.sha1(source.read_bytes()).hexdigest()[:16]


def _open(source):
    Image, _, ImageOps = _pillow()
    with Image.open(source) as image:
        image.seek(0)
        return ImageOps.exif_transpose(image).convert("RGB")


def _fit(image, edge):
    Image, ImageFilter, _ = _pillow()
    scale = edge / max(image.size)
    if scale >= 1:
        return image
    resized = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
    return resized.filter(ImageFilter.UnsharpMask(radius=0.8, percent=45, threshold=2))


def _crop(image, ratio, focus):
    width, height = image.size
    if width / height > ratio:
        new_width = round(height * ratio)
        left = min(max(0, round(focus[0] * width - new_width / 2)), width - new_width)
        return image.crop((left, 0, left + new_width, height))
    new_height = round(width / ratio)
    top = min(max(0, round(focus[1] * height - new_height / 2)), height - new_height)
    return image.crop((0, top, width, top + new_height))


def _exact(image, width, height):
    Image, ImageFilter, _ = _pillow()
    upscale = image.width < width
    resized = image.resize((width, height), Image.Resampling.LANCZOS)
    return resized.filter(ImageFilter.UnsharpMask(radius=1.0 if upscale else 0.7, percent=55 if upscale else 35, threshold=2))


class Images:
    """Turns repository image paths into published photos {"src", "w", "h"}."""

    def __init__(self, root, cache=None):
        self.root = Path(root)
        self.cache = Path(cache) if cache else self.root / ".cache" / "media"
        self.outputs = {}  # published path -> file on disk
        self.sizes = {}

    # ------------------------------------------------------------ helpers
    def source(self, path):
        """Resolve a repository path and refuse anything outside the project."""
        relative = str(path).replace("\\", "/").lstrip("/")
        target = (self.root / relative).resolve()
        if not target.is_relative_to(self.root.resolve()) or not target.is_file():
            raise ValueError(f"사진 파일을 찾을 수 없습니다: {path}")
        return target

    def _publish(self, published, file):
        self.outputs[published] = file

    # ------------------------------------------------------------- photos
    def photo(self, path):
        """A grid/gallery photo. path is a repository path with extension, or an assets/ base without one."""
        path = str(path).replace("\\", "/").lstrip("/")
        if path.startswith("assets/"):
            base = path[:-5] if path.endswith(".webp") else path
            full = self.source(base + ".webp")
            width, height = webp_size(full)
            photo = {"src": base, "w": width, "h": height}
            if not (self.root / (base + "-s.webp")).exists():
                photo["single"] = True
            return photo
        source = self.source(path)
        if source.suffix.lower() not in RASTER:
            raise ValueError(f"지원하지 않는 사진 형식입니다: {path}")
        relative = source.relative_to((self.root / "content").resolve()).with_suffix("")
        base = "media/" + relative.as_posix()
        if base in self.sizes:
            return self.sizes[base]
        key = _digest(source)
        full = self.cache / key[:2] / (key + ".webp")
        thumb = self.cache / key[:2] / (key + "-s.webp")
        if not (full.exists() and thumb.exists()):
            full.parent.mkdir(parents=True, exist_ok=True)
            if source.suffix.lower() == ".webp" and max(webp_size(source)) <= FULL_EDGE:
                shutil.copyfile(source, full)
                image = _open(source)
            else:
                image = _open(source)
                _fit(image, FULL_EDGE).save(full, "WEBP", quality=88, method=4)
            _fit(image, THUMB_EDGE).save(thumb, "WEBP", quality=82, method=4)
        width, height = webp_size(full)
        self._publish(base + ".webp", full)
        self._publish(base + "-s.webp", thumb)
        photo = {"src": base, "w": width, "h": height}
        self.sizes[base] = photo
        return photo

    def file(self, path):
        """Any other file (video, PDF) published as it is. Returns its public path."""
        source = self.source(path)
        relative = source.relative_to((self.root / "content").resolve())
        published = "media/" + relative.as_posix()
        self._publish(published, source)
        return published

    # --------------------------------------------------------------- hero
    def hero(self, path, focus, number):
        """16:9 and 4:5 crops of a hero slide. Slide 1 also makes og-image.jpg."""
        source = self.source(path)
        key = f"{_digest(source)}-{round(focus[0] * 1000)}-{round(focus[1] * 1000)}"
        wide_file = self.cache / "hero" / f"{key}.webp"
        tall_file = self.cache / "hero" / f"{key}-m.webp"
        og_file = self.cache / "hero" / f"{key}-og.jpg"
        if not (wide_file.exists() and tall_file.exists() and og_file.exists()):
            wide_file.parent.mkdir(parents=True, exist_ok=True)
            image = _open(source)
            wide = _crop(image, 16 / 9, focus)
            width = max(2400, min(wide.width, 3200))
            _exact(wide, width, round(width * 9 / 16)).save(wide_file, "WEBP", quality=90, method=6)
            _exact(_crop(image, 4 / 5, focus), 1080, 1350).save(tall_file, "WEBP", quality=88, method=6)
            _exact(wide, 1200, 675).crop((0, 22, 1200, 652)).save(og_file, "JPEG", quality=88, optimize=True, progressive=True)
        base = f"media/hero/hero-{number}"
        self._publish(base + ".webp", wide_file)
        self._publish(base + "-m.webp", tall_file)
        if number == 1:
            self._publish("og-image.jpg", og_file)
        width, height = webp_size(wide_file)
        return {"src": base, "w": width, "h": height}

    # -------------------------------------------------------------- output
    def write(self, staging):
        for published, file in self.outputs.items():
            target = Path(staging) / published
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)

    def stamp(self, published):
        """Short version tag for a published file, so replaced photos are fetched again."""
        file = self.outputs.get(published)
        if not file:
            return ""
        stat = file.stat()
        return f"{(stat.st_mtime_ns // 1_000_000 ^ stat.st_size) % 36**6:x}"
