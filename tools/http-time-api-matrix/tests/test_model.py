import json
from pathlib import Path
import unittest

from model import (
    PAYMENT_FORMS,
    SUB_MICROSECOND,
    MISSING_OFFSET,
    epoch_micros,
    expected_http_response,
    expected_physical_row,
    parse_offset_datetime,
    parse_iso_instant,
    validate_http_response,
    validate_manifest,
)


class Exp12ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(
            (Path(__file__).resolve().parents[1] / "manifest.json").read_text(encoding="utf-8")
        )

    def test_manifest_matches_independent_model_and_has_180_cases(self):
        validate_manifest(self.manifest)
        self.assertEqual(180, len(self.manifest["cases"]))
        self.assertEqual(540, self.manifest["httpRequestCount"])
        self.assertEqual(180, len({case["orderId"] for case in self.manifest["cases"]}))

    def test_four_original_forms_represent_the_same_instant(self):
        expected = parse_iso_instant("2026-12-31T17:45:00.654321Z")
        for variant, original in PAYMENT_FORMS:
            with self.subTest(variant=variant):
                self.assertEqual(expected, parse_offset_datetime(original).astimezone(expected.tzinfo))

    def test_original_fractional_digits_are_not_normalized_by_model(self):
        values = dict(PAYMENT_FORMS)
        self.assertEqual(6, len(values["V01"].split(".")[1].split("+")[0]))
        self.assertEqual(9, len(values["V02"].split(".")[1].split("+")[0]))
        self.assertEqual(values["V02"], "2027-01-01T01:45:00.654321000+08:00")

    def test_nine_digits_with_zero_tail_are_exact_microseconds(self):
        parsed = parse_offset_datetime("2027-01-01T01:45:00.654321000+08:00")
        self.assertEqual(654321000, parsed.microsecond * 1000)
        self.assertEqual(0, parsed.microsecond * 1000 % 1000)

    def test_missing_offset_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_offset_datetime(MISSING_OFFSET)

    def test_sub_microsecond_nonzero_tail_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_offset_datetime(SUB_MICROSECOND)

    def test_epoch_microseconds_are_exact_integer_values(self):
        self.assertEqual(1798738200123456, epoch_micros(parse_iso_instant("2026-12-31T17:30:00.123456Z")))
        self.assertEqual(1798739100654321, epoch_micros(parse_iso_instant("2026-12-31T17:45:00.654321Z")))
        self.assertEqual(1798740000123456, epoch_micros(parse_iso_instant("2026-12-31T18:00:00.123456Z")))

    def test_response_requires_original_text_and_normalized_instant(self):
        case = self.manifest["cases"][0]
        expected = expected_http_response(case)
        self.assertEqual([], validate_http_response(case, expected))
        mutated = dict(expected)
        mutated["paidAt"] = expected["paidAtInstant"]
        errors = validate_http_response(case, mutated)
        self.assertTrue(any(error.startswith("paidAt:") for error in errors))

    def test_response_missing_original_field_fails(self):
        case = self.manifest["cases"][0]
        actual = expected_http_response(case)
        del actual["paidAt"]
        self.assertTrue(any("missing response field: paidAt" == error
                            for error in validate_http_response(case, actual)))

    def test_timestamp_cli_value_changes_with_session_but_instant_does_not(self):
        case = next(case for case in self.manifest["cases"]
                    if case["storage"] == "ts" and case["variant"] == "V01")
        utc = expected_physical_row(case, "+00:00")
        shanghai = expected_physical_row(case, "+08:00")
        self.assertNotEqual(utc["paid_at"], shanghai["paid_at"])
        self.assertEqual(case["paidAtOriginal"], utc["paid_at_original"])
        self.assertEqual(case["paidAtOriginal"], shanghai["paid_at_original"])

    def test_datetime_and_bigint_physical_values_do_not_depend_on_cli_zone(self):
        for storage in ("dt", "us"):
            case = next(case for case in self.manifest["cases"]
                        if case["storage"] == storage and case["variant"] == "V02")
            self.assertEqual(
                expected_physical_row(case, "+00:00"),
                expected_physical_row(case, "+08:00"),
            )


if __name__ == "__main__":
    unittest.main()
