#!/usr/bin/env python3
"""Offline EXP-12 matrix evidence replay; no Java, network or database required."""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import xml.etree.ElementTree as ET

from model import JVM_ZONES, MYSQL_GLOBAL_ZONES, build_manifest, expected_http_response, expected_physical_row

MANIFEST_SHA = "82ca16da27f3db3cf27706d61adab781f6a63b597df14ccbd5065e31dabce868"
DRIVER_SHA = "cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e"
FIELDS = ("order_id", "created_at", "expired_at", "paid_at", "settlement_date", "business_time_zone")
NEG = "j01-g01-ts-v01"
DIMENSIONS = ("Coverage", "Correctness", "Consistency", "Evidence Valid")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def jsonl_bytes(values):
    return "".join(json.dumps(v, ensure_ascii=False) + "\n" for v in values).encode()


def seal(files):
    files["evidence-hashes.json"] = json_bytes({n: sha(v) for n, v in files.items() if n != "evidence-hashes.json"})


def verify(files):
    errors = {d: [] for d in DIMENSIONS}

    def check(dim, ok, message):
        if not ok:
            errors[dim].append(message)

    def load(n):
        return json.loads(files[n])

    def rows(n):
        return [json.loads(line) for line in files[n].decode().splitlines() if line]

    manifest = build_manifest()
    cases = {c["caseId"]: c for c in manifest["cases"]}
    expected_keys = {k + "/" + phase for k in cases for phase in ("create", "pay", "get")}
    expected_keys.update(NEG + "/" + x for x in ("missing-offset", "sub-microsecond"))
    expected_cli = {(k, p, s) for k in cases for p, s in (
        ("absent", "+00:00"), ("paid", "+00:00"), ("paid", "+08:00"))}
    expected_cli.update((NEG, p, "+00:00") for p in (
        "before-negative", "after-missing-offset", "after-sub-microsecond"))

    commands = files.get("commands.log", b"").decode(errors="replace")
    try:
        hashes = load("evidence-hashes.json")
        check("Evidence Valid", hashes == {n: sha(v) for n, v in files.items() if n != "evidence-hashes.json"}, "file hash/set mismatch")
        check("Evidence Valid", sha(files["manifest.json"]) == MANIFEST_SHA and load("manifest.json") == manifest, "frozen manifest mismatch")
        check("Evidence Valid", load("inputs-before.json") == load("inputs-after.json") and bool(load("inputs-before.json")), "tracked inputs mismatch")
        check("Evidence Valid", load("jars.json").get("mysql-connector-j-26.10.0.jar") == DRIVER_SHA, "driver hash mismatch")
        check("Evidence Valid", load("cleanup.json").get("status") == "OK" and load("cleanup.json").get("owned") == load("owned.json"), "cleanup/ownership mismatch")
        run = load("run.json")
        check("Evidence Valid", run.get("mode") == "matrix" and len(run.get("head", "")) == 40, "run identity")
        check("Coverage", run.get("caseIds") == list(cases), "planned key list mismatch")
        processes = rows("processes.jsonl")
        expected_processes = [(j,g,f"app-j{ji:02d}-g{gi:02d}.log") for ji,j in enumerate(JVM_ZONES) for gi,g in enumerate(MYSQL_GLOBAL_ZONES)]
        check("Coverage", [(p["jvm"],p["global"],p["log"]) for p in processes] == expected_processes and len({p["pid"] for p in processes})==15, "independent JVM processes")
        check("Coverage", all(p["startedMonotonicNs"] < p["stoppedMonotonicNs"] for p in processes) and all(a["stoppedMonotonicNs"] <= b["startedMonotonicNs"] for a,b in zip(processes,processes[1:])), "non-overlapping process lifecycle")
        reports = [ET.fromstring(v) for n, v in files.items() if n.startswith("TEST-") and n.endswith(".xml")]
        check("Evidence Valid", len(reports) == 5 and sum(int(r.attrib["tests"]) for r in reports) == 22 and all(
            int(r.attrib[k]) == 0 for r in reports for k in ("failures", "errors", "skipped")), "Java test reports")
        commands = files["commands.log"].decode()
        check("Evidence Valid", "Ran 11 tests" in commands and "EXP12_SELFTEST PASS" in commands, "Python selftest evidence")
        check("Evidence Valid", commands.count(run["head"]) >= 2, "HEAD evidence")
    except Exception as ex:
        errors["Evidence Valid"].append("metadata: " + repr(ex))

    try:
        http = rows("http.jsonl")
        cli = rows("cli.jsonl")
    except Exception as ex:
        errors["Coverage"].append("raw stream missing/unreadable: " + repr(ex))
        http, cli = [], []
    http_index = {r["key"]: r for r in http}
    cli_index = {(r["key"], r["phase"], r["session"]): r for r in cli}
    check("Coverage", Counter(r["key"] for r in http) == Counter(expected_keys), "HTTP key coverage")
    check("Coverage", Counter((r["key"], r["phase"], r["session"]) for r in cli) == Counter(expected_cli), "CLI key coverage")

    trace = defaultdict(list)
    expected_logs = {f"app-j{j:02d}-g{g:02d}.log" for j in range(5) for g in range(3)}
    check("Coverage", {n for n in files if n.startswith("app-") and n.endswith(".log")} == expected_logs, "JVM log coverage")
    for ji, zone in enumerate(JVM_ZONES):
        for gi, global_zone in enumerate(MYSQL_GLOBAL_ZONES):
            prefix = f"j{ji:02d}-g{gi:02d}"
            name = "app-" + prefix + ".log"
            if name not in files:
                continue
            environments = []
            try:
                for line in files[name].decode().splitlines():
                    if not line.startswith("EXP12\t"):
                        continue
                    _, kind, *encoded = line.split("\t")
                    f = [base64.b64decode(x, validate=True).decode() for x in encoded]
                    if kind == "ENV":
                        environments.append(f)
                    else:
                        check("Coverage", f[0].startswith(prefix + "-"), "trace assigned to wrong JVM: " + f[0])
                        trace[f[0]].append((kind, f[1:]))
                check("Coverage", environments == [[zone, zone, "25.0.2+10-LTS", "Eclipse Adoptium", "2025b", global_zone, zone]], "JVM environment: " + prefix)
            except Exception as ex:
                errors["Evidence Valid"].append(name + ": " + repr(ex))
    check("Coverage", set(trace) == expected_keys, "server request coverage")

    def records(key, kind):
        return [f for k, f in trace[key] if k == kind]

    def state_ok(f, c):
        a = f[0].split("|")
        return (len(a) == 16 and a[0].isdigit() and a[1] and a[2:5] == [c["mysqlGlobal"], "+00:00", "UTC"]
                and all(v in a[5].split(",") for v in ("STRICT_TRANS_TABLES", "NO_ZERO_DATE", "ERROR_FOR_DIVISION_BY_ZERO", "NO_ENGINE_SUBSTITUTION"))
                and a[6:11] == ["lab_exp10@%", "UTC", "UTC", "true", "true"]
                and "26.10.0" in a[11] and a[12:15] == ["8.4.11", "false", "true"])

    def http_check(key, method, path, payload, status, response):
        r = http_index.get(key)
        if r is None:
            return
        try:
            body = json.loads(r["requestBody"]) if r["requestBody"] is not None else None
            value = json.loads(r["responseBody"])
            check("Correctness", (r["method"], r["url"], body, r["status"], value) ==
                  (method, "http://127.0.0.1:19012" + path, payload, status, response), "HTTP values: " + key)
            server = records(key, "HTTP")
            check("Evidence Valid", len(server) == 1 and
                  (server[0][0], server[0][1], server[0][3], server[0][6], server[0][7], server[0][-1]) ==
                  (method, path, key, r["requestBody"] or "", str(r["status"]), r["responseBody"]), "client/server HTTP mismatch: " + key)
        except Exception as ex:
            errors["Correctness"].append(key + ": " + repr(ex))

    def cli_row(c, phase, session):
        key = c["caseId"]
        r = cli_index.get((key, phase, session))
        if r is None:
            return None, None
        lines = r["stdout"].strip().splitlines()
        try:
            state = lines[0].split("\t")
            check("Coverage", len(state) == 5 and state[0].isdigit() and state[2:] == [session, c["mysqlGlobal"], "UTC"], "CLI state: " + key + "/" + phase)
            expected_sql = ("SET SESSION time_zone='" + session + "';\n"
                            "SELECT CONNECTION_ID(),@@server_uuid,@@session.time_zone,@@global.time_zone,@@system_time_zone;\n"
                            "SELECT " + ",".join(FIELDS) + " FROM exp12_order_" + c["storage"] + " WHERE order_id='" + c["orderId"] + "';")
            check("Evidence Valid", r["query"] == expected_sql, "CLI SQL mismatch: " + key)
            check("Evidence Valid", "STDIN:\n" + r["query"] + "\n\n" + r["stdout"] in commands, "CLI command transcript mismatch: " + key + "/" + phase)
            if len(lines) == 1:
                return state, None
            check("Correctness", len(lines) == 2 and len(lines[1].split("\t")) == len(FIELDS), "CLI row shape: " + key)
            return state, dict(zip(FIELDS, lines[1].split("\t")))
        except Exception as ex:
            errors["Evidence Valid"].append("CLI " + key + ": " + repr(ex))
            return None, None

    normalized = []
    physical_groups = defaultdict(list)
    for key, c in cases.items():
        oid = c["orderId"]
        s = c["storage"]
        e = c["expected"]
        path = "/api/exp12/" + s + "/orders"
        http_check(key + "/create", "POST", path, {"orderId": oid}, 201, {"orderId": oid, "status": "CREATED"})
        http_check(key + "/pay", "POST", path + "/" + oid + "/payment", {"paidAt": c["paidAtInput"]}, 200, {"orderId": oid, "status": "PAID"})
        http_check(key + "/get", "GET", path + "/" + oid, None, 200, expected_http_response(c))
        _, absent = cli_row(c, "absent", "+00:00")
        check("Correctness", absent is None, "pre-existing row: " + key)
        states = []
        for session in ("+00:00", "+08:00"):
            state, row = cli_row(c, "paid", session)
            states.append(state)
            check("Correctness", row == expected_physical_row(c, session), "physical value: " + key + "/" + session)
            if row is not None:
                physical_groups[(s, session)].append(tuple(row[f] for f in FIELDS[1:]))
        if all(states):
            check("Coverage", states[0][0] != states[1][0] and states[0][1] == states[1][1], "independent CLI readers: " + key)
        handler = {"ts": "TimestampInstant", "dt": "UtcDatetime", "us": "EpochMicros"}[s]
        def event_value(field):
            value = e[field]
            if s == "ts":
                return value
            if s == "dt":
                return value[:-1] + "000"
            return str(e[field.replace("Instant", "") + "EpochMicros"])
        t0, e0, p0 = (event_value(f) for f in ("createdAt", "expiredAt", "paidAtInstant"))
        bind_method = {"ts": "setTimestamp", "dt": "setObject", "us": "setLong"}[s]
        bind_type = {"ts": "java.sql.Timestamp", "dt": "java.time.LocalDateTime", "us": "java.lang.Long"}[s]
        mysql_type = {"ts": "TIMESTAMP", "dt": "DATETIME", "us": "BIGINT"}[s]
        date_bind = ["setObject", "2", "java.time.LocalDate", e["settlementDate"], "DATE"]
        id_bind = ["setString", "1", "java.lang.String", oid, "VARCHAR"]
        expected_bind = {
            "create": [id_bind, [bind_method,"2",bind_type,t0,mysql_type], [bind_method,"3",bind_type,e0,mysql_type],
                       ["setNull","4","java.lang.Integer","-5" if s == "us" else "93","NULL"],
                       ["setNull","5","java.lang.Integer","91","NULL"],
                       ["setString","6","java.lang.String",e["businessTimeZone"],"VARCHAR"]],
            "pay": [id_bind,[bind_method,"1",bind_type,p0,mysql_type],date_bind,["setString","3","java.lang.String",oid,"VARCHAR"]],
            "get": [id_bind],
        }
        for phase, methods in (("create", ["insert"]), ("pay", ["select", "pay"]), ("get", ["select"])):
            k = key + "/" + phase
            ss = records(k, "STATE")
            check("Coverage", len(ss) == 1 and state_ok(ss[0], c), "driver/session: " + k)
            if ss and all(states):
                check("Evidence Valid", ss[0][0].split("|")[1] == states[0][1] and ss[0][0].split("|")[0] not in {a[0] for a in states}, "app/CLI server identity: " + k)
            maps = records(k, "MAP")
            sqls = records(k, "SQL")
            execs = records(k, "EXEC")
            check("Coverage", len(maps) == len(sqls) == len(execs) == len(methods), "SQL/mapper count: " + k)
            check("Correctness", [f[0].rsplit(".",1)[-1] for f in maps] == [method + s.title() for method in methods], "mapper identity: " + k)
            check("Correctness", all("exp12_order_" + s in f[0] for f in sqls) and [f[1] for f in maps] == [f[0] for f in sqls], "SQL table/text: " + k)
            check("Correctness", [f[0].strip().split()[0].upper() for f in sqls] == [{"insert":"INSERT","select":"SELECT","pay":"UPDATE"}[v] for v in methods], "SQL operation: " + k)
            check("Correctness", records(k,"DML") == ([["INSERT",s,oid,"1"]] if phase=="create" else [["UPDATE",s,oid,"1"]] if phase=="pay" else []), "DML affected rows: " + k)
            check("Correctness", all(handler in (f[2]+f[3]) for f in maps if not f[0].rsplit(".",1)[-1].startswith("select") or f[3]), "time handler: " + k)
            check("Correctness", all(f[1].endswith(".ClientPreparedStatement") and f[2] == "-" for f in execs), "JDBC execution/warnings: " + k)
            binds = [[f[0],f[2],f[3],f[4],f[5]] for f in records(k,"BIND")]
            check("Correctness", binds == expected_bind[phase], "actual JDBC bindings: " + k)
            check("Correctness", records(k,"TX") == [["COMMIT",k]], "transaction: " + k)
            kinds = [kind for kind,_ in trace[k]]
            check("Evidence Valid", bool(kinds) and kinds[-1] == "HTTP" and "TX" in kinds and max(i for i,v in enumerate(kinds) if v=="EXEC") < kinds.index("TX") if "EXEC" in kinds and "TX" in kinds else False, "execution/commit/response order: " + k)
        check("Correctness", records(key+"/pay","DTO") == [["java.time.OffsetDateTime", c["paidAtInput"], "+08:00", e["paidAtInstant"]]], "DTO parsing: " + key)
        for phase, verb in (("create","CREATE"),("pay","PAY"),("get","GET")):
            d = [verb,oid,e["createdAt"],e["expiredAt"]]
            d += ["<NULL>",e["businessTimeZone"]] if phase=="create" else [e["paidAtInstant"],e["settlementDate"],e["businessTimeZone"]]
            check("Correctness", records(key+"/"+phase,"DOMAIN") == [d], "domain: " + key + "/" + phase)
        reads = [f for f in records(key+"/get","READ") if len(f)==6]
        read_method = {"ts":"getTimestamp","dt":"getObject","us":"getLong"}[s]
        expected_reads = [
            ["getString","order_id","java.lang.String",oid],
            [read_method,"created_at",bind_type,t0],
            [read_method,"expired_at",bind_type,e0],
            [read_method,"paid_at",bind_type,p0],
            ["getObject","settlement_date","java.time.LocalDate",e["settlementDate"]],
            ["getString","business_time_zone","java.lang.String",e["businessTimeZone"]]]
        check("Correctness", [f[:4] for f in reads] == expected_reads, "JDBC read values: " + key)
        check("Coverage", bool(records(key+"/pay","READ")) and bool(reads), "JDBC read coverage: " + key)
        r = http_index.get(key+"/get")
        if r:
            try:
                value = json.loads(r["responseBody"])
                normalized.append(tuple(value[f] for f in ("createdAt","expiredAt","paidAt","settlementDate","businessTimeZone")))
            except Exception:
                pass

    c = cases[NEG]
    _, before = cli_row(c,"before-negative","+00:00")
    unpaid = expected_physical_row(c,"+00:00")
    unpaid.update(paid_at="NULL",settlement_date="NULL")
    check("Correctness", before == unpaid, "negative precondition")
    for suffix, fixed, code in (("missing-offset","missingOffsetNegative","INVALID_REQUEST"),
                                ("sub-microsecond","subMicrosecondNegative","INVALID_ARGUMENT")):
        k = NEG+"/"+suffix
        path = "/api/exp12/ts/orders/"+c["orderId"]+"/payment"
        r = http_index.get(k)
        if r:
            body = json.loads(r["responseBody"])
            check("Correctness", body.get("code")==code, "negative error code: "+k)
            http_check(k,"POST",path,{"paidAt":manifest["fixed"][fixed]},400,body)
        _, after = cli_row(c,"after-"+suffix,"+00:00")
        check("Correctness", after==before and before is not None, "negative changed row: "+k)
        check("Correctness", not any(records(k,t) for t in ("SQL","MAP","DML","BIND","EXEC")), "negative business SQL: "+k)
        check("Correctness", records(k,"TX")==([] if suffix=="missing-offset" else [["ROLLBACK",k]]), "negative transaction: "+k)

    check("Consistency", len(normalized)==45 and len(set(normalized))==1, "normalized GET results not equal across all 45")
    check("Consistency", len(physical_groups)==6 and all(len(v)==15 and len(set(v))==1 for v in physical_groups.values()), "physical storage/session group consistency")
    return {"dimensions": {d: "PASS" if not errors[d] else "FAIL" for d in DIMENSIONS},
            "errors": errors, "counts": {"http":len(http),"cli":len(cli),"get":len(normalized),"appLogs":len(expected_logs & set(files))}}


def mutations(files):
    results = {}
    def run(name, change, reseal, expected):
        clone = dict(files)
        change(clone)
        if reseal:
            seal(clone)
        actual = verify(clone)["dimensions"]
        results[name] = {"expected":expected, "actual":actual, "pass":all(actual[k]==v for k,v in expected.items())}
    def delete(f):
        rows = [json.loads(l) for l in f["http.jsonl"].decode().splitlines()]
        rows.pop(next(i for i,r in enumerate(rows) if r["key"].endswith("/get")))
        f["http.jsonl"]=jsonl_bytes(rows)
    def env(f):
        n="app-j00-g00.log"
        f[n]=f[n].replace(b"EXP12\tENV\tVVRD\t",b"EXP12\tENV\tQmFk\t",1)
    def change_response(f, all_cases):
        rows=[json.loads(l) for l in f["http.jsonl"].decode().splitlines()]
        for r in rows:
            if r["key"].endswith("/get"):
                body=json.loads(r["responseBody"])
                body["paidAt"]="2026-12-31T17:45:01.654321Z"
                original=r["responseBody"]
                r["responseBody"]=json.dumps(body,separators=(",",":"))
                n="app-"+r["key"][:7]+".log"
                f[n]=f[n].replace(base64.b64encode(original.encode()),base64.b64encode(r["responseBody"].encode()),1)
                if not all_cases:
                    break
        f["http.jsonl"]=jsonl_bytes(rows)
    run("missing-get",delete,True,{"Coverage":"FAIL"})
    run("wrong-jvm",env,True,{"Coverage":"FAIL"})
    run("one-wrong-response",lambda f:change_response(f,False),True,{"Correctness":"FAIL","Consistency":"FAIL"})
    run("all-wrong-response",lambda f:change_response(f,True),True,{"Correctness":"FAIL","Consistency":"PASS"})
    run("hash-tamper",lambda f:f.__setitem__("commands.log",f["commands.log"]+b"\n"),False,{"Evidence Valid":"FAIL"})
    return results


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    parser.add_argument("--sha256",required=True)
    args=parser.parse_args()
    raw=args.archive.read_bytes()
    if sha(raw)!=args.sha256.lower():
        raise SystemExit("archive SHA-256 mismatch")
    with zipfile.ZipFile(args.archive) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or any(Path(n).name!=n for n in names):
            raise SystemExit("invalid ZIP entry names")
        files={n:z.read(n) for n in names}
    result=verify(files)
    result["archiveSha256"]=sha(raw)
    result["mutations"]=mutations(files) if all(v=="PASS" for v in result["dimensions"].values()) else {}
    result["status"]="VERIFY_PASS" if all(v=="PASS" for v in result["dimensions"].values()) and len(result["mutations"])==5 and all(v["pass"] for v in result["mutations"].values()) else "VERIFY_FAIL"
    result["formalAcceptance"]=False
    out=args.archive.with_suffix(".verify.json")
    out.write_bytes(json_bytes(result))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print("Report:",out)
    return 0 if result["status"]=="VERIFY_PASS" else 1


if __name__=="__main__":
    raise SystemExit(main())
