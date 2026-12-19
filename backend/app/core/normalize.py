"""Text normalisation for matching only — never for display (PRD §8).

`normalize_with_map` also returns, for every character of the normalised text, the index of the
original character it came from. Verification uses that map to show the *original* text span and
to place an excerpt in its section and page.
"""

from __future__ import annotations

import unicodedata

# Characters a reader cannot see; removed entirely.
_INVISIBLE = frozenset("\u200b\u200c\u200d\u2060\ufeff\u00ad")

# Quote, dash and bullet variants.
_QUOTES = {"‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
           "“": '"', "”": '"', "„": '"', "‟": '"', "″": '"'}
_DASHES = frozenset("‐‑‒–—―−﹘﹣－")
_BULLETS = frozenset("•◦▪▫●○■□➢➤►▶▸‣⁃❖✓✔✗✘·◆◇★☆→⇒")

# Broken ligature glyphs some PDF fonts emit (e.g. "ƫ" for "ti" in Calibri exports).
_LIGATURE_FIXES = {"ƫ": "ti"}


def _expand(ch: str) -> str:
    if ch in _INVISIBLE:
        return ""
    if ch in _LIGATURE_FIXES:
        return _LIGATURE_FIXES[ch]
    if ch in _QUOTES:
        return _QUOTES[ch]
    if ch in _DASHES:
        return "-"
    if ch in _BULLETS:
        return " "
    out = unicodedata.normalize("NFKC", ch).casefold()
    # NFKC may itself produce quote/dash variants.
    return "".join(_QUOTES.get(c, "-" if c in _DASHES else c) for c in out)


def normalize_with_map(text: str) -> tuple[str, list[int]]:
    """Normalised text plus `index_map[i]` = original index of normalised character i."""
    out: list[str] = []
    index_map: list[int] = []
    pending_space_at: int | None = None
    for i, ch in enumerate(text):
        for c in _expand(ch):
            if c.isspace():
                if out and pending_space_at is None:
                    pending_space_at = i
                continue
            if pending_space_at is not None:
                out.append(" ")
                index_map.append(pending_space_at)
                pending_space_at = None
            out.append(c)
            index_map.append(i)
    return "".join(out), index_map


def normalize(text: str | None) -> str:
    if not text:
        return ""
    return normalize_with_map(text)[0]
