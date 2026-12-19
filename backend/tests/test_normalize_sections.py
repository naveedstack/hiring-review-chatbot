import pytest

from app.core.normalize import normalize, normalize_with_map
from app.core.sections import UNLABELED, detect_sections, heading_kind, section_at

# --- normalize (matching only) ----------------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Cash\u200b Application", "cash application"),  # zero-width space
        ("Accounts\u2060Receivable", "accountsreceivable"),  # word joiner
        ("Mar 2021 – Present", "mar 2021 - present"),  # en dash
        ("Mar 2021 — Present", "mar 2021 - present"),  # em dash
        ("“Steel” coil’s", "\"steel\" coil's"),  # curly quotes
        ("• Issued invoices", "issued invoices"),  # bullet glyph
        ("Issued   \n\t invoices", "issued invoices"),  # whitespace collapsed
        ("Reconciliaƫons", "reconciliations"),  # broken "ti" ligature
        ("ﬁnance", "finance"),  # ﬁ ligature via NFKC
        ("ＡＢＣ", "abc"),  # full-width via NFKC
        ("STRASSE Straße", "strasse strasse"),  # casefold
        ("soft\u00adhyphen", "softhyphen"),
        ("  leading and trailing  ", "leading and trailing"),
        ("", ""),
    ],
)
def test_normalize(raw, expected):
    assert normalize(raw) == expected


def test_index_map_points_back_to_original_text():
    raw = "• Issued\u200b customer  invoices – steel"
    norm, idx = normalize_with_map(raw)
    assert len(norm) == len(idx)
    start = norm.index("customer")
    end = start + len("customer invoices")
    assert raw[idx[start]: idx[end - 1] + 1] == "customer  invoices"


def test_index_map_with_expanding_characters():
    raw = "Reconciliaƫons done"
    norm, idx = normalize_with_map(raw)
    assert norm == "reconciliations done"
    pos = norm.index("done")
    assert raw[idx[pos]:idx[pos] + 4] == "done"


# --- headings ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "line, kind",
    [
        ("EXPERIENCE", "experience"),
        ("Professional Experience", "experience"),
        ("WORK EXPERIENCE:", "experience"),
        ("Work History", "experience"),
        ("Employment History", "experience"),
        ("Additional Work History", "experience"),
        ("Relevant Accounting Experience", "experience"),
        ("Volunteer Experience", "volunteer"),
        ("EDUCATION", "education"),
        ("Education & Training", "education"),
        ("Skills", "skills"),
        ("TECHNICAL SKILLS", "skills"),
        ("Core Competencies", "skills"),
        ("Areas of Expertise", "skills"),
        ("Professional Summary", "summary"),
        ("PROFILE", "summary"),
        ("Summary of Qualifications", "summary"),
        ("Objective", "summary"),
        ("Certifications", "certifications"),
        ("Licenses & Certifications", "certifications"),
        ("Projects", "projects"),
        ("Leadership & Activities", "activities"),
        ("Relevant Coursework", "coursework"),
        ("Awards & Honors", "awards"),
    ],
)
def test_heading_kind(line, kind):
    assert heading_kind(line) == kind


@pytest.mark.parametrize(
    "line",
    [
        "Issued customer invoices for steel products and reconciled customer accounts",
        "Accounts Receivable Specialist",
        "Acme Metals Inc.",
        "Mar 2021 – Present",
        "experience with QuickBooks and SAP",
        "",
    ],
)
def test_non_headings(line):
    assert heading_kind(line) is None


# --- section spans ---------------------------------------------------------------------------

RESUME = """Jane Q. Sample
jane@example.com

PROFESSIONAL EXPERIENCE
Billing Clerk, Acme Metals    Mar 2021 – Present
• Issued customer invoices for steel coil.

SKILLS
Cash Application, Collections

EDUCATION
B.S. in Accounting, State University
"""


def test_detect_sections_covers_every_character_in_order():
    sections = detect_sections(RESUME)
    assert [s.name for s in sections] == [UNLABELED, "PROFESSIONAL EXPERIENCE", "SKILLS", "EDUCATION"]
    assert sections[0].start == 0 and sections[-1].end == len(RESUME)
    for a, b in zip(sections, sections[1:]):
        assert a.end == b.start


def test_section_at_assigns_excerpt_by_position():
    sections = detect_sections(RESUME)
    assert section_at(sections, RESUME.index("Issued customer")).name == "PROFESSIONAL EXPERIENCE"
    assert section_at(sections, RESUME.index("Cash Application")).kind == "skills"
    assert section_at(sections, RESUME.index("B.S. in Accounting")).kind == "education"
    assert section_at(sections, RESUME.index("jane@")).name == UNLABELED


def test_no_headings_is_one_unlabeled_section():
    sections = detect_sections("just some text\nmore text")
    assert len(sections) == 1 and sections[0].name == UNLABELED


def test_heading_name_kept_as_written_without_colon():
    assert detect_sections("x\nWork Experience:\ny")[1].name == "Work Experience"


# --- heading forms found in the 162 sample resumes ---------------------------------------------


@pytest.mark.parametrize(
    "line, kind",
    [
        ("W O R K E X P E R I E N C E", "experience"),  # letter-spaced
        ("P R O F E S S I O N A L S U M M A R Y", "summary"),
        ("I Experience", "experience"),  # icon glyph extracted as one character
        ("I Education & Certification", "education"),
        ("​EDUCATION​", "education"),  # zero-width marks around the heading
        ("WORK EXPERIENCES – CAREER PROGRESSION", "experience"),  # caps + extra words
        ("CAREER HISTORY INCLUDING EXPERIENCE", "experience"),
        ("WORK & LEADERSHIP EXPERIENCE", "experience"),
        ("TECHNICAL AND PROFESSIONAL SKILL", "skills"),
        ("SKILLS AND CERTIFICATES", "skills"),
        ("PROFESSIONAL DEVELOPMENT & CERTIFICATIONS", "certifications"),
        ("Summary & Skills", "summary"),
    ],
)
def test_heading_forms_from_samples(line, kind):
    assert heading_kind(line) == kind


@pytest.mark.parametrize("line", [
    "A C C O U N T I N G S P E C I A L I S T",  # letter-spaced job title, not a heading
    "ERP Implementation Experience: led go-live for three plants",
    "Experienced in payroll and billing",
])
def test_heading_forms_that_are_not_headings(line):
    assert heading_kind(line) is None


def test_heading_name_has_invisible_marks_removed():
    assert detect_sections("x\n​EDUCATION​\ny")[1].name == "EDUCATION"


@pytest.mark.parametrize("line, name", [
    ("I Experience", "Experience"),
    ("• RELEVANT COURSEWORK", "RELEVANT COURSEWORK"),
    ("WORK EXPERIENCE:", "WORK EXPERIENCE"),
])
def test_heading_display_name_drops_icon_glyph(line, name):
    assert detect_sections(f"x\n{line}\ny")[1].name == name
