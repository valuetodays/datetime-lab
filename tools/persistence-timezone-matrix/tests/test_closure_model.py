import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import unittest
from closure_model import ROWS,POOL_KEYS,PROTOCOLS,batches,manifest,E,POLLUTED
from datetime import datetime,timezone

class ClosureModelTest(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(len(batches()),5)
        self.assertEqual(len(ROWS)*len(PROTOCOLS),8)
        self.assertEqual(len(POOL_KEYS),4)
        self.assertFalse(manifest()["formalAcceptance"])
    def test_explicit_jdbc_hint(self):
        self.assertEqual(ROWS["hint"][1],"DATE")
        self.assertEqual(ROWS["hint"][6],"TIMESTAMP")
        self.assertEqual(ROWS["exact"][3],"Handlers$CalendarInstant")
    def test_counter(self):
        self.assertEqual(manifest()["serverCounterDelta"],{"client":[0,0,0],"server":[8,8,8]})
    def test_pollution(self):
        self.assertEqual(int(datetime.fromisoformat(POLLUTED.replace("Z","+00:00")).timestamp()),E+18000)
        self.assertEqual(manifest()["pool"]["pollutedEpoch"],E+18000)
