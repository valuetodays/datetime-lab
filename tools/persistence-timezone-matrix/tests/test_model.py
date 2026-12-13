import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from model import *
import unittest

class ModelTest(unittest.TestCase):
    def test_counts(self):
        c=generate();self.assertEqual(len(c),4842);self.assertEqual(len({a.key for a in c}),4842)
        self.assertEqual(Counter((a.group,a.op) for a in c),{("G09","W"):756,("G09","R"):3006,("G04","W"):180,("G04","R"):900})
    def test_reader_rows(self):
        c=generate();w={a.row:a for a in c if a.op=="W"}
        for a in c:
            if a.op=="R":self.assertEqual((a.global_,a.path,a.sample),(w[a.row].global_,w[a.row].path,w[a.row].sample))
    def test_environments(self):
        c=generate()
        self.assertEqual({(a.jvm,a.global_) for a in c if a.op=="W" and a.contract=="K3"},set((j,g) for j in JVM for g in GLOBALS))
    def test_epoch(self):
        self.assertEqual(seconds(dt("T1")),1798738200);self.assertEqual(seconds(dt("T2")),1782927000)
    def test_stored(self):
        self.assertEqual(stored("W01","T1","+08:00"),"2027-01-01 01:30:00.000000")
        self.assertEqual(stored("W06","T1"),"2027-01-01 01:30:00.000000")
        self.assertEqual(stored("H03","T1"),"2026-12-31 17:30:00.000000")
        self.assertEqual(stored("H05","T1"),"1798738200000000")
    def test_semantic(self):
        self.assertEqual(semantic("W08","T1"),"01:30:00.000000000")
        self.assertEqual(semantic("W07","T1"),"2027-01-01")
        self.assertEqual(semantic("W09","T1"),"1798738200000")
    def test_zones(self):
        self.assertTrue(zone_match("GMT+08:00","+08:00"))
        self.assertFalse(zone_match("America/New_York","-05:00"))
        self.assertEqual(offsets("America/New_York"),(-18000,-14400))
        self.assertEqual(offsets("Europe/London"),(0,3600))
    def test_scope(self):
        self.assertFalse(manifest()["formalAcceptance"])
        self.assertEqual(len(manifest()["pool"]),15)
if __name__=="__main__":unittest.main()
