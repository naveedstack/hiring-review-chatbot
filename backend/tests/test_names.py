import pytest

from app.core.names import derive_family_name, family_name, sort_key


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Nhung (Jenny) Nguyen", "Nguyen"),
        ("Karen (Kay) Lebouef", "Lebouef"),
        ("Alexandra (Sandie) Wright", "Wright"),
        ("Alexander Valdez III", "Valdez"),
        ("John Smith Jr.", "Smith"),
        ("Heather D. Vinson", "Vinson"),
        ("Iryna N Mills", "Mills"),
        ("Abdel-Rahman S. Telfah", "Telfah"),
        ("Jane Doe, CPA", "Doe"),
        ("Jane Doe, CPA, MBA", "Doe"),
        ("Jane Doe CPA", "Doe"),
        ('Robert "Bob" Jones', "Jones"),
        ("Elizabeth O'Hara", "O'Hara"),
        ("Cher", "Cher"),
    ],
)
def test_derive_family_name(name, expected):
    assert derive_family_name(name) == expected


def test_llm_family_name_used_when_it_appears_in_the_name():
    assert family_name("Maria De La Cruz", "De La Cruz") == "De La Cruz"
    assert family_name("Alelhi Peña", "Peña") == "Peña"


def test_llm_family_name_rejected_when_not_in_the_name():
    assert family_name("Heather D. Vinson", "Smith") == "Vinson"
    # A nickname in parentheses is not a family name.
    assert family_name("Nhung (Jenny) Nguyen", "Jenny") == "Nguyen"
    # Partial-word matches don't count.
    assert family_name("Iryna N Mills", "Mill") == "Mills"


def test_sort_key_folds_case_accents_and_punctuation():
    assert sort_key("Peña") == "pena"
    assert sort_key("O'Hara") == "ohara"
    assert sort_key("  VALDEZ ") == "valdez"
