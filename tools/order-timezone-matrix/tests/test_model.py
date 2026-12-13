import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import unittest
from model import *
class ModelTest(unittest.TestCase):
    def test_manifest(self):self.assertEqual(len(manifest()["rows"]),1551)
    def test_partition(self):
        m=manifest();self.assertCountEqual([r["key"] for _,_,_,rs in batches(m) for r in rs],[r["key"] for r in m["rows"]])
    def test_microseconds(self):
        self.assertEqual(us(T0),1798738200000000)
        self.assertEqual(us("1969-12-31T23:59:59.999999Z"),-1)
        with self.assertRaises(ValueError):us("2026-12-31T17:30:00.000000001Z")
    def test_midnight(self):
        rows=manifest()["rows"];a=next(r for r in rows if r["scenario"]=="O09" and r["stage"]=="F")
        b=next(r for r in rows if r["scenario"]=="O10" and r["stage"]=="F")
        self.assertEqual(expected(a)[4],"2026-12-31")
        self.assertEqual(expected(b)[4],"2027-01-01")
    def test_expiry(self):
        rows=manifest()["rows"]
        a=next(r for r in rows if r["scenario"]=="O01" and r["stage"]=="C")
        b=next(r for r in rows if r["scenario"]=="O01" and r["stage"]=="F")
        self.assertEqual(expected_app(a)[2],["false","true","true"])
        self.assertEqual(expected_app(b)[2],["false","false","false"])
    def test_cli(self):
        r=next(r for r in manifest()["rows"] if r["scenario"]=="O01" and r["stage"]=="C" and r["s"]=="ts")
        a,b=cli_expected(r,"+00:00"),cli_expected(r,"+08:00")
        self.assertEqual(a[1],"2026-12-31 17:30:00.000000")
        self.assertEqual(b[1],"2027-01-01 01:30:00.000000")
        self.assertEqual(a[6:],b[6:])
    def test_null(self):
        r=next(r for r in manifest()["rows"] if r["scenario"]=="Q01")
        self.assertEqual(expected(r),[N]*6)
        self.assertEqual(cli_expected(r,"+00:00"),[])
    def test_bad_shift(self):
        r=next(r for r in manifest()["rows"] if r["scenario"]=="NEG01")
        self.assertEqual(expected(r)[1],1798785000000000)
        self.assertEqual(expected(r,True)[1],1798738200000000)
    def test_unit(self):
        r=next(r for r in manifest()["rows"] if r["scenario"]=="NEG06")
        self.assertEqual(expected(r)[1],1798738200)
    def test_dst(self):
        for r in manifest()["rows"]:
            if r["scenario"].startswith("DST") and r["stage"]=="F":
                v=expected(r);self.assertEqual(v[2]-v[1],1800000000)
                self.assertEqual(v[4],"2026-03-08" if r["scenario"]=="DST_GAP" else "2026-11-01")
    def test_quant(self):
        for r in manifest()["rows"]:
            if r.get("quant"):
                self.assertEqual(us(r["quant"])%1000000,0 if r["action"]=="QUANT_ROUND" else 999999)
if __name__=="__main__":unittest.main()
