"""Gate grouping, sorting and competition ranks (Rules §8) — pure, no LLM imports."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.names import sort_key


@dataclass(frozen=True)
class RankInput:
    candidate_id: str
    name: str  # exactly as written
    family_name: str
    file_name: str  # exactly as uploaded
    both_gates_met: bool
    total: int  # hundredths


@dataclass(frozen=True)
class NotAssessed:
    candidate_id: str
    file_name: str
    reason: str


@dataclass(frozen=True)
class RankedRow:
    rank: int
    group: int  # 1 = both gates met, 2 = everyone else
    row: RankInput


def _order(r: RankInput) -> tuple:
    group = 1 if r.both_gates_met else 2
    return (group, -r.total, sort_key(r.family_name), sort_key(r.name), r.file_name)


def rank(rows: list[RankInput]) -> list[RankedRow]:
    """Group 1 first, then total descending; ties share a rank and the next rank skips (1,2,3,3,5).

    Tied = same group AND same total. Tied rows are listed by last name, then full name, then file
    name; the extra keys only fix the order and never break the shared rank.
    """
    ordered = sorted(rows, key=_order)
    out: list[RankedRow] = []
    for i, r in enumerate(ordered):
        group = 1 if r.both_gates_met else 2
        if out and out[-1].group == group and out[-1].row.total == r.total:
            position = out[-1].rank
        else:
            position = i + 1
        out.append(RankedRow(position, group, r))
    return out


def build_ranking(
    items: list[RankInput | NotAssessed],
) -> tuple[list[RankedRow], list[NotAssessed]]:
    """Only assessed candidates are ranked; the rest are listed separately, never scored (K3)."""
    assessed = [x for x in items if isinstance(x, RankInput)]
    not_assessed = sorted((x for x in items if isinstance(x, NotAssessed)), key=lambda x: x.file_name)
    return rank(assessed), not_assessed
