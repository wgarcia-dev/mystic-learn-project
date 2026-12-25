import re
from html import unescape
from urllib.parse import urlsplit

from django import template
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe

register = template.Library()

_ESCAPE = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#x27;"}

FENCE_RE = re.compile(r"^(`{3,}|~{3,})(.*?)$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
HR_RE = re.compile(r"^\s{0,3}([-*_])([ \t]*\1){2,}[ \t]?$")
QUOTE_RE = re.compile(r"^>\s?(.*)$")
ULIST_RE = re.compile(r"^([-*+])\s+(.+)$")
OLIST_RE = re.compile(r"^\d+[.)]\s+(.+)$")
INLINE_TOKEN = re.compile(
    r"(`[^`]+`|~~.+?~~|\*\*.+?\*\*|__.+?__|\*.+?\*|_.+?_|!\[[^\]]*\]\([^)]+\)|\[[^\]]+\]\([^)]+\))"
)


def _escape(text):
    return re.sub(r"[&<>\"']", lambda m: _ESCAPE[m.group(0)], text)


def _safe_url(value):
    candidate = unescape(value).strip()
    if any(ord(char) < 32 for char in candidate) or candidate.startswith("//"):
        return None
    scheme = urlsplit(candidate).scheme.lower()
    return candidate if scheme in {"", "http", "https"} else None


def _inline(text):
    def repl(m):
        token = m.group(0)
        if token.startswith("`"):
            return f"<code>{_escape(token[1:-1])}</code>"
        if token.startswith("~~"):
            return f"<del>{_escape(token[2:-2].strip())}</del>"
        if token.startswith("**") or token.startswith("__"):
            return f"<strong>{_escape(token[2:-2].strip())}</strong>"
        if token.startswith(("*", "_")):
            return f"<em>{_escape(token[1:-1].strip())}</em>"
        if token.startswith("!"):
            inner = token[2:-1]
            alt, _, src = inner.partition("](")
            safe_src = _safe_url(src)
            if safe_src is None:
                return _escape(alt)
            return (
                f'<img src="{_escape(safe_src)}" alt="{_escape(alt)}" '
                'class="my-4 rounded border border-void-500/40" loading="lazy">'
            )
        inner = token[1:-1]
        label, _, href = inner.partition("](")
        safe_href = _safe_url(href)
        if safe_href is None:
            return _escape(label)
        return (
            f'<a href="{_escape(safe_href)}" target="_blank" rel="noopener" '
            'class="text-neon-400 underline hover:glow-neon">'
            f"{_escape(label)}</a>"
        )

    parts, end = [], 0
    for match in INLINE_TOKEN.finditer(text):
        parts.extend((_escape(text[end : match.start()]), repl(match)))
        end = match.end()
    parts.append(_escape(text[end:]))
    return "".join(parts)


def _markdown(value):
    """Convierte una cadena Markdown (subconjunto: encabezados, código, listas,
    negrita/cursiva, enlaces, imágenes, citas, tablas, HR) a HTML seguro."""
    if not value:
        return mark_safe("")

    raw = value.replace("\r\n", "\n")
    lines = raw.split("\n")
    html = []
    para = []
    list_tag = None

    def close_para():
        nonlocal para
        if para:
            html.append("<p>" + _inline("\n".join(para)) + "</p>")
            para = []

    def close_list():
        nonlocal list_tag
        if list_tag:
            html.append(f"</{list_tag}>")
            list_tag = None

    i = 0
    while i < len(lines):
        line = lines[i]

        if "|" in line and i + 1 < len(lines):
            headers = re.split(r"(?<!\\)\|", line.strip().strip("|"))
            separators = lines[i + 1].strip().strip("|").split("|")
            if len(headers) == len(separators) and all(
                re.fullmatch(r"\s*:?-{3,}:?\s*", cell) for cell in separators
            ):
                close_para()
                close_list()
                html.append(
                    '<div class="markdown-table" tabindex="0" role="region" aria-label="Tabla"><table><thead><tr>'
                )
                html.extend(
                    f'<th scope="col">{_inline(cell.strip())}</th>' for cell in headers
                )
                html.append("</tr></thead><tbody>")
                i += 2
                while i < len(lines) and "|" in lines[i] and lines[i].strip():
                    cells = re.split(r"(?<!\\)\|", lines[i].strip().strip("|"))
                    cells = (cells + [""] * len(headers))[: len(headers)]
                    html.append(
                        "<tr>"
                        + "".join(
                            f"<td>{_inline(cell.strip().replace(chr(92) + '|', '|'))}</td>"
                            for cell in cells
                        )
                        + "</tr>"
                    )
                    i += 1
                html.append("</tbody></table></div>")
                continue

        if FENCE_RE.match(line):
            close_para()
            close_list()
            lang = FENCE_RE.match(line).group(2).strip()
            body = []
            i += 1
            while i < len(lines) and not FENCE_RE.match(lines[i]):
                body.append(_escape(lines[i]))
                i += 1
            i += 1
            cls = f' class="language-{_escape(lang)}"' if lang else ""
            html.append("<pre><code%s>%s</code></pre>" % (cls, "\n".join(body)))
            continue

        if HR_RE.match(line):
            close_para()
            close_list()
            html.append("<hr>")
        elif HEADING_RE.match(line):
            close_para()
            close_list()
            m = HEADING_RE.match(line)
            lvl = len(m.group(1))
            html.append(f"<h{lvl}>{_inline(m.group(2))}</h{lvl}>")
        elif QUOTE_RE.match(line):
            close_para()
            close_list()
            html.append(
                f"<blockquote>{_inline(QUOTE_RE.match(line).group(1))}</blockquote>"
            )
        elif ULIST_RE.match(line):
            close_para()
            if list_tag != "ul":
                close_list()
                html.append("<ul>")
                list_tag = "ul"
            html.append(f"<li>{_inline(ULIST_RE.match(line).group(2))}</li>")
        elif OLIST_RE.match(line):
            close_para()
            if list_tag != "ol":
                close_list()
                html.append("<ol>")
                list_tag = "ol"
            html.append(f"<li>{_inline(OLIST_RE.match(line).group(1))}</li>")
        elif line.strip() == "":
            close_para()
            close_list()
        else:
            para.append(line)

        i += 1

    close_para()
    close_list()
    return mark_safe("\n".join(html))


@register.filter
def markdown_inline(value):
    return mark_safe(_inline(value or ""))


@register.filter
def markdown(value):
    return _markdown(value or "")


@register.filter
def markdown_excerpt(value):
    paragraph = re.search(r"<p>(.*?)</p>", _markdown(value or ""), re.DOTALL)
    return unescape(strip_tags(paragraph.group(1))) if paragraph else ""
