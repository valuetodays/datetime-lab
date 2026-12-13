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
if __name__=="__main__":unittest.main()
