#!/usr/bin/env python3
"""EXP-14 candidate independent raw-evidence replay; no database or JVM execution."""
from __future__ import annotations
import argparse
import base64
from collections import Counter, defaultdict
import json
from pathlib import Path, PurePosixPath
import re
import xml.etree.ElementTree as ET
import zipfile

from model import (manifest, canonical, sha, need, parse, iso, logical_id, physical_id,
                   scope, wire, http_request, http_expected, children, P0, PAY, ZONE)
from run import cli_query, cli_expected, DRIVER_SHA, HTTP_MAIN, READER_MAIN, NEG_MAIN, hash_file

DIMS=("Coverage","Correctness","Consistency","Evidence Valid")
C,K,I,E=DIMS
PASS,FAIL,NE="PASS","FAIL","NOT_EVALUATED"
ZERO={"UTC","GMT","Z","+00:00","GMT+00:00","Etc/UTC"}
MODES={"STRICT_TRANS_TABLES","NO_ZERO_IN_DATE","NO_ZERO_DATE","ERROR_FOR_DIVISION_BY_ZERO","NO_ENGINE_SUBSTITUTION"}
FIELDS="order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone"
COL={"created":"created_at","expired":"expired_at","paid":"paid_at","settlement":"settlement_date","between":"paid_at"}

def jsonl(items):
    return b"".join(canonical(x) for x in items)

def rows(raw):
    return [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]

def encode_line(kind,fields):
    return "\t".join(["EXP12",kind,*[base64.b64encode(s.encode()).decode() for s in fields]])

def decode_line(line):
    prefix,kind,*fields=line.split("\t")
    need(prefix=="EXP12","trace prefix")
    return kind,[base64.b64decode(s,validate=True).decode("utf-8") for s in fields]

def seal(files):
    files["evidence-hashes.json"]=canonical({n:sha(v) for n,v in files.items() if n!="evidence-hashes.json"})

def sealed(files):
    return json.loads(files["evidence-hashes.json"])=={n:sha(v) for n,v in files.items() if n!="evidence-hashes.json"}

def read_archive(path,digest):
    need(re.fullmatch(r"[0-9a-f]{64}",digest) is not None,"expected external SHA-256")
    need(hash_file(path)==digest,"HASH_MISMATCH: archive")
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        need(len(set(names))==len(names),"duplicate ZIP name")
        need(all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts and "\\" not in n
                 and not n.endswith("/") for n in names),"invalid ZIP paths")
        need(sum(x.file_size for x in z.infolist())<=1024**3,"archive exceeds candidate verifier memory limit")
        return {n:z.read(n) for n in names}

def sql_compact(s):
    return re.sub(r"\s+","",s).lower()

def state_ok(s,uuid,global_,session=None):
    return (len(s)==16 and s[0].isdigit() and s[1]==uuid and s[2]==global_
            and (s[3] in ZERO if session is None else s[3]==session)
            and s[4]=="UTC" and s[6]=="lab_exp10@%" and s[7] in ZERO
            and s[8:11]==["UTC","true","true"] and "26.10.0" in s[11]
            and s[12:16]==["8.4.11","false","true","false"]
            and MODES.issubset(s[5].split(",")) and "TIME_TRUNCATE_FRACTIONAL" not in s[5].split(","))

def instant_value(s):
    need(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z",s) is not None,
         "UTC exact microsecond Instant required")
    return parse(s)

def nullable(s):
    return None if s=="<NULL>" else s

def event_value(s,t):
    if s=="ts":
        value=iso(t)
        fraction=t%1000000
        return value[:19]+"Z" if fraction==0 else value[:23]+"Z" if fraction%1000==0 else value
    if s=="dt": return iso(t)[:-1]+"000"
    return str(t)

def event_binding(storage,index,t):
    method,typ,mysql={"ts":("setTimestamp","java.sql.Timestamp","TIMESTAMP"),
                     "dt":("setObject","java.time.LocalDateTime","DATETIME"),
                     "us":("setLong","java.lang.Long","BIGINT")}[storage]
    return [method,str(index),typ,event_value(storage,t),mysql]

def string_binding(index,s):
    return ["setString",str(index),"java.lang.String",s,"VARCHAR"]

def date_binding(index,s):
    return ["setObject",str(index),"java.time.LocalDate",s,"DATE"]

def null_binding(index,sqltype):
    return ["setNull",str(index),"java.lang.Integer",str(sqltype),"NULL"]

def compact_binding(f):
    need(len(f)==7,"BIND shape")
    return [f[0],f[2],f[3],f[4],f[5]]

def expected_http_sql(run_id,a):
    s=a["storage"];table="exp12_order_"+s;oid=physical_id(run_id,a["group"],a["order"])
    query="SELECT "+FIELDS+" FROM "+table+" WHERE order_id=?"
    select=(query,"select"+s.title(),[string_binding(1,oid)])
    if a["operation"]=="create":
        from model import T0,E0
        return [("INSERT INTO "+table+" ("+FIELDS+") VALUES (?,?,?,?,?,?)","insert"+s.title(),
                 [string_binding(1,oid),event_binding(s,2,T0),event_binding(s,3,E0),
                  null_binding(4,-5 if s=="us" else 93),null_binding(5,91),string_binding(6,ZONE)])]
    if a["operation"]=="get" or a["expected"]["status"]==400:
        return [select]
    return [select,("UPDATE "+table+" SET paid_at=?, settlement_date=? WHERE order_id=? AND paid_at IS NULL",
                    "pay"+s.title(),[event_binding(s,1,parse(PAY[a["order"]])),date_binding(2,"2027-01-01"),string_binding(3,oid)])]

def expected_reader_sql(run_id,a):
    s=a["storage"];table="exp12_order_"+s;pattern=scope(run_id,a["group"])+"%"
    snapshot=("SELECT "+FIELDS+" FROM "+table+" WHERE order_id LIKE ? ORDER BY order_id","rows"+s.title(),[string_binding(1,pattern)])
    if a["operation"]=="snapshot":return [snapshot]
    x=a["expected"];field=x["field"];between=a["operation"]=="wrong-between"
    f="between" if between else field
    where=" FROM "+table+" WHERE order_id LIKE ? AND "+COL[f]+(" BETWEEN ? AND ?" if between else " >= ? AND "+COL[f]+" < ?")
    bound=[string_binding(1,pattern)]+[(date_binding(i,v) if field=="settlement" else event_binding(s,i,v)) for i,v in enumerate((x["start"],x["end"]),2)]
    queries=[("SELECT order_id"+where+" ORDER BY order_id","ids"+s.title()+f.title(),bound),
             ("SELECT COUNT(*)"+where,"count"+s.title()+f.title(),bound)]
    return ([snapshot] if a["operation"]=="wrong-default-day" else [])+queries

def trace_parts(trace):
    blocks=[]
    for kind,f in trace:
        if kind=="SQL":
            blocks.append(dict(sql=f[0],bind=[],exec=[],read=[]))
        elif kind in ("BIND","EXEC","READ"):
            need(bool(blocks),"trace outside SQL")
            blocks[-1][{"BIND":"bind","EXEC":"exec","READ":"read"}[kind]].append(f)
    return blocks

def rec(trace,kind):
    return [f for k,f in trace if k==kind]

def one(trace,kind):
    found=rec(trace,kind)
    need(len(found)==1,"expected single "+kind)
    return found[0]

def normalize_http(run_id,a,body,status):
    body=dict(body)
    if "orderId" in body:
        body["orderId"]=logical_id(run_id,a["group"],body["orderId"])
    for f in ("createdAt","expiredAt","paidAt"):
        if f in body and body[f] is not None:
            body[f]=instant_value(body[f])
    return dict(status=status,body=body)

def reader_value(run_id,a,trace):
    def oid(x):return logical_id(run_id,a["group"],x)
    if a["operation"]=="snapshot":
        out=[]
        for f in rec(trace,"EXP14_ROW"):
            need(len(f)==7,"ROW shape")
            id_,created,expired,paid,settlement,zone,calculated=f
            need(settlement==calculated,"derived settlement mismatch")
            out.append(dict(orderId=oid(id_),created=instant_value(created),expired=instant_value(expired),
                            paid=None if nullable(paid) is None else instant_value(paid),
                            settlement=nullable(settlement),zone=zone))
        ex=[]
        for id_,at,flag in rec(trace,"EXP14_EXPIRY"):
            need(flag in ("true","false"),"expiry boolean")
            ex.append(dict(orderId=oid(id_),at=instant_value(at),expired=flag=="true"))
        need(one(trace,"EXP14_ROW_DONE")==[str(len(out))],"ROW_DONE")
        return dict(rows=out,expiry=ex)
    op,s,field,cohort,kind,label,zone,start,end=one(trace,"EXP14_RANGE")
    need((op,s,cohort)==(a["operation"],a["storage"],scope(run_id,a["group"])),"RANGE identity")
    result=dict(field="paid" if field=="between" else field,
                start=start if field=="settlement" else instant_value(start),
                end=end if field=="settlement" else instant_value(end),
                members=[oid(x[0]) for x in rec(trace,"EXP14_MEMBER")],
                count=int(one(trace,"EXP14_COUNT")[0]))
    need(one(trace,"EXP14_QUERY_DONE")==[str(len(result["members"]))],"QUERY_DONE")
    need(field==("between" if op=="wrong-between" else a["expected"]["field"]),"RANGE field identity")
    if op=="period":
        result.update(kind=kind,label=label,zone=zone)
    elif op=="wrong-utc-day":
        result.update(zone=zone)
    elif op=="wrong-default-day":
        id_,paid,jvm,wrong=one(trace,"EXP14_NEG_DEFAULT")
        need(oid(id_)=="O02" and instant_value(paid)==P0,"NEG01 source")
        result.update(wrongDate=wrong,jvm=jvm)
        need(label==wrong and zone==ZONE and kind=="day","NEG01 report identity")
    return result

def partition(total,buckets):
    if not buckets:return True
    all_ids=[i for b in buckets for i in b["members"]]
    return (buckets[0]["start"]==total["start"] and buckets[-1]["end"]==total["end"]
            and all(a["end"]==b["start"] for a,b in zip(buckets,buckets[1:]))
            and len(all_ids)==len(set(all_ids)) and sorted(all_ids)==sorted(total["members"])
            and sum(b["count"] for b in buckets)==total["count"])

def equivalence(values):
    """Actual values only; one group per logical checkpoint, within and across storage."""
    same=defaultdict(list);across=defaultdict(list)
    for a,value in values:
        if "-NEG-" in a["group"] or a.get("category")=="negative" or a["op"]=="negative-writer":
            continue
        suffix=a["key"].split("/",1)[1]
        same[(a["storage"],suffix)].append(value)
        # physical CLI display is comparable across environments within each storage only
        if a["op"]!="cli":
            across[suffix].append(value)
    return same,across

class Checks:
    def __init__(self):
        self.errors={d:[] for d in DIMS}
        self.blocked=set()
        self.metrics={}
    def check(self,dim,condition,code,key):
        if not condition:self.errors[dim].append(dict(code=code,key=key))
    def fail(self,dim,code,key):
        self.check(dim,False,code,key)
    def result(self):
        states={d:FAIL if self.errors[d] else NE if d in self.blocked else PASS for d in DIMS}
        return dict(status="REPLAY_CANDIDATE_PASS" if all(v==PASS for v in states.values()) else "FAIL",
                    dimensions=states,errors=self.errors,counts=self.metrics,formalAcceptance=False)

def coverage(ch,actual,expected,label):
    # Inputs are iterables of keys, including mappings keyed by process/environment.
    # Counter(mapping) treats VALUES as counts; explicitly iterate to count keys.
    ac=Counter(iter(actual));ex=Counter(iter(expected))
    for k in sorted(ex.keys()-ac.keys()):ch.fail(C,"MISSING_KEY",label+":"+k)
    for k in sorted(ac.keys()-ex.keys()):ch.fail(C,"EXTRA_KEY",label+":"+k)
    for k,n in ac.items():
        if n>ex.get(k,0) and k in ex:ch.fail(C,"DUPLICATE_KEY",label+":"+k)
        if 0<n<ex.get(k,0):ch.fail(C,"MISSING_KEY",label+":"+k)

def verify(files, trusted_manifest, trusted_history, expected_head, provisional=False):
    """All trusted bytes/HEAD must come from outside the archive. No accepted status is issued."""
    ch=Checks()
    ck=ch.check
    def load(n):return json.loads(files[n])
    try:
        if not provisional and not sealed(files):
            ch.fail(E,"HASH_MISMATCH","sealed file set/hash")
            ch.blocked.update((C,K,I))
            return ch.result()
    except Exception as ex:
        ch.fail(E,"HASH_MISMATCH",repr(ex));ch.blocked.update((C,K,I));return ch.result()
    try:
        m=json.loads(trusted_manifest);mode=m["mode"]
        need(trusted_manifest==canonical(manifest(mode)),"untrusted manifest/model mismatch")
        run=load("run.json");rid=run["runId"]
        need(run["mode"]==mode,"run mode")
        planned=[a for e in m["environments"] for a in e["events"]]
        actions={a["key"]:a for a in planned}
        envs={e["id"]:e for e in m["environments"]}
        uuid=load("server.json")["uuid"]
        ck(E,run["head"]==expected_head and re.fullmatch(r"[0-9a-f]{40}",expected_head) is not None
           and run["formalAcceptance"] is False,"HEAD","run.json")
        ck(E,run.get("manifestSha256")==sha(trusted_manifest) and files["manifest.json"]==trusted_manifest,"MANIFEST_HASH","manifest.json")
        ck(E,files["historical-evidence.json"]==trusted_history,"HISTORICAL_REFERENCE","historical-evidence.json")
        from history import validate_index
        history=validate_index(trusted_history)
        hr=load("historical-review.json")
        ck(E,hr["head"]==expected_head and hr["indexSha256"]==sha(trusted_history) and hr["status"]=="REFERENCE_AND_SOURCE_CONTINUITY_VERIFIED" and hr["continuity"]["sourceContinuous"] is True and hr["rawEvidenceReverified"] is False,"HISTORICAL_REFERENCE","actual history review")
        ck(E,sorted(r["reportId"] for r in history["reports"])==[f"RPT-{i:02}" for i in range(5,14)],
           "HISTORICAL_REFERENCE","trusted index coverage")
        ck(E,load("inputs-before.json")==load("inputs-after.json") and bool(load("inputs-before.json")),"INPUT_HASH","inputs")
        ck(E,load("history-protection.json").get("protected") is True and load("history-protection.json").get("head")==expected_head,
           "HISTORY_PROTECTION","git")
        ck(E,load("jars.json").get("mysql-connector-j-26.10.0.jar")==DRIVER_SHA,"DRIVER_HASH","jars")
        ck(E,load("server.json")==dict(uuid=uuid,version="8.4.11",system="UTC",initialGlobal="SYSTEM") and bool(uuid),"DB_BASELINE","server")
        reports=[ET.fromstring(v) for n,v in files.items() if n.startswith("test-reports/TEST-") and n.endswith(".xml")]
        ck(E,bool(reports) and any("Exp14ReaderContractTest" in r.attrib.get("name","") for r in reports)
           and all(int(r.attrib[k])==0 for r in reports for k in ("failures","errors","skipped")),"BUILD_TESTS","surefire")
        if not provisional:
            ck(E,load("cleanup.json")==dict(status="OK",owned=load("owned.json")) and load("owned-before-cleanup.json")==load("owned.json"),
               "CLEANUP","ownership")
        commands=files["commands.log"].decode()
    except Exception as ex:
        ch.fail(E,"METADATA",repr(ex));ch.blocked.update((C,K,I));return ch.result()

    traces={}; trace_role={}; boot_ids={}; process_expected={}
    try:
        processes=rows(files["processes.jsonl"])
        for env in envs.values():
            for role in env["roles"]:
                name=env["id"]+"-"+role
                process_expected[name]=(env,role)
        starts=[r for r in processes if r["event"]=="START"]
        exits=[r for r in processes if r["event"]=="EXIT"]
        coverage(ch,[r["name"] for r in starts],process_expected,"process START")
        coverage(ch,[r["name"] for r in exits],process_expected,"process EXIT")
        ck(E,len(processes)==len(starts)+len(exits)+sum(r["event"]=="READY" for r in processes),"PROCESS_EVENT","unexpected event")
        expected_logs={"jvm-logs/"+n+".log" for n in process_expected}
        coverage(ch,[n for n in files if n.startswith("jvm-logs/") and n.endswith(".log")],expected_logs,"JVM logs")
        for name,(env,role) in process_expected.items():
            log="jvm-logs/"+name+".log"
            if log not in files:continue
            envlines=[];boots=[];initial=[];end=[];case_order=[]
            for line in files[log].decode().splitlines():
                if not line.startswith("EXP12\t"):continue
                kind,f=decode_line(line)
                if kind=="ENV":envlines.append(f);continue
                if kind in ("BOOT","EXP14_BOOT"):boots.append(f);continue
                if kind=="STATE" and len(f)==1:initial.append(f[0]);continue
                if kind=="EXP14_END":end.append(f);continue
                need(bool(f),"missing case")
                key=f[0]
                ck(E,trace_role.setdefault(key,name)==name,"TRACE_ROLE",key)
                traces.setdefault(key,[]).append((kind,f[1:]))
                if kind=="EXP14_ACTION_DONE":case_order.append(key)
            expected_env=[env["jvm"],env["jvm"],"25.0.2+10-LTS","Eclipse Adoptium","2025b",env["globalZone"],env["jvm"]]
            good=envlines==[expected_env]
            ck(E,good,"ENVIRONMENT_MISMATCH",name)
            ck(C,good,"ENVIRONMENT_MISMATCH",name)
            start=[r for r in starts if r["name"]==name];exit_=[r for r in exits if r["name"]==name]
            if len(start)!=1 or len(exit_)!=1:continue
            a,b=start[0],exit_[0]
            main={"HTTP":HTTP_MAIN,"READER":READER_MAIN,"NEGATIVE_WRITER":NEG_MAIN}[role]
            ck(E,a["pid"]==b["pid"] and a["log"]==log and "-Duser.timezone="+env["jvm"] in a["command"]
               and main in a["command"] and a["startedNs"]<=b["finishedNs"] and b["exitCode"] in ((-15,143) if role=="HTTP" else (0,)),
               "PROCESS_IDENTITY",name)
            if role!="NEGATIVE_WRITER":
                need(len(boots)==len(initial)==1,"boot shape "+name)
                boot=boots[0];state=(boot[2] if role=="HTTP" else boot[1]).split("|")
                ck(E,boot[0]==str(a["pid"]) and initial==["|".join(state)] and state_ok(state,uuid,env["globalZone"]),
                   "SESSION_CONTRACT",name+"/BOOT")
                boot_ids[name]=state[0]
            if role=="READER":
                rr=[a for a in env["events"] if a["op"]=="reader"]
                ck(C,case_order==[a["key"] for a in rr] and end==[[str(len(rr))]],"READER_ORDER",name)
                ck(E,files["inputs/"+env["id"]+"-reader.tsv"].decode()=="\n".join(wire(rid,a) for a in rr)+"\n",
                   "READER_INPUT",name)
        ck(E,len(set(boot_ids.values()))==len(boot_ids),"CONNECTION_IDENTITY","distinct roles")
        observed=rows(files["environment.jsonl"])
        coverage(ch,[r["env"] for r in observed],envs,"global")
        for r in observed:
            env=envs[r["env"]]
            ck(E,r["stdout"].strip().split("\t")==[env["globalZone"],uuid] and r["resources"]==load("owned.json"),"GLOBAL_STATE",r["env"])
        expected_trace=[a["key"] for a in planned if a["op"] in ("http","reader","negative-writer")]
        coverage(ch,traces.keys(),expected_trace,"trace")
    except Exception as ex:
        ch.fail(E,"TRACE_PARSE",repr(ex));ch.fail(C,"TRACE_COVERAGE","unavailable")
    try:
        http=rows(files["http.jsonl"]);cli=rows(files["cli.jsonl"]);events=rows(files["events.jsonl"])
        completed=rows(files["reader-completed.jsonl"])
        reader_timing=rows(files["reader-timing.jsonl"])
        coverage(ch,[r["key"] for r in reader_timing],[a["key"] for a in planned if a["op"]=="reader"],"READER_TIMING")
        timing_map={r["key"]:r for r in reader_timing}
        aggregates=rows(files["reader-storage-timing.jsonl"])
        expected_agg={(env["id"]+"-READER",s) for env in envs.values() for s in ("ts","dt","us")}
        ck(E,len(aggregates)==len(expected_agg) and {(x["process"],x["storage"]) for x in aggregates}==expected_agg,"READER_TIMING","storage coverage")
        for x in aggregates:
            group=[d for d in reader_timing if d["process"]==x["process"] and d["storage"]==x["storage"]]
            ck(E,x["actions"]==len(group) and x["durationNs"]==sum(d["durationNs"] for d in group),"READER_TIMING","storage aggregate")
        for label,records,op in (("HTTP",http,"http"),("CLI",cli,"cli"),("READER",completed,"reader")):
            coverage(ch,[r["key"] for r in records],[a["key"] for a in planned if a["op"]==op],label)
        coverage(ch,[r["key"] for r in events],[a["key"] for a in planned if a["op"]!="reader"],"events")
        ck(E,[r["key"] for r in events]==[a["key"] for a in planned if a["op"]!="reader"],"ACTION_ORDER","events")
        ck(E,all(r.get("executionStatus")=="SUCCESS" and r["durationNs"]>=0 for r in events),"ACTION_STATUS","events")
        ck(E,[r["key"] for r in completed]==[a["key"] for a in planned if a["op"]=="reader"],"READER_ORDER","completion")
        hmap={r["key"]:r for r in http};cmap={r["key"]:r for r in cli};emap={r["key"]:r for r in events}
        for r in http+cli:
            full=emap.get(r["key"],{})
            ck(E,all(full.get(k)==v for k,v in r.items()),"RAW_EVENT_LINK",r["key"])
        ck(E,set(hmap)=={k for k,a in actions.items() if a["op"]=="http" and k in traces} and len(http)==len(hmap),
           "HTTP_LINK","client/server")
        ck(E,len(cli)==len(cmap),"CLI_LINK","unique")
        ch.metrics.update(http=len(http),cli=len(cli),reader=len(completed),processStarts=len(starts) if "starts" in locals() else 0)
    except Exception as ex:
        ch.fail(E,"RAW_PARSE",repr(ex));ch.fail(C,"RAW_COVERAGE","unavailable")
        ch.blocked.update((K,I));return ch.result()

    values=[]; actual_queries={}
    for a in planned:
        key=a["key"];op=a["op"];env=envs[a["group"].split("-",1)[0]]
        t=traces.get(key,[])
        role=env["id"]+"-"+a["role"]
        try:
            if op=="cli":
                if key not in cmap:continue
                r=cmap[key];q=cli_query(rid,a)
                ck(E,r["query"]==q and r["exitCode"]==0 and "STDIN:\n"+q in commands,"CLI_TRANSCRIPT",key)
                lines=r["stdout"].rstrip("\n").splitlines()
                st=lines[0].split("\t")
                ck(E,len(st)==5 and st[0].isdigit() and st[1:]==[uuid,a["session"],env["globalZone"],"UTC"],"CLI_STATE",key)
                actual=None if len(lines)==1 else lines[1].split("\t")
                ck(K,len(lines) in (1,2) and actual==cli_expected(rid,a),"WRONG_PHYSICAL",key)
                values.append((a,None if actual is None else actual[1:]))
                continue
            if not t:continue
            ck(E,trace_role.get(key)==role,"TRACE_ROLE",key)
            if op!="negative-writer":
                ss=one(t,"STATE")[0].split("|")
                ck(E,state_ok(ss,uuid,env["globalZone"]) and ss[0]==boot_ids.get(role),"SESSION_CONTRACT",key)
                ck(E,not rec(t,"GUARD"),"UNEXPECTED_GUARD",key)
            if op=="http":
                if key not in hmap:continue
                r=hmap[key];method,path,payload=http_request(rid,a);srv=one(t,"HTTP")
                ck(E,r["method"]==method and r["url"]=="http://127.0.0.1:19012"+path and r["requestHeaders"]["X-Exp12-Case"]==key
                   and (srv[0],srv[1],srv[3],srv[6],srv[7],srv[-1])==(method,path,key,r["requestBody"] or "",str(r["status"]),r["responseBody"]),
                   "HTTP_LINK",key)
                ck(K,(json.loads(r["requestBody"]) if r["requestBody"] is not None else None)==payload,"WRONG_INPUT",key)
                status,expected=http_expected(rid,a)
                actual=normalize_http(rid,a,json.loads(r["responseBody"]),r["status"])
                ck(K,actual==normalize_http(rid,a,expected,status),"WRONG_VALUE",key)
                values.append((a,actual))
                sqls=expected_http_sql(rid,a)
                ck(K,rec(t,"TX")==[[a["expected"]["transaction"],key]],"WRONG_TRANSACTION",key)
                dml=[x for x in a["expected"]["sql"] if x in ("INSERT","UPDATE")]
                ck(K,rec(t,"DML")==[[v,a["storage"],physical_id(rid,a["group"],a["order"]),"1"] for v in dml],"WRONG_DML",key)
                if a["operation"]=="get":
                    d=one(t,"DOMAIN")
                    from model import order
                    row=order(a["order"],a["checkpoint"]=="final")
                    expected_domain=["GET",physical_id(rid,a["group"],a["order"]),iso(row["created"]),iso(row["expired"]),
                                     "<NULL>" if row["paid"] is None else iso(row["paid"]),row["settlement"] or "<NULL>",ZONE]
                    domain=[*d[:2],iso(instant_value(d[2])),iso(instant_value(d[3])),
                            "<NULL>" if d[4]=="<NULL>" else iso(instant_value(d[4])),*d[5:]]
                    ck(K,domain==expected_domain and actual==normalize_http(rid,a,expected,status),"WRONG_VALUE",key+"/domain")
            elif op=="reader":
                ck(E,one(t,"EXP14_ACTION")[:3]==[a["operation"],a["storage"],scope(rid,a["group"])] and one(t,"EXP14_ACTION")[3]=="|".join(ss),
                   "READER_ACTION_LINK",key)
                ck(C,one(t,"EXP14_ACTION_DONE")==[],"READER_DONE",key)
                storage,start_time,end_time,duration,success=one(t,"EXP14_ACTION_TIMING")
                tm=timing_map[key]
                ck(E,storage==a["storage"] and int(duration)>=0 and success=="SUCCESS" and start_time.endswith("Z") and end_time.endswith("Z")
                   and tm==dict(key=key,storage=storage,startedAtUtc=start_time,finishedAtUtc=end_time,durationNs=int(duration),status=success,process=role),
                   "READER_TIMING",key)
                ck(K,rec(t,"TX")==[["ROLLBACK",key]],"WRONG_TRANSACTION",key)
                actual=reader_value(rid,a,t)
                code="WRONG_BUCKET" if a.get("category")=="bucket" else "WRONG_MEMBER" if "members" in actual and actual["members"]!=a["expected"]["members"] else "WRONG_VALUE"
                ck(K,actual==a["expected"],code,key)
                values.append((a,actual))
                if "members" in actual:actual_queries[key]=actual
                sqls=expected_reader_sql(rid,a)
            else:
                before=one(t,"EXP14_NEG_BEFORE");after=one(t,"EXP14_NEG_AFTER")[0].split("|")
                bs=before[1].split("|")
                ck(E,state_ok(bs,uuid,env["globalZone"]) and state_ok(after,uuid,env["globalZone"],"-05:00") and bs[0]==after[0],
                   "NEG_STATE",key)
                ck(K,one(t,"EXP14_NEG_GUARD_REJECTED")==["EXP13_SESSION_CONTRACT","08004"]
                   and rec(t,"GUARD")==[["EXP13_SESSION_CONTRACT","|".join(after)]],"NEG_GUARD",key)
                oid=physical_id(rid,a["group"],a["order"])
                times=a["expected"]["binds"]
                wr=one(t,"EXP14_NEG_WRITTEN")
                ck(K,wr[0]==oid and list(map(instant_value,wr[1:]))==times,"NEG_WRITE",key)
                ck(K,rec(t,"TX")==[["COMMIT",key]],"WRONG_TRANSACTION",key)
                sqls=[("INSERT INTO exp12_order_ts ("+FIELDS+") VALUES (?,?,?,?,?,?)",None,
                       [string_binding(1,oid),*[event_binding("ts",i,v) for i,v in enumerate(times,2)],date_binding(5,"2027-01-01"),string_binding(6,ZONE)])]

            blocks=trace_parts(t);maps=rec(t,"MAP")
            ck(C,len(blocks)==len(sqls) and len(maps)==sum(x[1] is not None for x in sqls),"SQL_COVERAGE",key)
            for index,(b,(sql,mapper,bindings)) in enumerate(zip(blocks,sqls)):
                ck(K,sql_compact(b["sql"])==sql_compact(sql),"WRONG_SQL",key)
                ck(K,[compact_binding(x) for x in b["bind"]]==bindings,"WRONG_BIND",key)
                ck(E,len(b["exec"])==1 and b["exec"][0][2]=="-" and b["exec"][0][1].endswith("ClientPreparedStatement"),
                   "EXEC_EVIDENCE",key)
                if mapper is not None and index<len(maps):
                    ck(K,maps[index][0].rsplit(".",1)[-1]==mapper and sql_compact(maps[index][1])==sql_compact(sql),"WRONG_MAP",key)
                if sql.lstrip().upper().startswith("SELECT"):
                    ck(E,bool(b["read"]) and any(f[:2]==["next","false"] for f in b["read"]),"READ_EVIDENCE",key)
                elif sql.lstrip().upper().startswith(("INSERT","UPDATE")):
                    ck(K,len(b["exec"])==1 and b["exec"][0][0] in ("execute","executeUpdate") and b["exec"][0][3] in ("false","1"),"DML_EXEC",key)
            if op=="reader" and "members" in actual and len(blocks)>=2:
                ids=[logical_id(rid,a["group"],f[3]) for f in blocks[-2]["read"] if f[0]=="getString"]
                numbers=[int(f[3]) for f in blocks[-1]["read"] if f[0] in ("getLong","getInt")]
                ck(K,ids==actual["members"] and numbers==[actual["count"]],"WRONG_BUCKET" if a.get("category")=="bucket" else "WRONG_MEMBER",key+"/SQL_READ")
        except Exception as ex:
            ch.fail(K,"VALUE_PARSE",key+":"+repr(ex))
            # Malformed/missing required structural trace cannot become a semantic PASS.
            if not t and op!="cli":ch.fail(E,"TRACE_MISSING",key)

    for a in planned:
        if a.get("category")!="total" or a["key"] not in actual_queries:continue
        x=a["expected"];child=children(x["kind"],x["label"])
        if child:
            keys=[a["key"].removesuffix("/total")+"/bucket/"+label for _,label in child]
            ck(K,all(k in actual_queries for k in keys) and partition(actual_queries[a["key"]],[actual_queries[k] for k in keys if k in actual_queries]),
               "WRONG_BUCKET",a["key"]+"/partition")
    same,across=equivalence(values)
    expected_same,expected_across=equivalence([(a,None) for a in planned if a["op"]!="negative-writer"])
    for groups,expected_groups,label in ((same,expected_same,"same-storage"),(across,expected_across,"cross-storage")):
        ck(C,set(groups)==set(expected_groups),"EQUIVALENCE_COVERAGE",label)
        for key,vals in groups.items():
            ck(C,len(vals)==len(expected_groups.get(key,[])),"EQUIVALENCE_COVERAGE",label+":"+str(key))
            ck(I,all(v==vals[0] for v in vals),"INCONSISTENT",label+":"+str(key))
    ch.metrics.update(actualValues=len(values),sameStorageGroups=len(same),crossStorageGroups=len(across))
    if ch.errors[C]:
        ch.blocked.update((K,I))
        # Coverage failures preclude full semantic evaluation; retain partial diagnostics.
        ch.metrics["partialSemanticDiagnostics"]={d:ch.errors[d] for d in (K,I)}
        ch.errors[K]=[];ch.errors[I]=[]
    return ch.result()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path);p.add_argument("--sha256",required=True)
    p.add_argument("--manifest",required=True,type=Path);p.add_argument("--history",required=True,type=Path)
    p.add_argument("--head",required=True);p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    try: result=verify(read_archive(a.archive,a.sha256),a.manifest.read_bytes(),a.history.read_bytes(),a.head)
    except Exception as ex:
        c=Checks();c.fail(E,"ARCHIVE_INPUT",repr(ex));c.blocked.update((C,K,I));result=c.result()
    with a.output.open("xb") as f:f.write(canonical(result))
    print(result["status"],json.dumps(result["dimensions"]),flush=True)
    return 0 if result["status"]=="REPLAY_CANDIDATE_PASS" else 1

if __name__=="__main__":raise SystemExit(main())
