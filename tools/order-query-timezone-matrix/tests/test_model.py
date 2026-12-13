import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import unittest
from model import *

class ModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=manifest()
        cls.q={q["key"]:q for q in cls.data["queries"]}
        cls.seeds=cls.data["seeds"]

    def test_anchor(self):
        assert_anchors()
        self.assertEqual(micros(T0),1798738200000000)
        self.assertEqual(micros(instant("1969-12-31T23:59:59.999999Z")),-1)
    def test_range(self):
        for short,f in (("C","created"),("P","paid"),("E","expired")):
            q=self.q[f"RANGE-{short}/{f}/instant/main/-/-"]
            self.assertEqual(q["count"],5)
            self.assertEqual(q["members"],sorted([f"R-{short}-{i}" for i in (1,2,3)]+[f"R-{short}-MID-A",f"R-{short}-MID-B"]))
    def test_empty(self):
        self.assertEqual(self.q["RANGE-P/paid/instant/empty/-/-"]["members"],[])
        self.assertEqual(self.q["RANGE-P/paid/instant/none/-/-"]["count"],0)
    def test_sparse(self):
        for z in JVM:
            q=self.q[f"SPARSE-{SHORT[z]}/paid/month/2027-01/{SHORT[z]}/-"]
            self.assertEqual(len(q["buckets"]),31)
            self.assertEqual([self.q[k]["count"] for k in q["buckets"][:5]],[2,0,1,0,1])
            self.assertEqual(q["count"],4)
    def test_samecount(self):
        a=self.q["SAMECOUNT/paid/day/2027-01-01/Shanghai/-"]
        b=self.q["SAMECOUNT/paid/day/2027-01-01/UTC/-"]
        self.assertEqual(a["count"],b["count"])
        self.assertEqual(a["members"],list("ABC"))
        self.assertEqual(b["members"],list("BCD"))
    def test_mix(self):
        self.assertEqual(self.q["MIX/paid/day/2027-01-01/Shanghai/-"]["count"],5)
        self.assertEqual(self.q["MIX/settlement/day/2027-01-01/-/-"]["members"],["M-Shanghai"])
        self.assertEqual(self.q["MIX/settlement/day/2026-12-31/-/-"]["count"],4)
    def test_ceil(self):
        self.assertEqual(ceil_us(-1),0)
        self.assertEqual(ceil_us(-1001),-1)
        self.assertEqual(ceil_us(123456789),123457)
        with self.assertRaises(ValueError):ceil_us((2**63-1)*1000+1)
    def test_seed_contract(self):
        for rows in self.seeds.values():
            for r in rows:
                self.assertEqual(r["expired"]-r["created"],1800000000)
                if r["paid"] is None:self.assertIsNone(r["settlement"])
                else:
                    self.assertTrue(r["created"]<=r["paid"]<r["expired"])
                    self.assertEqual(r["settlement"],from_us(r["paid"]).astimezone(ZoneInfo(r["zone"])).date().isoformat())
    def test_buckets(self):
        for q in self.q.values():
            if "buckets" in q:
                ids=sorted(i for k in q["buckets"] for i in self.q[k]["members"])
                self.assertEqual(ids,q["members"])
                self.assertEqual(len(ids),len(set(ids)))
    def test_dst_months(self):
        for z,label,h in (("America/New_York","2026-03",743),("America/New_York","2026-11",721),("Europe/London","2026-03",743),("Europe/London","2026-10",745)):
            a,b=bounds("month",label,z)
            self.assertEqual(b-a,timedelta(hours=h))
    def test_manifest_scope(self):
        self.assertEqual(self.data["stage"],"positive-design-slice")
        self.assertEqual(len(self.q),len(self.data["queries"]))
        self.assertEqual(self.data["counts"]["physicalSeedRows"],45*self.data["counts"]["logicalSeeds"])
        self.assertEqual(self.data["counts"]["queryExecutionsPerReader"],45*len(self.q))
if __name__=="__main__":unittest.main()
