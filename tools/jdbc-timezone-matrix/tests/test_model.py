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
        self.assertEqual(len(self.cases),7457)
        self.assertEqual(Counter(x.direction for x in self.cases),{"W":2024,"R":5433})
        groups=Counter(x.group for x in self.cases)
        self.assertEqual(sum(groups[k] for k in ("G01_02","G03","G04","G05_CAL","G07_W","G07_R","G07_X")),5433)
        self.assertEqual(sum(x.group=="G06_PREC" and x.direction=="W" for x in self.cases),504)
        self.assertEqual(groups["G05_API"],32)
        self.assertEqual(groups["G06_NOFRAC"],16)
        self.assertEqual(groups["G07_TYPED"],180)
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
        self.assertEqual(len(writes),sum(x.direction=="W" for x in self.cases))
        self.assertTrue(not writes.intersection(self.seeds))
        for x in self.cases:
            if x.direction=="R":self.assertIn((x.global_,x.column,x.row),writes.union(self.seeds))
    def test_all_writer_reader_jvms(self):
        for x in self.cases:
            if x.group=="G07_W":
                readers=[r.jvm for r in self.cases if r.group=="G07_R" and r.row==x.row]
                self.assertCountEqual(readers,JVM)
    def test_precision_double_rounding(self):
        d=datetime(2026,12,31,23,59,59)
        self.assertEqual(precision_candidates(d,123499500,3,False),
                         ("2026-12-31 23:59:59.123","2026-12-31 23:59:59.124"))
        self.assertEqual(precision_candidates(d,999999500,6,False),("2027-01-01 00:00:00.000000",))
        self.assertEqual(precision_candidates(d,999999500,6,True),("2026-12-31 23:59:59.999999",))
    def test_precision_modes_reach_cases_and_connection(self):
        xs=[x for x in self.cases if x.group in ("G06_PREC","G06_NOFRAC")]
        self.assertEqual(Counter((x.group,x.direction,x.mode) for x in xs),
            {("G06_PREC","W",MODE):252,("G06_PREC","W",TRUNCATE):252,
             ("G06_PREC","R",MODE):260,("G06_PREC","R",TRUNCATE):252,
             ("G06_NOFRAC","W",MODE):8,("G06_NOFRAC","W",TRUNCATE):8})
        for x in xs:
            self.assertEqual(props(x.config,x.server,x.mode,x.extra)["lab.sqlMode"],x.mode)
        ys=[x for x in xs if x.group=="G06_PREC" and x.direction=="W"
            and x.java_type=="timestamp" and x.column=="dt0" and not x.server
            and x.input=="2026-12-31T23:59:59.999999500Z"]
        self.assertEqual({x.mode:x.expected for x in ys},
            {MODE:"2027-01-01 00:00:00",TRUNCATE:"2026-12-31 23:59:59"})
    def test_cross_contract_instant_does_not_inherit_typed_metadata(self):
        xs=[x for x in self.cases if x.group=="G07_X"]
        self.assertEqual(len(xs),18)
        by_row={x.row:x for x in self.cases if x.group=="G07_W"}
        for x in xs:
            writer=by_row[x.row]
            value,cls=core_expected(writer.java_type,T["T1"])
            self.assertEqual((x.expected,x.expected_class),(value,cls))
            if x.java_type=="instant":self.assertNotIn("|",x.expected)
        self.assertEqual(sum(by_row[x.row].java_type in ("odt","zdt") for x in xs),4)
    def test_dst_fold_reference(self):
        self.assertEqual(instant(datetime(2026,11,1,1,30),"-04:00"),1793511000)
        self.assertEqual(instant(datetime(2026,11,1,1,30),"-05:00"),1793514600)
        self.assertEqual(FOLD_INPUTS["seed-fold-ny-0-ts"],"2026-11-01 01:30:00-04:00")
    def test_config_keys(self):
        self.assertEqual(len(CONFIG_CASES),13)
        self.assertEqual(len({c[0] for c in CONFIG_CASES}),13)
    def test_values_not_consistency_only(self):
        expected={x.expected for x in self.cases if x.group=="G07_R" and x.semantic_key=="timestamp.T1"}
        self.assertEqual(expected,{"1798738200:000000000"})

if __name__=="__main__":unittest.main()
