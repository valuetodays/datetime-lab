#!/usr/bin/env python3
"""EXP-13 independent replay of ordered raw HTTP/JDBC/CLI/process evidence."""
from __future__ import annotations
import argparse
import base64
from collections import Counter, defaultdict
from datetime import timedelta
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from model import (actions, manifest_sha, sha, oid, response, physical, cli_query, request,
                   business_sql, T0, E0, P0, PAY_INPUT, DATE, ZONE, iso, micros)

DIMS=("Coverage","Correctness","Consistency","Evidence Valid")
C,K,I,E=DIMS
DRIVER_SHA="cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e"
ZERO={"UTC","GMT","Z","+00:00","GMT+00:00","Etc/UTC"}
MODES={"STRICT_TRANS_TABLES","NO_ZERO_IN_DATE","NO_ZERO_DATE","ERROR_FOR_DIVISION_BY_ZERO","NO_ENGINE_SUBSTITUTION"}
FIELDS="order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone"

def json_bytes(v):
    return (json.dumps(v,ensure_ascii=False,indent=2)+"\n").encode()

def jsonl(v):
    return "".join(json.dumps(x,ensure_ascii=False)+"\n" for x in v).encode()

def rows(raw):
    return [json.loads(l) for l in raw.decode().splitlines() if l.strip()]

def seal(files):
    files["evidence-hashes.json"]=json_bytes({n:sha(v) for n,v in files.items() if n!="evidence-hashes.json"})

def decode_line(line):
    prefix,kind,*raw=line.split("\t")
    if prefix!="EXP12":
        raise ValueError("unexpected trace prefix")
    return kind,[base64.b64decode(s,validate=True).decode() for s in raw]

def encode_line(kind,fields):
    return "EXP12\t"+kind+"\t"+"\t".join(base64.b64encode(s.encode()).decode() for s in fields)

def state_ok(state,uuid,g,s):
    return (len(state)==16 and state[0].isdigit() and state[1:7]==[uuid,g,s,"UTC",state[5],"lab_exp10@%"]
            and MODES.issubset(state[5].split(",")) and "TIME_TRUNCATE_FRACTIONAL" not in state[5].split(",")
            and state[7] in ZERO and state[8:11]==["UTC","true","true"]
            and "26.10.0" in state[11] and state[12:16]==["8.4.11","false","true","false"])

def compact_sql(s):
    return re.sub(r"\s+","",s).lower()

def expected_sql(storage,verb):
    t="exp12_order_"+storage
    return compact_sql({
        "INSERT":"INSERT INTO "+t+" ("+FIELDS+") VALUES (?,?,?,?,?,?)",
        "SELECT":"SELECT "+FIELDS+" FROM "+t+" WHERE order_id = ?",
        "UPDATE":"UPDATE "+t+" SET paid_at = ?, settlement_date = ? WHERE order_id = ? AND paid_at IS NULL"
    }[verb])

def event_value(s,t):
    if s=="ts":
        return iso(t)
    if s=="dt":
        return iso(t)[:-1]+"000"
    return str(micros(t))

def binding_contract(run_id,e):
    s=e["storage"]; id_=oid(run_id,e["order"])
    method,typ,mysql={"ts":("setTimestamp","java.sql.Timestamp","TIMESTAMP"),
                       "dt":("setObject","java.time.LocalDateTime","DATETIME"),
                       "us":("setLong","java.lang.Long","BIGINT")}[s]
    def val(i,t):
        return [method,str(i),typ,event_value(s,t),mysql]
    key=["setString","1","java.lang.String",id_,"VARCHAR"]
    if e["action"] in ("create","negative-write"):
        return [key,val(2,T0),val(3,E0),
            ["setNull","4","java.lang.Integer","-5" if s=="us" else "93","NULL"],
            ["setNull","5","java.lang.Integer","91","NULL"],
            ["setString","6","java.lang.String",ZONE,"VARCHAR"]]
    if e["action"]=="pay":
        return [key,val(1,P0),["setObject","2","java.time.LocalDate",DATE,"DATE"],
                ["setString","3","java.lang.String",id_,"VARCHAR"]]
    return [key]

def read_contract(run_id,e):
    s=e["storage"]; id_=oid(run_id,e["order"])
    method,typ={"ts":("getTimestamp","java.sql.Timestamp"),"dt":("getObject","java.time.LocalDateTime"),"us":("getLong","java.lang.Long")}[s]
    wrong=e["expected"]=="wrong"
    paid=e["action"]=="get" and e["expected"]=="P"
    t,e0=(T0+timedelta(hours=5),E0+timedelta(hours=5)) if wrong else (T0,E0)
    return [["getString","order_id","java.lang.String",id_],
            [method,"created_at",typ,event_value(s,t)],
            [method,"expired_at",typ,event_value(s,e0)],
            [method,"paid_at",typ,event_value(s,P0)] if paid else
                [method,"paid_at","java.lang.Long","0"] if s=="us" else [method,"paid_at","<NULL>","<NULL>"],
            ["getObject","settlement_date","java.time.LocalDate" if paid else "<NULL>",DATE if paid else "<NULL>"],
            ["getString","business_time_zone","java.lang.String",ZONE]]

def verify(files,provisional=False):
    errors={d:[] for d in DIMS}
    def check(d,ok,msg):
        if not ok:
            errors[d].append(msg)
    def load(n):
        return json.loads(files[n])
    counts={}
    try:
        run=load("run.json")
        planned=actions(run["mode"])
        run_id=run["runId"]
        uuid=load("server.json")["uuid"]
        commands=files["commands.log"].decode()
        check(E,bool(re.fullmatch(r"[0-9a-f]{40}",run["head"])) and run["formalAcceptance"] is False,"run identity")
        check(E,run["manifestSha256"]==manifest_sha() and sha(files["manifest.json"])==manifest_sha(),"manifest SHA")
        check(E,load("inputs-before.json")==load("inputs-after.json") and bool(load("inputs-before.json")),"controlled input hashes")
        check(E,commands.count(run["head"])>=2,"HEAD command evidence")
        check(E,load("jars.json").get("mysql-connector-j-26.10.0.jar")==DRIVER_SHA,"driver hash")
        check(E,load("server.json")=={"uuid":uuid,"version":"8.4.11","system":"UTC","initialGlobal":"SYSTEM"} and bool(uuid),"server baseline")
        reports=[ET.fromstring(v) for n,v in files.items() if n.startswith("TEST-") and n.endswith(".xml")]
        check(E,len(reports)==6 and sum(int(r.attrib["tests"]) for r in reports)==26 and all(int(r.attrib[k])==0 for r in reports for k in ("failures","errors","skipped")),"Java regression reports")
        check(E,"Ran 8 tests" in commands and "Ran 7 tests" in commands,"Python selftest evidence")
        if not provisional:
            check(E,load("evidence-hashes.json")=={n:sha(v) for n,v in files.items() if n!="evidence-hashes.json"},"file hash/set mismatch")
            check(E,load("cleanup.json")=={"status":"OK","owned":load("owned.json")} and load("owned-before-cleanup.json")==load("owned.json"),"cleanup ownership and container continuity")
            check(E,load("result.json").get("status")=="RUNTIME_PASS","runtime status")
    except Exception as ex:
        errors[E].append("metadata: "+repr(ex))
        errors[C].append("cannot reconstruct planned actions")
        return report(errors,counts)
    try:
        raw=rows(files["events.jsonl"])
        actual={r["key"]:r for r in raw}
        check(C,[(r["key"],r["op"]) for r in raw]==[(p["key"],p["op"]) for p in planned],"ordered action key coverage")
        check(E,all("error" not in r for r in raw),"runtime action error")
    except Exception as ex:
        errors[C].append("events: "+repr(ex))
        return report(errors,counts)

    starts={p["app"]:p for p in planned if p["op"]=="start"}
    logs={"app-"+app+".log" for app in starts}
    check(C,{n for n in files if n.startswith("app-") and n.endswith(".log")}==logs,"application log set")
    trace=defaultdict(list)
    trace_app={}
    boots={}
    for app,p in starts.items():
        try:
            envs=[]; boot=[]; initial=[]
            for line in files["app-"+app+".log"].decode().splitlines():
                if not line.startswith("EXP12\t"):
                    continue
                kind,f=decode_line(line)
                if kind=="ENV":
                    envs.append(f)
                elif kind=="BOOT":
                    boot.append(f)
                elif kind=="STATE" and len(f)==1:
                    initial.append(f[0].split("|"))
                else:
                    key=f[0]
                    check(E,trace_app.setdefault(key,app)==app,"cross-log trace key "+key)
                    trace[key].append((kind,f[1:]))
            check(E,envs==[[p["jvm"],p["jvm"],"25.0.2+10-LTS","Eclipse Adoptium","2025b",p["global"],p["jvm"]]],"JVM actual ENV "+app)
            check(E,len(boot)==1 and len(initial)==1,"boot state count "+app)
            if len(boot)==1 and len(initial)==1:
                b=boot[0]; st=b[2].split("|")
                check(E,len(b)==7 and b[1]==p["mode"] and b[3:]==["1","0","0","0"] and st==initial[0] and state_ok(st,uuid,p["global"],"+00:00"),"boot actual state "+app)
                boots[app]=(b[0],st[0])
        except Exception as ex:
            errors[E].append("app log "+app+": "+repr(ex))
    expected_trace={p["key"] for p in planned if p["op"] in ("http","control")}
    check(C,set(trace)==expected_trace,"server request trace key coverage")
    check(E,set(trace)=={p["key"] for p in planned if p["op"] in ("http","control") and p["key"] in actual},"client/server trace key relationship")

    def rec(key,kind):
        return [f for k,f in trace[key] if k==kind]

    live={}
    roles={}
    cli_ids=[]
    previous=-1
    current_global=None
    groups=defaultdict(list)
    expected_groups=Counter()
    physical_groups=defaultdict(list)
    expected_physical=Counter()
    for p in planned:
        if p["op"]=="http" and p["action"]=="get" and p["expected"] in ("U","P"):
            expected_groups[p["expected"]]+=1
        if p["op"]=="cli" and p["expected"] in ("U","P"):
            expected_physical[(p["storage"],p["session"],p["expected"])]+=1

    def role_id(role,st,g,s,key):
        check(E,state_ok(st,uuid,g,s),"actual connection state "+key)
        check(E,roles.setdefault(role,st[0])==st[0],"physical role changed "+role+" "+key)

    def transcript(r,q):
        check(E,r["query"]==q and "STDIN:\n"+q+"\n\n"+r["stdout"] in commands,"CLI transcript "+r["key"])

    def request_trace(p,r,method,path,payload):
        key=p["key"]
        check(E,trace_app.get(key)==p["app"],"request wrong application "+key)
        expected_url="http://127.0.0.1:"+str(starts[p["app"]]["port"])+path
        check(E,r["method"]==method and r["url"]==expected_url and r["requestHeaders"]["X-Exp12-Case"]==key,"HTTP route/role "+key)
        check(K,(json.loads(r["requestBody"]) if r["requestBody"] is not None else None)==payload,"HTTP input "+key)
        server=rec(key,"HTTP")
        check(E,len(server)==1 and (server[0][0],server[0][1],server[0][3],server[0][6],server[0][7],server[0][-1])==(method,path,key,r["requestBody"] or "",str(r["status"]),r["responseBody"]),"raw client/server HTTP mismatch "+key)
        check(E,bool(trace[key]) and trace[key][-1][0]=="HTTP","HTTP terminal record "+key)
        return json.loads(r["responseBody"])

    for p in planned:
        key=p["key"]; op=p["op"]; r=actual.get(key)
        if r is None:
            errors[E].append("missing action evidence "+key)
            continue
        try:
            check(E,previous<=r["startNs"]<=r["endNs"],"action chronology "+key)
            previous=r["endNs"]
            check(E,r["activeBefore"]==live,"live JVM before "+key)
            if op=="start":
                app=p["app"]; pid=r["pid"]
                check(E,app not in live and pid not in live.values() and r["startNs"]<=r["startedNs"]<=r["readyNs"]<=r["endNs"],"JVM start identity "+key)
                check(E,boots.get(app,(None,None))[0]==str(pid) and r["log"]=="app-"+app+".log","boot process association "+key)
                check(E,r["command"][0]=="java" and "-Duser.timezone="+p["jvm"] in r["command"] and "io.github.valuetodays.datetime.ordercross.Exp13Main" in r["command"] and "--server.port="+str(p["port"]) in r["command"] and "--exp13.control-mode="+p["mode"] in r["command"] and "--exp13.initial-global="+p["global"] in r["command"] and "--exp13.expected-jvm-zone="+p["jvm"] in r["command"] and "$ "+" ".join(r["command"]) in commands,"actual launch command "+key)
                check(E,current_global==p["global"],"start Global "+key)
                live[app]=pid
                role={"G02-A":"A1","G02-B":"B1"}.get(app,app)
                if app in boots:
                    roles[role]=boots[app][1]
            elif op=="stop":
                app=p["app"]
                check(E,live.get(app)==r["pid"] and r["exitCode"] in (-15,143) and r["startNs"]<=r["stoppedNs"]<=r["endNs"],"JVM stop identity "+key)
                live.pop(app,None)
            elif op=="global":
                current_global=p["global"]
                q="SET GLOBAL time_zone='"+current_global+"';\nSELECT @@global.time_zone,@@server_uuid;"
                transcript(r,q)
                check(E,r["stdout"].strip().split("\t")==[current_global,uuid],"Global applied "+key)
            elif op=="cli":
                check(E,p["global"]==current_global,"CLI expected Global "+key)
                transcript(r,cli_query(run_id,p))
                lines=r["stdout"].strip().splitlines()
                st=lines[0].split("\t")
                check(E,len(st)==5 and st[0].isdigit() and st[1:]==[uuid,p["session"],p["global"],"UTC"],"CLI identity "+key)
                cli_ids.append(st[0])
                value=None if len(lines)==1 else lines[1].split("\t")
                check(K,len(lines) in (1,2) and value==physical(run_id,p),"physical row "+key)
                if p["expected"] in ("U","P") and value is not None:
                    physical_groups[(p["storage"],p["session"],p["expected"])].append(tuple(value[1:]))
            elif op=="native":
                q="SELECT CONNECTION_ID(),@@server_uuid,@@session.time_zone,@@global.time_zone,@@system_time_zone,CURRENT_USER();"
                transcript(r,q)
                st=r["stdout"].strip().split("\t")
                check(E,len(st)==6 and st[0].isdigit() and st[1:]==[uuid,p["session"],p["global"],"UTC","lab_exp10@%"] and current_global==p["global"],"native Global inheritance "+key)
                cli_ids.append(st[0])
            elif op=="closed":
                q="SELECT COUNT(*) FROM information_schema.PROCESSLIST WHERE ID="+roles[p["role"]]+";"
                check(E,r["query"]==q and bool(r["attempts"]) and r["attempts"][-1].strip()=="0" and all("STDIN:\n"+q+"\n\n"+v in commands for v in r["attempts"]),"old physical ID closed "+key)
            elif op=="control":
                check(E,p["app"] in live and set(live)=={"G02-A","G02-B"} and current_global==p["global"],"two live applications "+key)
                body=request_trace(p,r,"POST","/internal/exp13/"+p["action"],None)
                check(K,r["status"]==200,"control HTTP "+key)
                states=[body["state"]] if p["action"]=="state" else [body["before"],body["after"]]
                names={"state":["STATE"],"pollute":["POLLUTE_BEFORE","POLLUTE_AFTER"],"rebuild":["REBUILD_BEFORE","REBUILD_AFTER"]}[p["action"]]
                check(E,rec(key,"CONTROL")==[[n,"|".join(s)] for n,s in zip(names,states,strict=True)],"control raw state trace "+key)
                for role,session,state in zip(p["roles"],p["states"],states,strict=True):
                    role_id(role,state,p["global"],session,key)
                check(E,not any(rec(key,x) for x in ("SQL","MAP","BIND","EXEC","DML")),"control not business SQL "+key)
            elif op=="http":
                check(E,p["app"] in live and current_global==p["global"],"HTTP application/global "+key)
                if p["group"]=="G02":
                    check(E,set(live)=={"G02-A","G02-B"},"G02 simultaneous live JVMs "+key)
                method,path,payload=request(run_id,p)
                body=request_trace(p,r,method,path,payload)
                status,expected=response(run_id,p)
                comparable={k:body.get(k) for k in expected} if p["action"]=="negative-write" else body
                check(K,(r["status"],comparable)==(status,expected),"independent HTTP value "+key)
                if p["action"]=="get" and p["expected"] in ("U","P"):
                    groups[p["expected"]].append(tuple(body.get(f) for f in ("createdAt","expiredAt","paidAt","settlementDate","businessTimeZone")))
                neg=p["action"]=="negative-write"
                rejected=p["expected"]=="rejected"
                role=p.get("role",p["app"])
                if neg:
                    controls=rec(key,"CONTROL")
                    check(E,len(controls)==2 and [f[0] for f in controls]==["NEG_BEFORE","NEG_AFTER"],"NEG writer actual states "+key)
                    if len(controls)==2:
                        a,b=(f[1].split("|") for f in controls)
                        role_id(role,a,p["global"],"+00:00",key)
                        role_id(role,b,p["global"],"-05:00",key)
                        check(E,body.get("state")==b,"NEG HTTP state evidence "+key)
                else:
                    ss=rec(key,"STATE")
                    check(E,len(ss)==1,"business connection state count "+key)
                    if len(ss)==1:
                        st=ss[0][0].split("|")
                        role_id(role,st,p["global"],p["session"],key)
                        if rejected:
                            check(K,rec(key,"GUARD")==[["EXP13_SESSION_CONTRACT","|".join(st)]],"explicit guard rejection "+key)
                verbs=business_sql(p)
                sqls=rec(key,"SQL"); maps=rec(key,"MAP"); execs=rec(key,"EXEC")
                check(C,len(sqls)==len(execs)==len(verbs) and len(maps)==(0 if neg else len(verbs)),"SQL/MAP/EXEC coverage "+key)
                check(K,[compact_sql(f[0]) for f in sqls]==[expected_sql(p["storage"],v) for v in verbs],"actual SQL text "+key)
                if not neg:
                    names=[{"INSERT":"insert","UPDATE":"pay","SELECT":"select"}[v]+p["storage"].title() for v in verbs]
                    check(K,[f[0].rsplit(".",1)[-1] for f in maps]==names and [f[1] for f in maps]==[f[0] for f in sqls],"actual Mapper/BoundSql "+key)
                    handler={"ts":"TimestampInstant","dt":"UtcDatetime","us":"EpochMicros"}[p["storage"]]
                    jdbc="BIGINT" if p["storage"]=="us" else "TIMESTAMP"
                    for v,m in zip(verbs,maps):
                        if v=="SELECT":
                            result_fields={x.split("|")[1]:x.split("|") for x in m[3].split(";") if x}
                            check(K,set(result_fields)=={"id","created","expired","paid","settlement","zone"} and all(result_fields[n][3]==jdbc and result_fields[n][4].endswith("$"+handler) for n in ("created","expired","paid")) and result_fields["settlement"][3]=="DATE" and result_fields["settlement"][4].endswith("LocalDateTypeHandler"),"actual result handlers "+key)
                        else:
                            params={x.split("|")[0]:x.split("|") for x in m[2].split(";") if x}
                            names_=("created","expired","paid") if v=="INSERT" else ("paid",)
                            check(K,all(params[n][1]==jdbc and params[n][2].endswith("$"+handler) for n in names_) and params["settlement"][1]=="DATE" and params["settlement"][2].endswith("LocalDateTypeHandler"),"actual parameter handlers "+key)
                binds=rec(key,"BIND")
                wanted=[] if rejected else binding_contract(run_id,p)
                check(K,all(len(f)==7 and f[6]=="-" for f in binds) and [[f[0],*f[2:6]] for f in binds]==wanted,"actual JDBC bindings "+key)
                check(K,all(len(f)==4 and f[1].endswith("ClientPreparedStatement") and f[2]=="-" for f in execs),"driver actual execution/warnings "+key)
                tx=rec(key,"TX")
                check(K,tx==([] if rejected else [["COMMIT",key]]),"transaction outcome "+key)
                if rejected:
                    check(K,not any(rec(key,x) for x in ("SQL","MAP","DML","BIND","EXEC","READ","DOMAIN","DTO")),"rejected business operation "+key)
                else:
                    kinds=[k for k,_ in trace[key]]
                    check(E,"EXEC" in kinds and "TX" in kinds and max(i for i,k in enumerate(kinds) if k=="EXEC")<kinds.index("TX"),"SQL/commit order "+key)
                    dml=[] if p["action"]=="get" or neg else [[verbs[-1],p["storage"],oid(run_id,p["order"]),"1"]]
                    check(K,rec(key,"DML")==dml,"actual DML count "+key)
                    if p["action"] in ("pay","get"):
                        reads=rec(key,"READ")
                        check(K,[f[:4] for f in reads if len(f)==6]==read_contract(run_id,p),"actual JDBC reads "+key)
                        check(C,any(f==["next","true"] for f in reads),"ResultSet cursor "+key)
                        if p["storage"]=="us":
                            nulls=[f[1] for f in reads if f[0]=="wasNull"]
                            want_nulls=["false","false","false" if p["action"]=="get" and p["expected"]=="P" else "true"]
                            check(K,nulls==want_nulls,"BIGINT NULL read "+key)
                    if p["action"]=="pay":
                        check(K,rec(key,"DTO")==[["java.time.OffsetDateTime",PAY_INPUT,"+08:00",iso(P0)]],"actual DTO "+key)
                    if not neg:
                        id_=oid(run_id,p["order"])
                        if p["action"]=="create":
                            domain=["CREATE",id_,iso(T0),iso(E0),"<NULL>",ZONE]
                        elif p["action"]=="pay":
                            domain=["PAY",id_,iso(T0),iso(E0),iso(P0),DATE,ZONE]
                        else:
                            domain=["GET",id_,expected["createdAt"],expected["expiredAt"],expected["paidAt"] or "<NULL>",expected["settlementDate"] or "<NULL>",ZONE]
                        check(K,rec(key,"DOMAIN")==[domain],"actual domain "+key)
            check(E,r["activeAfter"]==live,"live JVM after "+key)
        except Exception as ex:
            errors[E].append("action "+key+": "+repr(ex))
    check(E,not live,"all JVMs stopped")
    check(E,len(set(roles.values()))==len(roles),"physical roles must have distinct IDs")
    check(E,len(set(cli_ids))==len(cli_ids) and not set(cli_ids)&set(roles.values()),"CLI/native reader physical identities")
    check(I,all(len(groups[k])==n and len(set(groups[k]))==1 for k,n in expected_groups.items()),"normalized HTTP phase consistency")
    check(I,all(len(physical_groups[k])==n and len(set(physical_groups[k]))==1 for k,n in expected_physical.items()),"physical per-storage/session/phase consistency")
    counts=dict(actions=len(raw),processes=sum(r["op"]=="start" for r in raw),http=sum(r["op"]=="http" for r in raw),cli=sum(r["op"]=="cli" for r in raw),
                businessSql=sum(len(rec(p["key"],"SQL")) for p in planned if p["op"]=="http"),control=sum(r["op"]=="control" for r in raw))
    return report(errors,counts)

def report(errors,counts):
    return {"dimensions":{d:"PASS" if not errors[d] else "FAIL" for d in DIMS},"errors":errors,"counts":counts,"formalAcceptance":False}

def replace_trace(files,app,key,kind,transform):
    name="app-"+app+".log"
    lines=files[name].decode().splitlines(keepends=True)
    n=0
    for i,line in enumerate(lines):
        if line.startswith("EXP12\t"):
            k,f=decode_line(line.rstrip("\r\n"))
            if k==kind and f[0]==key:
                lines[i]=encode_line(k,transform(f))+"\n";n+=1
    if n!=1:
        raise ValueError("mutation target not unique: "+key)
    files[name]="".join(lines).encode()

def change_responses(files,all_results):
    planned=actions(json.loads(files["run.json"])["mode"])
    keys={p["key"]:p["app"] for p in planned if p["op"]=="http" and p["action"]=="get" and p["expected"]=="P"}
    raw=rows(files["events.jsonl"])
    hits=0
    for r in raw:
        if r["key"] in keys:
            body=json.loads(r["responseBody"])
            body["paidAt"]="2026-12-31T17:45:00.654322Z"
            r["responseBody"]=json.dumps(body,separators=(",",":"))
            replace_trace(files,keys[r["key"]],r["key"],"HTTP",lambda f:f[:-1]+[r["responseBody"]])
            hits+=1
            if not all_results:
                break
    if hits!=(len(keys) if all_results else 1):
        raise ValueError("response mutation coverage")
    files["events.jsonl"]=jsonl(raw)
    return hits

def change_identity(files,old_role,new_role):
    raw=rows(files["events.jsonl"])
    planned={p["key"]:p for p in actions(json.loads(files["run.json"])["mode"])}
    ids={}
    for r in raw:
        p=planned[r["key"]]
        if p["op"]=="control":
            b=json.loads(r["responseBody"])
            states=[b["state"]] if p["action"]=="state" else [b["before"],b["after"]]
            for role,state in zip(p["roles"],states,strict=True):
                ids.setdefault(role,state[0])
    old,new=ids[old_role],ids[new_role]
    hits=0
    for n in list(files):
        if not n.startswith("app-") or not n.endswith(".log"):
            continue
        lines=files[n].decode().splitlines(keepends=True)
        for i,line in enumerate(lines):
            if not line.startswith("EXP12\t"):
                continue
            k,f=decode_line(line.rstrip("\r\n"))
            changed=False
            for j,v in enumerate(f):
                if v.startswith(old+"|"):
                    f[j]=new+v[len(old):];changed=True
                elif k=="HTTP" and j==len(f)-1:
                    try: b=json.loads(v)
                    except (ValueError,TypeError): continue
                    if isinstance(b,dict):
                        for field in ("state","before","after"):
                            if isinstance(b.get(field),list) and b[field][0]==old:
                                b[field][0]=new;changed=True
                        if changed: f[j]=json.dumps(b,separators=(",",":"))
            if changed:
                lines[i]=encode_line(k,f)+"\n";hits+=1
        files[n]="".join(lines).encode()
    # Use the exact mutated server HTTP text for corresponding control client records.
    for r in raw:
        p=planned[r["key"]]
        if p["op"]=="control":
            b=json.loads(r["responseBody"])
            if any(isinstance(b.get(k),list) and b[k][0]==old for k in ("state","before","after")):
                log=files["app-"+p["app"]+".log"].decode()
                candidates=[f[-1] for k,f in (decode_line(l) for l in log.splitlines() if l.startswith("EXP12\t")) if k=="HTTP" and f[0]==r["key"]]
                if len(candidates)!=1: raise ValueError("control HTTP identity mutation")
                r["responseBody"]=candidates[0]
        if p["op"]=="closed" and p["role"]==old_role:
            r["query"]=r["query"].replace("WHERE ID="+old+";","WHERE ID="+new+";")
    files["commands.log"]=files["commands.log"].replace(("WHERE ID="+old+";").encode(),("WHERE ID="+new+";").encode())
    files["events.jsonl"]=jsonl(raw)
    if hits==0: raise ValueError("identity mutation did not hit")
    return hits

def mutations(files):
    out={}
    def case(name,fn,reseal,expected):
        clone=dict(files)
        hits=fn(clone)
        if reseal: seal(clone)
        actual=verify(clone)["dimensions"]
        want=dict(zip(DIMS,expected))
        out[name]={"hits":hits,"expected":want,"actual":actual,"pass":actual==want and hits>0}
    def delete(f):
        raw=rows(f["events.jsonl"])
        keys={p["key"] for p in actions(json.loads(f["run.json"])["mode"]) if p["group"].startswith("X") and p["op"]=="http" and p["action"]=="get" and p["expected"]=="U"}
        i=next(i for i,r in enumerate(raw) if r["key"] in keys)
        raw.pop(i);f["events.jsonl"]=jsonl(raw)
        return 1
    def tamper(f):
        f["commands.log"]+=b"\n";return 1
    case("FI-01",delete,True,("FAIL","PASS","FAIL","FAIL"))
    case("FI-02",lambda f:change_responses(f,False),True,("PASS","FAIL","FAIL","PASS"))
    case("FI-03",lambda f:change_responses(f,True),True,("PASS","FAIL","PASS","PASS"))
    case("FI-04",lambda f:change_identity(f,"B1","A1"),True,("PASS","PASS","PASS","FAIL"))
    case("FI-05",lambda f:change_identity(f,"A2","A1"),True,("PASS","PASS","PASS","FAIL"))
    case("FI-06",tamper,False,("PASS","PASS","PASS","FAIL"))
    return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("archive",type=Path);ap.add_argument("--sha256",required=True)
    a=ap.parse_args()
    raw=a.archive.read_bytes()
    if sha(raw)!=a.sha256.lower(): raise SystemExit("archive SHA-256 mismatch")
    with zipfile.ZipFile(a.archive) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or any(Path(n).name!=n for n in names): raise SystemExit("invalid ZIP entry names")
        files={n:z.read(n) for n in names}
    result=verify(files)
    root=Path(__file__).resolve().parents[2]
    try:
        run=json.loads(files["run.json"])
        head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
        status=subprocess.check_output(["git","status","--porcelain"],cwd=root,text=True)
        inputs=json.loads(files["inputs-before.json"])
        tracked=subprocess.check_output(["git","ls-files","order-lab","tools/cross-environment-matrix",
            "mysql-lab/environments/m01","mysql-lab/environment-baseline.json",
            "docs/experiments/EXP-13-cross-environment.md",
            "docs/experiments/EXP-13-cross-environment-expectations.md"],cwd=root,text=True).splitlines()
        current={p:sha((root/p).read_bytes()) for p in tracked}
        if head!=run["head"] or status.strip() or current!=inputs:
            result["errors"][E].append("offline replay requires same clean tested HEAD and input hashes")
            result["dimensions"][E]="FAIL"
    except Exception as ex:
        result["errors"][E].append("offline HEAD: "+repr(ex));result["dimensions"][E]="FAIL"
    result["archiveSha256"]=sha(raw)
    result["mutations"]={}
    if all(v=="PASS" for v in result["dimensions"].values()):
        try:
            result["mutations"]=mutations(files)
        except Exception as ex:
            result["mutationError"]=repr(ex)
    result["status"]="VERIFY_PASS" if all(v=="PASS" for v in result["dimensions"].values()) and len(result["mutations"])==6 and all(v["pass"] for v in result["mutations"].values()) else "VERIFY_FAIL"
    path=a.archive.with_suffix(".verify.json");path.write_bytes(json_bytes(result))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print("Report:",path)
    return 0 if result["status"]=="VERIFY_PASS" else 1

if __name__=="__main__":
    raise SystemExit(main())
