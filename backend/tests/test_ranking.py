from app.core.ranking import NotAssessed, RankInput, build_ranking, rank


def row(cid, name, family, total, both=True, file_name=None):
    return RankInput(cid, name, family, file_name or f"{name}.pdf", both, total)


def test_competition_ranking_1_2_3_3_5():
    rows = [
        row("a", "Ann Able", "Able", 9000),
        row("b", "Ben Brown", "Brown", 8000),
        row("c", "Cal Young", "Young", 7000),
        row("d", "Dee Adams", "Adams", 7000),
        row("e", "Eve Evans", "Evans", 6000),
    ]
    out = rank(rows)
    assert [r.rank for r in out] == [1, 2, 3, 3, 5]
    # Ties listed alphabetically by last name.
    assert [r.row.candidate_id for r in out] == ["a", "b", "d", "c", "e"]


def test_both_gates_group_first_even_with_lower_total():
    rows = [row("x", "X Hi", "Hi", 10000, both=False), row("y", "Y Lo", "Lo", 1000, both=True)]
    out = rank(rows)
    assert [(r.row.candidate_id, r.group, r.rank) for r in out] == [("y", 1, 1), ("x", 2, 2)]


def test_same_total_across_groups_is_not_a_tie():
    rows = [row("g1", "A One", "One", 5000, both=True), row("g2", "B Two", "Two", 5000, both=False)]
    assert [r.rank for r in rank(rows)] == [1, 2]


def test_group_two_numbering_continues_and_ties_skip():
    rows = [
        row("a", "A A", "Aa", 9000, both=True),
        row("b", "B B", "Bb", 9000, both=True),
        row("c", "C C", "Cc", 9000, both=False),
        row("d", "D D", "Dd", 9000, both=False),
        row("e", "E E", "Ee", 100, both=False),
    ]
    assert [r.rank for r in rank(rows)] == [1, 1, 3, 3, 5]


def test_tie_order_is_case_and_accent_insensitive():
    rows = [
        row("1", "Zoe peña", "peña", 5000),
        row("2", "Al Perez", "Perez", 5000),
        row("3", "Bo ADAMS", "ADAMS", 5000),
        row("4", "Cy O'Hara", "O'Hara", 5000),
    ]
    assert [r.row.candidate_id for r in rank(rows)] == ["3", "4", "1", "2"]


def test_tie_order_falls_back_to_full_name_then_file_name():
    rows = [
        row("2", "Zed Smith", "Smith", 5000, file_name="b.pdf"),
        row("1", "Amy Smith", "Smith", 5000, file_name="c.pdf"),
        row("3", "Amy Smith", "Smith", 5000, file_name="a.pdf"),
    ]
    out = rank(rows)
    assert [r.row.candidate_id for r in out] == ["3", "1", "2"]
    assert {r.rank for r in out} == {1}


def test_unreadable_files_are_excluded_from_ranking():
    items = [
        row("a", "Ann Able", "Able", 0),
        NotAssessed("z", "Alelhi Pe#U00f1a.pdf", "Image-only PDF (no text layer); OCR not applied"),
    ]
    ranked, not_assessed = build_ranking(items)
    assert [r.row.candidate_id for r in ranked] == ["a"]
    assert not_assessed[0].file_name == "Alelhi Pe#U00f1a.pdf"
    assert not hasattr(not_assessed[0], "total")


def test_empty():
    assert rank([]) == []
