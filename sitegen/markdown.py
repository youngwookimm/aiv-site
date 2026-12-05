"""A small, safe Markdown renderer for text written in the admin editor.

Everything is HTML-escaped. Only this subset becomes markup:
headings (#..####), paragraphs (single line breaks become <br>), bulleted and
numbered lists (one nesting level), block quotes, horizontal rules, fenced code,
images on a line of their own (rendered by a callback so they get srcset and a
caption; image lines with no blank line between them form one row of photos, and
"{width=40%}" after an image sets its share of the row, or the width of a lone photo),
**bold**, _italic_, ~~strike~~, `code`, [links](https://...) and bare
https:// links. Raw HTML is shown as text, except the <figure><img><figcaption>
block the editor writes for captioned images, which is parsed, not passed through.
"""
import re
from html import escape, unescape
from urllib.parse import urlsplit

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
BULLET = re.compile(r"^(\s*)([-*+])\s+(.*)$")
NUMBER = re.compile(r"^(\s*)(\d{1,3})[.]\s+(.*)$")
RULE = re.compile(r"^\s{0,3}(?:\*\s*){3,}$|^\s{0,3}(?:-\s*){3,}$|^\s{0,3}(?:_\s*){3,}$")
FENCE = re.compile(r"^\s{0,3}(```+|~~~+)\s*([\w+-]*)\s*$")
IMAGE_LINE = re.compile(
    r'^!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+"([^"]*)")?\s*\)'
    r'(?:\{\s*width\s*=\s*(\d{1,3}(?:\.\d+)?)%\s*\})?$'
)
FIGURE = re.compile(
    r'^<figure>\s*<img\s+src="([^"]+)"(?:\s+alt="([^"]*)")?(?:\s+title="([^"]*)")?\s*/?>\s*'
    r'(?:<figcaption>(.*?)</figcaption>\s*)?</figure>$',
    re.S,
)
ESCAPABLE = r"\\`*_{}\[\]()#+\-.!~>|<"


def safe_href(url):
    """Allow https/http/mailto and site-relative links only."""
    url = unescape(url.strip())
    if not url or any(ord(char) < 32 for char in url) or "\\" in url:
        return None
    scheme = urlsplit(url).scheme.lower()
    if scheme not in ("", "http", "https", "mailto") or url.startswith("//"):
        return None
    return url


def _link(url, label):
    href = safe_href(url)
    if not href:
        return label
    external = urlsplit(href).scheme in ("http", "https")
    target = ' target="_blank" rel="noopener"' if external else ""
    return f'<a href="{escape(href, quote=True)}"{target}>{label}</a>'


INLINE = re.compile(
    r"(?P<esc>\\[" + ESCAPABLE + r"])"
    r"|(?P<code>`+)(?P<code_body>.+?)(?P=code)"
    r"|\[(?P<label>(?:[^\[\]]|\[[^\]]*\])+)\]\(\s*<?(?P<url>[^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)"
    r"|<(?P<auto>https?://[^\s<>]+)>"
    r"|(?P<bare>https?://[^\s<>()\[\]]+[^\s<>()\[\].,;:!?'\"])"
    r"|\*\*(?P<strong>(?:(?!\*\*).)+?)\*\*"
    r"|__(?P<strong2>(?:(?!__).)+?)__"
    r"|~~(?P<del>(?:(?!~~).)+?)~~"
    r"|(?<![\w*])\*(?P<em>[^*\s](?:[^*]*[^*\s])?)\*(?![\w*])"
    r"|(?<![\w_])_(?P<em2>[^_\s](?:[^_]*[^_\s])?)_(?![\w_])"
)


def inline(text):
    out, position = [], 0
    for match in INLINE.finditer(text):
        out.append(escape(text[position:match.start()], quote=False))
        position = match.end()
        group = match.lastgroup
        if match.group("esc"):
            out.append(escape(match.group("esc")[1], quote=False))
        elif match.group("code"):
            out.append(f"<code>{escape(match.group('code_body').strip(), quote=False)}</code>")
        elif match.group("label") is not None:
            out.append(_link(match.group("url"), inline(match.group("label"))))
        elif match.group("auto"):
            url = match.group("auto")
            out.append(_link(url, escape(url, quote=False)))
        elif match.group("bare"):
            url = match.group("bare")
            out.append(_link(url, escape(url, quote=False)))
        elif match.group("strong") is not None or match.group("strong2") is not None:
            out.append(f"<strong>{inline(match.group('strong') or match.group('strong2'))}</strong>")
        elif match.group("del") is not None:
            out.append(f"<del>{inline(match.group('del'))}</del>")
        elif match.group("em") is not None or match.group("em2") is not None:
            out.append(f"<em>{inline(match.group('em') or match.group('em2'))}</em>")
        else:  # pragma: no cover - every alternative is handled above
            out.append(escape(match.group(0), quote=False))
        del group
    out.append(escape(text[position:], quote=False))
    return "".join(out)


def _list_html(lines):
    """lines: list of (indent, ordered, text). Supports one nested level."""
    html, stack = [], []

    def open_list(ordered, indent):
        tag = "ol" if ordered else "ul"
        html.append(f"<{tag}>")
        stack.append((tag, indent))

    for indent, ordered, text in lines:
        if not stack:
            open_list(ordered, indent)
        elif indent > stack[-1][1] + 1 and len(stack) < 3:
            # nested list goes inside the previous <li>
            if html and html[-1] == "</li>":
                html.pop()
            open_list(ordered, indent)
        else:
            while len(stack) > 1 and indent < stack[-1][1]:
                tag, _ = stack.pop()
                html.append(f"</{tag}></li>")
        html.append(f"<li>{inline(text)}</li>")
    while stack:
        tag, _ = stack.pop()
        html.append(f"</{tag}>" + ("</li>" if stack else ""))
    return "".join(html)


def _width(value):
    """A share in percent from "{width=40%}", kept between 10 and 100."""
    return min(100.0, max(10.0, float(value))) if value else None


def _photos(row, image):
    """One photo (optionally narrower than the column) or a row of photos side by side."""
    if len(row) == 1:
        src, alt, caption, width = row[0].group(2), row[0].group(1), row[0].group(3) or "", _width(row[0].group(4))
        return image(src, alt, caption, width=width) if width and width < 100 else image(src, alt, caption)
    widths = [_width(match.group(4)) for match in row]
    if any(widths) and not all(widths):  # written by hand with some shares missing: they split what is left
        missing = widths.count(None)
        rest = max(10.0, 100.0 - sum(width for width in widths if width)) / missing
        widths = [width or rest for width in widths]
    # every photo of the row is passed along so a share set by hand can be cropped to the row's one height
    sources = [match.group(2) for match in row]
    figures = "".join(
        image(match.group(2), match.group(1), match.group(3) or "", width=width, row=sources) for match, width in zip(row, widths)
    )
    return f'<div class="photo-row">{figures}</div>'


def render(text, image=None, heading_ids=False):
    """Return (html, headings). image(src, alt, caption) renders a figure; None skips images.

    headings is a list of (anchor, text) for h2 headings when heading_ids is True.
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    parts, headings = [], []
    paragraph, items, quote = [], [], []

    def flush():
        if paragraph:
            parts.append("<p>" + "<br>".join(inline(line.strip()) for line in paragraph) + "</p>")
            paragraph.clear()
        if items:
            parts.append(_list_html(items))
            items.clear()
        if quote:
            inner, _ = render("\n".join(quote), image)
            parts.append(f"<blockquote>{inner}</blockquote>")
            quote.clear()

    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        fence = FENCE.match(line)
        if fence:
            flush()
            marker, body = fence.group(1), []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith(marker):
                body.append(lines[index])
                index += 1
            parts.append(f"<pre><code>{escape(chr(10).join(body), quote=False)}</code></pre>")
            index += 1
            continue
        if not stripped:
            flush()
            index += 1
            continue
        if stripped.startswith("<figure"):
            block = [stripped]
            while "</figure>" not in block[-1] and index + 1 < len(lines):
                index += 1
                block.append(lines[index].strip())
            flush()
            match = FIGURE.match(" ".join(block))
            if match and image:
                src, alt, title, caption = match.groups()
                parts.append(image(unescape(src), unescape(alt or ""), unescape(caption or title or "")))
            elif not match:
                parts.append(f"<p>{escape(' '.join(block), quote=False)}</p>")
            index += 1
            continue
        picture = IMAGE_LINE.match(stripped)
        if picture:
            flush()
            row = [picture]  # image lines that follow without a blank line sit in the same row
            while index + 1 < len(lines) and IMAGE_LINE.match(lines[index + 1].strip()):
                index += 1
                row.append(IMAGE_LINE.match(lines[index].strip()))
            if image:
                parts.append(_photos(row, image))
            index += 1
            continue
        if stripped.startswith(">"):
            if not quote:
                flush()
            quote.append(re.sub(r"^\s*>\s?", "", line))
            index += 1
            continue
        if quote:
            flush()
        heading = HEADING.match(stripped)
        if heading:
            flush()
            level = min(4, max(2, len(heading.group(1))))
            content = inline(heading.group(2))
            if heading_ids and level == 2:
                anchor = f"s{len(headings) + 1}"
                headings.append((anchor, re.sub(r"<[^>]+>", "", content)))
                parts.append(f'<h2 id="{anchor}">{content}</h2>')
            else:
                parts.append(f"<h{level}>{content}</h{level}>")
            index += 1
            continue
        if RULE.match(line):
            flush()
            parts.append("<hr>")
            index += 1
            continue
        bullet, number = BULLET.match(line), NUMBER.match(line)
        if bullet or number:
            if paragraph:
                flush()
            match = bullet or number
            indent = len(match.group(1).expandtabs(4))
            items.append((indent, bool(number), match.group(3)))
            index += 1
            continue
        if items and line.startswith(("  ", "\t")):
            indent, ordered, text = items[-1]
            items[-1] = (indent, ordered, text + " " + stripped)
            index += 1
            continue
        if items:
            flush()
        paragraph.append(line)
        index += 1
    flush()
    return "".join(parts), headings


def plain_length(text):
    """Characters of readable text, for reading-time estimates."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)|<[^>]+>", "", text)
    return len(re.sub(r"[\s#*_>`~\-\[\]()]", "", text))
