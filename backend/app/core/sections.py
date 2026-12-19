"""Heading detection → section spans (PRD §8). Pure; works on the evidence text.

The section name shown in citations is the heading exactly as written ("WORK EXPERIENCE").
Code — not the LLM — decides which section an excerpt belongs to, from its character position.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

SectionKind = Literal[
    "experience", "education", "skills", "summary", "certifications", "projects",
    "activities", "volunteer", "awards", "coursework", "other", "unlabeled",
]

UNLABELED = "Unlabeled section"


@dataclass(frozen=True)
class Section:
    name: str  # heading as written, or "Unlabeled section"
    kind: SectionKind
    start: int  # char offset of the heading line (inclusive)
    end: int  # char offset where the next section starts (exclusive)


# Order matters: more specific kinds first ("Volunteer Experience" is volunteer, not experience).
_VOCAB: list[tuple[SectionKind, str]] = [
    ("volunteer", r"(volunteer(ing)?|community)( (experience|work|service|involvement|activities))?"),
    ("coursework", r"(relevant )?(course ?work|courses)"),
    ("summary", r"(professional |career |executive |personal )?(summary|profile|objective|overview)"
                r"( of qualifications)?|summary of qualifications|qualifications summary|about( me)?"
                r"|(professional )?(summary|profile)( and| &) (skills|qualifications|highlights)"),
    ("experience", r"((professional|work|relevant|employment|career|accounting|related|additional|other|"
                   r"industry|finance|business) )*(experience|work history|employment( history)?|"
                   r"history|background)|experience( and| &)? (highlights|summary)"),
    ("education", r"education( (and|&) (training|certifications?|credentials))?|academic (background|"
                  r"history|credentials)|educational background"),
    ("certifications", r"(licenses?|certifications?|certificates|credentials)"
                       r"(( and| &) (licenses?|certifications?|training))?|professional development|training"),
    ("skills", r"((technical|core|key|computer|software|professional|relevant|accounting|additional) )*"
               r"(skills|competenc(y|ies)|proficienc(y|ies)|expertise|tools|technologies)"
               r"(( and| &) (abilities|tools|certifications|competencies|interests|languages))?|"
               r"areas of expertise|skills summary|software"),
    ("projects", r"((academic|selected|key|relevant) )?projects"),
    ("activities", r"(leadership|activities|extracurricular activities|involvement|affiliations|"
                   r"memberships|professional (affiliations|memberships)|leadership( and| &) "
                   r"(activities|involvement))"),
    ("awards", r"(awards|honors|honours|achievements)(( and| &) (awards|honors|honours|achievements))?"),
    ("other", r"languages|interests|references|additional information|publications"),
]
_VOCAB_RE = [(kind, re.compile(rf"^(?:{pattern})$")) for kind, pattern in _VOCAB]
# Same vocabulary with spaces removed, for letter-spaced headings ("W O R K E X P E R I E N C E").
_VOCAB_NOSPACE_RE = [(kind, re.compile(rf"^(?:{pattern.replace(' ', '')})$")) for kind, pattern in _VOCAB]

# Fallback for ALL-CAPS headings that carry a key word plus extra words
# ("WORK EXPERIENCES – CAREER PROGRESSION", "CAREER HISTORY INCLUDING EXPERIENCE").
_CAPS_KEYWORDS: list[tuple[SectionKind, re.Pattern[str]]] = [
    ("volunteer", re.compile(r"\bvolunteer")),
    ("experience", re.compile(r"\b(experiences?|employment|work history|career history)\b")),
    ("education", re.compile(r"\beducation")),
    ("skills", re.compile(r"\b(skills?|competenc)")),
    ("certifications", re.compile(r"\b(certifications?|certificates|licenses?)\b")),
]

_INVISIBLE_RE = re.compile(r"[​‌‍⁠﻿­]")


def clean_heading(line: str) -> str:
    """Heading text as written, minus invisible marks, a trailing colon and a leading icon glyph."""
    text = _INVISIBLE_RE.sub("", line).strip().rstrip(":").strip()
    tokens = text.split()
    if len(tokens) < 2 or len(tokens[0]) != 1:
        return text
    rest = " ".join(tokens[1:])
    is_symbol = not tokens[0].isalnum()  # "• Relevant Coursework"
    is_icon_letter = bool(_match(_key(rest))) and not _match(_key(text))  # "I Experience"
    return rest if is_symbol or is_icon_letter else text


def _key(text: str) -> str:
    key = re.sub(r"[^a-z& ]", " ", text.lower().replace("’", "'"))
    return re.sub(r"\s+", " ", key).strip()


def _match(key: str) -> SectionKind | None:
    for kind, regex in _VOCAB_RE:
        if regex.match(key):
            return kind
    return None


def heading_kind(line: str) -> SectionKind | None:
    """The section kind if `line` is a heading, else None. Short lines only."""
    text = _INVISIBLE_RE.sub("", line).strip().rstrip(":").strip()
    tokens = text.split()
    if not text or len(text) > 60 or len(tokens) > 20:
        return None

    # Letter-spaced: most tokens are single characters.
    if len(tokens) >= 4 and sum(len(t) == 1 for t in tokens) >= 0.8 * len(tokens):
        squashed = _key(text).replace(" ", "")
        for kind, regex in _VOCAB_NOSPACE_RE:
            if regex.match(squashed):
                return kind
        return None

    if len(tokens) > 6:
        return None
    kind = _match(_key(text))
    if kind:
        return kind
    # A leading icon glyph extracted as one character ("I Experience", "• Skills").
    if len(tokens) >= 2 and len(tokens[0]) == 1:
        kind = _match(_key(" ".join(tokens[1:])))
        if kind:
            return kind
    # ALL-CAPS heading with a key word plus extra words.
    letters = [c for c in text if c.isalpha()]
    if letters and all(c.isupper() for c in letters) and len(tokens) <= 6:
        key = _key(text)
        for kind, regex in _CAPS_KEYWORDS:
            if regex.search(key):
                return kind
    return None


def detect_sections(text: str) -> list[Section]:
    """Split `text` into consecutive sections covering every character."""
    headings: list[tuple[int, str, SectionKind]] = []
    offset = 0
    for line in text.splitlines(keepends=True):
        kind = heading_kind(line)
        if kind is not None:
            lead = len(line) - len(line.lstrip())
            headings.append((offset + lead, clean_heading(line), kind))
        offset += len(line)

    sections: list[Section] = []
    first_start = headings[0][0] if headings else len(text)
    if first_start > 0 or not headings:
        sections.append(Section(UNLABELED, "unlabeled", 0, first_start))
    for i, (start, name, kind) in enumerate(headings):
        end = headings[i + 1][0] if i + 1 < len(headings) else len(text)
        sections.append(Section(name, kind, start, end))
    return sections


def section_at(sections: list[Section], offset: int) -> Section:
    for s in sections:
        if s.start <= offset < s.end:
            return s
    return sections[-1]
