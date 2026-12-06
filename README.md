# qm-points-check

Compute the federal qualified-mortgage points-and-fees cap for one loan file and print PASS or FAIL with cited, to-the-cent math.

[![Checks](https://github.com/bde-labs/qm-points-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/qm-points-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/qm-points-check qm-points-check loan.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/qm-points-check
qm-points-check loan.json

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/qm-points-check.git && cd qm-points-check
python3 -B -m qm_points_check samples/pass-2026.json
python3 -B -m qm_points_check samples/fail-2026.json
bash check
```

Output of `python3 -B -m qm_points_check samples/fail-2026.json` (exit code 1):

```text
qm-points-check: consummation 2026-06-15, note amount $60,000.00, amount financed $58,800.00
fees:
  Origination charge | $2,000.00 | included | 1026.32(b)(1)(i)
  Processing fee | $300.00 | included | 1026.32(b)(1)(i)
  Creditor appraisal | $450.00 | included | 1026.32(b)(1)(iii)
  Single-premium credit insurance | $600.00 | included | 1026.32(b)(1)(iv)
  Discount points | $600.00 | included | 1026.32(b)(1)(i)
discount points: 1 paid, undiscounted rate 8.4, APOR 6, difference 2.4: 0 point(s) excluded = $0.00 [1026.32(b)(1)(i)(F)]
points and fees total: $3,950.00
total loan amount: $58,800.00 amount financed - $1,050.00 financed fees counted = $57,750.00 [1026.32(b)(4)(i)]
tier C (note amount $60,000.00, >= $27,592.00, < $82,775.00) [1026.43(e)(3)(i)]
cap: 5% of the total loan amount = $2,887.50
threshold source: FR 2025-22773 (effective 2026-01-01), 12 CFR 1026 Supp. I, comment 43(e)(3)(ii)-1.xii
result: FAIL, total $3,950.00 against cap $2,887.50, margin -$1,062.50
disclaimer: engineering exercise, not legal or compliance advice; the inputs are facts you state, and thresholds must be re-checked every January
```

An offline calculator for the federal qualified-mortgage points-and-fees cap (12 CFR 1026.43(e)(3)) on one made-up loan file. It adds up the points and fees, applies the tier cap for the year, and prints PASS or FAIL with the margin to the cent and a paragraph citation on every line. It only reads the one file you name and never uses the network.

**This is an engineering exercise, not legal or compliance advice.** The input states facts (what a fee is, who was paid, whether a fee is reasonable, whether a point is bona fide, who employs the originator); the tool does not decide any of them, and its only test of "bona fide" is the rate test of 1026.32(b)(1)(i)(E) and (F). Threshold values change every January and must be re-checked against the Federal Register and eCFR each year.

```
python3 -B -m qm_points_check LOAN.json [--json]
```

Exit 0 on PASS, 1 on FAIL, 2 on malformed input or a consummation year that is not in `qm_points_check/thresholds.json` (2024 to 2026). All money is `Decimal`; amounts are JSON numbers or strings with at most two decimal places, and the cap is rounded down to the cent.

**Input.** `consummation_date`, `note_amount`, `amount_financed`, `fees` (each with `name`, `amount`, `category`, `paid_to`, and optional `affiliate`, `financed`, `reasonable`, `creditor_compensated`, `refundable_pro_rata`, `fha_equivalent_amount`, `lo_employee_of`, `already_counted`) and an optional `discount` (`points_paid`, `undiscounted_rate`, `apor`). Absent flags are false. `financed` means financed by the creditor.

**Method.** The tier comes from the note amount (1026.43(b)(5)). For percentage tiers the percentage applies to the total loan amount, which is the amount financed less the financed fees counted in points and fees under 1026.32(b)(1)(iii), (iv) or (vi) (1026.32(b)(4)(i)). Dollar tiers ignore the total loan amount. Up to two bona fide discount points are excluded when the undiscounted rate is no more than 1.00 above the APOR, otherwise up to one when it is no more than 2.00 above (an inclusive boundary); one point is 1 percent of the note amount. The tool does not apply the HOEPA test, which uses a different basis, and does not cover the APR/APOR spread test, open-end credit, small-creditor or agency QMs, or any post-consummation cure.

**Thresholds.** The 2025 D tier appears as $1,348 in the 2025 rule (FR 2024-27553) and as $1,305 in the FR 2025-22773 reprint and in eCFR as of 2026-11-20. The tool uses $1,348 and prints a note when a 2025 loan is in that tier. It is not known which value the CFPB intends.

Source text: 12 CFR 1026.32, 1026.43 and Supplement I (US Government works; quoted briefly). All sample loans are invented.

## Contributing

Bug reports, new synthetic loan files and each January's threshold update (with its Federal Register citation) are welcome. Open an issue at https://github.com/bde-labs/qm-points-check/issues or start a conversation at https://github.com/bde-labs/qm-points-check/discussions. Run `bash check` before you send a pull request.
