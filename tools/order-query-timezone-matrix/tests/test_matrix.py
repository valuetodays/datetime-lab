import sys
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE.parent/"mysql-timezone-matrix"))
import unittest
from model import manifest,positive_matrix,positive_slice,CONTRACTS,JVM
from grouping import local_expression,report,compare_conversion
from matrix import cli_batch,check_partitions

class FakeReader:
    def __init__(self,query_responses=(),row_responses=()):
        self.queries=iter(query_responses);self.rows=iter(row_responses);self.sql=[]
    def query(self,sql):
        self.sql.append(sql)
        return next(self.queries),{},[]
    def row(self,sql):
        self.sql.append(sql)
        return next(self.rows),{}

class MatrixTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=positive_matrix(manifest())
        cls.queries={q["key"]:q for q in cls.data["queries"]}
    def test_full_matrix_scope(self):
        d=self.data;c=d["counts"]
        self.assertEqual(c["environments"],15)
        self.assertEqual(c["storageCombinations"],45)
        self.assertEqual(c["businessCombinations"],225)
        self.assertEqual(set(d["axes"]["jvm"]),set(JVM))
        self.assertEqual(c["logicalQueries"],len(self.queries))
        self.assertEqual(c["reportExecutionsB"],45*sum(bool(q.get("report")) for q in self.queries.values()))
        self.assertTrue({"APP","PREC"}<=set(d["seeds"]))
        self.assertEqual(c["appWrites"],180)
        self.assertEqual(c["precisionRejects"],270)
        self.assertEqual(c["precisionQueries"],405)
        for q in self.queries.values():
            self.assertTrue(set(q.get("buckets",[]))<=set(self.queries))
    def test_slice_stays_bounded(self):
        slice_=positive_slice(manifest())
        self.assertLess(slice_["counts"]["logicalQueries"],self.data["counts"]["logicalQueries"])
        self.assertEqual(slice_["axes"]["jvm"],["UTC"])
    def test_group_expression(self):
        for s in CONTRACTS:
            self.assertEqual(local_expression(s,"settlement",None),"settlement_date")
        x=local_expression("us","paid","America/New_York")
        for part in ("CONVERT_TZ","DIV 1000000","MOD(paid_at,1000000)","TIMESTAMPADD(MICROSECOND","'+00:00'"):
            self.assertIn(part,x)
        self.assertNotIn("FROM_UNIXTIME",x)
        self.assertEqual(local_expression("dt","paid","UTC"),"CONVERT_TZ(paid_at,'+00:00','UTC')")
    def sparse(self):
        return self.queries["SPARSE-Shanghai/paid/month/2027-01/Shanghai/-"]
    def test_actual_sparse_report(self):
        q=self.sparse();prefix="scope-"
        pairs=["2027-01-01\t2","2027-01-03\t1","2027-01-05\t1"]
        rows=["2027-01-01\tscope-SP-01-A","2027-01-01\tscope-SP-01-B","2027-01-03\tscope-SP-03","2027-01-05\tscope-SP-05"]
        r=FakeReader([pairs,rows],[["4"]]);issues=[]
        actual=report(r,"us",q,prefix+"%",self.queries,lambda ok,msg:issues.append(msg) if not ok else None)
        self.assertEqual(issues,[])
        self.assertEqual(len(actual[1]),31)
        self.assertEqual(actual[1][1],("2027-01-02",(),0))
        self.assertIn("GROUP BY bucket",r.sql[0])
        self.assertIn("local_value >= '2027-01-01'",r.sql[0])
        self.assertNotIn(q["start"],r.sql[0])
        self.assertIn("SELECT COUNT(*)",r.sql[2])
    def test_nonzero_omission_detected(self):
        q=self.sparse()
        r=FakeReader([["2027-01-01\t2"],["2027-01-01\tscope-SP-01-A","2027-01-01\tscope-SP-01-B"]],[["2"]])
        issues=[]
        report(r,"dt",q,"scope-%",self.queries,lambda ok,msg:issues.append(msg) if not ok else None)
        self.assertTrue(any("B sparse" in x for x in issues))
        self.assertTrue(any("B bucket" in x for x in issues))
        self.assertTrue(any("B total" in x for x in issues))
    def test_conversion_null_diagnostic(self):
        q=self.sparse();seeds=[x for x in self.data["seeds"][q["dataset"]] if x["paid"] is None]
        r=FakeReader([["scope-SP-02-U\t1\tNULL"]],[["0"]]);issues=[]
        compare_conversion(r,"ts",q,"scope-%",seeds,lambda ok,msg:issues.append(msg) if not ok else None)
        self.assertEqual(issues,[])
        self.assertIn("source_null=0 AND local_value IS NULL",r.sql[1])
    def test_cli_union_and_zero(self):
        q=self.queries["RANGE-C/created/instant/main/-/-"]
        e=self.queries["RANGE-C/created/instant/empty/-/-"]
        r=FakeReader([["a\tscope-X"],["a\t1","b\t0"]])
        out=cli_batch(r,[("a",(q,"ts","scope-%")),("b",(e,"ts","scope-%"))],8)
        self.assertEqual(out,{"a":(["scope-X"],1),"b":([],0)})
        self.assertIn("UNION ALL",r.sql[0])
        self.assertIn("2027-01-01 08:00:00.000000",r.sql[0])
        self.assertEqual(r.sql[1].count("COUNT(*)"),2)
    def test_actual_partition_detects_wrong_members(self):
        q=self.sparse()
        actual={x["key"]:(x["members"],x["count"]) for x in self.queries.values()}
        small={"queries":[q]}
        issues=[]
        check_partitions(small,actual,lambda ok,msg:issues.append(msg) if not ok else None,"A")
        self.assertEqual(issues,[])
        k=q["buckets"][0];actual[k]=(["wrong","another"],2)
        check_partitions(small,actual,lambda ok,msg:issues.append(msg) if not ok else None,"A")
        self.assertEqual(len(issues),1)

if __name__=="__main__":unittest.main()
