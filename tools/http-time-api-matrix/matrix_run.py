#!/usr/bin/env python3
"""EXP-12 full matrix. Reuses the proven pilot lifecycle; one local disposable m01."""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError

from model import JVM_ZONES, MYSQL_GLOBAL_ZONES, expected_physical_row, expected_http_response, validate_manifest
from run import sha256_file

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
NAME = "datetime-lab-m01"
VOLUME = NAME + "-data"
NETWORK = NAME + "_default"
IMAGE = "mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364"
COMPOSE = ["docker", "compose", "-f", str(ROOT / "mysql-lab/environments/m01/docker-compose.yml")]
ROOT_PASSWORD = "lab-root-test-only"
FIELDS = ("order_id", "created_at", "expired_at", "paid_at", "settlement_date", "business_time_zone")
DRIVER_SHA = "cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e"
MANIFEST_SHA = "82ca16da27f3db3cf27706d61adab781f6a63b597df14ccbd5065e31dabce868"


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def port_free(port):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))


def main():
    if sys.argv[1:] != ["matrix"]:
        print("Usage: python3 tools/http-time-api-matrix/matrix_run.py matrix")
        return 2
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)
    out = ROOT / "local-reports/EXP-12" / ("matrix-" + run_id)
    out.mkdir(parents=True, exist_ok=False)
    logfile = out / "commands.log"
    httpfile = out / "http.jsonl"
    cli_file = out / "cli.jsonl"
    process_file = out / "processes.jsonl"
    JVM = GLOBAL = None
    appfile = None
    secret = secrets.token_hex(24)
    owned = {}
    process = None
    started = False
    status = "MATRIX_FAIL"
    error = None
    cleanup = {"status": "NOT_ATTEMPTED"}
    counts = {"orders": 0, "positiveHttp": 0, "negativeHttp": 0, "postPaymentCliRows": 0}
    env = dict(os.environ, EXP10_PASSWORD=secret, PYTHONDONTWRITEBYTECODE="1")

    def redact(s):
        return s.replace(ROOT_PASSWORD, "<LAB_ROOT_PASSWORD>").replace(secret, "<LAB_APP_PASSWORD>")

    def command(args, input_text=None, timeout=120, check=True):
        p = subprocess.run(args, cwd=ROOT, env=env, input=input_text, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        with logfile.open("a", encoding="utf-8") as f:
            f.write("$ " + redact(" ".join(args)) + "\n")
            if input_text is not None:
                f.write("STDIN:\n" + redact(input_text) + "\n")
            f.write(redact(p.stdout) + "\n[exit=" + str(p.returncode) + "]\n")
        if check:
            need(p.returncode == 0, "command failed: " + redact(" ".join(args)) + "\n" + redact(p.stdout[-2000:]))
        return p

    def sql(query, check=True):
        return command(["docker", "exec", "-i", "-e", "MYSQL_PWD=" + ROOT_PASSWORD, NAME,
                        "mysql", "--no-defaults", "--no-login-paths", "--protocol=socket",
                        "--batch", "--raw", "--skip-column-names", "--skip-reconnect",
                        "-uroot", "datetime_lab"], input_text=query + "\n", check=check)

    def names():
        return {
            "container": command(["docker", "ps", "-a", "--format", "{{.Names}}"]).stdout.splitlines(),
            "volume": command(["docker", "volume", "ls", "--format", "{{.Name}}"]).stdout.splitlines(),
            "network": command(["docker", "network", "ls", "--format", "{{.Name}}"]).stdout.splitlines(),
        }

    def absent():
        n = names()
        return NAME not in n["container"] and VOLUME not in n["volume"] and NETWORK not in n["network"]

    def resources():
        c = json.loads(command(["docker", "inspect", NAME]).stdout)[0]
        v = json.loads(command(["docker", "volume", "inspect", VOLUME]).stdout)[0]
        n = json.loads(command(["docker", "network", "inspect", NETWORK]).stdout)[0]
        for x in (c["Config"], v, n):
            need((x.get("Labels") or {}).get("com.docker.compose.project") == NAME, "resource ownership label mismatch")
        return {"containerId": c["Id"], "imageId": c["Image"], "volumeName": v["Name"],
                "volumeCreatedAt": v.get("CreatedAt"), "networkId": n["Id"]}

    def request(method, path, key, payload=None):
        body = None if payload is None else json.dumps(payload, separators=(",", ":")).encode()
        headers = {"Accept": "application/json", "X-Exp12-Case": key}
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = Request("http://127.0.0.1:19012" + path, data=body, headers=headers, method=method)
        try:
            response = build_opener(ProxyHandler({})).open(req, timeout=15)
        except HTTPError as e:
            response = e
        with response:
            raw = response.read().decode("utf-8")
            code = response.status
            response_headers = list(response.headers.items())
        record = {"key": key, "method": method, "url": req.full_url,
                  "requestHeaders": headers, "requestBody": None if body is None else body.decode(),
                  "status": code, "responseHeaders": response_headers, "responseBody": raw}
        with httpfile.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return code, json.loads(raw)

    def physical(case, session, phase):
        oid = case["orderId"]
        storage = case["storage"]
        need(re.fullmatch(r"[A-Za-z0-9_-]+", oid) and storage in ("ts", "dt", "us"), "invalid fixed case key")
        need(session in ("+00:00", "+08:00"), "invalid CLI session")
        q = ("SET SESSION time_zone='" + session + "';\n"
             "SELECT CONNECTION_ID(),@@server_uuid,@@session.time_zone,@@global.time_zone,@@system_time_zone;\n"
             "SELECT " + ",".join(FIELDS) + " FROM exp12_order_" + storage + " WHERE order_id='" + oid + "';")
        raw = sql(q).stdout
        with cli_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"key": case["caseId"], "phase": phase, "session": session, "query": q, "stdout": raw}) + "\n")
        rows = raw.strip().splitlines()
        need(len(rows) in (1, 2), "unexpected physical rows: " + str(rows))
        state = rows[0].split("\t")
        need(len(state) == 5 and state[2:] == [session, GLOBAL, "UTC"], "CLI session state mismatch")
        if len(rows) == 1:
            return state, None
        values = rows[1].split("\t")
        need(len(values) == len(FIELDS), "unexpected CLI field count")
        return state, dict(zip(FIELDS, values))

    try:
        need(sys.platform.startswith("linux") and sys.version_info[:3] == (3, 12, 3), "fixed Ubuntu/Python baseline required")
        need(not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"), "external Docker override forbidden")
        host = command(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"]).stdout.strip()
        need(host == "unix:///var/run/docker.sock", "only local Linux Docker socket allowed")
        head = command(["git", "rev-parse", "HEAD"]).stdout.strip()
        need(not command(["git", "status", "--porcelain"]).stdout.strip(), "working tree must be clean")
        manifest_path = HERE / "manifest.json"
        need(sha256_file(manifest_path) == MANIFEST_SHA, "frozen manifest SHA mismatch")
        manifest = json.loads(manifest_path.read_text())
        validate_manifest(manifest)
        all_cases = manifest["cases"]
        need(len(all_cases) == 45, "matrix case count")
        shutil.copyfile(manifest_path, out / "manifest.json")
        write(out / "run.json", {"head": head, "mode": "matrix", "formalAcceptance": False,
                                 "caseIds": [c["caseId"] for c in all_cases]})
        tracked = command(["git", "ls-files", "order-lab", "tools/http-time-api-matrix", "mysql-lab/environments/m01", "docs/experiments/EXP-12-http-time-api.md", "docs/experiments/EXP-12-http-time-api-expectations.md"]).stdout.splitlines()
        inputs = {p: sha256_file(ROOT / p) for p in tracked}
        write(out / "inputs-before.json", inputs)
        command([sys.executable, str(HERE / "run.py"), "selftest"])
        need("Temurin-25.0.2+10" in command(["java", "-version"]).stdout, "JDK baseline mismatch")
        need("Apache Maven 3.9.11" in command(["mvn", "-version"]).stdout, "Maven baseline mismatch")
        need(command(["date", "+%z"]).stdout.strip() == "+0000", "Linux host must be UTC")
        command(["timedatectl"])
        command(["docker", "version"])
        command(["docker", "compose", "version"])
        maven = ["mvn", "-B", "-ntp", "-f", "order-lab/pom.xml"]
        command(maven + ["clean", "test"], timeout=900)
        command(maven + ["-Dtest=QueryContractChecks", "test"], timeout=900)
        cp = ROOT / "order-lab/target/exp12-classpath.txt"
        command(maven + ["dependency:build-classpath", "-Dmdep.outputFile=" + str(cp)], timeout=900)
        command(maven + ["dependency:tree"], timeout=900)
        for f in (ROOT / "order-lab/target/surefire-reports").glob("TEST-*.xml"):
            shutil.copyfile(f, out / f.name)
        jars = [Path(x) for x in cp.read_text().strip().split(os.pathsep)]
        need(all(p.is_file() for p in jars), "missing runtime JAR")
        jar_hashes = {p.name: sha256_file(p) for p in jars}
        need(jar_hashes.get("mysql-connector-j-26.10.0.jar") == DRIVER_SHA, "driver mismatch")
        write(out / "jars.json", jar_hashes)
        need(absent(), "m01 container/volume/network already exists; do not delete or reuse it")
        port_free(19001)
        port_free(19012)
        image = json.loads(command(["docker", "image", "inspect", IMAGE]).stdout)[0]
        need(any(x.endswith("@" + IMAGE.split("@", 1)[1]) for x in image["RepoDigests"]) and image["Architecture"] == "amd64", "fixed image not present")
        started = True
        command(COMPOSE + ["up", "-d", "--pull", "never"], timeout=180)
        owned = resources()
        write(out / "owned.json", owned)
        need(owned["imageId"] == image["Id"], "actual container image mismatch")
        deadline = time.monotonic() + 120
        while True:
            p = sql("SELECT 1;", check=False)
            if p.returncode == 0 and p.stdout.strip() == "1":
                break
            need(time.monotonic() < deadline, "MySQL readiness timeout")
            time.sleep(2)
        need(command(["docker", "exec", NAME, "date", "+%z"]).stdout.strip() == "+0000", "container TZ mismatch")
        state = sql("SELECT VERSION(),@@system_time_zone,@@global.time_zone;").stdout.strip()
        need(state == "8.4.11\tUTC\tSYSTEM", "initial MySQL baseline mismatch: " + state)
        sql("CREATE USER 'lab_exp10'@'%' IDENTIFIED BY '" + secret +
            "';\nGRANT SELECT, INSERT, UPDATE, DELETE ON datetime_lab.* TO 'lab_exp10'@'%';")
        sql((ROOT / "order-lab/sql/exp12-schema.sql").read_text())
        sql("SHOW GRANTS FOR 'lab_exp10'@'%';\nSHOW CREATE TABLE exp12_order_ts;\nSHOW CREATE TABLE exp12_order_dt;\nSHOW CREATE TABLE exp12_order_us;")
        for ji, JVM in enumerate(JVM_ZONES):
            for gi, GLOBAL in enumerate(MYSQL_GLOBAL_ZONES):
                cases = [c for c in all_cases if c["jvmZone"] == JVM and c["mysqlGlobal"] == GLOBAL]
                need(len(cases) == 3, "environment case count")
                need(process is None, "prior JVM not stopped")
                sql("SET GLOBAL time_zone='" + GLOBAL + "';")
                need(sql("SELECT @@global.time_zone;").stdout.strip() == GLOBAL, "Global not effective")
                appfile = out / f"app-j{ji:02d}-g{gi:02d}.log"
                java = ["java", "-Duser.timezone=" + JVM, "-cp",
                        str(ROOT / "order-lab/target/classes") + os.pathsep + cp.read_text().strip(),
                        "io.github.valuetodays.datetime.orderapi.OrderApiMain", "--server.port=19012",
                        "--exp12.expected-global=" + GLOBAL, "--exp12.expected-jvm-zone=" + JVM]
                with logfile.open("a", encoding="utf-8") as f:
                    f.write("$ " + " ".join(java) + "\n")
                with appfile.open("w", encoding="utf-8") as f:
                    process = subprocess.Popen(java, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT)
                started_at = time.monotonic_ns()
                pid = process.pid
                deadline = time.monotonic() + 90
                while True:
                    need(process.poll() is None, "HTTP JVM exited; inspect application.log")
                    if "EXP12\tENV\t" in appfile.read_text(encoding="utf-8", errors="replace"):
                        break
                    need(time.monotonic() < deadline, "HTTP JVM readiness timeout")
                    time.sleep(1)
                for i, case in enumerate(cases):
                    key = case["caseId"]
                    oid = case["orderId"]
                    path = "/api/exp12/" + case["storage"] + "/orders"
                    _, absent_row = physical(case, "+00:00", "absent")
                    need(absent_row is None, "case row already exists")
                    code, body = request("POST", path, key + "/create", {"orderId": oid})
                    need((code, body) == (201, {"orderId": oid, "status": "CREATED"}), "create response mismatch")
                    counts["positiveHttp"] += 1
                    if i == 0 and JVM == "Asia/Shanghai" and GLOBAL == "+08:00":
                        _, before = physical(case, "+00:00", "before-negative")
                        need(before and before["paid_at"] == "NULL", "unpaid baseline mismatch")
                        for suffix, value in (("missing-offset", manifest["fixed"]["missingOffsetNegative"]),
                                              ("sub-microsecond", manifest["fixed"]["subMicrosecondNegative"])):
                            code, body = request("POST", path + "/" + oid + "/payment", key + "/" + suffix, {"paidAt": value})
                            need(code == 400 and body.get("code") == ("INVALID_REQUEST" if suffix == "missing-offset" else "INVALID_ARGUMENT"), "negative request not rejected as expected")
                            _, after = physical(case, "+00:00", "after-" + suffix)
                            need(before == after, "negative request changed physical row")
                            counts["negativeHttp"] += 1
                    code, body = request("POST", path + "/" + oid + "/payment", key + "/pay", {"paidAt": case["paidAtInput"]})
                    need((code, body) == (200, {"orderId": oid, "status": "PAID"}), "payment response mismatch")
                    counts["positiveHttp"] += 1
                    readers = []
                    for session in ("+00:00", "+08:00"):
                        identity, row = physical(case, session, "paid")
                        need(row == expected_physical_row(case, session), "physical row mismatch: " + key + " " + session + " " + str(row))
                        readers.append(identity)
                        counts["postPaymentCliRows"] += 1
                    need(readers[0][0] != readers[1][0] and readers[0][1] == readers[1][1], "CLI reader identities mismatch")
                    code, body = request("GET", path + "/" + oid, key + "/get")
                    need(code == 200 and body == expected_http_response(case), "GET response mismatch: " + key + " " + str(body))
                    counts["positiveHttp"] += 1
                    counts["orders"] += 1
                    print("PASS", key, flush=True)
                process.terminate()
                process.wait(timeout=30)
                with process_file.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"jvm": JVM, "global": GLOBAL, "pid": pid, "startedMonotonicNs": started_at, "stoppedMonotonicNs": time.monotonic_ns(), "exitCode": process.returncode, "log": appfile.name}) + "\n")
                process = None
                events = {}
                for line in appfile.read_text(encoding="utf-8").splitlines():
                    if not line.startswith("EXP12\t"):
                        continue
                    pieces = line.split("\t")
                    kind = pieces[1]
                    fields = [base64.b64decode(x, validate=True).decode() for x in pieces[2:]]
                    if kind == "ENV":
                        need(fields[0] == JVM and fields[-2:] == [GLOBAL, JVM], "actual JVM environment mismatch")
                        continue
                    events.setdefault(fields[0], []).append((kind, fields[1:]))
                for case in cases:
                    key = case["caseId"]
                    for phase, verbs in (("create", ["INSERT"]), ("pay", ["SELECT", "UPDATE"]), ("get", ["SELECT"])):
                        records = events.get(key + "/" + phase, [])
                        kinds = [k for k, _ in records]
                        need(all(k in kinds for k in ("STATE", "MAP", "SQL", "BIND", "EXEC", "TX", "HTTP")), "missing trace: " + key + "/" + phase)
                        actual = [f[0].strip().split()[0].upper() for k, f in records if k == "SQL"]
                        need(actual == verbs, "unexpected SQL sequence: " + key + "/" + phase + " " + str(actual))
                        need(any(k == "TX" and f[0] == "COMMIT" for k, f in records), "missing commit")
                        need(kinds[-1] == "HTTP", "missing terminal HTTP event")
                        if phase in ("pay", "get"):
                            need("READ" in kinds, "missing JDBC reads")
                if JVM == "Asia/Shanghai" and GLOBAL == "+08:00":
                    first = cases[0]["caseId"]
                    for suffix in ("missing-offset", "sub-microsecond"):
                        records = events.get(first + "/" + suffix, [])
                        need(any(k == "HTTP" for k, _ in records), "missing negative HTTP event")
                        need(not any(k in ("SQL", "DML", "MAP") for k, _ in records), "negative request reached business SQL")
        need(counts == {"orders": 45, "positiveHttp": 135, "negativeHttp": 2, "postPaymentCliRows": 90}, "matrix count mismatch")
        need(head == command(["git", "rev-parse", "HEAD"]).stdout.strip(), "HEAD changed")
        need(not command(["git", "status", "--porcelain"]).stdout.strip(), "working tree changed")
        write(out / "inputs-after.json", {p: sha256_file(ROOT / p) for p in tracked})
        need(json.loads((out / "inputs-after.json").read_text()) == inputs, "tracked inputs changed")
        need(resources() == owned, "resource ownership changed; cleanup refused")
        sql("SET GLOBAL time_zone='SYSTEM';")
        command(COMPOSE + ["down", "--volumes"], timeout=180)
        need(absent(), "owned resource cleanup incomplete")
        cleanup = {"status": "OK", "owned": owned}
        status = "MATRIX_PASS"
    except Exception as exc:
        error = redact(str(exc))
        (out / "error.txt").write_text(redact(traceback.format_exc()), encoding="utf-8")
        cleanup = {"status": "NOT_ATTEMPTED_OR_INCOMPLETE", "owned": owned,
                   "started": started, "reason": "failure: inspect evidence before manual cleanup"}
        print("MATRIX_FAIL:", error, flush=True)
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        cleanup_path = out.with_name(out.name + "-cleanup.json")
        write(cleanup_path, cleanup)
        write(out / "cleanup.json", cleanup)
        write(out / "result.json", {"status": status, "formalAcceptance": False, "counts": counts, "error": error})
        write(out / "evidence-hashes.json", {p.name: sha256_file(p) for p in sorted(out.iterdir()) if p.is_file()})
        archive = Path(shutil.make_archive(str(out), "zip", root_dir=out))
        print(status, "\nArchive:", archive, "\nSHA-256:", sha256_file(archive), "\nCleanup:", cleanup_path, flush=True)
    if status != "MATRIX_PASS":
        return 1
    return subprocess.run([sys.executable, str(HERE / "verify.py"), str(archive), "--sha256", sha256_file(archive)], cwd=ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())
