"""Text and JSON output."""

import json
from decimal import Decimal
from typing import Any, Dict, List

from .calc import Result

def plain(value: Decimal) -> str:
    return format(value.normalize(), "f")


DISCLAIMER = "engineering exercise, not legal or compliance advice; the inputs are facts you state, and thresholds must be re-checked every January"


def usd(value: Decimal) -> str:
    return ("-" if value < 0 else "") + "${:,.2f}".format(abs(value))


def tier_text(result: Result) -> str:
    tier = result.tier
    bounds = ["note amount %s" % usd(result.loan.note_amount)]
    if tier.lower is not None:
        bounds.append(">= %s" % usd(tier.lower))
    if tier.upper is not None:
        bounds.append("< %s" % usd(tier.upper))
    return "tier %s (%s)" % (tier.letter, ", ".join(bounds))


def cap_text(result: Result) -> str:
    tier = result.tier
    if tier.percent is not None:
        return "%s%% of the total loan amount = %s" % (plain(tier.percent * 100), usd(result.cap))
    return "dollar cap %s" % usd(result.cap)


def render_text(result: Result) -> str:
    loan = result.loan
    out = ["qm-points-check: consummation %s, note amount %s, amount financed %s" % (loan.consummation_date, usd(loan.note_amount), usd(loan.amount_financed)), "fees:"]
    for part in result.lines:
        out.append("  %s | %s | %s | %s" % (part.name, usd(part.amount), "included" if part.included else "excluded", part.paragraph))
    if loan.discount is not None:
        out.append("discount points: %s paid, undiscounted rate %s, APOR %s, difference %s: %s point(s) excluded = %s [%s]" % (
            plain(loan.discount.points_paid), plain(loan.discount.undiscounted_rate), plain(loan.discount.apor), plain(result.discount_gap), plain(result.discount_points), usd(result.discount_excluded), result.discount_paragraph))
    out.append("points and fees total: %s" % usd(result.total))
    out.append("total loan amount: %s amount financed - %s financed fees counted = %s [1026.32(b)(4)(i)]" % (usd(loan.amount_financed), usd(result.deductions), usd(result.total_loan_amount)))
    out.append("%s [1026.43(e)(3)(i)]" % tier_text(result))
    out.append("cap: %s" % cap_text(result))
    out.append("threshold source: %s" % result.row.source)
    if result.note:
        out.append("note: %s" % result.note)
    verdict = "PASS" if result.passed else "FAIL"
    out.append("result: %s, total %s against cap %s, margin %s" % (verdict, usd(result.total), usd(result.cap), usd(result.margin)))
    out.append("disclaimer: %s" % DISCLAIMER)
    return "\n".join(out) + "\n"


def render_json(result: Result) -> str:
    data: Dict[str, Any] = {
        "result": "PASS" if result.passed else "FAIL",
        "lines": [{"name": p.name, "amount": str(p.amount), "status": "included" if p.included else "excluded", "paragraph": p.paragraph} for p in result.lines],
        "discount_points_excluded": str(result.discount_points),
        "discount_excluded_amount": str(result.discount_excluded),
        "total": str(result.total),
        "total_loan_amount": str(result.total_loan_amount),
        "tier": result.tier.letter,
        "cap": str(result.cap),
        "margin": str(result.margin),
        "threshold_source": result.row.source,
        "note": result.note,
    }
    return json.dumps(data, indent=2) + "\n"
