import tempfile
import unittest
from pathlib import Path
from model import manifest
from run import parse_tree, protect, cli_query, cli_expected, check_cli, RUNTIME_ENABLED
from timing import Timing

class RuntimeContractTest(unittest.TestCase):
    def test_history_protection(self):
        before={"order-lab/pom.xml":("100644","blob","x"),"docs/PROGRESS.md":("100644","blob","a")}
        after=dict(before)
        after["docs/PROGRESS.md"]=("100644","blob","b")
        after["tools/integration-timezone-matrix/run.py"]=("100644","blob","c")
        self.assertEqual(len(protect(before,after)),2)
        after["order-lab/pom.xml"]=("100644","blob","y")
        with self.assertRaises(ValueError): protect(before,after)
    def test_git_tree(self):
        self.assertEqual(parse_tree("100644 blob abc\tfile.txt\0"),{"file.txt":("100644","blob","abc")})
    def test_cli(self):
        events=manifest("pilot")["environments"][0]["events"]
        initial=next(e for e in events if e["op"]=="cli")
        self.assertIsNone(cli_expected("run",initial))
        self.assertIn("UNIX_TIMESTAMP",cli_query("run",initial))
        check_cli("1\tuuid\t+00:00\t+00:00\tUTC\n","run",initial,"uuid","+00:00")
        with self.assertRaises(ValueError):check_cli("1\tuuid\t+08:00\t+00:00\tUTC\n","run",initial,"uuid","+00:00")
    def test_cli_values(self):
        e=next(e for e in manifest("pilot")["environments"][0]["events"]
               if e["key"]=="J0G0-ts/CLI/O04/after-pay/+08:00")
        row=cli_expected("run",e)
        self.assertEqual(row[3],"2027-01-01 02:00:00.123455")
        check_cli("2\tuuid\t+08:00\t+00:00\tUTC\n"+"\t".join(row)+"\n","run",e,"uuid","+00:00")
    def test_timing(self):
        with tempfile.TemporaryDirectory() as d:
            t=Timing(Path(d),"test")
            with t.stage("success"):pass
            with self.assertRaises(ValueError):
                with t.stage("failure"):raise ValueError("expected")
            result=t.finish_core("FAIL")
            self.assertEqual([x["status"] for x in result["stages"]],["SUCCESS","FAIL"])
            self.assertTrue(all(x["durationNs"]>=0 and x["finishedAtUtc"] for x in result["stages"]))
            self.assertTrue(result["finishedAtUtc"])
    def test_runtime_requires_review(self):
        self.assertTrue(RUNTIME_ENABLED)
        from gate import check_review
        with self.assertRaises(ValueError):check_review(b"{}","pilot","a","b","c","d")

if __name__=="__main__":unittest.main()
