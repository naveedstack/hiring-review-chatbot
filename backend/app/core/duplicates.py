"""Duplicate detection within one batch: the same resume uploaded twice, or the same person in two files.

Pure: no database, no AI. Everything is decided by code from the file's bytes (its hash), the
resume's visible text, and the candidate name that verification found in the resume.

A duplicate is only ever *flagged* for the reviewer. It never changes a rating, a total, a gate, a
rank, or which files are listed: the Scoring Rules do not say which copy should count, so a person
decides (docs/ASSUMPTIONS.md DUP1).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Literal

from app.core.names import person_key
from app.core.normalize import normalize

Kind = Literal["same_file", "same_text", "same_person", "possible"]

LABELS: dict[str, str] = {
    "same_file": "Same file",
    "same_text": "Same resume text",
    "same_person": "Same person",
    "possible": "Possible duplicate",
}
# Strongest first: a pair is reported once, under the strongest kind that applies.
_ORDER: tuple[Kind, ...] = ("same_file", "same_text", "same_person", "possible")

REASON_SAME_FILE = "identical file (the same bytes uploaded twice)"
REASON_SAME_TEXT = "identical resume text in a different file"

EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()  # an empty upload, or one too large to be read
MIN_TEXT_CHARS = 200  # shorter texts are too little to call two resumes "the same text"

_EMAIL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# A phone number as resumes write it: optional country code, then 3-3-4 digits with the usual
# separators ("(555) 010-1234", "555.010.1234", "+1 555 010 1234", "5550101234").
_PHONE_RE = re.compile(r"(?<![\w.])(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\w)")


@dataclass(frozen=True)
class Fingerprint:
    """What one resume text offers for comparison. Holds keys only, never shown to anyone."""

    text_key: str | None = None
    emails: frozenset[str] = frozenset()
    phones: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Entry:
    """One uploaded file. `name` is the candidate name only if it was found in the resume."""

    file_id: int
    file_name: str
    sha256: str
    fingerprint: Fingerprint = Fingerprint()
    name: str | None = None


@dataclass(frozen=True)
class Match:
    """Another file in the batch that looks like the same resume or the same person."""

    other_id: int
    other_file_name: str
    kind: Kind
    reason: str

    @property
    def label(self) -> str:
        return LABELS[self.kind]


def fingerprint(text: str | None) -> Fingerprint:
    """Comparison keys from a resume's visible text. Hidden text was already removed by ingest."""
    if not text:
        return Fingerprint()
    normalised = normalize(text)
    text_key = hashlib.sha256(normalised.encode()).hexdigest() if len(normalised) >= MIN_TEXT_CHARS else None
    emails = frozenset(m.group().casefold() for m in _EMAIL_RE.finditer(text))
    phones = frozenset(re.sub(r"\D", "", m.group())[-10:] for m in _PHONE_RE.finditer(text))
    return Fingerprint(text_key, emails, phones)


def _shared_contact(a: Fingerprint, b: Fingerprint) -> str | None:
    """Which contact details two resumes share, in words. The values themselves are never returned."""
    shared = [words for words, same in (("email address", a.emails & b.emails), ("phone number", a.phones & b.phones))
              if same]
    return " and ".join(shared) if shared else None


def _name_key(entry: Entry) -> str | None:
    return person_key(entry.name) if entry.name else None


def compare(a: Entry, b: Entry) -> tuple[Kind, str] | None:
    """The strongest way two files match, with the reason in words, or None."""
    return _compare(a, b, _name_key(a), _name_key(b))


def _compare(a: Entry, b: Entry, key_a: str | None, key_b: str | None) -> tuple[Kind, str] | None:
    if a.sha256 == b.sha256 and a.sha256 != EMPTY_SHA256:
        return "same_file", REASON_SAME_FILE
    fa, fb = a.fingerprint, b.fingerprint
    if fa.text_key and fa.text_key == fb.text_key:
        return "same_text", REASON_SAME_TEXT
    same_name = key_a is not None and key_a == key_b
    contact = _shared_contact(fa, fb)
    if same_name and contact:
        return "same_person", f"same name and {contact}"
    if same_name:
        return "possible", "same name, but no shared email address or phone number"
    if contact and key_a and key_b:
        return "possible", f"same {contact}, but a different name"
    if contact:
        return "possible", f"same {contact}; the names could not be compared"
    return None


def find_duplicates(entries: list[Entry]) -> dict[int, list[Match]]:
    """For each file that has one, the other files in the batch it matches, strongest kind first."""
    found: dict[int, list[Match]] = {}
    keys = [_name_key(e) for e in entries]  # once per file, not once per pair
    for i, a in enumerate(entries):
        for j in range(i + 1, len(entries)):
            b = entries[j]
            result = _compare(a, b, keys[i], keys[j])
            if result is None:
                continue
            kind, reason = result
            found.setdefault(a.file_id, []).append(Match(b.file_id, b.file_name, kind, reason))
            found.setdefault(b.file_id, []).append(Match(a.file_id, a.file_name, kind, reason))
    for matches in found.values():
        matches.sort(key=lambda m: (_ORDER.index(m.kind), m.other_file_name.casefold(), m.other_id))
    return found
