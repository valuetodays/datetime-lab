import unittest
from model import manifest, canonical, P0, iso, physical_id
from verify import *
from fault_suite import mutate

class VerifyTest(unittest.TestCase):
    def test_trace_codec(self):
        fields=["key","a\tb","中文",""]
        self.assertEqual(decode_line(encode_line("TEST",fields)),("TEST",fields))
        with self.assertRaises(Exception):decode_line("EXP12\tX\t!")

    def test_seal(self):
        files={"a":b"x"};seal(files);self.assertTrue(sealed(files))
        files["a"]+=b"\n"
        self.assertFalse(sealed(files))
        r=verify(files,b"",b"","")
        self.assertEqual(list(r["dimensions"].values()),[NE,NE,NE,FAIL])

    def test_coverage(self):
        c=Checks()
        coverage(c,["a","a","z"],["a","b"],"test")
        self.assertEqual({x["code"] for x in c.errors[C]},{"MISSING_KEY","DUPLICATE_KEY","EXTRA_KEY"})

    def test_coverage_mapping_keys_not_values(self):
        expected={"J0G0-HTTP":({"id":"J0G0"},"HTTP"),"J0G0-READER":({"id":"J0G0"},"READER")}
        c=Checks()
        coverage(c,list(expected),expected,"process START")
        self.assertEqual(c.errors[C],[])
        c=Checks()
        coverage(c,["J0G0-HTTP","J0G0-HTTP"],expected,"process START")
        self.assertEqual({x["code"] for x in c.errors[C]},{"MISSING_KEY","DUPLICATE_KEY"})
        c=Checks()
        coverage(c,{"J0G0": {"jvm":"UTC"}},{"J0G0": {"jvm":"UTC"}},"global")
        self.assertEqual(c.errors[C],[])

    def test_actual_equivalence(self):
        m=manifest("pilot");aa=[a for e in m["environments"] for a in e["events"] if a["key"].endswith("/HTTP/O02/final")]
        same,across=equivalence([(a,{"paid":P0+1}) for a in aa])
        self.assertEqual(len(same),3)
        self.assertEqual(list(across.values()),[[{"paid":P0+1}]*3])
        self.assertNotEqual(P0+1,P0)
        _,across=equivalence([(a,{"paid":P0+(i==0)}) for i,a in enumerate(aa)])
        self.assertEqual(len({v["paid"] for v in next(iter(across.values()))}),2)

    def test_partition(self):
        a=dict(start=0,end=1,members=["O01"],count=1)
        b=dict(start=1,end=2,members=["O02"],count=1)
        total=dict(start=0,end=2,members=["O01","O02"],count=2)
        self.assertTrue(partition(total,[a,b]))
        self.assertFalse(partition(total,[a,dict(b,members=["O01"])]))
        self.assertFalse(partition(total,[a,dict(b,count=2)]))

    def test_utc_contract(self):
        self.assertEqual(instant_value(iso(P0)),P0)
        self.assertEqual(event_value("ts",parse("2027-01-01T00:00:00Z")),"2027-01-01T00:00:00Z")
        self.assertEqual(event_value("ts",parse("2027-01-01T00:00:00.123Z")),"2027-01-01T00:00:00.123Z")
        for v in ("2026-12-31T17:45:00.654321+00:00","2026-12-31T17:45:00.654321001Z"):
            with self.assertRaises(ValueError):instant_value(v)

    def test_reader_member(self):
        a=next(a for a in manifest("pilot")["environments"][0]["events"] if a["key"]=="J0G0-ts/Q06")
        trace=[("EXP14_RANGE",["range","ts","paid","EXP14-run-J0G0-ts-","explicit","-","-",iso(P0),iso(P0+1)]),
               ("EXP14_COUNT",["2"]),("EXP14_MEMBER",["EXP14-run-J0G0-ts-O02"]),
               ("EXP14_MEMBER",["EXP14-run-J0G0-ts-O03"]),("EXP14_QUERY_DONE",["2"])]
        self.assertEqual(reader_value("run",a,trace),a["expected"])

    def test_sql_contract(self):
        a=next(a for a in manifest("pilot")["environments"][0]["events"] if a["key"]=="J0G0-us/Q06")
        specs=expected_reader_sql("run",a)
        self.assertEqual(len(specs),2)
        self.assertIn("paid_at >= ? AND paid_at < ?",specs[0][0])
        self.assertEqual(specs[0][2][-1],["setLong","3","java.lang.Long",str(P0+1),"BIGINT"])

    def test_fault_targets_raw(self):
        m=manifest("pilot");key="J0G0-ts/HTTP/O02/final"
        r=dict(key=key,responseBody=json.dumps({"paidAt":iso(P0)}))
        base={"run.json":canonical({"runId":"run"}),"http.jsonl":jsonl([r]),"events.jsonl":jsonl([r]),
              "jvm-logs/J0G0-HTTP.log":(encode_line("HTTP",[key,r["responseBody"]])+"\n").encode(),
              "console.log":b"original\n"}
        seal(base);digest=sha(base["http.jsonl"])
        for i in (0,1,3,9):
            copy,hits=mutate(base,m["faults"][i],m)
            self.assertEqual(hits,1)
            self.assertEqual(sha(base["http.jsonl"]),digest)
            self.assertEqual(sealed(copy),i!=9)
        changed,_=mutate(base,m["faults"][3],m)
        self.assertEqual(json.loads(rows(changed["http.jsonl"])[0]["responseBody"])["paidAt"],iso(P0+1))

if __name__=="__main__":unittest.main()
