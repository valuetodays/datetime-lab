import sys
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE));sys.path.insert(1,str(HERE.parent/"mysql-timezone-matrix"))
import unittest
from model import data_sets,micros,instant,members,JVM,CONTRACTS
from specials import precision_cases,app_wire,REJECTS,normalize_row
from negatives import specs

class SpecialsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data={"seeds":data_sets()}
    def test_precision_actual_expectation(self):
        cases=precision_cases()
        expected={"ceil-0":["P2"],"ceil-1":["P1","P2"],"ceil-2":[],"ceil-3":[],"ceil-4":["P2"],
                  "ceil-5":["MID-1","MID-2"],"floor-0":["P1","P2"],"floor-1":["P1"],"round-4":["P1","P2"]}
        self.assertEqual(set(cases),set(expected))
        for k,(a,b) in cases.items():
            self.assertEqual(members(self.data["seeds"]["PREC"],"paid",micros(instant(a)),micros(instant(b))),expected[k],k)
    def test_app_wire(self):
        rows=app_wire(self.data,"run","j0g0").decode().splitlines()
        self.assertEqual(len(rows),12)
        self.assertEqual(len({x.split("\t")[1] for x in rows}),12)
        self.assertEqual(sum("<NULL>" in x for x in rows),3)
    def test_negative_fixture_differences(self):
        for jvm in JVM:
            for s in CONTRACTS:
                rows=specs(self.data,jvm,s)
                self.assertTrue(all(x["correct"]!=x["wrong"] for x in rows))
                x=next(x for x in rows if x["name"]=="NEG02-UTC")
                self.assertEqual((x["correct"],x["wrong"]),(["A","B","C"],["B","C","D"]))
                self.assertEqual(any(x["name"]=="NEG01-JVM" for x in rows),jvm!="Asia/Shanghai")
    def test_full_row_null(self):
        x=normalize_row(["id","2027-01-01T00:00:00Z","2027-01-01T00:30:00Z","<NULL>","<NULL>","UTC"])
        self.assertIsNone(x[3]);self.assertIsNone(x[4]);self.assertEqual(x[2]-x[1],1800000000)
    def test_rejections(self):
        self.assertEqual(len(REJECTS),6)
        self.assertEqual(REJECTS["nano-equal"],"PRECISION_UNSUPPORTED")
        self.assertEqual(REJECTS["null-start"],"RANGE_REQUIRED")
if __name__=="__main__":unittest.main()
