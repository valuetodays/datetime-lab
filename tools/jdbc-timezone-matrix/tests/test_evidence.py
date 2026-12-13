import unittest
from pathlib import Path
import sys
from base64 import b64encode
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(1,str(Path(__file__).resolve().parents[2]/"mysql-timezone-matrix"))
from engine import parse_probe, equivalent, epoch_sql, timestamp_at, batches, raw_zone_matches, config_rejection_matches
from model import generate

def line(kind,*fields):
    return "EXP08\t"+kind+"\t"+"\t".join(b64encode(f.encode()).decode() for f in fields)

class EvidenceTest(unittest.TestCase):
    def test_decode_fields_including_tabs(self):
        self.assertEqual(parse_probe("\n".join((line("ENV","a"),line("CASE","x\t\n",""),line("END","a"))))[1],("CASE",["x\t\n",""]))
    def test_raw_default_zone(self):
        self.assertTrue(raw_zone_matches("C01","<UNSET>"))
        self.assertFalse(raw_zone_matches("C01","LOCAL"))
        self.assertTrue(raw_zone_matches("C02","LOCAL"))
        self.assertFalse(raw_zone_matches("C02","<UNSET>"))
        self.assertFalse(raw_zone_matches("C01",""))
    def test_invalid_zone_requires_specific_cause(self):
        outer="java.sql.SQLNonTransientConnectionException|08001|0|Could not create connection to database server."
        cause="java.time.zone.ZoneRulesException|<NO_SQLSTATE>|<NO_VENDOR_CODE>|Unknown time-zone ID: Lab/Invalid_Zone"
        self.assertFalse(config_rejection_matches("INVALID_ZONE","connect",outer))
        self.assertFalse(config_rejection_matches("INVALID_ZONE","connect",outer+" Access denied"))
        self.assertTrue(config_rejection_matches("INVALID_ZONE","connect",outer+"\n"+cause))
        self.assertFalse(config_rejection_matches("INVALID_ZONE","write",cause))
        self.assertTrue(config_rejection_matches("NO_TABLE_NAMED","connect","SQLException|HY000|1298|Unknown or incorrect time zone"))
    def test_missing_end(self):
        with self.assertRaises(Exception):parse_probe(line("ENV","x"))
    def test_unknown_line(self):
        with self.assertRaises(Exception):parse_probe("untrusted\n"+line("ENV","x")+"\n"+line("END","x"))
    def test_invalid_base64(self):
        with self.assertRaises(Exception):parse_probe("EXP08\tENV\t!!!\n"+line("END","x"))
    def test_duplicate_env(self):
        with self.assertRaises(Exception):parse_probe("\n".join((line("ENV","x"),line("ENV","y"),line("END","x"))))
    def test_utc_alias(self):
        self.assertTrue(equivalent("GMT+00:00","+00:00"))
        self.assertTrue(equivalent("GMT+05:30","+05:30"))
        self.assertFalse(equivalent("America/New_York","-05:00"))
    def test_epoch_exact(self):
        self.assertEqual(epoch_sql("2026-12-31 17:30:00.123456"),Decimal("1798738200.123456"))
    def test_timestamp_display(self):
        self.assertEqual(timestamp_at("2026-12-31 17:30:00.123456","+08:00"),"2027-01-01 01:30:00.123456")
    def test_batches_partition(self):
        cases,_=generate()
        for g in ("+00:00","+08:00","-05:00"):
            for d in ("W","R"):
                actual=[c.key for _,items in batches(cases,g,d) for c in items]
                self.assertCountEqual(actual,[c.key for c in cases if c.global_==g and c.direction==d])
