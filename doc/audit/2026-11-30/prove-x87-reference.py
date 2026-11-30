#!/usr/bin/env python3
"""Reproduce the exact-rational explanation of the printed native CI failures.

No host floating arithmetic participates in parsing, arithmetic, rounding, or
distance comparisons. The reported outputs in this record are all normal
binary64 values, so the normalized precision-only rounding below is sufficient.
"""

from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re


BASE = Path(__file__).resolve().parent


def parse_hex(text):
    sign = -1 if text.startswith("-") else 1
    significand, exponent = text.lstrip("+-").split("p")
    whole, fractional = significand[2:].split(".")
    integer = int(whole + fractional, 16)
    exponent = int(exponent) - 4 * len(fractional)
    return sign * (Fraction(integer << exponent, 1) if exponent >= 0
                   else Fraction(integer, 1 << -exponent))


def nearest_even(value, precision):
    sign = -1 if value < 0 else 1
    numerator, denominator = abs(value).numerator, abs(value).denominator
    exponent = numerator.bit_length() - denominator.bit_length()
    if exponent >= 0:
        if numerator < denominator << exponent:
            exponent -= 1
    elif numerator << -exponent < denominator:
        exponent -= 1
    quantum_exponent = exponent - precision + 1
    scaled_numerator, scaled_denominator = (
        (numerator, denominator << quantum_exponent) if quantum_exponent >= 0
        else (numerator << -quantum_exponent, denominator))
    quotient, remainder = divmod(scaled_numerator, scaled_denominator)
    if (2 * remainder > scaled_denominator or
            (2 * remainder == scaled_denominator and quotient & 1)):
        quotient += 1
    return sign * (Fraction(quotient << quantum_exponent, 1)
                   if quantum_exponent >= 0 else
                   Fraction(quotient, 1 << -quantum_exponent))


def rational(value):
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator)}


def log_record(path, **fields):
    return {"path": str(path.relative_to(BASE)),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), **fields}


source = BASE / "linux32-failure-52116c3.log"
pattern = re.compile(r"double (\S+) ([*/]) (\S+) \(alias 0\): "
                     r"want (\S+)/0, got (\S+)/0")
cases = []
for left_text, operator, right_text, expected_text, actual_text in pattern.findall(source.read_text()):
    left, right = parse_hex(left_text), parse_hex(right_text)
    exact = left * right if operator == "*" else left / right
    old_reference, actual = parse_hex(expected_text), parse_hex(actual_text)
    direct = nearest_even(exact, 53)
    intermediate = nearest_even(exact, 64)
    double_rounded = nearest_even(intermediate, 53)
    midpoint = (actual + old_reference) / 2
    ulp = abs(actual - old_reference)
    assert direct == actual
    assert double_rounded == old_reference
    assert intermediate == midpoint
    assert exact != midpoint
    assert abs(actual - exact) < abs(old_reference - exact)
    cases.append({
        "left": left_text, "operator": operator, "right": right_text,
        "old_host_reference": expected_text, "ack_actual": actual_text,
        "exact_nearest_binary64": actual_text,
        "exact_round64_then_round53": expected_text,
        "round64_is_midpoint_of_reported_adjacent_values": True,
        "exact_value_is_binary64_midpoint": False,
        "ack_absolute_error_in_ulp": rational(abs(actual - exact) / ulp),
        "old_host_absolute_error_in_ulp": rational(abs(old_reference - exact) / ulp),
    })

assert len(cases) == 10
before = BASE / "x87-reference-before.log"
nominal = BASE / "nominal-reference-after.log"
guard = BASE / "x87-reference-after.log"
assert "57 of 1606612 results not as in IEEE arithmetic" in before.read_text()
assert "1606614 results as in IEEE arithmetic" in nominal.read_text()
assert "FLT_EVAL_METHOD=0" in nominal.read_text()
assert "FLT_EVAL_METHOD=2" in guard.read_text()
assert "returned non-zero exit status 2" in guard.read_text()
record = {
    "schema": "ack-exact-x87-reference-proof-v1",
    "date_utc": "2026-11-30",
    "ci_revision_prefix": "52116c3",
    "ci_run": "https://github.com/CrispStrobe/ack/actions/runs/46359345769/job/141650734393",
    "conclusion": "The ten printed CI mismatches are incorrect x87 double-rounded host references; ACK's actual outputs are the exact correctly rounded binary64 results. The complete 57-failure count is reproduced locally with x87 arithmetic.",
    "scope": "All ten printed failures are proven exactly. The other 47 were not printed by the harness and are covered by reproduction and the strict nominal-precision rerun, not individual exact proofs in this record.",
    "method": "Integer hexadecimal decoding and fractions.Fraction arithmetic only. Round to nearest with ties to even at 53 bits; independently round to 64 bits then 53. No host floating arithmetic or conversions are used.",
    "reason_volatile_is_insufficient": "A volatile binary64 store guarantees the second rounding, but does not undo the preceding x87 arithmetic rounding to a 64-bit significand. Each printed case first rounds onto an exact binary64 midpoint and then rounds to the wrong adjacent even binary64 value.",
    "production_arithmetic_changed_for_this_fix": False,
    "printed_cases_proven": len(cases),
    "ci_evidence": log_record(source, native_long_bits=32, failures=57, checks=1606612),
    "local_reproduction": log_record(before, command="python3 scripts/test-native-numerics.py --cflags=-mfpmath=387 --arithmetic-only", native_long_bits=64, failures=57, checks=1606612, harness_exit_status=1),
    "nominal_precision_validation": log_record(nominal, command="python3 scripts/test-native-numerics.py --arithmetic-only", native_long_bits=64, flt_eval_method=0, failures=0, checks=1606614, sanitizer="UBSan", harness_exit_status=0),
    "unsupported_reference_validation": log_record(guard, command="python3 scripts/test-native-numerics.py --cflags=-mfpmath=387 --arithmetic-only", native_long_bits=64, flt_eval_method=2, checks_run=0, harness_exit_status=2),
    "local_actual_32bit_validation": "Not performed in this record; root's Linux CI runs an actual -m32 binary with -msse2 -mfpmath=sse and required sizeof(long)==4.",
    "cases": cases,
}
output = BASE / "x87-reference-proof.json"
output.write_text(json.dumps(record, indent=2) + "\n")
print("Proven", len(cases), "printed failures with exact integer/rational arithmetic:", output)
