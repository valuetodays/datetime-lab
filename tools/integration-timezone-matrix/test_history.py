import unittest
import json
from model import canonical
from history import INDEX,validate_index,continuity_diff

class HistoryTest(unittest.TestCase):
    def test_reference_scope(self):
        h=validate_index(INDEX.read_bytes())
        self.assertEqual(len(h["reports"]),9)
        self.assertEqual(sum(len(r["archives"]) for r in h["reports"]),12)
        self.assertEqual(sum(len(r["acceptedItems"]) for r in h["reports"]),76)
        self.assertEqual(h["continuity"]["acB01"],"PENDING_COMPOSITE_REVIEW")
    def test_no_false_raw_reverify(self):
        h=json.loads(INDEX.read_bytes())
        h["reports"][0]["rawEvidenceStatus"]="RAW_EVIDENCE_REVERIFIED"
        with self.assertRaises(ValueError):validate_index(canonical(h))
    def test_missing_report(self):
        h=json.loads(INDEX.read_bytes());h["reports"].pop()
        with self.assertRaises(ValueError):validate_index(canonical(h))
    def test_protected_source(self):
        a={"java-lab/pom.xml":("100644","a"),"tools/timezone-matrix/README.md":("100644","b")}
        b=dict(a);b["tools/timezone-matrix/README.md"]=("100644","c")
        self.assertTrue(continuity_diff(a,b,"tools/timezone-matrix/README.md")["sourceContinuous"])
        b["java-lab/pom.xml"]=("100644","x")
        self.assertFalse(continuity_diff(a,b,"tools/timezone-matrix/README.md")["sourceContinuous"])
        del b["tools/timezone-matrix/README.md"]
        self.assertFalse(continuity_diff(a,b,"tools/timezone-matrix/README.md")["sourceContinuous"])

if __name__=="__main__":unittest.main()
