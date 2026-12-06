"""Fee classification per 12 CFR 1026.32(b)(1)(i) to (vi), and the discount-point rule of (b)(1)(i)(E) and (F)."""

from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional, Tuple

from .model import Discount, Fee, Line

CENT = Decimal("0.01")


def line(fee: Fee, amount: Decimal, included: bool, paragraph: str) -> Line:
    return Line(fee.name, amount, included, "1026.32(b)(1)" + paragraph, fee.category, fee.financed)


def classify(fee: Fee) -> List[Line]:
    """The lines one fee produces (a partly excluded upfront premium produces two). Absent flags count as false."""
    kind = fee.category
    if kind == "interest":
        return [line(fee, fee.amount, False, "(i)(A)")]
    if kind == "gov_guaranty":
        return [line(fee, fee.amount, False, "(i)(B)")]
    if kind == "pmi_upfront":
        excluded = min(fee.amount, fee.fha_equivalent_amount or Decimal(0)) if fee.refundable_pro_rata else Decimal(0)
        parts = [line(fee, excluded, False, "(i)(C)(2)"), line(fee, fee.amount - excluded, True, "(i)")]
        return [part for part in parts if part.amount > 0] or [parts[1]]
    if kind == "real_estate_4c7":
        excluded = fee.reasonable and fee.paid_to != "creditor" and not fee.creditor_compensated and not fee.affiliate
        return [line(fee, fee.amount, not excluded, "(iii)(A)-(C)" if excluded else "(iii)")]
    if kind == "credit_insurance":
        return [line(fee, fee.amount, True, "(iv)")]
    if kind == "lo_comp":
        for owner, paragraph in (("creditor", "(ii)(C)"), ("broker", "(ii)(B)")):
            if fee.lo_employee_of == owner:
                return [line(fee, fee.amount, False, paragraph)]
        return [line(fee, fee.amount, not fee.already_counted, "(ii)(A)" if fee.already_counted else "(ii)")]
    if kind == "max_prepayment_penalty":
        return [line(fee, fee.amount, True, "(v)")]
    if kind == "same_holder_refi_penalty":
        return [line(fee, fee.amount, True, "(vi)")]
    if kind == "finance_charge" and fee.paid_to == "third_party" and not fee.affiliate:
        return [line(fee, fee.amount, False, "(i)(D)")]
    return [line(fee, fee.amount, True, "(i)")]


def excluded_points(discount: Optional[Discount]) -> Tuple[Decimal, Decimal, str]:
    """(points excluded, rate difference, paragraph). The difference is the undiscounted rate minus the APOR."""
    if discount is None:
        return Decimal(0), Decimal(0), "1026.32(b)(1)(i)(E)"
    gap = discount.undiscounted_rate - discount.apor
    if gap <= 1:
        return min(discount.points_paid, Decimal(2)), gap, "1026.32(b)(1)(i)(E)"
    if gap <= 2:
        return min(discount.points_paid, Decimal(1)), gap, "1026.32(b)(1)(i)(F)"
    return Decimal(0), gap, "1026.32(b)(1)(i)(F)"


def point_dollars(points: Decimal, note_amount: Decimal) -> Decimal:
    """One point is 1 percent of the loan amount (1026.32(b)(3)(i))."""
    return (points * note_amount / 100).quantize(CENT, rounding=ROUND_HALF_UP)
