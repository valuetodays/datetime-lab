import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE.parent/"mysql-timezone-matrix"))
import model
from model import N,normalize,manifest,expected
from engine import Engine,parse,query_sql
from run import encode,mutate
class ValidatorTest(unittest.TestCase):
    def test_duplicate_missing_extra(self):
        for kind in ("duplicate","missing","extra"):
            m=manifest()
            if kind=="duplicate":m["rows"][-1]=m["rows"][0]
            elif kind=="missing":m["rows"].pop()
            else:m["rows"][-1]["key"]+="wrong"
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/"m.json";p.write_text(json.dumps(m))
                with patch.object(model,"MANIFEST",p):
                    with self.assertRaises(ValueError):manifest()
    def test_same_wrong_not_correct(self):
        rows=[r for r in manifest()["rows"] if r["scenario"]=="NEG10" and r["stage"]=="F"]
        self.assertEqual(len(rows),45)
        self.assertEqual(len({tuple(expected(r)[1:]) for r in rows}),1)
        for r in rows:
            clean={k:v for k,v in r.items() if k!="badDate"}
            self.assertNotEqual(expected(r),expected(clean))
    def test_invalid_settlement(self):
        rows=[r for r in manifest()["rows"] if r["scenario"]=="SEED_BAD"]
        self.assertEqual(len(rows),9)
        self.assertTrue(all(model.expected_app(r)[0]=="INVALID_SETTLEMENT" for r in rows))
    def test_null_zero(self):
        a=normalize(["a","1970-01-01T00:00:00Z","1970-01-01T00:00:00.000001Z",N,N,"UTC"])
        self.assertEqual(a[1:5],[0,1,N,N])
    def test_events(self):
        v=["key",N,"","1970-01-01T00:00:00Z"]
        self.assertEqual(parse(encode("APP",v)),[("APP",v)])
        with self.assertRaises(Exception):parse("EXP10\tAPP\t!!")
    def test_sql(self):
        self.assertIn("UNIX_TIMESTAMP",query_sql("ts",["a"]))
        self.assertNotIn("UNIX_TIMESTAMP",query_sql("dt",["a"]))
    def test_state(self):
        e=Engine.__new__(Engine);e.uuid="server";e.system_value="UTC"
        r={"key":"k","j":"UTC","g":"+08:00","action":"CREATE"}
        from scenario import SQL_MODE
        s=["12","server","+08:00","+00:00","UTC",",".join(sorted(SQL_MODE)),"lab_exp10@%","UTC","UTC","true","true","26.10.0","8.4.11","false","true","false"]
        e.statecheck(r,"W",s,"K3")
        s[3]="-05:00"
        with self.assertRaises(Exception):e.statecheck(r,"W",s,"K3")
    def test_hash_mutation(self):
        from run import seal,check_hashes
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"raw.txt").write_text("one");seal(p);check_hashes(p)
            (p/"raw.txt").write_text("two")
            with self.assertRaises(Exception):check_hashes(p)
    def test_run_scope(self):
        from engine import scoped_rows
        rows=manifest()["rows"];r=scoped_rows(rows,"20261213T112302Z-5cca0136")
        self.assertEqual([x["key"] for x in r],[x["key"] for x in rows])
        self.assertTrue(all(x["id"]=="20261213T112302Z-5cca0136-"+y["id"] for x,y in zip(r,rows)))
        with self.assertRaises(Exception):scoped_rows(rows,"bad")
    def test_dst_offsets(self):
        from engine import dst_expected
        rows=manifest()["rows"]
        for r in rows:
            if r["scenario"].startswith("DST_"):
                expected=dst_expected(r)
                self.assertEqual(expected[1:3],["-18000","-14400"] if r["scenario"]=="DST_GAP" else ["-14400","-18000"])
                self.assertEqual(expected[3],N if r["stage"]=="C" else expected[2])
    def test_mapping_identity(self):
        e=Engine.__new__(Engine);e.issues=[]
        r={"s":"ts","key":"unit","action":"PAY"}
        sql="UPDATE exp10_order_ts SET paid_at=?,settlement_date=? WHERE order_id=?"
        p="paid|TIMESTAMP|io.github.valuetodays.datetime.persistence.Handlers$TimestampInstant;settlement|DATE|org.apache.ibatis.type.LocalDateTypeHandler;id|null|org.apache.ibatis.type.StringTypeHandler"
        mapping=["MAP","io.github.valuetodays.datetime.order.OrderMapper.payTs",sql,p,""]
        e.mapping_check(r,"update",sql,mapping);self.assertFalse(e.issues)
        mapping[1]="wrong";e.mapping_check(r,"update",sql,mapping);self.assertTrue(e.issues)
if __name__=="__main__":unittest.main()
