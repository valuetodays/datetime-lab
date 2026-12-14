import unittest
from collections import Counter
from model import *

class ModelTest(unittest.TestCase):
    def test_manifest(self):
        m=load_manifest()
        self.assertEqual(len(m["paths"]),15)
        self.assertEqual(len(actions("matrix")),len(m["events"]))
        self.assertEqual(Counter(e["op"] for e in actions("matrix"))["start"],49)
    def test_pilot(self):
        self.assertEqual({e["group"] for e in actions("pilot")},{"X02","G02","NEG01"})
        self.assertEqual(sum(e["op"]=="start" for e in actions("pilot")),7)
    def test_anchors(self):
        self.assertEqual((micros(T0),micros(E0),micros(P0)),(1798738200123456,1798740000123456,1798739100654321))
        self.assertEqual(DATE,"2027-01-01")
    def test_unpaid_and_paid(self):
        for kind in ("U","P"):
            for s in S:
                e={"order":"Q1-"+s,"storage":s,"session":"+00:00","expected":kind}
                row=physical("test",e)
                self.assertEqual(row[3]=="NULL",kind=="U")
                self.assertEqual(response("test",e)[1]["paidAt"],None if kind=="U" else iso(P0))
    def test_physical(self):
        e={"order":"Q1-ts","storage":"ts","expected":"P","session":"+08:00"}
        row=physical("test",e)
        self.assertEqual(row[3],"2027-01-01 01:45:00.654321")
        self.assertEqual(row[-1],"1798739100654321")
        e.update(storage="dt")
        self.assertEqual(physical("test",e)[3],"2026-12-31 17:45:00.654321")
        e.update(storage="us")
        self.assertEqual(physical("test",e)[3],"1798739100654321")
    def test_wrong(self):
        e={"order":"NEG01","storage":"ts","expected":"wrong","session":"+08:00"}
        self.assertEqual(physical("test",e)[1],"2027-01-01 06:30:00.123456")
        self.assertEqual(physical("test",e)[-3],"1798756200123456")
        self.assertEqual(response("test",e)[1]["createdAt"],"2026-12-31T22:30:00.123456Z")
    def test_sql_counts(self):
        self.assertEqual(sum(len(business_sql(e)) for e in actions("matrix") if e["op"]=="http" and e["group"].startswith("X")),225)
    def test_key_injection(self):
        with self.assertRaises(ValueError): oid("test","x'")

if __name__=="__main__":
    unittest.main()
