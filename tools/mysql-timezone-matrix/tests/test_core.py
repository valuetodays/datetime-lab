import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import LabError, check_record, load_spec, offset_at, utc_epoch, validate_records
from datetime import datetime, timezone


class ExpectationsTest(unittest.TestCase):
    def setUp(self):
        self.spec = load_spec()

    def fixture(self, key):
        record = self.spec["records"][key]
        return {f: r["eq"] for f, r in record["fields"].items() if "eq" in r}

    def test_fixed_counts(self):
        self.assertEqual(len(self.spec["records"]), 384)

    def test_winter_and_summer(self):
        self.assertEqual(self.fixture("B07/M09/S0/T1")["offset"], -18000)
        self.assertEqual(self.fixture("B07/M09/S0/T2")["offset"], -14400)
        self.assertEqual(self.fixture("B07/M12/S0/T2")["offset"], -18000)

    def test_fixed_wrong(self):
        key = "B07/M07/S0/T1"
        row = self.fixture(key)
        check_record(key, row, self.spec)
        row["utc"] = "2027-01-01 01:30:00"
        with self.assertRaises(LabError):
            check_record(key, row, self.spec)

    def test_wrong_default_cross_read(self):
        key = "B08/M07/S0/T1"
        row = self.fixture(key)
        check_record(key, row, self.spec)
        row["utcTimestamp"] = row["writerTimestamp"]
        with self.assertRaises(LabError):
            check_record(key, row, self.spec)

    def test_missing_and_duplicate(self):
        key = "B07/M07/S0/T1"
        report = validate_records([(key, self.fixture(key))] * 2, self.spec)
        self.assertFalse(report["coverage"])
        self.assertFalse(report["consistency"])

    def test_real_clock_outside(self):
        key = "B07/M07/S0/REAL"
        row = self.fixture(key)
        row.update(now="2027-01-01 01:30:00", current="2027-01-01 01:30:00",
                   utc="2026-12-31 17:30:00", epoch=1798738200, offset=28800,
                   before=1798738199.9, after=1798738200.1)
        check_record(key, row, self.spec)
        row["after"] = row["before"] = 1798738000
        with self.assertRaises(LabError):
            check_record(key, row, self.spec)

    def test_dst_independent_reference(self):
        self.assertEqual(offset_at("America/New_York", utc_epoch("2026-03-08 06:59:59"), self.spec), -18000)
        self.assertEqual(offset_at("America/New_York", utc_epoch("2026-03-08 07:00:00"), self.spec), -14400)
        self.assertEqual(offset_at("America/New_York", utc_epoch("2026-11-01 06:00:00"), self.spec), -18000)

    def test_boolean_rejected_as_integer(self):
        key = "B07/M07/S0/T1"
        row = self.fixture(key)
        row["epoch"] = True
        with self.assertRaises(LabError):
            check_record(key, row, self.spec)

    def test_extra_field_rejected(self):
        key = "B07/M07/S0/T1"
        row = self.fixture(key)
        row["extra"] = "bad"
        with self.assertRaises(LabError):
            check_record(key, row, self.spec)


    def synthetic_matrix(self):
        """Synthetic fixture for validator tests only, never used by live runner."""
        records = []
        epoch = 1798738200
        def fmt(sec):
            return datetime.fromtimestamp(sec, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        for key, entry in self.spec["records"].items():
            row = self.fixture(key)
            kind = entry["kind"]
            if kind in ("realFunction", "realDefault"):
                offset = offset_at(row["effectiveZone"], epoch, self.spec)
                local, utc, east = fmt(epoch + offset), fmt(epoch), fmt(epoch + 28800)
                row.update(before=epoch - 0.1, after=epoch + 0.1)
                if kind == "realFunction":
                    row.update(now=local, current=local, utc=utc, epoch=epoch, offset=offset)
                else:
                    row.update(writerDatetime=local, writerTimestamp=local, writerEpoch=epoch,
                               utcDatetime=local, utcTimestamp=utc, utcEpoch=epoch,
                               eastDatetime=local, eastTimestamp=east, eastEpoch=epoch)
            records.append((key, row))
        return records

    def test_synthetic_complete_matrix(self):
        result = validate_records(self.synthetic_matrix(), self.spec)
        self.assertTrue(result["correctness"])
        self.assertTrue(result["coverage"])
        self.assertTrue(result["consistency"])

    def test_same_wrong_but_consistent(self):
        records = self.synthetic_matrix()
        for key, row in records:
            if key.startswith("B07/") and key.endswith("/T1"):
                row["utc"] = "2026-12-31 17:30:01"
        result = validate_records(records, self.spec)
        self.assertTrue(result["coverage"])
        self.assertFalse(result["correctness"])
        self.assertTrue(result["consistency"])

    def test_single_wrong_not_consistent(self):
        records = self.synthetic_matrix()
        records[0][1]["utc"] = "2026-12-31 17:30:01"
        result = validate_records(records, self.spec)
        self.assertFalse(result["correctness"])
        self.assertFalse(result["consistency"])

    def test_control_wrong_session(self):
        records = self.synthetic_matrix()
        records[0][1]["session"] = "+08:00"
        result = validate_records(records, self.spec)
        self.assertFalse(result["correctness"])
        self.assertTrue(result["consistency"])

    def test_missing_group_and_unknown(self):
        records = [(key, row) for key, row in self.synthetic_matrix() if "/M12/" not in key]
        records.append(("unknown", {}))
        result = validate_records(records, self.spec)
        self.assertFalse(result["coverage"])
        self.assertFalse(result["correctness"])

    def test_real_wrong_offset(self):
        key = "B07/M09/S0/REAL"
        row = dict(self.synthetic_matrix())[key]
        row["offset"] = 0
        with self.assertRaises(LabError):
            check_record(key, row, self.spec)


if __name__ == "__main__":
    unittest.main()
