"""Read and validate one loan file. Every number is kept as text until it is checked, then becomes a Decimal."""

import datetime
import json
import re
from decimal import Decimal
from typing import Any, Dict, List, Optional

from .model import Discount, Fee, InputError, Loan

MAX_BYTES = 1048576
MAX_FEES = 200
CATEGORIES = ("finance_charge", "lo_comp", "real_estate_4c7", "credit_insurance", "max_prepayment_penalty", "same_holder_refi_penalty", "gov_guaranty", "pmi_upfront", "discount_points", "interest")
PAID_TO = ("creditor", "loan_originator", "third_party")
EMPLOYERS = ("creditor", "broker", "none")
FLAGS = ("affiliate", "financed", "reasonable", "creditor_compensated", "refundable_pro_rata", "already_counted")
TOP_KEYS = {"consummation_date", "note_amount", "amount_financed", "fees", "discount"}
FEE_KEYS = {"name", "amount", "category", "paid_to", "fha_equivalent_amount", "lo_employee_of"} | set(FLAGS)
DISCOUNT_KEYS = {"points_paid", "undiscounted_rate", "apor"}
MONEY = re.compile(r"[0-9]{1,12}(\.[0-9]{1,2})?")
PERCENT = re.compile(r"[0-9]{1,3}(\.[0-9]{1,4})?")
DATE = re.compile(r"([0-9]{4})-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])")
NAME = re.compile(r"[ -~]{1,60}")


def money(value: Any, where: str) -> Decimal:
    if not (isinstance(value, str) and MONEY.fullmatch(value)):
        raise InputError("%s must be a plain amount with at most 2 decimal places" % where)
    return Decimal(value)


def percent(value: Any, where: str) -> Decimal:
    if not (isinstance(value, str) and PERCENT.fullmatch(value)) or Decimal(value) > 100:
        raise InputError("%s must be a plain number from 0 to 100 with at most 4 decimal places" % where)
    return Decimal(value)


def pick(value: Any, allowed: Any, where: str) -> str:
    if not (isinstance(value, str) and value in allowed):
        raise InputError("%s must be one of %s" % (where, ", ".join(allowed)))
    return value


def flag(obj: Dict[str, Any], key: str, where: str) -> bool:
    value = obj.get(key, False)
    if not isinstance(value, bool):
        raise InputError("%s.%s must be true or false" % (where, key))
    return value


def keys_ok(obj: Any, allowed: Any, where: str) -> Dict[str, Any]:
    if not isinstance(obj, dict):
        raise InputError("%s must be an object" % where)
    for key in obj:
        if key not in allowed:
            raise InputError("%s has an unknown field %s" % (where, json.dumps(key)[:40]))
    return obj


def parse_fee(raw: Any, where: str) -> Fee:
    obj = keys_ok(raw, FEE_KEYS, where)
    for key in ("name", "amount", "category", "paid_to"):
        if key not in obj:
            raise InputError("%s is missing %s" % (where, key))
    if not (isinstance(obj["name"], str) and NAME.fullmatch(obj["name"])):
        raise InputError("%s.name must be 1 to 60 printable ASCII characters" % where)
    category = pick(obj["category"], CATEGORIES, where + ".category")
    flags = {key: flag(obj, key, where) for key in FLAGS}
    fha: Optional[Decimal] = money(obj["fha_equivalent_amount"], where + ".fha_equivalent_amount") if "fha_equivalent_amount" in obj else None
    if category == "pmi_upfront" and flags["refundable_pro_rata"] and fha is None:
        raise InputError("%s needs fha_equivalent_amount when refundable_pro_rata is true" % where)
    return Fee(obj["name"], money(obj["amount"], where + ".amount"), category, pick(obj["paid_to"], PAID_TO, where + ".paid_to"), flags["affiliate"], flags["financed"], flags["reasonable"], flags["creditor_compensated"], flags["refundable_pro_rata"], fha, pick(obj.get("lo_employee_of", "none"), EMPLOYERS, where + ".lo_employee_of"), flags["already_counted"])


def parse_loan(path: str, data: bytes) -> Loan:
    if len(data) > MAX_BYTES:
        raise InputError("%s is over %d bytes" % (path, MAX_BYTES))

    def reject(name: str) -> Any:
        raise ValueError(name)

    try:
        doc = json.loads(data.decode("utf-8"), parse_float=str, parse_int=str, parse_constant=reject)
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise InputError("%s is not a JSON document" % path)
    top = keys_ok(doc, TOP_KEYS, "the loan file")
    for key in ("consummation_date", "note_amount", "amount_financed", "fees"):
        if key not in top:
            raise InputError("the loan file is missing %s" % key)
    match = DATE.fullmatch(top["consummation_date"]) if isinstance(top["consummation_date"], str) else None
    try:
        if match:
            datetime.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        else:
            raise ValueError("shape")
    except ValueError:
        raise InputError("consummation_date must be a real date like 2026-03-02")
    note, financed = money(top["note_amount"], "note_amount"), money(top["amount_financed"], "amount_financed")
    if note <= 0 or financed <= 0:
        raise InputError("note_amount and amount_financed must be above zero")
    if not isinstance(top["fees"], list) or len(top["fees"]) > MAX_FEES:
        raise InputError("fees must be a list of at most %d entries" % MAX_FEES)
    fees: List[Fee] = [parse_fee(raw, "fees[%d]" % index) for index, raw in enumerate(top["fees"])]
    discount: Optional[Discount] = None
    if "discount" in top:
        obj = keys_ok(top["discount"], DISCOUNT_KEYS, "discount")
        for key in sorted(DISCOUNT_KEYS):
            if key not in obj:
                raise InputError("discount is missing %s" % key)
        discount = Discount(percent(obj["points_paid"], "discount.points_paid"), percent(obj["undiscounted_rate"], "discount.undiscounted_rate"), percent(obj["apor"], "discount.apor"))
    return Loan(top["consummation_date"], note, financed, fees, discount)
