import io
import json
import os
import sys
import unittest
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True

from qm_points_check import calc, cli, parse, rules, thresholds  # noqa: E402
from qm_points_check.model import Line  # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")
D = Decimal
BASE_TABLE = [thresholds.Row(2013, "test-only base-year figures", [D(100000), D(60000), D(20000), D(12500)], [D(3000), D(1000)], None)]


def fee(name: str = "Fee", amount: str = "100.00", category: str = "finance_charge", paid_to: str = "creditor", **extra: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {"name": name, "amount": amount, "category": category, "paid_to": paid_to}
    out.update(extra)
    return out


def loan(note: str = "100000", financed: str = "100000", fees: Optional[List[Dict[str, Any]]] = None, date: str = "2026-03-02", **extra: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {"consummation_date": date, "note_amount": note, "amount_financed": financed, "fees": fees or []}
    out.update(extra)
    return out


def run(doc: Any, table: Optional[List[thresholds.Row]] = None, args: Optional[List[str]] = None) -> Tuple[int, str, str]:
    """Run the CLI in-process on an in-memory document; nothing is read from or written to disk."""
    blob = doc if isinstance(doc, bytes) else json.dumps(doc).encode("utf-8")
    out, err = io.StringIO(), io.StringIO()
    code = cli.main((args or []) + ["loan.json"], out, err, lambda path: blob, table)
    return code, out.getvalue(), err.getvalue()


def result(doc: Dict[str, Any], table: Optional[List[thresholds.Row]] = None) -> calc.Result:
    return calc.compute(parse.parse_loan("loan.json", json.dumps(doc).encode("utf-8")), table if table is not None else thresholds.load_table())


def base(doc: Dict[str, Any]) -> calc.Result:
    doc["consummation_date"] = "2013-06-01"
    return result(doc, BASE_TABLE)


def lines(**kwargs: Any) -> List[Tuple[str, bool, str]]:
    parsed = parse.parse_fee(fee(**kwargs), "fee")
    return [(str(part.amount), part.included, part.paragraph.replace("1026.32(b)(1)", "")) for part in rules.classify(parsed)]


class QmPointsCheckTest(unittest.TestCase):
    def test_base_year_tier_examples(self) -> None:
        for note, financed, cap in (("105000", "102000", "3060.00"), ("75000", "70000", "3000"), ("50000", "48000", "2400.00"), ("15000", "14000", "1000"), ("10000", "7000", "560.00")):
            self.assertEqual(base(loan(note, financed)).cap, D(cap), note)

    def test_percentage_applies_to_total_loan_amount(self) -> None:
        got = base(loan("55000", "52000"))
        self.assertEqual((got.tier.letter, got.total_loan_amount, got.cap), ("C", D(52000), D("2600.00")))

    def test_total_loan_amount_examples_i_to_iv(self) -> None:
        appraisal = fee("Appraisal", "300", "real_estate_4c7", "creditor", reasonable=True, financed=True)
        independent = fee("Appraisal", "300", "real_estate_4c7", "third_party", reasonable=True, financed=True)
        insurance = fee("Insurance", "500", "credit_insurance", "third_party", financed=True)
        cases = (("9900", [appraisal], "9600"), ("9600", [dict(appraisal, financed=False)], "9600"), ("9900", [independent], "9900"), ("10400", [appraisal, insurance], "9600"))
        for financed, fees, expected in cases:
            self.assertEqual(base(loan("10000", financed, fees)).total_loan_amount, D(expected), financed)

    def test_discount_point_examples(self) -> None:
        for points, rate, apor, gap_points, paragraph in (("2", "6.5", "5.5", "2", "(E)"), ("4", "7", "5", "1", "(F)")):
            doc = loan("100000", "100000", [fee("Points", str(int(points) * 1000), "discount_points")], discount={"points_paid": points, "undiscounted_rate": rate, "apor": apor})
            got = base(doc)
            self.assertEqual((got.discount_points, got.discount_excluded, got.discount_paragraph[-3:]), (D(gap_points), D(gap_points) * 1000, paragraph))
            self.assertEqual(got.total, D(points) * 1000 - D(gap_points) * 1000)

    def test_rate_gap_above_two_excludes_none(self) -> None:
        doc = loan("100000", "100000", [fee("Points", "1000", "discount_points")], discount={"points_paid": "1", "undiscounted_rate": "7.01", "apor": "5"})
        got = base(doc)
        self.assertEqual((got.discount_points, got.discount_excluded, got.total), (D(0), D(0), D(1000)))

    def test_2026_tier_boundaries(self) -> None:
        at = result(loan("137958", "137958"))
        below = result(loan("137957", "137957"))
        self.assertEqual((at.tier.letter, at.cap), ("A", D("4138.74")))
        self.assertEqual((below.tier.letter, below.cap), ("B", D(4139)))
        self.assertEqual([result(loan(note, "50000")).tier.letter for note in ("82775", "82774", "27592", "27591", "17245", "17244")], ["B", "C", "C", "D", "D", "E"])

    def test_total_equal_to_cap_passes_and_one_cent_over_fails(self) -> None:
        equal = run(loan("60000", "60000", [fee("Fee", "3000.00")]))
        over = run(loan("60000", "60000", [fee("Fee", "3000.01")]))
        self.assertEqual(equal[0], 0)
        self.assertIn("result: PASS, total $3,000.00 against cap $3,000.00, margin $0.00", equal[1])
        self.assertEqual(over[0], 1)
        self.assertIn("result: FAIL, total $3,000.01 against cap $3,000.00, margin -$0.01", over[1])

    def test_2025_d_tier_prints_disagreement_note(self) -> None:
        text = "note: official texts disagree ($1,305 vs $1,348)"
        code, out, _ = run(loan("20000", "20000", date="2025-09-30"))
        self.assertEqual(code, 0)
        self.assertIn(text, out)
        self.assertIn("cap: dollar cap $1,348.00", out)
        self.assertNotIn(text, run(loan("20000", "20000", date="2026-09-30"))[1])
        self.assertNotIn(text, run(loan("50000", "50000", date="2025-09-30"))[1])

    def test_year_outside_table_exits_2(self) -> None:
        for date in ("2023-12-31", "2027-01-01"):
            self.assertEqual(run(loan(date=date))[0::2], (2, "error: no threshold row for %s (the table covers 2024 to 2026)\n" % date[:4]))

    def test_decimal_amounts_sum_exactly(self) -> None:
        blob = ('{"consummation_date": "2026-03-02", "note_amount": 100000, "amount_financed": "100000", "fees": '
                '[{"name": "a", "amount": 0.1, "category": "finance_charge", "paid_to": "creditor"}, '
                '{"name": "b", "amount": "0.20", "category": "finance_charge", "paid_to": "creditor"}]}').encode("utf-8")
        code, out, _ = run(blob)
        self.assertEqual(code, 0)
        self.assertIn("points and fees total: $0.30\n", out)

    def test_threshold_table_rows_and_sources(self) -> None:
        rows = {row.year: row for row in thresholds.load_table()}
        self.assertEqual(sorted(rows), [2024, 2025, 2026])
        self.assertEqual(rows[2026].loan_amounts, [D(137958), D(82775), D(27592), D(17245)])
        self.assertEqual(rows[2026].dollar_caps, [D(4139), D(1380)])
        self.assertEqual(rows[2025].dollar_caps, [D(4045), D(1348)])
        self.assertEqual(rows[2024].loan_amounts, [D(130461), D(78277), D(26092), D(16308)])
        self.assertEqual(rows[2024].dollar_caps, [D(3914), D(1305)])
        self.assertEqual(rows[2025].disagreement["tier"] if rows[2025].disagreement else "", "D")
        self.assertTrue(all("comment 43(e)(3)(ii)-1" in row.source for row in rows.values()))

    def test_inclusion_rules_by_category(self) -> None:
        self.assertEqual(lines(category="interest"), [("100.00", False, "(i)(A)")])
        self.assertEqual(lines(category="gov_guaranty"), [("100.00", False, "(i)(B)")])
        self.assertEqual(lines(amount="250", category="pmi_upfront", refundable_pro_rata=True, fha_equivalent_amount="100"), [("100", False, "(i)(C)(2)"), ("150", True, "(i)")])
        self.assertEqual(lines(category="pmi_upfront", paid_to="third_party"), [("100.00", True, "(i)")])
        self.assertEqual(lines(paid_to="third_party"), [("100.00", False, "(i)(D)")])
        self.assertEqual(lines(paid_to="third_party", affiliate=True), [("100.00", True, "(i)")])
        self.assertEqual(lines(category="discount_points", paid_to="third_party"), [("100.00", True, "(i)")])
        for extra, included in (({"reasonable": True, "paid_to": "third_party"}, False), ({"reasonable": True, "paid_to": "loan_originator"}, False), ({"paid_to": "third_party"}, True), ({"reasonable": True, "paid_to": "creditor"}, True),
                                ({"reasonable": True, "paid_to": "third_party", "creditor_compensated": True}, True), ({"reasonable": True, "paid_to": "third_party", "affiliate": True}, True)):
            self.assertEqual(lines(category="real_estate_4c7", **extra)[0][1], included, str(extra))
        self.assertEqual(lines(category="credit_insurance", paid_to="third_party"), [("100.00", True, "(iv)")])
        self.assertEqual(lines(category="lo_comp", lo_employee_of="creditor"), [("100.00", False, "(ii)(C)")])
        self.assertEqual(lines(category="lo_comp", lo_employee_of="broker"), [("100.00", False, "(ii)(B)")])
        self.assertEqual(lines(category="lo_comp", already_counted=True), [("100.00", False, "(ii)(A)")])
        self.assertEqual(lines(category="lo_comp", paid_to="loan_originator"), [("100.00", True, "(ii)")])
        self.assertEqual(lines(category="max_prepayment_penalty"), [("100.00", True, "(v)")])
        self.assertEqual(lines(category="same_holder_refi_penalty"), [("100.00", True, "(vi)")])
        self.assertEqual(lines(amount="0", category="pmi_upfront", refundable_pro_rata=True, fha_equivalent_amount="5"), [("0", True, "(i)")])

    def test_bad_input_exits_2(self) -> None:
        good = loan(fees=[fee()])
        bad: List[Any] = [b"not json", b"[]", b'{"a": NaN}', b"\xff", b"[" * 100000, dict(good, extra=1), {k: v for k, v in good.items() if k != "fees"}, dict(good, consummation_date="2026-02-30"), dict(good, consummation_date="20260302"),
                          dict(good, note_amount="0"), dict(good, note_amount="1.234"), dict(good, note_amount="-5"), dict(good, note_amount=True), dict(good, note_amount="1e3"), dict(good, amount_financed="0"), dict(good, fees="x"),
                          loan(fees=[fee(extra=1)]), loan(fees=[fee(category="nope")]), loan(fees=[fee(paid_to="nope")]), loan(fees=[fee(name="")]), loan(fees=[fee(name="a\nb")]), loan(fees=[fee(affiliate="yes")]),
                          loan(fees=[fee(lo_employee_of="nope")]), loan(fees=[fee(category="pmi_upfront", refundable_pro_rata=True)]), loan(fees=[{"name": "x"}]), loan(fees=["x"]),
                          dict(good, discount={"points_paid": "1", "undiscounted_rate": "6"}), dict(good, discount={"points_paid": "1", "undiscounted_rate": "6", "apor": "101"}), dict(good, discount=[]),
                          loan(fees=[fee()] * 201), loan("200000", "100", [fee("Appraisal", "300", "real_estate_4c7", reasonable=False, financed=True)]), b" " * 1048577]
        for index, doc in enumerate(bad):
            code, out, err = run(doc)
            self.assertEqual((code, out, err.startswith("error: "), err.count("\n")), (2, "", True, 1), str(index))
        usage = "error: expected LOAN.json [--json]\n"
        for argv in ([], ["a.json", "b.json"], ["--json"], ["--json", "--json", "a.json"], ["--x", "a.json"], [""]):
            self.assertEqual(cli.main(argv, io.StringIO(), io.StringIO(), lambda path: b"{}"), 2, str(argv))
        err = io.StringIO()
        cli.main([], io.StringIO(), err)
        self.assertEqual(err.getvalue(), usage)
        err = io.StringIO()
        self.assertEqual(cli.main(["missing-file.json"], io.StringIO(), err), 2)
        self.assertEqual(err.getvalue(), "error: cannot read missing-file.json\n")

    def test_json_output(self) -> None:
        code, out, _ = run(loan("60000", "60000", [fee("Fee", "3000.01")]), args=["--json"])
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual((data["result"], data["total"], data["cap"], data["margin"], data["tier"]), ("FAIL", "3000.01", "3000.00", "-0.01", "C"))
        self.assertEqual(data["lines"], [{"name": "Fee", "amount": "3000.01", "status": "included", "paragraph": "1026.32(b)(1)(i)"}])

    def test_committed_samples(self) -> None:
        expected = {"pass-2026.json": (0, "result: PASS, total $2,945.00 against cap $8,895.00, margin $5,950.00"),
                    "fail-2026.json": (1, "result: FAIL, total $3,950.00 against cap $2,887.50, margin -$1,062.50"),
                    "d-tier-2025.json": (0, "note: official texts disagree ($1,305 vs $1,348)")}
        for name, (want, text) in expected.items():
            out, err = io.StringIO(), io.StringIO()
            code = cli.main([os.path.join(SAMPLES, name)], out, err)
            self.assertEqual((code, err.getvalue()), (want, ""), name)
            self.assertIn(text, out.getvalue(), name)
