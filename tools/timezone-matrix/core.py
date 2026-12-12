"""EXP-05 evidence parser and independent validator. Standard library only."""
import collections
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

CHECKS = ("executionComplete", "environmentValid", "testCoverageValid",
          "expectedValuesValid", "crossZoneConsistent", "controlsValid",
          "evidenceValid", "toolTestsValid", "reportGenerated")
DERIVED = {"evidence-hashes.json", "validation.json", "report.md"}
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
TAG = re.compile(r"^\[(A\d\d)\]\s+(RESULT|CONTROL)\s+([^=]+)=(.*)$")
OBS = re.compile(r"^\[(A0[1-7])\]\s+([^=]+?)\s*=(.*)$")
ENV = re.compile(r"^\[(?:ENV|EXP-04)\]")
TOTAL = re.compile(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)\s*$")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def file_hashes(root):
    result = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("symlink in archive: " + str(p))
        if p.is_file():
            name = p.relative_to(root).as_posix()
            if name not in DERIVED:
                result[name] = sha(p)
    return result


def seal(root):
    write_json(root / "evidence-hashes.json", file_hashes(root))


def check_hashes(root):
    expected = read_json(root / "evidence-hashes.json")
    return expected == file_hashes(root)


def parse(text):
    records = []
    env = []
    malformed = []
    for raw in text.splitlines():
        line = ANSI.sub("", raw).strip()
        m = TAG.fullmatch(line)
        if m:
            records.append((f"{m[1]} {m[2]} {m[3].strip()}", m[4].strip()))
        elif (m := OBS.fullmatch(line)) and not re.match(r"^\[A\d\d\]\s+(RESULT|CONTROL)\b", line):
            records.append((f"{m[1]} OBSERVE {m[2].strip()}", m[3].strip()))
        elif re.match(r"^\[A\d\d\]", line):
            malformed.append(line)
        elif ENV.match(line) or line.startswith("Java: "):
            env.append(line)
    return records, env, malformed


def method_counter(spec):
    return collections.Counter((cls, method) for cls, methods in spec["methods"].items() for method in methods)


def group_name(zone):
    return zone.replace("/", "-")


def issue(check, code, message, module=None, zone=None, **details):
    return dict(check=check, code=code, message=message, module=module, zone=zone, **details)


def validate_group(root, module, zone, spec, baseline):
    """Return actual observations, independently classified errors and diagnostics."""
    folder = root / module / group_name(zone)
    issues = []
    def fail(check, code, message, **details):
        issues.append(issue(check, code, message, module, zone, **details))

    result = {"module": module, "zone": zone, "status": "NOT_RUN", "records": [],
              "env": [], "issues": issues, "methods": [], "warnings": [],
              "counts": {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "xml": 0},
              "readable": False}
    try:
        execution = read_json(folder / "execution.json")
    except (OSError, ValueError) as e:
        fail("executionComplete", "MISSING_GROUP", str(e))
        return result
    result["execution"] = execution
    result["status"] = execution.get("status", "UNKNOWN")
    expected_args = ["clean", "test", "-D" + spec["parameter"] + "=" + zone]
    if (execution.get("module") != module or execution.get("zone") != zone
            or execution.get("args") != expected_args or not execution.get("command")
            or execution.get("status") != "COMPLETED" or execution.get("returncode") != 0
            or not execution.get("archived") or not execution.get("started") or not execution.get("ended")):
        fail("executionComplete", "PROCESS", "incorrect, failed or incomplete execution metadata")
    try:
        console = (folder / "console.log").read_bytes().decode("utf-8-sig", errors="strict")
        console = ANSI.sub("", console)
    except (OSError, UnicodeError) as e:
        fail("evidenceValid", "CONSOLE", str(e))
        return result
    records, env, malformed = parse(console)
    result["records"], result["env"] = records, env
    result["readable"] = True
    if malformed:
        fail("evidenceValid", "MALFORMED", "malformed experiment line", actual=malformed)
    totals = [tuple(map(int, m.groups())) for line in console.splitlines()
              if (m := TOTAL.search(line.strip()))]
    expected_total = sum(method_counter(spec).values())
    if totals != [(expected_total, 0, 0, 0)]:
        fail("testCoverageValid", "CONSOLE_TOTAL", "Maven summary does not match expected", actual=totals)
    if "BUILD SUCCESS" not in console or "BUILD FAILURE" in console or not re.search(r"---\s+clean:", console):
        fail("executionComplete", "BUILD", "missing successful clean/build evidence")
    # Full original warnings remain archived; only summary lines are reproduced.
    result["warnings"] = [l.strip() for l in console.splitlines()
                          if "[WARNING]" in l or l.startswith("WARNING:")][:100]
    reports = folder / "surefire-reports"
    xml_files = sorted(reports.glob("TEST-*.xml"))
    result["counts"]["xml"] = len(xml_files)
    xml_records, xml_env, methods = [], [], []
    suites = []
    for path in xml_files:
        try:
            tree = ET.parse(path).getroot()
            if tree.tag != "testsuite":
                raise ValueError("not a testsuite")
            suites.append(tree.attrib["name"])
            properties = tree.find("properties")
            if properties is None:
                raise ValueError("missing properties")
            prop_pairs = [(x.attrib["name"], x.attrib.get("value", "")) for x in properties.findall("property")]
            props = dict(prop_pairs)
            if len(props) != len(prop_pairs):
                raise ValueError("duplicate XML properties")
            for key, expected in {"user.timezone": zone, "lab.expectedTimeZone": zone,
                                  "java.runtime.version": baseline["java"],
                                  "os.name": baseline["os"]}.items():
                if props.get(key) != expected:
                    fail("environmentValid", "XML_ENV", f"{path.name}: {key}",
                         expected=expected, actual=props.get(key))
            cases = tree.findall("testcase")
            counts = {k: int(tree.attrib[k]) for k in ("tests", "failures", "errors", "skipped")}
            actual = {"tests": len(cases), "failures": sum(c.find("failure") is not None for c in cases),
                      "errors": sum(c.find("error") is not None for c in cases),
                      "skipped": sum(c.find("skipped") is not None for c in cases)}
            for key, n in actual.items():
                result["counts"][key] += n
            if counts != actual or any(actual[k] for k in ("failures", "errors", "skipped")):
                fail("testCoverageValid", "TEST_STATUS", path.name, expected=counts, actual=actual)
            for case in cases:
                cls, method = case.attrib["classname"], case.attrib["name"]
                if cls != tree.attrib["name"]:
                    fail("testCoverageValid", "SUITE_CLASS", path.name)
                methods.append((cls, method))
            for stdout in tree.iter("system-out"):
                rec, en, bad = parse(stdout.text or "")
                xml_records.extend(rec)
                xml_env.extend(en)
                if bad:
                    fail("evidenceValid", "XML_MALFORMED", path.name, actual=bad)
        except (OSError, ET.ParseError, ValueError, KeyError, TypeError) as e:
            fail("testCoverageValid", "XML", f"{path.name}: {e}")
    result["methods"] = methods
    if collections.Counter(suites) != collections.Counter(spec["methods"].keys()) or collections.Counter(methods) != method_counter(spec):
        fail("testCoverageValid", "METHODS", "missing, extra or duplicate class/method",
             missing=list((method_counter(spec) - collections.Counter(methods)).elements()),
             extra=list((collections.Counter(methods) - method_counter(spec)).elements()))
    if collections.Counter(records) != collections.Counter(xml_records) or collections.Counter(env) != collections.Counter(xml_env):
        fail("evidenceValid", "DUAL_SOURCE", "XML and console records differ")
    for dump in reports.glob("*.dump*"):
        try:
            lines = dump.read_bytes().decode("utf-8", errors="strict").splitlines()
            result["warnings"].extend(l.strip() for l in lines if l.strip())
        except UnicodeError:
            fail("evidenceValid", "DUMP_ENCODING", dump.name)
    expected_env = []
    if module == "java-lab":
        expected_env = [f"Java: {baseline['java']}, user.timezone: {zone}, JVM zone: {zone}, expected: {zone}",
                        f"[EXP-04] ENV jvmZone={zone} expectedZone={zone} java={baseline['java']} locale={baseline['locale']}"]
        expected_env += [f"[EXP-04] ENV tzdb.{z}={baseline['tzdb']}" for z in
                         ("Asia/Shanghai", "America/New_York", "Asia/Kolkata", "Asia/Kathmandu")]
    elif module == "spring-boot-lab":
        expected_env = [f"[ENV] java={baseline['java']}", f"[ENV] os={baseline['os']}",
                        f"[ENV] user.timezone={zone}", f"[ENV] actual={zone}, expected={zone}",
                        f"[ENV] locale={baseline['locale']}", f"[ENV] tzdb={baseline['tzdb']}",
                        "[ENV] TZ=null", f"[ENV] boot={baseline['boot']}", f"[ENV] spring={baseline['spring']}",
                        f"[ENV] jackson={baseline['jackson']}", f"[ENV] jackson-jsr310={baseline['jackson']}",
                        f"[ENV] contractMapperZone={baseline['mapperZone']}"]
    if collections.Counter(env) != collections.Counter(expected_env):
        fail("environmentValid", "ENV", "actual environment diagnostics differ", expected=expected_env, actual=env)
    validate_fields(records, spec, zone, fail)
    result["fieldCounts"] = dict(collections.Counter(k.split(" ", 2)[1] for k, _ in records))
    return result


def validate_fields(records, spec, zone, fail):
    values = collections.defaultdict(list)
    for key, val in records:
        values[key].append(val)
    for key in sorted(set(values) | set(spec["fields"])):
        rule = spec["fields"].get(key)
        actual = values.get(key, [])
        tag = key.split(" ", 2)[1]
        check = "controlsValid" if tag == "CONTROL" or key.startswith("A07 OBSERVE") else "expectedValuesValid"
        if key.startswith("A01 OBSERVE"):
            check = "environmentValid"
        # Explicit multiplicity is part of the fixed expectation, not a tolerance.
        # Ordinary fields remain exactly-once; registered task observations are
        # intentionally repeated by each independent registration capture.
        count = 0 if rule is None else rule.get("count", 1)
        if rule is None or len(actual) != count:
            fail(check, "FIELD_COUNT", key, expected=count, actual=actual)
            continue
        wanted = rule.get("byZone", {}).get(zone, rule.get("value"))
        if "pattern" in rule:
            wanted = rule["pattern"]
            ok = all(re.fullmatch(wanted, val) is not None for val in actual)
        else:
            ok = all(val == wanted for val in actual)
        if not ok:
            fail(check, "FIELD_VALUE", key, expected=wanted, actual=actual)



def validate_matrix(root, manifest, *, auxiliary=True):
    issues, groups = [], []
    checks = {k: None for k in CHECKS}
    def fail(check, code, message, **details):
        issues.append(issue(check, code, message, **details))
    try:
        if not check_hashes(root):
            fail("evidenceValid", "HASH", "archive file inventory/hash mismatch")
    except (OSError, ValueError) as e:
        fail("evidenceValid", "HASH", str(e))
    try:
        snapshot = read_json(root / "expectations.json")
        if snapshot != manifest:
            fail("evidenceValid", "MANIFEST", "archived expectations differ from trusted manifest")
        meta = read_json(root / "run.json")
        pairs = [(g["module"], g["zone"]) for g in meta["matrix"]]
        wanted = [(m, z) for m in manifest["modules"] for z in manifest["zones"]]
        if collections.Counter(pairs) != collections.Counter(wanted):
            fail("executionComplete", "MATRIX", "missing/extra/duplicate group metadata")
        if meta.get("schema") != 1 or not meta.get("started") or not meta.get("ended") or meta.get("error") or meta.get("afterError"):
            fail("evidenceValid", "METADATA", "invalid or incomplete run metadata")
        before = read_json(root / "environment" / "before.json")
        after = read_json(root / "environment" / "after.json")
        if (not re.fullmatch(r"[0-9a-f]{40}", before.get("head", "")) or before != after
                or before.get("head") != meta.get("head") or not before.get("clean")
                or not before.get("inputs")):
            fail("environmentValid", "GIT_STATE", "commit, worktree or inputs changed")
        for file, wanted_version in [("maven-version.txt", "Apache Maven " + manifest["baseline"]["maven"]),
                                     ("java-version.txt", manifest["baseline"]["java"])]:
            if wanted_version not in ANSI.sub("", (root / "environment" / file).read_text(encoding="utf-8")):
                fail("environmentValid", "VERSION", file)
    except (OSError, ValueError, KeyError, TypeError) as e:
        fail("evidenceValid", "METADATA", str(e))
    for module, spec in manifest["modules"].items():
        directory = root / module
        if directory.is_dir():
            actual_dirs = {p.name for p in directory.iterdir() if p.is_dir()}
            expected_dirs = {group_name(z) for z in manifest["zones"]}
            if actual_dirs - expected_dirs:
                fail("executionComplete", "EXTRA_GROUP", "unexpected group directory",
                     module=module, actual=sorted(actual_dirs - expected_dirs))
        for zone in manifest["zones"]:
            group = validate_group(root, module, zone, spec, manifest["baseline"])
            groups.append(group)
            issues.extend(group["issues"])
    for module in manifest["modules"]:
        module_groups = [g for g in groups if g["module"] == module]
        if not all(g["readable"] for g in module_groups):
            fail("crossZoneConsistent", "NOT_EVALUATED", "missing readable group", module=module)
            continue
        base = collections.Counter((k, v) for k, v in module_groups[0]["records"] if " RESULT " in k)
        for group in module_groups[1:]:
            actual = collections.Counter((k, v) for k, v in group["records"] if " RESULT " in k)
            if actual != base:
                fail("crossZoneConsistent", "CROSS_ZONE", "RESULT differs from first zone (comparison only)",
                     module=module, zone=group["zone"], missing=list((base-actual).elements()),
                     extra=list((actual-base).elements()))
    if auxiliary:
        try:
            selftest = read_json(root / "selftest.json")
            faults = read_json(root / "fault-tests.json")
            test_log = (root / "selftest.log").read_text(encoding="utf-8")
            observed = re.search(r"Ran (\d+) tests?", test_log)
            if (selftest.get("returncode") != 0 or selftest.get("tests") != 38
                    or not observed or int(observed[1]) != 38
                    or not re.search(r"^OK\s*$", test_log, re.MULTILINE)):
                fail("toolTestsValid", "SELFTEST", "tool unit tests failed/incomplete")
            required = {"N07", "N08", "N09", "N11", "N13"}
            if set(faults) != required or not all(v.get("passed") is True and v.get("actualStatus") == "FAIL" for v in faults.values()):
                fail("toolTestsValid", "FAULT_TESTS", "real archive fault tests failed/incomplete")
        except (OSError, ValueError, KeyError, TypeError) as e:
            fail("toolTestsValid", "SELFTEST", str(e))
    for check in CHECKS:
        if check in ("reportGenerated", "toolTestsValid") and (check == "reportGenerated" or not auxiliary):
            continue
        errors = [x for x in issues if x["check"] == check]
        if errors:
            checks[check] = None if all(x["code"] == "NOT_EVALUATED" for x in errors) else False
        else:
            checks[check] = True
    # Unreadable/missing evidence cannot establish positive checks.
    if not all(g["readable"] for g in groups):
        for k in ("expectedValuesValid", "controlsValid", "environmentValid", "testCoverageValid"):
            if checks[k] is True:
                checks[k] = None
    status = "PASS" if all(v is True for k,v in checks.items() if k != "reportGenerated" and (auxiliary or k != "toolTestsValid")) else "FAIL"
    return {"schema": 1, "status": status, "checks": checks, "issues": issues, "groups": groups,
            "counts": {"tests": sum(g["counts"]["tests"] for g in groups),
                       "xml": sum(g["counts"]["xml"] for g in groups),
                       "independentMethods": sum(len(method_counter(s)) for s in manifest["modules"].values()),
                       "result": sum(g.get("fieldCounts", {}).get("RESULT", 0) for g in groups)}}
