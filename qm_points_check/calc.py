"""The points-and-fees total, the total loan amount, the tier cap and the verdict."""

from decimal import ROUND_DOWN, Decimal
from typing import List, NamedTuple, Optional

from . import rules
from .model import InputError, Line, Loan
from .thresholds import Row, Tier, row_for, tier_for

LOAN_AMOUNT_CATEGORIES = ("real_estate_4c7", "credit_insurance", "same_holder_refi_penalty")
CENT = Decimal("0.01")


class Result(NamedTuple):
    loan: Loan
    row: Row
    lines: List[Line]
    discount_points: Decimal
    discount_gap: Decimal
    discount_paragraph: str
    discount_excluded: Decimal
    total: Decimal
    deductions: Decimal
    total_loan_amount: Decimal
    tier: Tier
    cap: Decimal
    margin: Decimal
    passed: bool
    note: Optional[str]


def compute(loan: Loan, table: List[Row]) -> Result:
    row = row_for(table, int(loan.consummation_date[:4]))
    lines = [part for fee in loan.fees for part in rules.classify(fee)]
    points, gap, paragraph = rules.excluded_points(loan.discount)
    discount_fees = sum((part.amount for part in lines if part.included and part.category == "discount_points"), Decimal(0))
    discount_excluded = min(rules.point_dollars(points, loan.note_amount), discount_fees)
    total = sum((part.amount for part in lines if part.included), Decimal(0)) - discount_excluded
    deductions = sum((part.amount for part in lines if part.included and part.financed and part.category in LOAN_AMOUNT_CATEGORIES), Decimal(0))
    total_loan_amount = loan.amount_financed - deductions
    tier = tier_for(row, loan.note_amount)
    if tier.percent is not None:
        if total_loan_amount <= 0:
            raise InputError("the total loan amount is not above zero (amount_financed less the financed fees counted in points and fees)")
        cap = (total_loan_amount * tier.percent).quantize(CENT, rounding=ROUND_DOWN)
    else:
        cap = tier.dollars or Decimal(0)
    note = row.disagreement["note"] if row.disagreement and row.disagreement["tier"] == tier.letter else None
    return Result(loan, row, lines, points, gap, paragraph, discount_excluded, total, deductions, total_loan_amount, tier, cap, cap - total, total <= cap, note)
