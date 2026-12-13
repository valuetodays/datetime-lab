import sys
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE.parent/"mysql-timezone-matrix"))
import unittest
from freeze import make_manifest,logical_keys,MUTATIONS
from model import canonical,JVM,GLOBALS
from mutate import enc,dec,patch_java,patch_sql,SAME,SPARSE
from hashlib import sha256

class FreezeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=make_manifest()
    def test_manifest_axes(self):
        p=self.data["coveragePlan"]
        self.assertEqual(len(p["groups"]),15)
        self.assertEqual(p["semanticKeys"],sum(g["count"] for g in p["groups"].values()))
        self.assertEqual(set(self.data["specials"]["negativeCases"]),set(JVM))
    def test_key_hash(self):
        d=self.data;g=d["coveragePlan"]["groups"]["j0g0"]
        keys=list(logical_keys(d,JVM[0],GLOBALS[0]))
        self.assertEqual(len(keys),len(set(keys)))
        self.assertEqual(g["count"],len(keys))
        self.assertEqual(g["keysSha256"],sha256("".join("j0g0/"+k+"\n" for k in keys).encode()).hexdigest())
        self.assertIn("ts/REJECT/nano-start",keys)
        self.assertIn("us/NEG/NEG08-seconds",keys)
        self.assertIn("ts/APP/APP-T0/PAY",keys)
    def test_manifest_determinism(self):
        self.assertEqual(sha256(canonical(self.data)).hexdigest(),sha256(canonical(make_manifest())).hexdigest())
    def test_dimensions(self):
        self.assertEqual(MUTATIONS["HASH"],(False,None,None,None))
        self.assertEqual(MUTATIONS["ALL_RESULT"],(True,True,False,True))
        self.assertEqual(MUTATIONS["SAME_COUNT_WRONG_IDS"],(True,True,False,False))
        self.assertEqual(len(MUTATIONS),28)
    def java(self,kind,fields,main="OrderQueryMain"):
        return {"op":"command","args":["java","x."+main],"stdout":enc(["EXP11",kind],fields)}
    def test_member_mutation(self):
        e=self.java("MEMBER",["ts/"+SAME,"A","scope-A"])
        self.assertEqual(patch_java(e,"ALL_RESULT",12),1)
        self.assertEqual(dec(e["stdout"])[1][-1],"scope-D")
    def test_bucket_mutation(self):
        e=self.java("REPORT_BUCKET",["ts/"+SPARSE,"2027-01-02","0","0","digest"])
        self.assertEqual(patch_java(e,"EXTRA_BUCKET",0),1)
        self.assertEqual(len(e["stdout"].splitlines()),2)
        self.assertEqual(dec(e["stdout"].splitlines()[1])[1][1],"2027-02-01")
    def test_special_mutation(self):
        e=self.java("PREC_RANGE",["ts/ceil-0","2027-01-01T12:00:00.123457Z","2027-01-01T12:00:00.123458Z"],"QuerySpecialMain")
        self.assertEqual(patch_java(e,"PRECISION",0),1)
        self.assertEqual(dec(e["stdout"])[1][1],"2027-01-01T12:00:00.123456Z")
    def test_group_mutation(self):
        e={"op":"sql","sql":"SELECT DATE_FORMAT(local_value,'x') FROM (SELECT paid_at WHERE order_id LIKE 'run-ts-SPARSE-Shanghai-%') AS converted WHERE local_value >= '2027-01-01' AND local_value < '2027-02-01' GROUP BY bucket","raw":"2027-01-01\t2\n2027-01-03\t1\n__EXP06_END__:5:12\n"}
        self.assertEqual(patch_sql(e,"GROUP_LABEL",0),1)
        self.assertIn("2027-01-04\t1",e["raw"])
        self.assertIn("__EXP06_END__:5:12",e["raw"])

if __name__=="__main__":unittest.main()
