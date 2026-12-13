import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"mysql-timezone-matrix"))
from model import *
from experiment import diagnostic, adjustment_warning_ok, RANGE_WARNING_KEYS

class ReferenceTests(unittest.TestCase):
    def test_manifest(self):
        s=load();self.assertEqual(len(s["boundary"]),73)
    def test_t1(self):
        self.assertEqual(us("2026-12-31 17:30:00"),1798738200*M)
    def test_t2(self):
        self.assertEqual(us("2026-07-01 17:30:00"),1782927000*M)
    def test_offset(self):
        self.assertEqual(offset("America/New_York",1782927000),-14400)
        self.assertEqual(offset("America/New_York",1798738200),-18000)
    def test_same_text(self):
        self.assertEqual(pair("P01",1798738200,"+08:00","UTC"),["2026-12-31 17:30:00","2026-12-31 09:30:00","1798709400.000000","1798738200.000000"])
    def test_same_instant(self):
        self.assertEqual(pair("P02",1798738200,"+08:00","UTC")[:3],["2027-01-01 01:30:00","2026-12-31 17:30:00","1798738200.000000"])
    def test_offset_input(self):
        self.assertEqual(pair_input("P04",1798738200,"UTC"),"2027-01-01 01:30:00+08:00")
    def test_dst(self):
        self.assertEqual(local(1793511000*M,"America/New_York"),local(1793514600*M,"America/New_York"))
    def test_precision(self):
        self.assertEqual(precision("dt","2026-12-31 23:59:59.999999","UTC","UTC",False)[3],"2027-01-01 00:00:00.000")
        self.assertEqual(precision("dt","2026-12-31 23:59:59.999999","UTC","UTC",True)[3],"2026-12-31 23:59:59.999")
    def test_negative(self):
        self.assertEqual(precision("time","-01:30:00.123500","UTC","UTC",False)[3],"-01:30:00.124")
        self.assertEqual(precision("time","-01:30:00.123500","UTC","UTC",True)[3],"-01:30:00.123")
    def test_microseconds(self):
        self.assertEqual(us("2026-12-31 17:30:00.123456"),1798738200123456)
    def test_long_time(self):
        self.assertEqual(time_us("36:30:00"),131400000000)
    def test_same_wrong(self):
        c=Checks()
        for t in ["a","b"]:c.rows("date",t,["x\tbad"],{"x":["ok"]},(0,))
        r=c.report();self.assertTrue(r["coverage"] and r["consistency"]);self.assertFalse(r["correctness"])
    def test_single_wrong(self):
        c=Checks();c.rows("date","a",["x\tbad"],{"x":["ok"]},(0,));c.rows("date","b",["x\tok"],{"x":["ok"]},(0,))
        self.assertFalse(c.report()["consistency"])
    def test_missing(self):
        c=Checks();c.rows("date","a",[],{"x":["ok"]});self.assertFalse(c.report()["coverage"])
    def test_duplicate(self):
        c=Checks();c.rows("date","a",["x\tok","x\tok"],{"x":["ok"]});self.assertFalse(c.report()["coverage"])
    def test_extra(self):
        c=Checks();c.rows("date","a",["x\tok","y\tok"],{"x":["ok"]});self.assertFalse(c.report()["coverage"])
    def test_warning_frame(self):
        class Fake:
            def sql(self,name,sql,seq):
                if not sql.endswith(";\nSHOW WARNINGS"):raise AssertionError(sql)
                return {"raw":"Warning\t1264\tOut of range\n__EXP06_END__:1:42\n","before":1,"after":2}
        class Session:
            seq=0;id=42;name="s";driver=Fake()
        self.assertEqual(diagnostic(Session(),"INSERT X"),([], [("Warning",1264,"Out of range")], []))

    def test_ny_cross_year(self):
        self.assertEqual(pair("P02",1798738200,"+08:00","America/New_York")[3],"1798785000.000000")

    def test_temporal_range_warning(self):
        for key in RANGE_WARNING_KEYS:
            with self.subTest(key=key):
                self.assertTrue(adjustment_warning_ok(key,"DATE",[],[("Warning",1264,"Out of range value for column 'v' at row 1")]))
    def test_temporal_range_warning_missing(self):
        self.assertFalse(adjustment_warning_ok("BD03-DATE-0","DATE",[],[]))
    def test_temporal_range_warning_wrong_code(self):
        self.assertFalse(adjustment_warning_ok("BD03-DATE-0","DATE",[],[("Warning",1265,"Data truncated")]))
    def test_temporal_range_warning_wrong_column(self):
        self.assertFalse(adjustment_warning_ok("BD03-DATE-0","DATE",[],[("Warning",1264,"Out of range value for column 'other' at row 1")]))
    def test_temporal_range_warning_error_or_extra(self):
        warning=[("Warning",1264,"Out of range value for column 'v' at row 1")]
        self.assertFalse(adjustment_warning_ok("BD03-DATE-0","DATE",[(1264,"22003")],warning))
        self.assertFalse(adjustment_warning_ok("BD03-DATE-0","DATE",[],warning*2))
    def test_temporal_range_warning_scoped(self):
        self.assertFalse(adjustment_warning_ok("other","DATE",[],[("Warning",1264,"Out of range value for column 'v' at row 1")]))
