#!/usr/bin/env python3
"""EXP-06 runner: live MySQL CLI experiment and strict offline transcript verification."""
import sys
sys.dont_write_bytecode = True
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import traceback
import uuid

from core import ROOT, MANIFEST, need, load_spec
from scenario import Scenario, compose, FUNCTIONS
from transport import Live, Replay, redact

BASELINE = ROOT / "mysql-lab/environment-baseline.json"
TOOL = ROOT / "tools/mysql-timezone-matrix"
DERIVED = {"evidence-hashes.json", "validation.json", "report.md", "fault-injection.json"}


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8")


def snapshot():
    head = git("rev-parse", "HEAD").strip()
    full = git("status", "--porcelain=v1", "--untracked-files=all")
    status = [line for line in full.splitlines() if not line.startswith("?? local-reports/")]
    need(not status, "working tree is not clean: " + "\n".join(status))
    paths = git("ls-files", "-z", "--", "mysql-lab", "tools/mysql-timezone-matrix",
                "docs/experiments/EXP-06-mysql-native-time.md", "AGENTS.md", ".gitignore").split("\0")
    hashes = {}
    for rel in sorted(filter(None, paths)):
        path = ROOT / rel
        need(path.is_file() and not path.is_symlink(), f"invalid input file {rel}")
        hashes[rel] = sha(path)
    return {"head": head, "controlledStatus": status, "inputs": hashes, "fullStatus": full}


def comparable(snap):
    return {key: snap[key] for key in ("head", "controlledStatus", "inputs")}


def evidence_hashes(archive):
    result = {}
    for p in sorted(archive.rglob("*")):
        need(not p.is_symlink(), "symlinks are not allowed in evidence")
        if p.is_file() and p.relative_to(archive).as_posix() not in DERIVED:
            result[p.relative_to(archive).as_posix()] = sha(p)
    return result


def seal(archive):
    dump(archive / "evidence-hashes.json", evidence_hashes(archive))


def check_hashes(archive):
    mapping = read(archive / "evidence-hashes.json")
    need(type(mapping) is dict and bool(mapping) and evidence_hashes(archive) == mapping,
         "HASH: evidence contents or file set differ")
    return mapping


def selftest(log=None):
    proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(TOOL / "tests"), "-v"],
                          cwd=ROOT, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                          text=True, encoding="utf-8", capture_output=True)
    text = proc.stdout + proc.stderr
    if log:
        log.write_text(text, encoding="utf-8")
    print(text, end="", flush=True)
    count = re.search(r"Ran (\d+) tests? in ", text)
    need(proc.returncode == 0 and count and int(count.group(1)) > 0 and
         re.search(r"^OK$", text, re.M), "tool self-tests failed")
    return int(count.group(1))


def verify_archive(archive):
    try:
        mapping = check_hashes(archive)
        meta = read(archive / "run.json")
        need(meta["schema"] == 1 and meta["experiment"] == "EXP-06", "archive schema mismatch")
        need(meta["execution"] == "COMPLETE", "execution incomplete: " + str(meta.get("error")))
        need(comparable(meta["before"]) == comparable(meta["after"]) == comparable(snapshot()),
             "Git HEAD/input hash mismatch")
        need(sha(archive / "manifest.json") == sha(MANIFEST), "archived manifest differs from trusted input")
        need(sha(archive / "environment-baseline.json") == sha(BASELINE), "archived baseline differs")
        log = (archive / "selftest.log").read_text(encoding="utf-8")
        match = re.search(r"Ran (\d+) tests? in ", log)
        need(match and int(match.group(1)) == meta["selftests"] > 0 and re.search(r"^OK$", log, re.M),
             "invalid self-test evidence")
        replay = Replay(archive / "transcript.jsonl")
        report = Scenario(replay, load_spec(), read(BASELINE)).execute()
        replay.finish()
        return {"status": "PASS" if not report["issues"] else "FAIL",
                "evidenceValid": True, **report, "evidenceFiles": len(mapping), "selftests": meta["selftests"]}
    except Exception as exc:
        return {"status": "FAIL", "evidenceValid": False, "coverage": False,
                "correctness": False, "consistency": None, "issues": [str(exc)]}


def mutate(archive, kind):
    path = archive / "transcript.jsonl"
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    changed = 0
    sql = "SELECT @@session.time_zone, @@global.time_zone, " + FUNCTIONS
    for event in events:
        if event.get("op") != "sql" or not event.get("name", "").startswith("m") or event.get("sql") != sql:
            continue
        lines = event["raw"].splitlines(keepends=True)
        if len(lines) != 2:
            continue
        parts = lines[0].rstrip("\r\n").split("\t")
        if len(parts) != 7 or parts[3] != "2026-12-31 17:30:00":
            continue
        parts[2 if kind == "CONTROL" else 3] = "2026-12-31 17:30:01"
        lines[0] = "\t".join(parts) + "\n"
        event["raw"] = "".join(lines)
        changed += 1
        if kind != "ALL_RESULT":
            break
    need(changed == (72 if kind == "ALL_RESULT" else 1), f"fault target count {kind}: {changed}")
    with path.open("w", encoding="utf-8") as f:
        for event in events:
            f.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")
    if kind != "HASH":
        seal(archive)


def faults(archive):
    results = {}
    for kind in ("SINGLE_RESULT", "ALL_RESULT", "CONTROL", "HASH"):
        with tempfile.TemporaryDirectory(prefix="exp06-fault-") as tmp:
            dst = Path(tmp) / "archive"
            shutil.copytree(archive, dst)
            mutate(dst, kind)
            actual = verify_archive(dst)
            passed = actual["status"] == "FAIL"
            if kind == "HASH":
                passed = passed and not actual["evidenceValid"] and any("HASH:" in x for x in actual["issues"])
            else:
                passed = passed and actual["evidenceValid"] and actual["coverage"] and not actual["correctness"]
                passed = passed and actual["consistency"] == (kind != "SINGLE_RESULT")
            results[kind] = {"passed": passed, "actual": actual}
    return results


def full_verify(archive):
    before = check_hashes(archive)
    report = verify_archive(archive)
    injections = {}
    if report["status"] == "PASS":
        injections = faults(archive)
        report["faults"] = {name: item["passed"] for name, item in injections.items()}
        if not all(report["faults"].values()):
            report["status"] = "FAIL"
            report["issues"].append("fault-injection verification failed")
    need(check_hashes(archive) == before, "original evidence changed during replay")
    return report, injections


def cleanup(instances, path):
    results = {}
    for instance in sorted(instances):
        name = "datetime-lab-" + instance
        try:
            identity = subprocess.check_output(
                ["docker", "inspect", "--format", '{{.Id}} {{index .Config.Labels "com.docker.compose.project"}}', name],
                cwd=ROOT, text=True).strip().split()
            need(identity == [instances[instance], name], "cleanup container identity/ownership mismatch")
            volume_label = subprocess.check_output(
                ["docker", "volume", "inspect", "--format", '{{index .Labels "com.docker.compose.project"}}', name + "-data"],
                cwd=ROOT, text=True).strip()
            need(volume_label == name, "cleanup volume ownership mismatch")
            p = subprocess.run(compose(instance, "down", "-v"), cwd=ROOT, text=True, capture_output=True, timeout=120)
            results[instance] = {"rc": p.returncode, "stdout": redact(p.stdout), "stderr": redact(p.stderr)}
        except Exception as exc:
            results[instance] = {"rc": 1, "error": str(exc)}
    dump(path, results)
    return all(r["rc"] == 0 for r in results.values())


def run():
    ident = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    archive = ROOT / "local-reports/EXP-06" / ident
    archive.mkdir(parents=True, exist_ok=False)
    meta = {"schema": 1, "experiment": "EXP-06", "runId": ident, "execution": "INCOMPLETE",
            "startedUtc": datetime.now(timezone.utc).isoformat()}
    driver = None
    live_report = None
    try:
        need(sys.platform.startswith("linux"), "EXP-06 runner requires the Linux VM")
        need(not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),
             "external Docker endpoint override is not allowed")
        meta["before"] = snapshot()
        shutil.copyfile(MANIFEST, archive / "manifest.json")
        shutil.copyfile(BASELINE, archive / "environment-baseline.json")
        meta["selftests"] = selftest(archive / "selftest.log")
        driver = Live(archive / "transcript.jsonl")
        live_report = Scenario(driver, load_spec(), read(BASELINE)).execute()
        driver.finish()
        meta["after"] = snapshot()
        need(comparable(meta["before"]) == comparable(meta["after"]), "working tree changed during execution")
        meta["execution"] = "COMPLETE"
    except Exception as exc:
        meta["error"] = redact(str(exc))
        (archive / "execution-error.txt").write_text(redact(traceback.format_exc()), encoding="utf-8")
        if driver is not None and not driver.log.closed:
            driver.finish()
    meta["endedUtc"] = datetime.now(timezone.utc).isoformat()
    dump(archive / "run.json", meta)
    seal(archive)
    try:
        report, injections = full_verify(archive)
        if live_report is not None:
            need(all(report.get(k) == live_report[k] for k in
                     ("coverage", "correctness", "consistency", "count", "controls")),
                 "live and replay reports disagree")
    except Exception as exc:
        report, injections = {"status": "FAIL", "issues": [str(exc)], "evidenceValid": False}, {}
    if meta["execution"] != "COMPLETE" and (driver is None or not driver.created):
        report["status"] = "BLOCKED"
    dump(archive / "validation.json", report)
    dump(archive / "fault-injection.json", injections)
    (archive / "report.md").write_text("# EXP-06 automatic report\n\n" + f"Status: {report['status']}\n\n" +
        "This is automatic evidence, not the final RPT-06.\n\n" +
        "\n".join(f"- {k}: {v}" for k, v in report.items()) + "\n", encoding="utf-8")
    zip_path = Path(shutil.make_archive(str(archive), "zip", root_dir=archive))
    print(f"\n{report['status']} archive: {archive}\nZIP: {zip_path}\nSHA-256: {sha(zip_path)}", flush=True)
    if report["status"] == "PASS":
        need(driver is not None, "missing live ownership")
        need(set(driver.owned) == driver.created, "missing owned resource identity")
        ok = cleanup(driver.owned, archive.with_name(ident + "-cleanup.json"))
        print("Cleanup:", "OK" if ok else "FAILED; review cleanup JSON", flush=True)
        return 0 if ok else 2
    print("Failed/incomplete experiment resources are retained for diagnosis.", flush=True)
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("selftest")
    verify = sub.add_parser("verify")
    verify.add_argument("archive", type=Path)
    args = parser.parse_args()
    if args.action == "selftest":
        selftest()
        return 0
    if args.action == "verify":
        try:
            report, _ = full_verify(args.archive.resolve())
        except Exception as exc:
            report = {"status": "FAIL", "issues": [str(exc)]}
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["status"] == "PASS" else 1
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
