import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import unittest
from supplement_model import *

class SupplementModelTest(unittest.TestCase):
    def test_counts(self):
        b=batches()
        self.assertEqual(len(b),18)
        self.assertEqual(sum(len(expected_rows(x)) for x in b),215)
        self.assertEqual(sum(len(expected_rows(x)) for x in b if x["mode"]=="configs"),108)
    def test_calendar(self):
        self.assertEqual(cal_epoch("UTC","T1"),1798738200)
        self.assertEqual(cal_epoch("Asia/Shanghai","T1"),1798709400)
        self.assertEqual(cal_epoch("America/New_York","T1"),1798756200)
        self.assertEqual(cal_epoch("America/New_York","T2"),1782941400)
        self.assertEqual(cal_epoch("Europe/London","T2"),1782923400)
        self.assertEqual(cal_epoch("Asia/Kolkata","T1"),1798718400)
    def test_same_table(self):
        b=next(x for x in batches() if x["mode"]=="audit")
        p=b["prefix"];self.assertEqual(expected_rows(b),{p+"-omit":1798738260,p+"-fill":1798738200,p+"-null":None})
    def test_dual(self):
        for b in batches():
            if b["mode"]=="dual":self.assertEqual(set(expected_rows(b).values()),{1798738200})
    def test_registry(self):
        self.assertEqual(len(manifest()["registry"]),4)
        self.assertFalse(manifest()["formalAcceptance"])
    def test_keys(self):
        keys=[k for b in batches() for k in expected_rows(b)]
        self.assertEqual(len(keys),len(set(keys)))
