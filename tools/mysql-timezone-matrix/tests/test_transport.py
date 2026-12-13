import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import LabError
from transport import Session, decode_sql, Replay
from scenario import Scenario
import json
from run import seal, check_hashes


class FakeDriver:
    def __init__(self, rows):
        self.rows = iter(rows)
    def open(self, name, args):
        pass
    def sql(self, name, sql, seq):
        return {"raw": next(self.rows), "before": 1, "after": 2}
    def close(self, name):
        pass


class TransportTest(unittest.TestCase):
    def test_expected_error_and_same_connection(self):
        s = Session(FakeDriver(["ERROR 1227 (42000) at line 1: denied\n__EXP06_END__:1:9\n",
                                "+00:00\n__EXP06_END__:2:9\n"]), "test", "m01", "lab_app_a")
        s.exec("SET GLOBAL time_zone='+08:00'", error=(1227, "42000"))
        self.assertEqual(s.row("SELECT @@session.time_zone")[0], ["+00:00"])

    def test_unexpected_error(self):
        s = Session(FakeDriver(["ERROR 1298 (HY000): invalid\n__EXP06_END__:1:9\n"]), "test", "m01", "lab_app_a")
        with self.assertRaises(LabError):
            s.exec("SET GLOBAL time_zone='+08:00'", error=(1227, "42000"))

    def test_connection_change(self):
        s = Session(FakeDriver(["1\n__EXP06_END__:1:9\n", "1\n__EXP06_END__:2:10\n"]), "test", "m01", "lab_app_a")
        s.row("SELECT 1")
        with self.assertRaises(LabError):
            s.row("SELECT 1")

    def test_missing_marker(self):
        with self.assertRaises(LabError):
            decode_sql({"raw": "1\n"}, 1)

    def test_wrong_marker_sequence(self):
        with self.assertRaises(LabError):
            decode_sql({"raw": "1\n__EXP06_END__:2:9\n"}, 1)

    def test_hash_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "transcript.jsonl").write_text("original")
            seal(root)
            check_hashes(root)
            (root / "transcript.jsonl").write_text("changed")
            with self.assertRaises(LabError):
                check_hashes(root)

    def test_hash_missing_and_extra(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "original").write_text("original")
            seal(root)
            (root / "extra").write_text("extra")
            with self.assertRaises(LabError):
                check_hashes(root)
            (root / "extra").unlink()
            (root / "original").unlink()
            with self.assertRaises(LabError):
                check_hashes(root)

    def test_replay_wrong_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "transcript.jsonl"
            path.write_text(json.dumps({"op": "open", "name": "A", "args": []}) + "\n")
            replay = Replay(path)
            with self.assertRaises(LabError):
                replay.open("B", [])

    def test_replay_incomplete_and_trailing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "transcript.jsonl"
            path.write_text("")
            replay = Replay(path)
            with self.assertRaises(LabError):
                replay.command(["docker", "--version"])
            path.write_text(json.dumps({"op": "close", "name": "A"}) + "\n")
            with self.assertRaises(LabError):
                Replay(path).finish()

    def test_grant_exact_privileges(self):
        class FakeApp:
            user = "lab_app_a"
            def query(self, sql):
                return self.rows, {}, []
        app = FakeApp()
        suffix = " TO " + chr(96) + "lab_app_a" + chr(96) + "@" + chr(96) + "localhost" + chr(96)
        app.rows = ["GRANT USAGE ON *.*" + suffix,
                    "GRANT SELECT, INSERT, UPDATE, DELETE ON " + chr(96) + "datetime_lab" + chr(96) + ".*" + suffix]
        scenario = Scenario(None, {}, {})
        scenario.grants(app)
        app.rows[1] = "GRANT ALL PRIVILEGES ON *.*" + suffix
        with self.assertRaises(LabError):
            scenario.grants(app)
