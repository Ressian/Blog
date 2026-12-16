"""Small, safe renderer for article text.

The editor stores plain text. Blank lines separate paragraphs; a few line prefixes
add structure:

    ## Heading          section heading (collected into the table of contents)
    > Quote             pull quote
    - Item              bullet list
    **bold** `code` [label](https://...)   inline formatting
    [[hero:key]]        hero artwork key, stripped from the body
    [[exhibit:key]]     insert one of the built-in data exhibits

Every piece of user text is HTML-escaped before formatting, so raw HTML and scripts
in a post never reach the page.
"""

import re

from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.template.loader import render_to_string

EXHIBITS = {
    "routes": "blogs/exhibits/routes.html",
    "gates": "blogs/exhibits/gates.html",
    "domains": "blogs/exhibits/domains.html",
    "shapes": "blogs/exhibits/shapes.html",
    "iris": "blogs/exhibits/iris.html",
}

HEROES = {
    "face": "blogs/exhibits/hero_face.html",
    "rebuild": "blogs/exhibits/hero_rebuild.html",
}

_CODE_RE = re.compile(r"`([^`\n]+)`")
_LINK_RE = re.compile(r"\[([^\]\n]+)\]\(((?:https?://|/(?!/))[^)\s]+)\)")
_BOLD_RE = re.compile(r"\*\*([^*\n]+)\*\*")
_HERO_RE = re.compile(r"^\[\[hero:([a-z0-9_-]+)\]\]$")
_EXHIBIT_RE = re.compile(r"^\[\[exhibit:([a-z0-9_-]+)\]\]$")


def _inline(text):
    """Escape then apply inline markup; code spans are protected from other rules."""
    escaped = escape(text)
    codes = []

    def stash(match):
        codes.append(f"<code>{match.group(1)}</code>")
        return f"\x00{len(codes) - 1}\x00"

    escaped = _CODE_RE.sub(stash, escaped)
    escaped = _LINK_RE.sub(
        r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>', escaped
    )
    escaped = _BOLD_RE.sub(r"<strong>\1</strong>", escaped)
    for index, snippet in enumerate(codes):
        escaped = escaped.replace(f"\x00{index}\x00", snippet)
    return escaped


def render_exhibit(key):
    template = EXHIBITS.get(key)
    if not template:
        return ""
    return mark_safe(render_to_string(template))


def render_hero(key):
    template = HEROES.get(key)
    if not template:
        return ""
    return mark_safe(render_to_string(template))


def render_article(text):
    """Return (safe_html, toc) for a post body."""
    lines = text.replace("\r\n", "\n").split("\n")
    blocks = []
    toc = []
    paragraph = []
    heading_index = 0

    def flush_paragraph():
        if paragraph:
            blocks.append(f"<p>{_inline(' '.join(paragraph))}</p>")
            paragraph.clear()

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()

        if not stripped:
            flush_paragraph()
            i += 1
            continue

        hero_match = _HERO_RE.match(stripped)
        if hero_match:
            flush_paragraph()
            i += 1
            continue

        if stripped.startswith("Topic:") and not blocks and not paragraph:
            i += 1
            continue

        if stripped.startswith("## "):
            flush_paragraph()
            heading_index += 1
            title = stripped[3:].strip()
            anchor = f"section-{heading_index}"
            toc.append({"id": anchor, "title": title})
            blocks.append(f'<h2 id="{anchor}">{_inline(title)}</h2>')
            i += 1
            continue

        if stripped.startswith("### "):
            flush_paragraph()
            blocks.append(f"<h3>{_inline(stripped[4:].strip())}</h3>")
            i += 1
            continue

        exhibit_match = _EXHIBIT_RE.match(stripped)
        if exhibit_match:
            flush_paragraph()
            html = render_exhibit(exhibit_match.group(1))
            if html:
                blocks.append(html)
            i += 1
            continue

        if stripped.startswith(">"):
            flush_paragraph()
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            blocks.append(f"<blockquote><p>{_inline(' '.join(quote))}</p></blockquote>")
            continue

        if stripped.startswith("- "):
            flush_paragraph()
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(f"<li>{_inline(lines[i].strip()[2:].strip())}</li>")
                i += 1
            blocks.append(f"<ul>{''.join(items)}</ul>")
            continue

        paragraph.append(stripped)
        i += 1

    flush_paragraph()
    return mark_safe("".join(blocks)), toc
