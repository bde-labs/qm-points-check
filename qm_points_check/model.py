"""Shared types. All money is Decimal; floats are never used."""

from decimal import Decimal
from typing import List, NamedTuple, Optional


class InputError(Exception):
    """Unusable input; the CLI prints it after `error: ` and exits 2."""


class Fee(NamedTuple):
    name: str
    amount: Decimal
    category: str
    paid_to: str
    affiliate: bool
    financed: bool
    reasonable: bool
    creditor_compensated: bool
    refundable_pro_rata: bool
    fha_equivalent_amount: Optional[Decimal]
    lo_employee_of: str
    already_counted: bool


class Discount(NamedTuple):
    points_paid: Decimal
    undiscounted_rate: Decimal
    apor: Decimal


class Loan(NamedTuple):
    consummation_date: str
    note_amount: Decimal
    amount_financed: Decimal
    fees: List[Fee]
    discount: Optional[Discount]


class Line(NamedTuple):
    name: str
    amount: Decimal
    included: bool
    paragraph: str
    category: str
    financed: bool
