"""The dated threshold table (12 CFR 1026.43(e)(3)) and the tier lookup."""

import json
import os
from decimal import Decimal
from typing import Any, Dict, List, NamedTuple, Optional

from .model import InputError

PERCENTS = (Decimal("0.03"), None, Decimal("0.05"), None, Decimal("0.08"))
LETTERS = ("A", "B", "C", "D", "E")


class Row(NamedTuple):
    year: int
    source: str
    loan_amounts: List[Decimal]
    dollar_caps: List[Decimal]
    disagreement: Optional[Dict[str, str]]


class Tier(NamedTuple):
    letter: str
    percent: Optional[Decimal]  # a percentage of the total loan amount, or None for a dollar cap
    dollars: Optional[Decimal]
    lower: Optional[Decimal]
    upper: Optional[Decimal]


def load_table() -> List[Row]:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "thresholds.json"), "r", encoding="utf-8") as handle:
        raw: Any = json.load(handle)
    return [Row(item["year"], item["source"], [Decimal(v) for v in item["loan_amounts"]], [Decimal(v) for v in item["dollar_caps"]], item.get("disagreement")) for item in raw["rows"]]


def row_for(table: List[Row], year: int) -> Row:
    for row in table:
        if row.year == year:
            return row
    years = sorted(row.year for row in table)
    raise InputError("no threshold row for %d (the table covers %d to %d)" % (year, years[0], years[-1]))


def tier_for(row: Row, note_amount: Decimal) -> Tier:
    """Tier A is the largest loans. A loan is in a tier when it is >= the tier's lower bound and < the one above."""
    bounds = [row.loan_amounts[0], row.loan_amounts[1], row.loan_amounts[2], row.loan_amounts[3], None]
    for index, lower in enumerate(bounds):
        if lower is None or note_amount >= lower:
            dollars = {1: row.dollar_caps[0], 3: row.dollar_caps[1]}.get(index)
            return Tier(LETTERS[index], PERCENTS[index], dollars, lower, row.loan_amounts[index - 1] if index else None)
    raise AssertionError("unreachable")
