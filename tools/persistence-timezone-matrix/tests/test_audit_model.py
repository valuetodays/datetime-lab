import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import unittest
from audit_model import *

class AuditModelTest(unittest.TestCase):
    def test_batches(self):
        b=audit_batches()
        self.assertEqual(len(b),32)
        self.assertEqual(len({x["prefix"] for x in b}),32)
        self.assertEqual(len(audit_keys()),649)
        self.assertEqual(len(config_batches()),3)
    def test_fill(self):
        self.assertEqual(app_values("fresh","update",JVM[0])[2],"2026-12-31T17:31:00Z")
        self.assertEqual(app_values("loaded","update",JVM[0])[2],"2026-12-31T17:30:00Z")
        self.assertEqual(app_values("wrong-zone","insert",JVM[0])[3],"2026-12-31T17:30:00.000000000")
        self.assertEqual(app_values("disabled","insert",JVM[0]),["a"]+[N]*6)
    def test_db_now(self):
        self.assertEqual(db_values("now","insert","+08:00",True)[1],"2026-12-31T17:30:00Z")
        self.assertEqual(db_values("now","insert","+08:00")[1],"2027-01-01T01:30:00Z")
        self.assertEqual(db_values("utc","insert","+08:00",True)[1],"2026-12-31T09:30:00Z")
        self.assertEqual(db_values("utc","insert","-05:00",True)[1],"2026-12-31T22:30:00Z")
    def test_db_update(self):
        self.assertEqual(db_values("noop","update","+00:00")[2],iso(T))
        self.assertEqual(db_values("force","update","+00:00")[2],iso(U))
        self.assertEqual(db_values("preserve","update","+00:00")[2],iso(T))
        self.assertEqual(db_values("null","insert","+00:00"),["a"]+[N]*4)
    def test_configs(self):
        self.assertEqual(config_epoch("P01","Asia/Shanghai","-05:00","T1"),1798785000)
        self.assertEqual(config_epoch("P07","Asia/Shanghai","-05:00","T1"),1798756200)
        self.assertEqual(config_epoch("P08","Asia/Shanghai","-05:00","T1"),1798720200)
        for p in ("P02","P03","P05","P06"):
            for j,g in REP:
                for sample in ("T1","T2"):self.assertEqual(config_epoch(p,j,g,sample),seconds(dt(sample)))
    def test_dst_offset(self):
        self.assertEqual(config_epoch("P01","America/New_York","+00:00","T1"),seconds(T)-18000)
        self.assertEqual(config_epoch("P01","America/New_York","+00:00","T2"),seconds(dt("T2"))-14400)
    def test_lifecycle(self):
        self.assertEqual(len(lifecycle_batches()),15)
        for b in lifecycle_batches():self.assertNotEqual(b["global"],b["next"])
