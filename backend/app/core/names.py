"""Family-name extraction for the alphabetical tie-break (Rules §8) — pure, no LLM imports.

Names are always displayed exactly as written. These keys are only used for sorting.
"""

from __future__ import annotations

import re
import unicodedata

_SUFFIXES = frozenset(
    """
    jr sr ii iii iv v vi cpa cma cia cfa cfe ea mba macc mpa ms msa ma ba bs bsc phd dba
    esq pmp shrmcp shrmscp aca acca cga cpaca
    """.split()
)  # compared via sort_key, so punctuation-free ("SHRM-CP" → "shrmcp", "Jr." → "jr")
_PARENS_RE = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_QUOTED_RE = re.compile(r"[\"“”][^\"“”]*[\"“”]")


def sort_key(text: str) -> str:
    """Case-folded, accent-stripped, punctuation-free key (O'Hara → ohara)."""
    decomposed = unicodedata.normalize("NFKD", text)
    no_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    letters = re.sub(r"[^\w\s]|_", "", no_accents)
    return " ".join(letters.casefold().split())


def _tokens(name: str) -> list[str]:
    return name.split()


def derive_family_name(name: str) -> str:
    """Strip nicknames, suffixes and initials, then take the last remaining token (K1)."""
    text = _PARENS_RE.sub(" ", name)
    text = _QUOTED_RE.sub(" ", text)
    # "Jane Doe, CPA, MBA" → drop everything after the first comma when it holds only suffixes.
    head, *rest = text.split(",")
    if rest and all(sort_key(part).replace(" ", "") in _SUFFIXES or not part.strip() for part in rest):
        text = head
    kept = []
    for tok in _tokens(text):
        bare = tok.strip(".,;:")
        if not bare:
            continue
        if sort_key(bare) in _SUFFIXES:
            continue
        if len(bare.rstrip(".")) == 1:  # middle/first initial
            continue
        kept.append(bare)
    if not kept:
        return name.strip()
    return kept[-1]


def family_name(name_as_written: str, llm_family_name: str | None = None) -> str:
    """The LLM's family name if it appears as whole words in the name; otherwise derived."""
    if llm_family_name and llm_family_name.strip():
        needle = sort_key(llm_family_name)
        hay = sort_key(_PARENS_RE.sub(" ", name_as_written))
        if needle and re.search(rf"(?:^|\s){re.escape(needle)}(?:\s|$)", hay):
            return llm_family_name.strip()
    return derive_family_name(name_as_written)
