#!/usr/bin/env python3
"""EXP-14 orchestrator. Prepare is DB-free; real execution requires external stage review."""
from __future__ import annotations
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import time
import traceback
import threading
from contextlib import contextmanager
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError
import zipfile

from model import (canonical, manifest, load_candidate, need, sha, physical_id,
                   http_request, http_expected, wire, G, S)
from timing import Timing, atomic, append, utc

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE="4ead3fa485f21421d8b2206c8902b66b51206b8d"
NAME="datetime-lab-m01"
VOLUME=NAME+"-data"
NETWORK=NAME+"_default"
IMAGE="mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364"
COMPOSE=["docker","compose","-f",str(ROOT/"mysql-lab/environments/m01/docker-compose.yml")]
ROOT_PASSWORD="lab-root-test-only"
DRIVER_SHA="cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e"
HTTP_MAIN="io.github.valuetodays.datetime.ordercross.Exp13Main"
READER_MAIN="io.github.valuetodays.datetime.orderintegration.Exp14ReaderMain"
NEG_MAIN="io.github.valuetodays.datetime.ordercross.Exp14NegativeWriter"
HTTP_PORT=19012
HEARTBEAT=5
RUNTIME_ENABLED=True  # No runtime without externally reviewed stage authorization.
ALLOWED_DOCS={
    "docs/PROGRESS.md","docs/experiments/README.md","order-lab/README.md",
}
ALLOWED_NEW_PREFIXES=(
    "tools/integration-timezone-matrix/",
    "order-lab/src/main/java/io/github/valuetodays/datetime/orderintegration/",
    "order-lab/src/main/resources/exp14/",
    "order-lab/src/test/java/io/github/valuetodays/datetime/orderintegration/",
    "docs/experiments/EXP-14-",
)
ALLOWED_NEW_FILES={
    "order-lab/src/main/java/io/github/valuetodays/datetime/ordercross/Exp14NegativeWriter.java",
    "order-lab/exp14-java-integration.md",
}

def hash_file(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()

def port_free(port):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        s.bind(("127.0.0.1",port))
        s.listen(1)

def cli_query(run_id,e):
    s=e["storage"]
    session=e["session"]
    need(s in S and session in G[:2],"CLI contract")
    oid=physical_id(run_id,e["group"],e["order"])
    fields="order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone"
    if s=="ts":
        fields+=",CAST(UNIX_TIMESTAMP(created_at)*1000000 AS SIGNED),CAST(UNIX_TIMESTAMP(expired_at)*1000000 AS SIGNED),CAST(UNIX_TIMESTAMP(paid_at)*1000000 AS SIGNED)"
    return (f"SET SESSION time_zone='{session}';\n"
            "SELECT CONNECTION_ID(),@@server_uuid,@@session.time_zone,@@global.time_zone,@@system_time_zone;\n"
            f"SELECT {fields} FROM exp12_order_{s} WHERE order_id='{oid}';")

def cli_expected(run_id,e):
    row=e["expected"]
    if row is None:
        return None
    def text(x):
        return "NULL" if x is None else str(x)
    values=[physical_id(run_id,e["group"],row["orderId"])]+[text(row[k]) for k in ("created","expired","paid","settlement","zone")]
    if e["storage"]=="ts":
        values+=list(map(text,row["epochMicros"]))
    return values

def check_cli(raw,run_id,e,uuid,global_):
    lines=raw.rstrip("\n").splitlines()
    need(len(lines) in (1,2),"CLI shape")
    state=lines[0].split("\t")
    need(len(state)==5 and state[0].isdigit() and state[1:]==[uuid,e["session"],global_,"UTC"],"CLI environment")
    actual=None if len(lines)==1 else lines[1].split("\t")
    need(actual==cli_expected(run_id,e),"CLI physical value "+e["key"])
    return state

def parse_tree(raw):
    out={}
    for line in raw.split("\0"):
        if line:
            meta,path=line.split("\t",1)
            mode,kind,oid=meta.split()
            need(path not in out,"duplicate Git path")
            out[path]=(mode,kind,oid)
    return out

def protect(before,after):
    changes=[]
    for path in sorted(before.keys()|after.keys()):
        if before.get(path)==after.get(path):
            continue
        kind="added" if path not in before else "deleted" if path not in after else "modified"
        allowed=(kind=="modified" and path in ALLOWED_DOCS) or (kind=="added" and
            (path in ALLOWED_NEW_FILES or any(path.startswith(p) for p in ALLOWED_NEW_PREFIXES)))
        changes.append(dict(path=path,kind=kind,allowed=allowed))
    need(all(c["allowed"] for c in changes),"protected history changed: "+str([c for c in changes if not c["allowed"]]))
    return changes

class Experiment:
    def __init__(self,mode):
        self.mode=mode
        self.run_id=utc().replace("-","").replace(":","").split(".")[0]+"Z-"+secrets.token_hex(4)
        self.out=ROOT/"local-reports/EXP-14"/(mode+"-"+self.run_id)
        self.out.mkdir(parents=True,exist_ok=False)
        (self.out/"jvm-logs").mkdir()
        (self.out/"test-reports").mkdir()
        (self.out/"inputs").mkdir()
        self.secret=secrets.token_hex(24)
        self.env=dict(os.environ,EXP10_PASSWORD=self.secret,PYTHONDONTWRITEBYTECODE="1")
        self.timing=Timing(self.out,mode,self.redact)
        self.live={}
        self.owned={}
        self.started=False
        self.head=None
        self.inputs={}
        self.cp=None
        self.uuid=None
        self.initial_global=None
        self.manifest=None
        self.manifest_hash=None
        self.command_seq=0

    def redact(self,s):
        return s.replace(ROOT_PASSWORD,"<LAB_ROOT_PASSWORD>").replace(self.secret,"<LAB_APP_PASSWORD>")

    def log(self,text):
        with (self.out/"commands.log").open("a",encoding="utf-8") as f:
            f.write(self.redact(text)+"\n")

    def command(self,args,input_text=None,timeout=120,check=True):
        self.command_seq+=1
        cid=self.command_seq
        start=time.monotonic_ns()
        started=utc()
        self.log("$ "+" ".join(args))
        if input_text is not None:
            self.log("STDIN:\n"+input_text)
        p=subprocess.Popen(args,cwd=ROOT,env=self.env,stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8",errors="strict")
        deadline=time.monotonic()+timeout
        pending=input_text
        try:
            while True:
                remaining=deadline-time.monotonic()
                if remaining<=0:
                    p.kill()
                    stdout,stderr=p.communicate()
                    self.log(stdout+"\n"+stderr+"\n[TIMEOUT]")
                    raise TimeoutError(self.redact("command timeout: "+" ".join(args)))
                try:
                    stdout,stderr=p.communicate(input=pending,timeout=min(HEARTBEAT,remaining))
                    break
                except subprocess.TimeoutExpired:
                    pending=None
                    self.timing.message(f"RUNNING command {cid} {args[0]} elapsed={(time.monotonic_ns()-start)/1e9:.1f}s")
        except BaseException:
            if p.poll() is None:
                p.kill()
                p.communicate()
            raise
        finally:
            append(self.out/"command-timing.jsonl",dict(id=cid,command=[self.redact(a) for a in args],
                   startedAtUtc=started,finishedAtUtc=utc(),durationNs=time.monotonic_ns()-start,exitCode=p.returncode))
        self.log(stdout+("\nSTDERR:\n"+stderr if stderr else "")+"\n[exit="+str(p.returncode)+"]")
        result=subprocess.CompletedProcess(args,p.returncode,stdout,stderr)
        if check:
            need(p.returncode==0,"command failed: "+self.redact(" ".join(args))+"\n"+self.redact((stdout+stderr)[-2000:]))
        return result

    def sql(self,q,check=True):
        args=["docker","exec","-i","-e","MYSQL_PWD="+ROOT_PASSWORD,NAME,
              "mysql","--no-defaults","--no-login-paths","--batch","--raw","--skip-column-names",
              "--skip-reconnect","--protocol=socket","-uroot","datetime_lab"]
        return self.command(args,q+"\n",check=check,timeout=60)

    def names(self):
        return {k:self.command(a).stdout.splitlines() for k,a in (
            ("container",["docker","ps","-a","--format","{{.Names}}"]),
            ("volume",["docker","volume","ls","--format","{{.Name}}"]),
            ("network",["docker","network","ls","--format","{{.Name}}"]))}

    def absent(self):
        n=self.names()
        return NAME not in n["container"] and VOLUME not in n["volume"] and NETWORK not in n["network"]

    def resources(self):
        c=json.loads(self.command(["docker","inspect",NAME]).stdout)[0]
        v=json.loads(self.command(["docker","volume","inspect",VOLUME]).stdout)[0]
        n=json.loads(self.command(["docker","network","inspect",NETWORK]).stdout)[0]
        for x in (c["Config"],v,n):
            need((x.get("Labels") or {}).get("com.docker.compose.project")==NAME,"resource ownership label")
        need(c["State"]["Running"],"container not running")
        return dict(containerId=c["Id"],imageId=c["Image"],volumeName=v["Name"],volumeCreatedAt=v.get("CreatedAt"),
                    networkId=n["Id"],containerStartedAt=c["State"]["StartedAt"],containerPid=c["State"]["Pid"],
                    containerRestartCount=c["RestartCount"])

    def tracked(self):
        paths=self.command(["git","ls-files","-z"]).stdout.split("\0")
        return {p:hash_file(ROOT/p) for p in paths if p}

    def preflight(self):
        need(sys.platform.startswith("linux") and sys.version_info[:3]==(3,12,3),"fixed Linux/Python baseline")
        self.head=self.command(["git","rev-parse","HEAD"]).stdout.strip()
        need(not self.command(["git","status","--porcelain"]).stdout.strip(),"working tree must be clean")
        before=parse_tree(self.command(["git","ls-tree","-rz",BASE]).stdout)
        after=parse_tree(self.command(["git","ls-tree","-rz",self.head]).stdout)
        changes=protect(before,after)
        atomic(self.out/"history-protection.json",dict(base=BASE,head=self.head,changes=changes,protected=True))
        self.inputs=self.tracked()
        atomic(self.out/"inputs-before.json",self.inputs)
        need("Ubuntu 24.04.4 LTS" in self.command(["cat","/etc/os-release"]).stdout,"Ubuntu baseline")
        need(self.command(["uname","-m"]).stdout.strip()=="x86_64","architecture")
        j=self.command(["java","-version"])
        need("Temurin-25.0.2+10" in j.stdout+j.stderr,"JDK baseline")
        need("Apache Maven 3.9.11" in self.command(["mvn","-version"]).stdout,"Maven baseline")
        need(self.command(["date","+%z"]).stdout.strip()=="+0000","host TZ")
        self.command(["timedatectl"])
        atomic(self.out/"run.json",dict(experiment="EXP-14",mode=self.mode,runId=self.run_id,head=self.head,
                                      formalAcceptance=False,runtimeEnabled=RUNTIME_ENABLED))

    def prepare(self):
        with self.timing.stage("preflight"):
            self.preflight()
        with self.timing.stage("selftest"):
            self.command([sys.executable,"-B",str(HERE/"test_model.py")],timeout=120)
            self.command([sys.executable,"-B",str(HERE/"test_runtime.py")],timeout=120)
            self.command([sys.executable,"-B",str(HERE/"test_verify.py")],timeout=120)
            self.command([sys.executable,"-B",str(HERE/"test_history.py")],timeout=120)
            self.command([sys.executable,"-B",str(HERE/"test_integration.py")],timeout=120)
        with self.timing.stage("historical-reference-review"):
            from history import INDEX, audit
            raw=INDEX.read_bytes()
            (self.out/"historical-evidence.json").write_bytes(raw)
            atomic(self.out/"historical-review.json",audit(raw,self.head,lambda args:self.command(args).stdout))
        with self.timing.stage("build"):
            mvn=["mvn","-B","-ntp","-f","order-lab/pom.xml"]
            self.command(mvn+["clean","test"],timeout=900)
            self.command(mvn+["-Dtest=QueryContractChecks","test"],timeout=900)
            cp=ROOT/"order-lab/target/exp14-classpath.txt"
            self.command(mvn+["dependency:build-classpath","-Dmdep.outputFile="+str(cp)],timeout=900)
            self.command(mvn+["dependency:tree"],timeout=900)
            for f in (ROOT/"order-lab/target/surefire-reports").glob("TEST-*.xml"):
                shutil.copyfile(f,self.out/"test-reports"/f.name)
            jars=[Path(x) for x in cp.read_text().strip().split(os.pathsep)]
            need(all(p.is_file() for p in jars),"missing runtime jar")
            hashes={p.name:hash_file(p) for p in jars}
            need(hashes.get("mysql-connector-j-26.10.0.jar")==DRIVER_SHA,"driver SHA")
            atomic(self.out/"jars.json",hashes)
            self.cp=str(ROOT/"order-lab/target/classes")+os.pathsep+cp.read_text().strip()
        with self.timing.stage("candidate-manifest"):
            for mode in ("pilot","matrix"):
                data=canonical(manifest(mode))
                path=self.out/"inputs"/("candidate-"+mode+".json")
                path.write_bytes(data)
                self.timing.message(f"CANDIDATE_NOT_FROZEN {mode} SHA256={sha(data)}")
            self.check_inputs()

    def check_inputs(self):
        need(self.head==self.command(["git","rev-parse","HEAD"]).stdout.strip(),"HEAD changed")
        need(not self.command(["git","status","--porcelain"]).stdout.strip(),"work tree changed")
        actual=self.tracked()
        atomic(self.out/"inputs-after.json",actual)
        need(actual==self.inputs,"controlled input changed")

    def setup(self):
        need(not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"external Docker override forbidden")
        need(self.command(["docker","context","inspect","--format","{{.Endpoints.docker.Host}}"]).stdout.strip()=="unix:///var/run/docker.sock","local Docker only")
        need("29.5.2" in self.command(["docker","version"]).stdout,"Docker baseline")
        need("5.1.4" in self.command(["docker","compose","version"]).stdout,"Compose baseline")
        need(self.absent(),"m01 resources already present: do not delete or reuse")
        for port in (19001,HTTP_PORT):
            port_free(port)
        image=json.loads(self.command(["docker","image","inspect",IMAGE]).stdout)[0]
        need(image["Architecture"]=="amd64" and any(x.endswith("@"+IMAGE.split("@",1)[1]) for x in image["RepoDigests"]),"fixed image")
        self.started=True
        self.command(COMPOSE+["up","-d","--pull","never"],timeout=180)
        self.owned=self.resources()
        atomic(self.out/"owned.json",self.owned)
        need(self.owned["imageId"]==image["Id"],"actual image")
        deadline=time.monotonic()+120
        while True:
            p=self.sql("SELECT 1;",check=False)
            if p.returncode==0 and p.stdout.strip()=="1":
                break
            need(time.monotonic()<deadline,"MySQL readiness timeout")
            self.timing.message("RUNNING mysql readiness")
            time.sleep(2)
        need(self.command(["docker","exec",NAME,"date","+%z"]).stdout.strip()=="+0000","container TZ")
        st=self.sql("SELECT VERSION(),@@system_time_zone,@@global.time_zone,@@server_uuid;").stdout.strip().split("\t")
        need(len(st)==4 and st[:3]==["8.4.11","UTC","SYSTEM"],"initial DB baseline")
        self.initial_global,self.uuid=st[2],st[3]
        self.sql("CREATE USER 'lab_exp10'@'%' IDENTIFIED BY '"+self.secret+"';\n"
                 "GRANT SELECT, INSERT, UPDATE, DELETE ON datetime_lab.* TO 'lab_exp10'@'%';")
        self.sql((ROOT/"order-lab/sql/exp12-schema.sql").read_text())
        self.sql("SHOW GRANTS FOR 'lab_exp10'@'%';\nSHOW CREATE TABLE exp12_order_ts;\nSHOW CREATE TABLE exp12_order_dt;\nSHOW CREATE TABLE exp12_order_us;")
        atomic(self.out/"server.json",dict(uuid=self.uuid,version=st[0],system=st[1],initialGlobal=st[2]))

    def java(self,env,role,main,args):
        name=env["id"]+"-"+role
        need(name not in self.live,"duplicate process")
        cmd=["java","-Duser.timezone="+env["jvm"],"-cp",self.cp,main,*args]
        path=self.out/"jvm-logs"/(name+".log")
        self.log("$ "+" ".join(cmd))
        with path.open("xb") as f:
            p=subprocess.Popen(cmd,cwd=ROOT,env=self.env,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT)
        record=dict(name=name,env=env["id"],role=role,pid=p.pid,command=cmd,
                    log=str(path.relative_to(self.out)),startedAtUtc=utc(),startedNs=time.monotonic_ns())
        self.live[name]=(p,record,path)
        append(self.out/"processes.jsonl",dict(event="START",**record))
        return name

    def exited(self,name,allowed):
        p,r,path=self.live[name]
        need(p.poll() is not None,"process still running")
        append(self.out/"processes.jsonl",dict(event="EXIT",**r,finishedAtUtc=utc(),finishedNs=time.monotonic_ns(),exitCode=p.returncode))
        del self.live[name]
        need(p.returncode in allowed,"unexpected process exit "+name+" "+str(p.returncode))

    def start_http(self,env):
        port_free(HTTP_PORT)
        name=self.java(env,"HTTP",HTTP_MAIN,["--server.port="+str(HTTP_PORT),
            "--exp13.initial-global="+env["globalZone"],"--exp13.expected-jvm-zone="+env["jvm"],"--exp13.control-mode=none"])
        p,r,path=self.live[name]
        deadline=time.monotonic()+90
        last=time.monotonic()
        while True:
            need(p.poll() is None,"HTTP JVM exited")
            if any(line.startswith(b"EXP12\tBOOT\t") for line in path.read_bytes().splitlines()):
                break
            need(time.monotonic()<deadline,"HTTP readiness timeout")
            if time.monotonic()-last>=HEARTBEAT:
                self.timing.message("RUNNING HTTP startup "+name)
                last=time.monotonic()
            time.sleep(.25)
        append(self.out/"processes.jsonl",dict(event="READY",name=name,pid=p.pid,atUtc=utc(),atNs=time.monotonic_ns()))
        return name

    def stop_http(self,name):
        p,_,_=self.live[name]
        need(p.poll() is None,"HTTP JVM exited before planned stop")
        p.terminate()
        p.wait(timeout=30)
        self.exited(name,(-15,143))

    def wait_java(self,name,timeout,reader_keys=None):
        p,r,path=self.live[name]
        start=time.monotonic()
        done=[]
        durations={}
        offset=0
        pending=b""
        while True:
            try:
                p.wait(timeout=HEARTBEAT)
            except subprocess.TimeoutExpired:
                pass
            if reader_keys is not None:
                with path.open("rb") as f:
                    f.seek(offset)
                    raw=f.read()
                    offset=f.tell()
                lines=(pending+raw).split(b"\n")
                pending=lines.pop()
                for line in lines:
                    if line.startswith(b"EXP12\tEXP14_ACTION_TIMING\t"):
                        parts=line.split(b"\t")
                        need(len(parts)==8,"Reader ACTION_TIMING shape")
                        key,storage,started,finished,ns,status=[base64.b64decode(p,validate=True).decode("utf-8") for p in parts[2:]]
                        need(key not in durations and storage in S and int(ns)>=0,"Reader action timing")
                        timing=dict(key=key,storage=storage,startedAtUtc=started,finishedAtUtc=finished,durationNs=int(ns),status=status,process=name)
                        durations[key]=timing
                        append(self.out/"reader-timing.jsonl",timing)
                    prefix=b"EXP12\tEXP14_ACTION_DONE\t"
                    if line.startswith(prefix):
                        parts=line.split(b"\t")
                        need(len(parts)==3,"Reader ACTION_DONE shape")
                        key=base64.b64decode(parts[2],validate=True).decode("utf-8")
                        need(len(done)<len(reader_keys) and key==reader_keys[len(done)],"Reader actual completion order")
                        need(key in durations and durations[key]["status"]=="SUCCESS","Reader action completion missing timing")
                        done.append(key)
                        append(self.out/"reader-completed.jsonl",dict(key=key,process=name,observedAtUtc=utc()))
            if p.poll() is not None:
                self.exited(name,(0,))
                if reader_keys is not None:
                    need(done==reader_keys and set(durations)==set(reader_keys),"Reader completion coverage")
                    for storage in S:
                        group=[d for d in durations.values() if d["storage"]==storage]
                        append(self.out/"reader-storage-timing.jsonl",dict(process=name,storage=storage,actions=len(group),durationNs=sum(d["durationNs"] for d in group),clock="JVM System.nanoTime; sum of action durations; excludes bootstrap"))
                return
            need(time.monotonic()-start<timeout,"JVM timeout "+name)
            suffix=f" {len(done)}/{len(reader_keys)} actions" if reader_keys is not None else ""
            self.timing.message(f"RUNNING {name}{suffix} elapsed={time.monotonic()-start:.1f}s")

    def event(self,env,e,http_name):
        start=time.monotonic_ns()
        r=dict(key=e["key"],op=e["op"],env=env["id"],startedAtUtc=utc(),startedNs=start)
        try:
            if e["op"]=="http":
                p,_,_=self.live[http_name]
                need(p.poll() is None,"HTTP process not running")
                method,path,payload=http_request(self.run_id,e)
                body=None if payload is None else json.dumps(payload,separators=(",",":")).encode()
                headers={"Accept":"application/json","X-Exp12-Case":e["key"]}
                if body is not None:
                    headers["Content-Type"]="application/json"
                req=Request("http://127.0.0.1:"+str(HTTP_PORT)+path,data=body,headers=headers,method=method)
                r.update(process=http_name,method=method,url=req.full_url,requestHeaders=headers,
                         requestBody=None if body is None else body.decode())
                try:
                    raw=build_opener(ProxyHandler({})).open(req,timeout=20)
                except HTTPError as ex:
                    raw=ex
                with raw:
                    r.update(status=raw.status,responseHeaders=list(raw.headers.items()),responseBody=raw.read().decode("utf-8"))
                append(self.out/"http.jsonl",r)
                need((r["status"],json.loads(r["responseBody"]))==http_expected(self.run_id,e),"HTTP result "+e["key"])
            elif e["op"]=="cli":
                q=cli_query(self.run_id,e)
                r.update(query=q)
                p=self.sql(q)
                r.update(stdout=p.stdout,stderr=p.stderr,exitCode=p.returncode)
                append(self.out/"cli.jsonl",r)
                check_cli(p.stdout,self.run_id,e,self.uuid,env["globalZone"])
            elif e["op"]=="negative-writer":
                name=self.java(env,"NEGATIVE_WRITER",NEG_MAIN,[physical_id(self.run_id,e["group"],e["order"]),e["key"]])
                r.update(process=name)
                self.wait_java(name,120)
            else:
                raise ValueError("unexpected non-reader action")
            r["executionStatus"]="SUCCESS"
        except BaseException as failure:
            r.update(executionStatus="FAIL",error=self.redact(repr(failure)))
            raise
        finally:
            r.update(finishedAtUtc=utc(),durationNs=time.monotonic_ns()-start)
            append(self.out/"events.jsonl",r)

    def execute(self):
        for i,env in enumerate(self.manifest["environments"],1):
            with self.timing.stage("environment-"+env["id"],index=i,total=len(self.manifest["environments"])):
                need(not self.live,"previous JVM remains")
                need(self.resources()==self.owned,"MySQL identity/lifecycle changed")
                q="SET GLOBAL time_zone='"+env["globalZone"]+"';\nSELECT @@global.time_zone,@@server_uuid;"
                p=self.sql(q)
                need(p.stdout.strip().split("\t")==[env["globalZone"],self.uuid],"Global switch")
                append(self.out/"environment.jsonl",dict(env=env["id"],query=q,stdout=p.stdout,resources=self.owned))
                http_name=self.start_http(env)
                actions=env["events"]
                for group in env["groups"]:
                    with self.timing.stage("write-"+group):
                        for e in actions:
                            if e["group"]==group and e["op"]!="reader":
                                self.event(env,e,http_name)
                self.stop_http(http_name)
                for e in actions:
                    if "-NEG-" in e["group"] and e["op"]!="reader":
                        self.event(env,e,None)
                read=[e for e in actions if e["op"]=="reader"]
                path=self.out/"inputs"/(env["id"]+"-reader.tsv")
                path.write_text("\n".join(wire(self.run_id,e) for e in read)+"\n",encoding="utf-8")
                with self.timing.stage("reader-"+env["id"],expectedActions=len(read)):
                    name=self.java(env,"READER",READER_MAIN,[env["jvm"],env["globalZone"],str(path)])
                    self.wait_java(name,900,[e["key"] for e in read])
                self.timing.message(f"EXECUTED environment {i}/{len(self.manifest['environments'])} {env['id']} (not acceptance)")

    def stop_failed_processes(self):
        for name,(p,r,path) in list(self.live.items()):
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
            append(self.out/"processes.jsonl",dict(event="FAILURE_EXIT",**r,finishedAtUtc=utc(),finishedNs=time.monotonic_ns(),exitCode=p.returncode))
            del self.live[name]

    def cleanup(self):
        need(not self.live,"live JVMs remain")
        actual=self.resources()
        atomic(self.out/"owned-before-cleanup.json",actual)
        need(actual==self.owned,"resource ownership/lifecycle changed; cleanup refused")
        need(self.initial_global=="SYSTEM","unknown initial Global")
        self.sql("SET GLOBAL time_zone='SYSTEM';")
        need(self.sql("SELECT @@global.time_zone,@@server_uuid;").stdout.strip().split("\t")==["SYSTEM",self.uuid],"Global restore")
        self.command(COMPOSE+["down","-v"],timeout=180)
        need(self.absent(),"owned resource cleanup incomplete")
        return dict(status="OK",owned=self.owned)

    def archive(self,status,error,cleanup):
        self.stop_failed_processes()
        for path in (self.out/"jvm-logs").glob("*.log"):
            raw=path.read_bytes()
            redacted=raw.replace(self.secret.encode(),b"<LAB_APP_PASSWORD>").replace(ROOT_PASSWORD.encode(),b"<LAB_ROOT_PASSWORD>")
            if raw!=redacted:
                path.write_bytes(redacted)
        atomic(self.out/"result.json",dict(status=status,error=error,formalAcceptance=False))
        atomic(self.out/"cleanup.json",cleanup)
        atomic(self.out.with_name(self.out.name+"-cleanup.json"),cleanup)
        self.timing.message("CORE_END "+status)
        core=self.timing.finish_core(status)
        files={str(p.relative_to(self.out)):hash_file(p) for p in sorted(self.out.rglob("*")) if p.is_file() and p.name!="evidence-hashes.json"}
        atomic(self.out/"evidence-hashes.json",files)
        archive=self.out.with_suffix(".zip")
        archive_start=time.monotonic_ns()
        archive_utc=utc()
        try:
            with heartbeat("archive"), zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for p in sorted(self.out.rglob("*")):
                    if p.is_file():
                        z.write(p,str(p.relative_to(self.out)))
            digest=hash_file(archive)
        except BaseException as failure:
            atomic(self.out.with_name(self.out.name+"-execution.json"),
                   dict(status="ARCHIVE_FAIL",error=self.redact(repr(failure)),startedAtUtc=core["startedAtUtc"],
                        finishedAtUtc=utc(),durationNs=time.monotonic_ns()-self.timing.start,archiveSha256=None,formalAcceptance=False))
            raise
        elapsed=time.monotonic_ns()-self.timing.start
        execution=dict(status=status,mode=self.mode,head=self.head,startedAtUtc=core["startedAtUtc"],finishedAtUtc=utc(),durationNs=elapsed,
                       durationSeconds=elapsed/1e9,archive=archive.name,archiveSha256=digest,
                       stages=[*core["stages"],dict(name="archive",startedAtUtc=archive_utc,finishedAtUtc=utc(),
                                    durationNs=time.monotonic_ns()-archive_start,status="SUCCESS")],
                       offlineVerification="NOT_RUN",faultInjection="NOT_RUN",reportGeneration="NOT_RUN",formalAcceptance=False)
        atomic(self.out.with_name(self.out.name+"-execution.json"),execution)
        print(status,"\nHEAD:",self.head,"\nArchive:",archive,"\nSHA-256:",digest,
              "\nElapsed:",f"{elapsed/1e9:.3f}s",flush=True)
        return archive,digest

@contextmanager
def heartbeat(label):
    start=time.monotonic()
    stop=threading.Event()
    def tick():
        while not stop.wait(HEARTBEAT):
            print(f"[{utc()}] RUNNING {label} elapsed={time.monotonic()-start:.1f}s",flush=True)
    t=threading.Thread(target=tick,daemon=True)
    t.start()
    try:yield
    finally:
        stop.set()
        t.join()

def sidecar(path,suffix):
    return path.with_name(path.stem+suffix)

def external_stage(execution,path,name,fn):
    start=time.monotonic_ns()
    record=dict(name=name,startedAtUtc=utc(),finishedAtUtc=None,durationNs=None,status="RUNNING")
    execution["stages"].append(record)
    atomic(path,execution)
    try:
        print("START",name,flush=True)
        with heartbeat(name): result=fn()
        record["status"]="SUCCESS"
        return result
    except BaseException as ex:
        record.update(status="FAIL",error=repr(ex))
        raise
    finally:
        record.update(finishedAtUtc=utc(),durationNs=time.monotonic_ns()-start)
        record["durationSeconds"]=record["durationNs"]/1e9
        atomic(path,execution)
        print(record["status"],name,f"{record['durationSeconds']:.3f}s",flush=True)

def write_companion(path,value):
    with path.open("xb") as f:f.write(canonical(value))
    return dict(file=path.name,sha256=hash_file(path))

def postprocess(x,archive,digest,m,h,prepare_sha):
    from verify import verify,read_archive
    from fault_suite import suite
    from report import make_report
    ep=sidecar(archive,"-execution.json")
    execution=json.loads(ep.read_text())
    execution.update(status="POSTPROCESS_RUNNING",manifestSha256=sha(m),historySha256=sha(h),
                     prepareSha256=prepare_sha,companions={})
    replay={};fi={};status="FAIL"
    try:
        replay=external_stage(execution,ep,"offline-verification",lambda:verify(read_archive(archive,digest),m,h,x.head))
        execution["offlineVerification"]=replay["status"]
        execution["companions"]["verify"]=write_companion(sidecar(archive,".verify.json"),replay)
        if replay["status"]=="REPLAY_CANDIDATE_PASS":
            fi=external_stage(execution,ep,"fault-injection",lambda:suite(archive,digest,m,h,x.head,sidecar(archive,"-faults")))
            execution["faultInjection"]=fi["status"]
            execution["companions"]["faultSuite"]=write_companion(sidecar(archive,"-fault-suite.json"),fi)
        def reports():
            result,evidence,md=make_report(x.mode,json.loads(m),json.loads(h),replay,fi,
                         json.loads((x.out/"cleanup.json").read_text()),x.head,digest,
                         json.loads((x.out/"timing.json").read_text()),x.run_id)
            execution["companions"]["result"]=write_companion(sidecar(archive,"-result.json"),result)
            execution["companions"]["objectiveEvidence"]=write_companion(sidecar(archive,"-objective-evidence.json"),evidence)
            p=sidecar(archive,"-report.md")
            with p.open("x",encoding="utf-8") as f:f.write(md)
            execution["companions"]["report"]=dict(file=p.name,sha256=hash_file(p))
            return result["status"]
        status=external_stage(execution,ep,"report-generation",reports)
        execution["reportGeneration"]="SUCCESS"
    except BaseException:
        execution["error"]=x.redact(traceback.format_exc())
        print(execution["error"],flush=True)
    finally:
        elapsed=time.monotonic_ns()-x.timing.start
        execution.update(status=status,finishedAtUtc=utc(),durationNs=elapsed,durationSeconds=elapsed/1e9,
                         formalAcceptance=False)
        atomic(ep,execution)
        print(status,"\nExecution:",ep,"\nSHA-256:",hash_file(ep),"\nEnd-to-end:",f"{elapsed/1e9:.3f}s",flush=True)
    return status

def standalone(a):
    from gate import checked_bytes
    from verify import verify,read_archive
    from fault_suite import suite
    from report import make_report
    need(a.archive and a.archive_sha256 and a.manifest and a.sha256 and a.history and a.history_sha256
         and a.head and a.output,"standalone inputs required")
    a.output.mkdir(parents=True,exist_ok=False)
    t=Timing(a.output,a.mode)
    status="FAIL"
    try:
        with t.stage("input-check"):
            m=checked_bytes(a.manifest,a.sha256)
            h=checked_bytes(a.history,a.history_sha256)
            with heartbeat("archive-read"):files=read_archive(a.archive,a.archive_sha256)
        with t.stage("offline-verification"),heartbeat("offline-verification"):
            result=verify(files,m,h,a.head)
            atomic(a.output/"verify.json",result)
        if a.mode=="verify":
            status=result["status"]
        else:
            fi={}
            if result["status"]=="REPLAY_CANDIDATE_PASS":
                with t.stage("fault-injection"),heartbeat("fault-injection"):
                    fi=suite(a.archive,a.archive_sha256,m,h,a.head,a.output/"faults")
            with t.stage("report-generation"):
                run=json.loads(files["run.json"])
                out,evidence,md=make_report(run["mode"],json.loads(m),json.loads(h),result,fi,
                               json.loads(files["cleanup.json"]),a.head,a.archive_sha256,
                               json.loads(files["timing.json"]),run["runId"])
                atomic(a.output/"result.json",out)
                atomic(a.output/"objective-evidence.json",evidence)
                (a.output/"report.md").write_text(md,encoding="utf-8")
                status=out["status"]
    except BaseException:
        t.message(traceback.format_exc())
    finally:
        t.finish_core(status)
    return 0 if status.endswith("CANDIDATE_PASS") else 1

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("prepare","pilot","matrix","verify","report"))
    for name in ("manifest","history","review","prepare-archive","pilot-execution","archive","output"):
        p.add_argument("--"+name,type=Path)
    for name in ("sha256","history-sha256","review-sha256","prepare-sha256","pilot-execution-sha256","archive-sha256","head"):
        p.add_argument("--"+name)
    a=p.parse_args()
    if a.mode in ("verify","report"):return standalone(a)
    if a.mode!="prepare":
        if not RUNTIME_ENABLED:p.error("real runtime disabled")
        if not all((a.manifest,a.sha256,a.history,a.history_sha256,a.review,a.review_sha256,a.prepare_archive,a.prepare_sha256)):
            p.error("external manifest/history/prepare/review and their hashes required")
        if a.mode=="matrix" and not (a.pilot_execution and a.pilot_execution_sha256):
            p.error("reviewed Pilot execution and hash required")
    x=Experiment(a.mode)
    status="PREPARE_FAIL" if a.mode=="prepare" else "RUNTIME_FAIL"
    error=None
    cleanup=dict(status="NO_DATABASE_STARTED")
    try:
        x.prepare()
        if a.mode=="prepare":
            status="PREPARE_CANDIDATE"
        else:
            from gate import authorize
            from verify import verify
            with x.timing.stage("external-review"):
                m,h,review_raw,review=authorize(a,x.head)
                x.manifest=json.loads(m);x.manifest_hash=sha(m)
                (x.out/"manifest.json").write_bytes(m)
                (x.out/"historical-evidence.json").write_bytes(h)
                (x.out/"inputs"/"external-review.json").write_bytes(review_raw)
                run=json.loads((x.out/"run.json").read_text())
                run.update(manifestSha256=sha(m),historySha256=sha(h),reviewSha256=sha(review_raw),
                           prepareSha256=a.prepare_sha256)
                atomic(x.out/"run.json",run)
            with x.timing.stage("mysql-startup"):x.setup()
            with x.timing.stage("business-matrix"):x.execute()
            x.check_inputs()
            with x.timing.stage("runtime-verification"),heartbeat("runtime-verification"):
                files={str(f.relative_to(x.out)):f.read_bytes() for f in x.out.rglob("*") if f.is_file()}
                preliminary=verify(files,m,h,x.head,provisional=True)
                atomic(x.out/"runtime-verification.json",preliminary)
                need(preliminary["status"]=="REPLAY_CANDIDATE_PASS","runtime verification failed")
            with x.timing.stage("cleanup"):cleanup=x.cleanup()
            status="RUNTIME_COMPLETE"
    except BaseException:
        error=x.redact(traceback.format_exc())
        x.timing.message(error)
        if x.started and cleanup.get("status")!="OK":
            cleanup=dict(status="PRESERVED_FAILURE",owned=x.owned,reason="inspect before cleanup")
    archive,digest=x.archive(status,error,cleanup)
    if status=="RUNTIME_COMPLETE":
        status=postprocess(x,archive,digest,m,h,a.prepare_sha256)
    return 0 if status=="PREPARE_CANDIDATE" or status.endswith("_CANDIDATE_PASS") else 1

if __name__=="__main__":
    raise SystemExit(main())
