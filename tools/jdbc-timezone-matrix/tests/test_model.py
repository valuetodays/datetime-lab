import sys
import unittest
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from model import *

class MatrixTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.cases,cls.seeds=generate()
    def test_counts(self):
        self.assertEqual(len(self.cases),5433)
        self.assertEqual(Counter(x.direction for x in self.cases),{"W":1085,"R":4348})
    def test_wire_excludes_expected(self):
        for x in self.cases:
            self.assertEqual(len(x.wire().split("\t")),7)
            self.assertEqual(x.wire().split("\t")[-1],x.input)
    def test_defaults(self):
        self.assertNotIn("connectionTimeZone",props("C01"))
        self.assertEqual(config("Asia/Shanghai","-05:00","C01"),("Asia/Shanghai","-05:00",True))
    def test_force(self):
        self.assertEqual(config("Asia/Shanghai","-05:00","C03"),("Asia/Shanghai","Asia/Shanghai",True))
        self.assertEqual(config("Asia/Shanghai","-05:00","C05"),("-05:00","-05:00",True))
    def test_dst(self):
        self.assertEqual(iso(T["T2"],"America/New_York"),"2026-07-01T13:30:00")
        self.assertEqual(iso(T["T2"],"-05:00"),"2026-07-01T12:30:00")
        self.assertEqual(iso(T["T2"],"Europe/London"),"2026-07-01T18:30:00")
    def test_mismatch(self):
        rows=[x for x in self.cases if x.group=="G01_02" and x.jvm=="Asia/Shanghai" and x.config=="C01"
              and x.direction=="W" and x.column=="ts6" and x.input=="2026-12-31T17:30:00Z"]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0].expected,"2027-01-01 06:30:00.000000")
    def test_calendar(self):
        rows=[x for x in self.cases if x.group=="G05_CAL" and x.api=="timestamp@Asia/Kolkata"
              and x.column=="ts6" and x.direction=="W"]
        self.assertEqual(len(rows),4)
        self.assertTrue(all(x.expected=="2027-01-01 04:00:00.000000" for x in rows))
    def test_instant_unsupported(self):
        self.assertEqual(len([x for x in self.cases if x.group=="G04" and x.category=="REJECT"]),5)
    def test_seed_or_writer(self):
        writes={(x.global_,x.column,x.row) for x in self.cases if x.direction=="W"}
        self.assertEqual(len(writes),1085)
        self.assertTrue(not writes.intersection(self.seeds))
        for x in self.cases:
            if x.direction=="R":self.assertIn((x.global_,x.column,x.row),writes.union(self.seeds))
    def test_all_writer_reader_jvms(self):
        for x in self.cases:
            if x.group=="G07_W":
                readers=[r.jvm for r in self.cases if r.group=="G07_R" and r.row==x.row]
                self.assertCountEqual(readers,JVM)
    def test_values_not_consistency_only(self):
        expected={x.expected for x in self.cases if x.group=="G07_R" and x.semantic_key=="timestamp.T1"}
        self.assertEqual(expected,{"1798738200:000000000"})

if __name__=="__main__":unittest.main()
