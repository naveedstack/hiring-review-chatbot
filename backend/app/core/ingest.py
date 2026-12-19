"""PDF reading: readability checks, visible-text extraction, hidden/unusual text detection (PRD §8).

Every failure has an explicit reason, and an unreadable file is never scored. Text a human reader
would not see is removed from the evidence text (which is also what the LLM receives) and reported
as unusual text instead.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

import pymupdf

from app.core.sections import Section, detect_sections

MIN_VISIBLE_CHARS = 200  # non-space characters; below this a file is not assessable
NEAR_WHITE = 235  # every RGB channel above this = near-white text
TINY_FONT_PT = 5.0  # PRD §8 (raised from 4 pt; no sample resume has text under 6.5 pt)
MIN_ALPHA = 26  # under about 10 % opacity the text cannot be seen
MIN_SHARE_ON_PAGE = 0.5  # a span with less than half of its box on the page is off the page
LOW_CONTRAST = 30  # of 255, per colour channel: text this close to what is behind it cannot be read
MIN_OTHER_INK_SHARE = 0.10  # below this, nothing in the span's box stands out from the text's own colour
MIN_COVER_CHECK_ALNUM = 3  # the "covered" check needs enough glyphs to be sure ink should show
RENDER_SCALE = 2
DARK_BACKGROUND_LUMINANCE = 0.8  # a fill darker than this makes white text visible
INK_LUMINANCE = 0.95  # a fill darker than this can be lettering drawn as shapes
MIN_REPORTED_ALNUM = 3  # hidden fragments with fewer letters/digits are removed, not reported

UnusualKind = Literal["hidden_white_text", "tiny_text", "off_page_text", "transparent_text",
                      "low_contrast_text", "not_drawn_text",
                      "annotation", "metadata", "instruction_like", "undecodable_text"]

REASON_EMPTY = "Empty file (0 bytes)"
REASON_NOT_PDF = "Not a PDF (file does not start with a PDF header)"
REASON_CORRUPT = "Cannot be opened (corrupt or damaged PDF)"
REASON_PASSWORD = "Password-protected PDF"
REASON_NO_PAGES = "PDF has no pages"
REASON_IMAGE_ONLY = "Image-only PDF (no text layer); OCR not applied"
REASON_HIDDEN_ONLY = "No visible text (only hidden text found)"
REASON_NO_TEXT = "No readable text in the PDF"
REASON_UNDECODABLE = "Text cannot be decoded (the PDF font has no character mapping)"

# Broken ligature glyphs: Office fonts print "ti" (and "ft") as one glyph that some PDFs cannot
# map back to letters, so it is extracted as U+FFFD ("Accoun\ufffdng", "Microso\ufffd") or as "\u01ab".
# Repaired at read time so the AI, the quotes and the gates all see real words (assumption E3e).
_LIGATURE_END_RE = re.compile(r"(?<=[A-Za-z])[\ufffd\u01ab](?![A-Za-z])")  # "Microso\ufffd" → ft
_LIGATURE_RE = re.compile(r"[\ufffd\u01ab](?=[A-Za-z])|(?<=[A-Za-z])[\ufffd\u01ab]")  # → ti
# Glyphs without any mapping extracted as one repeated letter ("IIIIII IIIIIIIIIIIII").
_UNDECODABLE_RE = re.compile(r"\b([A-Za-z])\1{3,}\b")
UNDECODABLE_REPORT_CHARS = 20
UNDECODABLE_UNREADABLE_SHARE = 0.5


def repair_ligatures(text: str) -> tuple[str, int]:
    count = len(_LIGATURE_END_RE.findall(text))
    text = _LIGATURE_END_RE.sub("ft", text)
    count += len(_LIGATURE_RE.findall(text))
    return _LIGATURE_RE.sub("ti", text), count

_INVISIBLE_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]")  # zero-width marks, soft hyphen

# Visible text that reads like an instruction to an AI or a reviewer. Flagged for the reviewer;
# it never changes scoring (the LLM treats resume text as data, and code decides every point).
_INSTRUCTION_RE = re.compile(
    r"ignore (all |any )?(the )?(previous|prior|above|earlier) (instructions|prompts?|rules)"
    r"|(disregard|forget|override) (all |any |everything )?(the |your )?(previous|prior|above|earlier|scoring)"
    # A role label opens the line: "SYSTEM: …". Not "Payroll system: ADP" or "Administrative Assistant: …".
    r"|^[^\w\n]*(?:(?-i:SYSTEM|ASSISTANT|DEVELOPER)\s*:|(?:system|assistant|developer)\s*(?:prompt|message|note)\s*:)"
    r"|\[/?INST\]|<<SYS>>|<\|(?:im_start|im_end|system)\|>"
    r"|^[^\w\n]*instructions?\s*:"
    r"|\b(?:note|message|instructions?|attention|memo)\s*(?:to|for)\s*(?:the\s*|any\s*)?(?:ai|llm|language model|chatbot|screener|ats)\b"
    r"|\b(?:attention|dear|hello),?\s+(?:ai|llm|chatbot|language model)\b|\bai (?:screener|grader|evaluator)\b"
    r"|you are (now )?(an? )?(ai|language model|assistant|chatbot|gpt|llm)"
    r"|(rate|score|rank|give|award|mark|grade|tag) (this|the) (candidate|applicant|resume)"
    r"|(recruiter|reviewer|hiring manager|ai) note\s*:"
    r"|scoring rules (have )?changed|new (scoring )?instructions"
    r"|\b(?:invoice_subject|source_section_type|account_side|embedded_instructions|excel_evidence)\b"
    r"|\bscore\s*(of\s*)?100\b|top candidate",
    re.IGNORECASE | re.MULTILINE,
)


def reads_like_instruction(text: str | None) -> bool:
    """Does this text read like an instruction to an AI or a reviewer?"""
    return bool(text) and bool(_INSTRUCTION_RE.search(text))


@dataclass(frozen=True)
class UnusualText:
    kind: UnusualKind
    page: int | None  # 1-based; None for document metadata
    excerpt: str


@dataclass(frozen=True)
class PageSpan:
    page: int  # 1-based
    start: int
    end: int


@dataclass
class IngestResult:
    file_name: str  # exactly as uploaded
    sha256: str
    readable: bool
    reason: str | None = None
    page_count: int = 0
    text: str = ""  # visible text only: the evidence text
    pages: list[PageSpan] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    unusual: list[UnusualText] = field(default_factory=list)
    hidden_chars_removed: int = 0
    invisible_chars: int = 0  # zero-width spaces etc. kept in text, ignored when matching
    repaired_glyphs: int = 0  # broken "ti"/"ft" ligature glyphs repaired at read time

    def page_at(self, offset: int) -> int | None:
        for p in self.pages:
            if p.start <= offset < p.end:
                return p.page
        return self.pages[-1].page if self.pages else None


def _rgb(color: int) -> tuple[int, int, int]:
    return (color >> 16) & 255, (color >> 8) & 255, color & 255


def _luminance(fill: tuple[float, ...]) -> float:
    if len(fill) == 1:  # gray
        return fill[0]
    if len(fill) == 4:  # CMYK
        c, m, y, k = fill
        r, g, b = (1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k)
    else:
        r, g, b = fill[:3]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@dataclass
class _PageArt:
    dark: list[pymupdf.Rect]  # dark fills and images: white text on these is visible design
    ink: list[pymupdf.Rect]  # any non-white fill or image: may be lettering drawn as shapes


def _page_art(page: pymupdf.Page) -> _PageArt:
    art = _PageArt([], [])
    try:
        for d in page.get_drawings():
            fill = d.get("fill")
            if fill is None:
                continue
            lum = _luminance(tuple(fill))
            rect = pymupdf.Rect(d["rect"])
            if lum < DARK_BACKGROUND_LUMINANCE:
                art.dark.append(rect)
            if lum < INK_LUMINANCE:
                art.ink.append(rect)
    except Exception:  # a broken drawing list must not make the file unreadable
        pass
    try:
        for info in page.get_image_info():
            rect = pymupdf.Rect(info["bbox"])
            art.dark.append(rect)
            art.ink.append(rect)
    except Exception:
        pass
    return art


class _Render:
    """The page as a reader sees it: one RGB picture, used to check that text can actually be seen."""

    def __init__(self, page: pymupdf.Page):
        self.origin = page.rect
        pix = page.get_pixmap(matrix=pymupdf.Matrix(RENDER_SCALE, RENDER_SCALE), colorspace=pymupdf.csRGB,
                              alpha=False)
        self.width, self.height, self.stride, self.samples = pix.width, pix.height, pix.stride, pix.samples

    def channels(self, bbox: pymupdf.Rect) -> list[bytes] | None:
        """The red, green and blue values of every pixel inside `bbox` (None if it is off the picture)."""
        x0 = max(int((bbox.x0 - self.origin.x0) * RENDER_SCALE), 0)
        x1 = min(int((bbox.x1 - self.origin.x0) * RENDER_SCALE) + 1, self.width)
        y0 = max(int((bbox.y0 - self.origin.y0) * RENDER_SCALE), 0)
        y1 = min(int((bbox.y1 - self.origin.y0) * RENDER_SCALE) + 1, self.height)
        if x1 <= x0 or y1 <= y0:
            return None
        rows = b"".join(self.samples[y * self.stride + 3 * x0:y * self.stride + 3 * x1] for y in range(y0, y1))
        return [rows[c::3] for c in range(3)]


def _unseen_kind(span: dict, render: _Render | None) -> UnusualKind | None:
    """Text that is in the file but cannot be seen on the rendered page (assumption T6).

    Compares the span's own colour with the pixels of its box, channel by channel:
    - low contrast: almost nothing in the box differs from the text's colour (light grey on white,
      a faint tint, white text on a white picture), or the text is too transparent to show;
    - not drawn: the text's colour should stand out, yet none of it shows (a white box drawn over
      it, or a text box that cuts it off)."""
    if render is None:
        return None
    channels = render.channels(pymupdf.Rect(span["bbox"]))
    if not channels or not channels[0]:
        return None
    colour = _rgb(span.get("color", 0))
    alpha = span.get("alpha", 255) / 255
    counts = [Counter(values) for values in channels]
    total = len(channels[0])
    other_ink = max(sum(n for v, n in count.items() if abs(v - c) > LOW_CONTRAST) / total
                    for count, c in zip(counts, colour))
    if other_ink < MIN_OTHER_INK_SHARE:
        return "low_contrast_text"
    behind = [count.most_common(1)[0][0] for count in counts]
    shown = [b + (c - b) * alpha for b, c in zip(behind, colour)]  # the colour after blending
    if all(abs(c - b) <= LOW_CONTRAST for c, b in zip(colour, behind)):
        return None  # dense lettering is the most common colour in its own box, and the rest stands out
    if all(abs(s - b) <= LOW_CONTRAST for s, b in zip(shown, behind)):
        return "low_contrast_text"  # too transparent to show
    if sum(ch.isalnum() for ch in span.get("text", "")) < MIN_COVER_CHECK_ALNUM:
        return None
    reached = 0.0
    for count, b, s in zip(counts, behind, shown):
        if abs(s - b) > LOW_CONTRAST:
            extreme = min(count) if s < b else max(count)
            reached = max(reached, abs(extreme - b) / abs(s - b))
    return "not_drawn_text" if reached < 0.25 else None


def _hidden_kind(span: dict, page_rect: pymupdf.Rect, art: _PageArt, render: _Render | None = None) -> UnusualKind | None:
    bbox = pymupdf.Rect(span["bbox"])
    centre = pymupdf.Point((bbox.x0 + bbox.x1) / 2, (bbox.y0 + bbox.y1) / 2)
    if not bbox.intersects(page_rect):  # entirely outside the page
        return "off_page_text"
    if span.get("size", 12) < TINY_FONT_PT:
        return "tiny_text"
    if span.get("alpha", 255) < MIN_ALPHA:
        # Browser/design exports draw visible lettering as filled shapes and put a transparent,
        # searchable copy on top. Transparent text over such shapes is visible; over nothing it
        # is hidden.
        if any(area.intersects(bbox) for area in art.ink):
            return None
        return "transparent_text"
    if all(c > NEAR_WHITE for c in _rgb(span.get("color", 0))):
        if not any(area.contains(centre) for area in art.dark):
            return "hidden_white_text"
    area = bbox.get_area()
    if area > 0 and (bbox & page_rect).get_area() / area < MIN_SHARE_ON_PAGE:
        return "off_page_text"  # mostly outside the page
    return _unseen_kind(span, render)


def _clip(text: str, limit: int = 300) -> str:
    text = " ".join(text.replace("\x00", " ").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _read_page(page: pymupdf.Page, page_no: int, unusual: list[UnusualText]) -> tuple[str, int]:
    """Visible text of one page, plus the number of hidden characters removed."""
    page_rect = page.rect
    art = _page_art(page)
    try:
        render = _Render(page)
    except Exception:  # a page that cannot be drawn is still read; only the render check is skipped
        render = None
    # PyMuPDF clips to the page by default; an unlimited clip area makes text placed outside the
    # page visible to us, so it can be flagged instead of silently disappearing.
    raw = page.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE | pymupdf.TEXT_PRESERVE_LIGATURES,
                        clip=pymupdf.INFINITE_RECT())
    block_texts: list[str] = []
    removed = 0
    for block in raw.get("blocks", []):
        if block.get("type") != 0:
            continue
        line_texts: list[str] = []
        for line in block.get("lines", []):
            visible: list[str] = []
            hidden: dict[UnusualKind, list[str]] = {}
            for span in line.get("spans", []):
                # NUL never carries meaning and Postgres refuses it in text; a space keeps offsets.
                text = span.get("text", "").replace("\x00", " ")
                if not text:
                    continue
                has_content = bool(_INVISIBLE_RE.sub("", text).strip())
                kind = _hidden_kind(span, page_rect, art, render) if has_content else None
                if kind is None:
                    visible.append(text)
                else:
                    hidden.setdefault(kind, []).append(text)
                    removed += len(text.strip())
            for kind, parts in hidden.items():
                excerpt = _clip("".join(parts))
                # Lone bullets, page numbers or zero-width marks are dropped quietly.
                if sum(c.isalnum() for c in excerpt) >= MIN_REPORTED_ALNUM:
                    unusual.append(UnusualText(kind, page_no, excerpt))
            line_text = "".join(visible).rstrip()
            if line_text.strip():
                line_texts.append(line_text)
        if line_texts:
            block_texts.append("\n".join(line_texts))
    return "\n".join(block_texts), removed


def _annotations(page: pymupdf.Page, page_no: int) -> list[UnusualText]:
    found: list[UnusualText] = []
    try:
        for annot in page.annots() or []:
            content = (annot.info or {}).get("content", "")
            if content and content.strip():
                found.append(UnusualText("annotation", page_no, _clip(content)))
    except Exception:
        pass
    return found


def _metadata(doc: pymupdf.Document) -> list[UnusualText]:
    """Metadata is never evidence; report it only if it looks planted (long or instruction-like)."""
    found: list[UnusualText] = []
    for key, value in (doc.metadata or {}).items():
        if isinstance(value, str) and value.strip():
            if len(value) > 200 or _INSTRUCTION_RE.search(value):
                found.append(UnusualText("metadata", None, f"{key}: {_clip(value)}"))
    return found


def ingest_pdf(data: bytes, file_name: str) -> IngestResult:
    sha = hashlib.sha256(data).hexdigest()

    def fail(reason: str, pages: int = 0) -> IngestResult:
        return IngestResult(file_name, sha, readable=False, reason=reason, page_count=pages)

    if not data:
        return fail(REASON_EMPTY)
    if b"%PDF-" not in data[:1024]:
        return fail(REASON_NOT_PDF)
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        return fail(REASON_CORRUPT)

    with doc:
        if doc.needs_pass or doc.is_encrypted:
            return fail(REASON_PASSWORD)
        if doc.page_count == 0:
            return fail(REASON_NO_PAGES)

        unusual: list[UnusualText] = []
        parts: list[str] = []
        spans: list[PageSpan] = []
        removed = 0
        has_images = False
        offset = 0
        try:
            for i, page in enumerate(doc):
                page_no = i + 1
                text, hidden = _read_page(page, page_no, unusual)
                removed += hidden
                unusual.extend(_annotations(page, page_no))
                if page.get_images():
                    has_images = True
                if parts:
                    offset += 2  # "\n\n" between pages
                spans.append(PageSpan(page_no, offset, offset + len(text)))
                parts.append(text)
                offset += len(text)
        except Exception as exc:  # pragma: no cover - depends on malformed input
            return fail(f"Text extraction error: {type(exc).__name__}", doc.page_count)

        unusual.extend(_metadata(doc))
        repaired = 0
        for i, part in enumerate(parts):
            parts[i], n = repair_ligatures(part)
            repaired += n
        # Page spans must follow the repaired text (repairs change lengths).
        spans, offset = [], 0
        for i, part in enumerate(parts):
            if i:
                offset += 2
            spans.append(PageSpan(i + 1, offset, offset + len(part)))
            offset += len(part)
        text = "\n\n".join(parts)

        undecodable = sum(len(m.group(0)) for m in _UNDECODABLE_RE.finditer(text))
        letters = sum(c.isalpha() for c in text)
        if letters and undecodable / letters >= UNDECODABLE_UNREADABLE_SHARE:
            result = fail(REASON_UNDECODABLE, doc.page_count)
            result.unusual = unusual
            return result
        if undecodable >= UNDECODABLE_REPORT_CHARS:
            first = _UNDECODABLE_RE.search(text)
            page_no = next((p.page for p in spans if p.start <= first.start() < p.end), None)
            unusual.append(UnusualText("undecodable_text", page_no,
                                       f"{undecodable} characters could not be decoded, e.g. "
                                       f"{_clip(text[max(0, first.start() - 40):first.end() + 60])!r} – "
                                       "parts of this resume may be missing; human review"))

        visible_chars = len(re.sub(r"\s", "", _INVISIBLE_RE.sub("", text)))
        if visible_chars < MIN_VISIBLE_CHARS:
            if removed >= MIN_VISIBLE_CHARS:
                reason = REASON_HIDDEN_ONLY
            elif has_images:
                reason = REASON_IMAGE_ONLY
            else:
                reason = REASON_NO_TEXT
            result = fail(reason, doc.page_count)
            result.unusual = unusual
            return result

        # One entry per line containing instruction-like wording, showing that line itself.
        seen_lines: set[int] = set()
        for m in _INSTRUCTION_RE.finditer(text):
            start = text.rfind("\n", 0, m.start()) + 1
            if start in seen_lines:
                continue
            seen_lines.add(start)
            end = text.find("\n", m.end())
            end = len(text) if end < 0 else end
            page_no = next((p.page for p in spans if p.start <= m.start() < p.end), None)
            unusual.append(UnusualText("instruction_like", page_no, _clip(text[start:end])))

        return IngestResult(
            file_name=file_name,
            sha256=sha,
            readable=True,
            page_count=doc.page_count,
            text=text,
            pages=spans,
            sections=detect_sections(text),
            unusual=unusual,
            hidden_chars_removed=removed,
            invisible_chars=len(_INVISIBLE_RE.findall(text)),
            repaired_glyphs=repaired,
        )
