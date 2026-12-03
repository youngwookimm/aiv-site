"""Read the content/ folder written by the admin page (Sveltia CMS).

Entries are folders with an index.md file: a JSON front matter block followed
by the Markdown body. Their photos sit next to index.md. Site-wide lists
(hero slides, FAQ, history ...) are JSON files in content/settings/.
"""
import json
import re
from datetime import date
from pathlib import Path

# collection folder -> page kind used in URLs (activity-<slug>.html etc.)
POST_FOLDERS = {"activity": "activity", "news": "news", "seminars": "seminar", "recruit": "recruit"}
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}")


class ContentError(ValueError):
    pass


def read_entry(path):
    """Split index.md into (front matter dict, Markdown body)."""
    text = path.read_text(encoding="utf-8-sig")
    stripped = text.lstrip()
    if not stripped.startswith("{"):
        raise ContentError(f"{path}: 맨 앞에 JSON 머리말이 없습니다")
    try:
        meta, end = json.JSONDecoder().raw_decode(stripped)
    except json.JSONDecodeError as error:
        raise ContentError(f"{path}: 머리말 JSON을 읽을 수 없습니다 ({error})") from error
    if not isinstance(meta, dict):
        raise ContentError(f"{path}: 머리말은 객체여야 합니다")
    return meta, stripped[end:].strip("\n")


def read_json(path, default=None):
    if not path.exists():
        if default is not None:
            return default
        raise ContentError(f"설정 파일이 없습니다: {path}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def text(value):
    """Normalise a field value to a trimmed string (dates may come back as other types)."""
    if value is None:
        return ""
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def day(value, where, required=True):
    value = text(value)[:10]
    if not value:
        if required:
            raise ContentError(f"{where}: 날짜가 비어 있습니다")
        return ""
    try:
        date.fromisoformat(value)
    except ValueError as error:
        raise ContentError(f"{where}: 날짜 형식이 올바르지 않습니다 ({value})") from error
    return value


def entries(root, folder):
    """All entries of one collection folder, as dicts with slug, folder, meta and body."""
    base = Path(root) / "content" / folder
    found = []
    if not base.exists():
        return found
    for index in sorted(base.glob("*/index.md")):
        slug = index.parent.name
        if not SLUG.fullmatch(slug):
            raise ContentError(f"{index}: 폴더 이름은 영문, 숫자, -, _ 만 쓸 수 있습니다")
        meta, body = read_entry(index)
        if not text(meta.get("title")):
            raise ContentError(f"{index}: 제목이 비어 있습니다")
        if meta.get("draft"):
            continue
        found.append({"slug": slug, "dir": index.parent, "meta": meta, "body": body, "file": index})
    return found


def entry_file(entry, name, root):
    """Repository path of a file named in an entry field (relative to the entry folder or /absolute)."""
    name = text(name)
    if not name:
        return ""
    if name.startswith("/"):
        return name.lstrip("/")
    return (entry["dir"] / name).relative_to(Path(root)).as_posix()


def settings(root, name, default=None):
    return read_json(Path(root) / "content" / "settings" / f"{name}.json", default)
