import unittest
from verify import *

class VerifyTest(unittest.TestCase):
    def test_state(self):
        s=["1","uuid","+08:00","+00:00","UTC",",".join(sorted(MODES)),"lab_exp10@%","UTC","UTC","true","true","26.10.0","8.4.11","false","true","false"]
        self.assertTrue(state_ok(s,"uuid","+08:00","+00:00"))
        self.assertFalse(state_ok(s,"other","+08:00","+00:00"))
        s[3]="+05:30"
        self.assertTrue(state_ok(s,"uuid","+08:00","+05:30"))
        self.assertFalse(state_ok(s,"uuid","+08:00","+00:00"))
    def test_trace_codec(self):
        fields=["request","中文","a|b",""]
        self.assertEqual(decode_line(encode_line("STATE",fields)),("STATE",fields))
    def test_bindings(self):
        for storage in ("ts","dt","us"):
            e={"order":"X","storage":storage,"action":"create","expected":"created"}
            b=binding_contract("test",e)
            self.assertEqual(len(b),6)
            self.assertEqual(b[3][0],"setNull")
            self.assertEqual(b[3][3],"-5" if storage=="us" else "93")
    def test_null_read(self):
        e={"order":"X","storage":"us","action":"get","expected":"U"}
        self.assertEqual(read_contract("test",e)[3],["getLong","paid_at","java.lang.Long","0"])
        e["expected"]="P"
        self.assertEqual(read_contract("test",e)[3][-1],"1798739100654321")
    def test_sql(self):
        self.assertEqual(expected_sql("ts","UPDATE"),compact_sql("UPDATE exp12_order_ts SET paid_at = ?, settlement_date = ? WHERE order_id = ? AND paid_at IS NULL"))
        self.assertNotEqual(expected_sql("ts","UPDATE"),compact_sql("UPDATE exp12_order_ts SET paid_at = ? WHERE order_id = ?"))
    def test_seal(self):
        f={"a":b"a","b":b"b"}
        seal(f)
        h=json.loads(f["evidence-hashes.json"])
        self.assertEqual(h,{"a":sha(b"a"),"b":sha(b"b")})
        f["a"]+=b"x"
        self.assertNotEqual(h["a"],sha(f["a"]))
    def test_missing_metadata(self):
        r=verify({})
        self.assertEqual(r["dimensions"][E],"FAIL")
        self.assertEqual(r["dimensions"][C],"FAIL")

if __name__=="__main__":
    unittest.main()
