"""Regressed renderer (breaks escapes, empty input, XSS escaping, and unclosed markers)."""
from __future__ import annotations

import re

from parser.tokenizer import split_paragraphs

_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def render_html(text: str) -> str:
    # BUG: no empty handling, no HTML/URL escaping, no backslash escape handling, catastrophic-risk regexes
    out: list[str] = []
    for para in split_paragraphs(text):
        p = _LINK_RE.sub(r'<a href="\2">\1</a>', para)
        p = _BOLD_RE.sub(r"<strong>\1</strong>", p)
        out.append(f"<p>{p}</p>")
    return "\n".join(out)
