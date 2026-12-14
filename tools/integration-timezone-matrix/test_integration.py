import unittest
import json
from gate import check_review
from report import make_report
from history import INDEX
from model import canonical, manifest

class IntegrationTest(unittest.TestCase):
    def test_review_identity(self):
        r=dict(schemaVersion=1,experiment="EXP-14",decision="APPROVED_FOR_PILOT",
               reviewer="independent reviewer",reviewNotes="test fixture",
               testedHead="h",manifestSha256="m",historySha256="i",prepareSha256="p")
        self.assertEqual(check_review(canonical(r),"pilot","h","m","i","p"),r)
        with self.assertRaises(ValueError):check_review(canonical(r),"pilot","other","m","i","p")
        with self.assertRaises(ValueError):check_review(canonical(r),"matrix","h","m","i","p","x")
    def test_pilot_not_objective_acceptance(self):
        m=manifest("pilot");h=json.loads(INDEX.read_bytes())
        replay=dict(status="REPLAY_CANDIDATE_PASS",dimensions={x:"PASS" for x in ("Coverage","Correctness","Consistency","Evidence Valid")})
        fi=dict(status="FAULT_SUITE_PASS",originalUnchanged=True,originalSha256="sha",cases=[dict(status="PASS") for _ in range(10)])
        result,evidence,_=make_report("pilot",m,h,replay,fi,{"status":"OK"},"head","sha",{},"run")
        self.assertEqual(result["status"],"PILOT_CANDIDATE_PASS")
        self.assertTrue(all(x["status"]=="PENDING" for x in evidence["items"].values()))
        self.assertFalse(evidence["formalAcceptance"])
    def test_report_failure(self):
        result,evidence,_=make_report("matrix",manifest("pilot"),json.loads(INDEX.read_bytes()),{}, {}, {}, "head","sha",{},"run")
        self.assertEqual(result["status"],"FAIL")
        self.assertFalse(evidence["formalAcceptance"])

if __name__=="__main__":unittest.main()
