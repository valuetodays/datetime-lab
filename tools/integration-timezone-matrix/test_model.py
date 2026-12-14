import unittest
from collections import Counter
import json
from model import *

class ModelTest(unittest.TestCase):
    def test_epoch_and_offsets(self):
        self.assertEqual(parse("2026-12-31T17:30:00.123456Z"),T0)
        self.assertEqual(parse("2026-12-31T18:00:00.123456Z"),E0)
        self.assertEqual(parse(PAY["O02"]),P0)
        self.assertEqual(parse(PAY["O03"]),P0)
        self.assertEqual(E0-T0,1800000000)
        self.assertEqual(P0-T0,900530865)
        self.assertEqual(parse("1969-12-31T23:59:59.999999Z"),-1)
        with self.assertRaises(ValueError): instant(True)
        with self.assertRaises(ValueError): parse("2027-01-01T00:00:00")

    def test_orders_and_expiry(self):
        self.assertEqual([r["paid"] for r in cohort()],[T0,P0,P0,E0-1,None,None])
        self.assertEqual([r["settlement"] for r in cohort()],["2027-01-01"]*4+[None,None])
        self.assertTrue(all(order(o,False)["paid"] is None for o in ORDERS))
        self.assertEqual([[expiry(r,t) for t in ASOF] for r in cohort()],
                         [[False]*3]*4+[[False,True,True]]*2)

    def test_physical(self):
        r=order("O04")
        self.assertEqual(physical(r,"ts","+08:00")["paid"],"2027-01-01 02:00:00.123455")
        self.assertEqual(physical(r,"ts","+00:00")["epochMicros"],[T0,E0,E0-1])
        self.assertEqual(physical(r,"dt","+08:00")["paid"],"2026-12-31 18:00:00.123455")
        self.assertEqual(physical(r,"us","+08:00")["paid"],E0-1)
        self.assertIsNone(physical(order("O06"),"us","+00:00")["paid"])

    def test_ranges(self):
        expected=[list(ORDERS),[],list(ORDERS[:4]),["O01"],["O02","O03","O04"],
                  ["O02","O03"],["O04"],[],[],list(ORDERS),list(ORDERS[:4])]
        actual=[select(cohort(),f,a,b)["members"] for _,f,a,b in RANGES]
        self.assertEqual(actual,expected)
        self.assertEqual(actual[3]+actual[4],actual[2])

    def test_periods_and_partition(self):
        self.assertEqual(tuple(map(iso,bounds("paid","day","2027-01-01"))),
                         ("2026-12-31T16:00:00.000000Z","2027-01-01T16:00:00.000000Z"))
        self.assertEqual(len(children("month","2028-02")),29)
        self.assertEqual(len(children("year","2027")),12)
        for kind,label in PERIODS:
            for f in FIELDS:
                total=report(cohort(),f,kind,label)
                self.assertEqual(total["count"],(6 if f in ("created","expired") else 4)
                                 if label in ("2027-01-01","2027-01","2027") else 0)
                buckets=[report(cohort(),f,k,l) for k,l in children(kind,label)]
                if buckets:
                    self.assertEqual(buckets[0]["start"],total["start"])
                    self.assertEqual(buckets[-1]["end"],total["end"])
                    self.assertTrue(all(a["end"]==b["start"] for a,b in zip(buckets,buckets[1:])))
                    self.assertEqual(sorted(o for b in buckets for o in b["members"]),total["members"])

    def test_negative(self):
        self.assertEqual([wrong_order()[k] for k in ("created","expired","paid")],
                         [1798756200123456,1798758000123456,1798757100654321])
        self.assertEqual([instant(P0).astimezone(ZoneInfo(z)).date().isoformat() for z in J],
                         ["2026-12-31","2027-01-01","2026-12-31","2026-12-31","2026-12-31"])
        self.assertEqual(report([wrong_order()],"paid","day","2027-01-01")["members"],["N1"])
        self.assertEqual(select([wrong_order()],"paid",P0,P0+1)["members"],[])
        self.assertEqual(select(cohort(),"paid",T0,P0,True)["members"],["O01","O02","O03"])

    def test_ids_and_wire(self):
        group="J0G0-ts"
        self.assertEqual(logical_id("run",group,physical_id("run",group,"O01")),"O01")
        self.assertEqual(physical_id("run","J0G0-NEG-ts","N1"),"EXP14-run-J0G0-NEG-ts-N1")
        for bad in ("x%","x_","x'",""):
            with self.assertRaises(ValueError): scope(bad,group)
        with self.assertRaises(ValueError): physical_id("run",group,"N1")
        with self.assertRaises(ValueError): logical_id("run",group,"EXP14-run-J0G0-dt-O01")
        e=negative(0,0,[group])[0]
        self.assertTrue(wire("run",e).endswith("\tEXP14-run-J0G0-ts-O02"))

    def test_http(self):
        e=http("J0G0-ts","O06","pay")
        self.assertEqual(http_expected("run",e),(400,{"code":"INVALID_ARGUMENT",
                         "message":"Payment must be within the order validity window"}))
        self.assertEqual(http_request("run",e)[2],{"paidAt":PAY["O06"]})
        self.assertEqual(e["expected"]["sql"],["SELECT"])
        self.assertEqual(http_expected("run",http("J0G0-ts","O02","final"))[1]["paidAt"],iso(P0))

    def test_matrix_counts(self):
        m=manifest()
        self.assertEqual(len(m["environments"]),15)
        self.assertEqual(len({g for e in m["environments"] for g in e["groups"]}),45)
        c=m["counts"]
        for k,v in dict(http=1035,created=270,paid=180,rejected=45,expiry=810,ranges=495,
                        totals=1260,buckets=15480,positiveReader=17280,negativeReader=24,
                        negativeWriter=1,cli=1803,httpBusinessSql=1215,readerSelects=34567,
                        reader=17304,actions=20143).items():
            self.assertEqual(c[k],v,k)
        self.assertEqual(m["negativeCoverage"],12)
        self.assertEqual(len(m["faults"]),10)
        keys=[a["key"] for e in m["environments"] for a in e["events"]]
        self.assertEqual(len(keys),len(set(keys)))
        self.assertEqual(sum(a["key"].endswith("/HTTP/O02/final") for e in m["environments"] for a in e["events"]),45)

    def test_pilot_and_determinism(self):
        m=manifest("pilot")
        self.assertEqual([e["id"] for e in m["environments"]],["J0G0"])
        self.assertEqual(m["counts"]["created"],18)
        self.assertEqual(m["counts"]["buckets"],1032)
        self.assertEqual(m["negativeCoverage"],8)
        self.assertEqual(m["faults"][4]["hits"],3)
        self.assertEqual(canonical(m),canonical(manifest("pilot")))
        self.assertEqual(json.loads(canonical(m))["status"],"CANDIDATE_NOT_FROZEN")

    def test_fault_targets_and_no_expected_seed(self):
        m=manifest()
        keys={a["key"] for e in m["environments"] for a in e["events"]}
        for f in m["faults"]:
            if f["id"] in ("FI-01","FI-02","FI-04","FI-06","FI-07","FI-08"):
                self.assertIn(f["target"],keys)
        for env in m["environments"]:
            for a in env["events"]:
                if a["op"]=="reader":
                    self.assertNotIn("expected",wire("run",a))
                    self.assertNotIn("members",wire("run",a))
        self.assertEqual(m["faults"][4]["dimensions"],[PASS,FAIL,PASS,PASS])

if __name__=="__main__":
    unittest.main()
