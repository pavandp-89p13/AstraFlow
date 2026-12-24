"""Regressed tokenizer (breaks escapes and CRLF)."""
from __future__ import annotations


def split_paragraphs(text: str) -> list[str]:
    # BUG: does not normalize CRLF/CR and crashes/emits empty tags on blank input
    return text.split("\n\n")
