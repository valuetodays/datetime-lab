import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import unittest
from collections import Counter
from matrix_model import *

class MatrixModelTest(unittest.TestCase):
    def test_counts(self):
        rows=cases()
        self.assertEqual(len(rows),1178)
        self.assertEqual(len({x.key for x in rows}),1178)
        self.assertEqual(Counter(x.op for x in rows),{"W":586,"R":582,"I":10})
        self.assertEqual(sum(x.category=="OBSERVE" for x in rows),264)
        self.assertEqual(sum(x.category.startswith("REJECT_") for x in rows),34)
    def test_independent_seeds(self):
        for p in DEFAULTS:
            c=CORE[p]
            r,epoch=normal_read(p,c)
            self.assertIsNotNone(r)
            self.assertIsNotNone(normal_write(p,c))
        self.assertEqual(normal_read("W01","dt6")[1],"1798767000:000000000")
    def test_negative_floor(self):
        s="1969-12-31T23:59:59.999999999Z"
        self.assertEqual(ep(s),-1)
        self.assertEqual(boundary_value("H04","num",s,"round"),(None,"-1:999000000","-1"))
        self.assertEqual(boundary_value("H05","num",s,"round"),(None,"-1:999999000","-1"))
    def test_long_limits(self):
        for p in ("H04","H05"):
            for label,value in (("MIN",MIN),("MAX",MAX)):
                self.assertEqual(boundary_value(p,"num",label,"round")[2],str(value))
    def test_precision(self):
        self.assertEqual(boundary_value("H01","ts3","2026-12-31T17:30:00.123789Z","round")[2],"2026-12-31 17:30:00.124")
        self.assertEqual(boundary_value("H01","ts3","2026-12-31T17:30:00.123789Z","truncate")[2],"2026-12-31 17:30:00.123")
        self.assertEqual(boundary_value("W03","ts6",T4,"round")[1],"1798738200:123000000")
        self.assertEqual(boundary_value("W02","ts6",T4,"round")[1],"1798738200:123456000")
    def test_fold(self):
        a="NY:2026-11-01T05:30:00Z";b="NY:2026-11-01T06:30:00Z"
        self.assertEqual(ep(b)-ep(a),3600*10**9)
        self.assertEqual(boundary_value("H06","dt6",a,"round"),boundary_value("H06","dt6",b,"round"))
        self.assertNotEqual(boundary_value("H03","dt6",a[3:],"round"),boundary_value("H03","dt6",b[3:],"round"))
    def test_groups_and_plain_control(self):
        r=cases()
        self.assertEqual(sum(x.mode=="plain" for x in r),36)
        self.assertEqual(sum(x.consistency=="precision-round-H01-ts6-a" for x in r),2)
        self.assertTrue(all(x.expected is not None or x.epoch is not None for x in r if x.op=="R" and x.category=="RESULT"))
    def test_batches(self):
        for _,rows in batches():
            seq=[x.op=="W" for x in rows]
            self.assertEqual(seq,sorted(seq,reverse=True))
