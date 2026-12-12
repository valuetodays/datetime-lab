"""EXP-05 tool tests. All data are synthetic; no Maven, Git or Java required."""
import copy
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import (parse, read_json, write_json, seal, validate_matrix, validate_group, group_name)
from run import execute_group, write_report, verify
from core import validate_fields

ZONES = ["UTC", "Asia/Shanghai", "America/New_York", "Europe/London", "Asia/Kolkata"]
BASELINE = {"java": "25.0.2+10-LTS", "maven": "3.9.11", "os": "Windows 11"}
SPEC = {"parameter": "user.timezone", "methods": {"lab.Test": ["one", "two"]}, "fields": {
    "A25 RESULT atYear": {"value": "2027"},
    "A25 CONTROL utcYear": {"value": "2026"},
    "A23 CONTROL defaultDate": {"byZone": {z: "2027-01-02" if z == "Asia/Shanghai" else "2027-01-01" for z in ZONES}},
    "A15 CONTROL liveElapsedNanos": {"pattern": r"\d+"},
}}
MANIFEST = {"schema": 1, "zones": ZONES, "baseline": BASELINE, "modules": {
    "module-a": SPEC, "module-b": {**SPEC, "parameter": "lab.timezone"},
}}
MODULE = "module-a"
ZONE = "UTC"


def fixture(root):
    write_json(root / "expectations.json", MANIFEST)
    state = {"head": "a"*40, "clean": True, "status": [], "inputs": {"sample": "b"*64}}
    for name in ("before", "after"):
        write_json(root / "environment" / (name + ".json"), state)
    (root / "environment" / "maven-version.txt").write_text("Apache Maven 3.9.11", encoding="utf-8")
    (root / "environment" / "java-version.txt").write_text(BASELINE["java"], encoding="utf-8")
    matrix = []
    for mod, spec in MANIFEST["modules"].items():
        for zone in ZONES:
            matrix.append({"module": mod, "zone": zone})
            folder = root / mod / group_name(zone)
            (folder / "surefire-reports").mkdir(parents=True)
            args = ["clean", "test", "-D" + spec["parameter"] + "=" + zone]
            write_json(folder / "execution.json", dict(module=mod, zone=zone, args=args,
                command=["mvn", *args], started="start", ended="end", status="COMPLETED",
                returncode=0, archived=True))
            records = "\n".join(["[A25] RESULT atYear=2027", "[A25] CONTROL utcYear=2026",
                    "[A23] CONTROL defaultDate=" + SPEC["fields"]["A23 CONTROL defaultDate"]["byZone"][zone],
                    "[A15] CONTROL liveElapsedNanos=1000"]) + "\n"
            (folder / "console.log").write_text("[INFO] --- clean:3.2.0:clean ---\n" + records +
                "[INFO] Tests run: 2, Failures: 0, Errors: 0, Skipped: 0\n[INFO] BUILD SUCCESS\n", encoding="utf-8")
            suite = ET.Element("testsuite", name="lab.Test", tests="2", failures="0", errors="0", skipped="0")
            props = ET.SubElement(suite, "properties")
            for k,v in {"user.timezone": zone, "lab.expectedTimeZone": zone,
                        "java.runtime.version": BASELINE["java"], "os.name": BASELINE["os"]}.items():
                ET.SubElement(props, "property", name=k, value=v)
            case = ET.SubElement(suite, "testcase", classname="lab.Test", name="one")
            ET.SubElement(case, "system-out").text = records
            ET.SubElement(suite, "testcase", classname="lab.Test", name="two")
            ET.ElementTree(suite).write(folder / "surefire-reports" / "TEST-lab.Test.xml", encoding="utf-8")
    write_json(root / "run.json", dict(schema=1, started="start", ended="end", head=state["head"], matrix=matrix))
    seal(root)


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        fixture(self.root)
        self.folder = self.root / MODULE / ZONE
        self.xml = self.folder / "surefire-reports" / "TEST-lab.Test.xml"

    def result(self, reseal=True):
        if reseal:
            seal(self.root)
        return validate_matrix(self.root, MANIFEST, auxiliary=False)

    def reject(self, code, reseal=True):
        result = self.result(reseal)
        self.assertEqual("FAIL", result["status"])
        self.assertIn(code, {i["code"] for i in result["issues"]})
        return result

    def update_json(self, path, **updates):
        data = read_json(path)
        data.update(updates)
        write_json(path, data)

    def edit_xml(self, fn):
        tree = ET.parse(self.xml)
        fn(tree.getroot())
        tree.write(self.xml, encoding="utf-8")

    def replace(self, before, after, *, folder=None, both=True):
        folder = folder or self.folder
        for path in [folder / "console.log"] + (list((folder / "surefire-reports").glob("TEST-*.xml")) if both else []):
            text = path.read_text(encoding="utf-8")
            self.assertIn(before, text)
            path.write_text(text.replace(before, after), encoding="utf-8")

    def test_positive(self):
        r = self.result()
        self.assertEqual("PASS", r["status"])
        self.assertEqual(20, r["counts"]["tests"])
        self.assertEqual(10, r["counts"]["xml"])

    def test_n01_process_nonzero(self):
        self.update_json(self.folder / "execution.json", returncode=1)
        self.reject("PROCESS")

    def test_n02_missing_group(self):
        (self.folder / "execution.json").unlink()
        self.reject("MISSING_GROUP")

    def test_n02_missing_module_metadata(self):
        p = self.root / "run.json"
        data = read_json(p)
        data["matrix"] = [x for x in data["matrix"] if x["module"] == MODULE]
        write_json(p, data)
        self.reject("MATRIX")

    def test_n02_duplicate_group(self):
        p = self.root / "run.json"
        data = read_json(p)
        data["matrix"].append(data["matrix"][0])
        write_json(p, data)
        self.reject("MATRIX")

    def test_n03_wrong_zone(self):
        self.edit_xml(lambda r: r.find("properties/property[@name='user.timezone']").set("value", "Asia/Shanghai"))
        self.reject("XML_ENV")

    def test_n04_missing_method(self):
        self.edit_xml(lambda r: r.remove(r.findall("testcase")[1]))
        self.reject("METHODS")

    def test_n04_duplicate_method(self):
        self.edit_xml(lambda r: r.findall("testcase")[1].set("name", "one"))
        self.reject("METHODS")

    def test_n04_wrong_xml_count(self):
        self.edit_xml(lambda r: r.set("tests", "3"))
        self.reject("TEST_STATUS")

    def test_n05_failure_error_skip(self):
        for node, attr in (("failure", "failures"), ("error", "errors"), ("skipped", "skipped")):
            with self.subTest(node=node):
                original = self.xml.read_bytes()
                try:
                    def mutate(r):
                        ET.SubElement(r.find("testcase"), node)
                        r.set(attr, "1")
                    self.edit_xml(mutate)
                    self.reject("TEST_STATUS")
                finally:
                    self.xml.write_bytes(original)

    def test_n05_invalid_xml(self):
        self.xml.write_text("<invalid", encoding="utf-8")
        self.reject("XML")

    def test_n05_missing_xml(self):
        self.xml.unlink()
        self.reject("METHODS")

    def test_n06_missing_key(self):
        self.replace("[A25] RESULT atYear=2027", "removed")
        self.reject("FIELD_COUNT")

    def test_n06_extra_key(self):
        self.replace("[A25] RESULT atYear=2027", "[A25] RESULT atYear=2027\n[A25] RESULT unexpected=1")
        self.reject("FIELD_COUNT")

    def test_n06_duplicate_key(self):
        self.replace("[A25] RESULT atYear=2027", "[A25] RESULT atYear=2027\n[A25] RESULT atYear=2027")
        self.reject("FIELD_COUNT")

    def test_n06_declared_control_multiplicity(self):
        spec = {"fields": {"A21 CONTROL registration.expression":
                            {"value": "0 0 9 * * *", "count": 6}}}
        records = [("A21 CONTROL registration.expression", "0 0 9 * * *")] * 6
        errors = []
        validate_fields(records, spec, ZONE, lambda *a, **kw: errors.append((a, kw)))
        self.assertEqual([], errors)

    def test_n06_declared_control_missing_occurrence(self):
        spec = {"fields": {"A21 CONTROL registration.expression":
                            {"value": "0 0 9 * * *", "count": 6}}}
        records = [("A21 CONTROL registration.expression", "0 0 9 * * *")] * 5
        errors = []
        validate_fields(records, spec, ZONE, lambda *a, **kw: errors.append((a, kw)))
        self.assertEqual("FIELD_COUNT", errors[0][0][1])
        self.assertEqual(6, errors[0][1]["expected"])

    def test_n06_declared_control_extra_occurrence(self):
        spec = {"fields": {"A21 CONTROL registration.expression":
                            {"value": "0 0 9 * * *", "count": 6}}}
        records = [("A21 CONTROL registration.expression", "0 0 9 * * *")] * 7
        errors = []
        validate_fields(records, spec, ZONE, lambda *a, **kw: errors.append((a, kw)))
        self.assertEqual("FIELD_COUNT", errors[0][0][1])

    def test_n09_declared_control_wrong_value(self):
        spec = {"fields": {"A21 CONTROL registration.expression":
                            {"value": "0 0 9 * * *", "count": 6}}}
        records = [("A21 CONTROL registration.expression", "0 0 9 * * *")] * 5
        records.append(("A21 CONTROL registration.expression", "0 0 8 * * *"))
        errors = []
        validate_fields(records, spec, ZONE, lambda *a, **kw: errors.append((a, kw)))
        self.assertEqual("FIELD_VALUE", errors[0][0][1])
        self.assertEqual("controlsValid", errors[0][0][0])

    def test_n07_one_wrong(self):
        self.replace("[A25] RESULT atYear=2027", "[A25] RESULT atYear=2026")
        r = self.reject("FIELD_VALUE")
        self.assertIs(r["checks"]["expectedValuesValid"], False)
        self.assertIs(r["checks"]["crossZoneConsistent"], False)

    def test_n08_all_same_wrong(self):
        for z in ZONES:
            self.replace("[A25] RESULT atYear=2027", "[A25] RESULT atYear=2026",
                         folder=self.root / MODULE / group_name(z))
        r = self.reject("FIELD_VALUE")
        self.assertIs(r["checks"]["expectedValuesValid"], False)
        self.assertIs(r["checks"]["crossZoneConsistent"], True)

    def test_n09_missing_control(self):
        self.replace("[A25] CONTROL utcYear=2026", "removed")
        self.assertIs(self.reject("FIELD_COUNT")["checks"]["controlsValid"], False)

    def test_n09_wrong_control(self):
        self.replace("[A25] CONTROL utcYear=2026", "[A25] CONTROL utcYear=2027")
        self.assertIs(self.reject("FIELD_VALUE")["checks"]["controlsValid"], False)

    def test_n09_flattened_control(self):
        self.replace("defaultDate=2027-01-02", "defaultDate=2027-01-01",
                     folder=self.root / MODULE / "Asia-Shanghai")
        self.assertIs(self.reject("FIELD_VALUE")["checks"]["controlsValid"], False)

    def test_n10_dynamic_allowed(self):
        self.replace("liveElapsedNanos=1000", "liveElapsedNanos=123456")
        self.assertEqual("PASS", self.result()["status"])

    def test_n10_negative_elapsed_rejected(self):
        self.replace("liveElapsedNanos=1000", "liveElapsedNanos=-1")
        self.reject("FIELD_VALUE")

    def test_n11_disagreeing_sources(self):
        self.replace("atYear=2027", "atYear=2026", both=False)
        self.reject("DUAL_SOURCE")

    def test_n12_changed_commit(self):
        self.update_json(self.root / "environment" / "after.json", head="c"*40)
        self.reject("GIT_STATE")

    def test_n12_dirty_worktree(self):
        for name in ("before", "after"):
            self.update_json(self.root / "environment" / (name + ".json"), clean=False)
        self.reject("GIT_STATE")

    def test_n12_wrong_version(self):
        (self.root / "environment" / "java-version.txt").write_text("21", encoding="utf-8")
        self.reject("VERSION")

    def test_n13_hash_changed(self):
        self.replace("atYear=2027", "atYear=2026")
        self.reject("HASH", reseal=False)

    def test_n13_missing_metadata(self):
        (self.root / "run.json").unlink()
        self.reject("METADATA")

    def test_n14_order_irrelevant(self):
        self.replace("[A25] RESULT atYear=2027\n[A25] CONTROL utcYear=2026",
                     "[A25] CONTROL utcYear=2026\n[A25] RESULT atYear=2027")
        self.assertEqual("PASS", self.result()["status"])

    def test_n15_interrupted(self):
        self.update_json(self.folder / "execution.json", status="INTERRUPTED", returncode=None)
        self.reject("PROCESS")


class RunnerAndReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.archive = self.root / "archive"
        self.archive.mkdir()
        (self.root / MODULE).mkdir()

    def test_n01_start_failure(self):
        info = execute_group(self.archive, self.root, MODULE, ZONE, SPEC, "mvn",
                             invoke=Mock(side_effect=OSError("missing")))
        self.assertEqual("FAILED", info["status"])
        self.assertIsNone(info["returncode"])
        self.assertTrue((self.archive / MODULE / ZONE / "console.log").is_file())

    def test_n13_archive_failure(self):
        target = self.root / MODULE / "target" / "surefire-reports"
        def invoke(*args, **kwargs):
            target.mkdir(parents=True)
            return SimpleNamespace(returncode=0)
        with patch("run.shutil.copytree", side_effect=OSError("disk full")):
            info = execute_group(self.archive, self.root, MODULE, ZONE, SPEC, "mvn", invoke=invoke)
        self.assertFalse(info["archived"])
        self.assertEqual("FAILED", info["status"])
        self.assertIn("archiveError", info)

    def test_n15_report_write_failure(self):
        result = dict(status="PASS", checks={"reportGenerated": None}, groups=[], counts={}, issues=[])
        rc = write_report(self.archive, result, writer=Mock(side_effect=OSError("disk full")))
        self.assertEqual(2, rc)
        self.assertEqual("FAIL", result["status"])
        self.assertFalse((self.archive / "validation.json").exists())

    def test_report_and_verify_are_nonmutating(self):
        fixture(self.archive)
        result = validate_matrix(self.archive, MANIFEST, auxiliary=False)
        # The synthetic fixture deliberately does not claim auxiliary tests passed.
        self.assertEqual(1, write_report(self.archive, result))
        before = {p.relative_to(self.archive): p.read_bytes() for p in self.archive.rglob("*") if p.is_file()}
        self.assertEqual(1, verify(self.archive, MANIFEST))
        after = {p.relative_to(self.archive): p.read_bytes() for p in self.archive.rglob("*") if p.is_file()}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
