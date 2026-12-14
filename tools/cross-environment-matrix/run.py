#!/usr/bin/env python3
"""EXP-13 local disposable experiment, driven only by the frozen ordered manifest."""
from __future__ import annotations
import argparse
import base64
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
from datetime import datetime, timezone
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError
import zipfile
from collections import Counter
from model import actions, manifest_sha, need, sha, request, response, cli_query, physical

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NAME = "datetime-lab-m01"
VOLUME = NAME + "-data"
NETWORK = NAME + "_default"
IMAGE = "mysql:8.4.11@sha256:0f51e63e537a1f176423fa03ef559aabe6fa4372a53160a44bc7e75da7d15364"
COMPOSE = ["docker","compose","-f",str(ROOT/"mysql-lab/environments/m01/docker-compose.yml")]
ROOT_PASSWORD = "lab-root-test-only"
DRIVER_SHA = "cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e"

def write(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def hash_file(path):
    return sha(path.read_bytes())

def port_free(port):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1",port))
        sock.listen(1)

class Experiment:
    def __init__(self,mode):
        self.mode=mode
        self.run_id=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+secrets.token_hex(4)
        self.out=ROOT/"local-reports/EXP-13"/(mode+"-"+self.run_id)
        self.out.mkdir(parents=True,exist_ok=False)
        self.secret=secrets.token_hex(24)
        self.env=dict(os.environ,EXP10_PASSWORD=self.secret,PYTHONDONTWRITEBYTECODE="1")
        self.live={}
        self.roles={}
        self.owned={}
        self.started=False
        self.head=None
        self.inputs={}
        self.cp=None
        self.uuid=None

    def redact(self,s):
        return s.replace(ROOT_PASSWORD,"<LAB_ROOT_PASSWORD>").replace(self.secret,"<LAB_APP_PASSWORD>")

    def log(self,line):
        with (self.out/"commands.log").open("a",encoding="utf-8") as f:
            f.write(self.redact(line)+"\n")

    def command(self,args,input_text=None,timeout=120,check=True):
        self.log("$ "+" ".join(args))
        if input_text is not None:
            self.log("STDIN:\n"+input_text)
        p=subprocess.run(args,cwd=ROOT,env=self.env,input=input_text,text=True,
                         stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
        self.log(p.stdout+"\n[exit="+str(p.returncode)+"]")
        if check:
            need(p.returncode==0,"command failed: "+self.redact(" ".join(args))+"\n"+self.redact(p.stdout[-2000:]))
        return p

    def sql(self,q,check=True,app=False):
        args=["docker","exec","-i","-e","MYSQL_PWD="+(self.secret if app else ROOT_PASSWORD),NAME,
              "mysql","--no-defaults","--no-login-paths","--batch","--raw","--skip-column-names","--skip-reconnect"]
        args += ["--protocol=TCP","-h127.0.0.1","-ulab_exp10"] if app else ["--protocol=socket","-uroot"]
        return self.command(args+["datetime_lab"],q+"\n",check=check)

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
        need(c["State"]["Running"],"owned MySQL container not running")
        return {"containerId":c["Id"],"imageId":c["Image"],"volumeName":v["Name"],
                "volumeCreatedAt":v.get("CreatedAt"),"networkId":n["Id"],
                "containerStartedAt":c["State"]["StartedAt"],"containerPid":c["State"]["Pid"],
                "containerRestartCount":c["RestartCount"]}

    def tracked(self):
        paths=self.command(["git","ls-files","order-lab","tools/cross-environment-matrix",
            "mysql-lab/environments/m01","mysql-lab/environment-baseline.json",
            "docs/experiments/EXP-13-cross-environment.md",
            "docs/experiments/EXP-13-cross-environment-expectations.md"]).stdout.splitlines()
        return {p:hash_file(ROOT/p) for p in paths}

    def prepare(self,expected_sha):
        need(sys.platform.startswith("linux") and sys.version_info[:3]==(3,12,3),"fixed Ubuntu/Python baseline required")
        self.head=self.command(["git","rev-parse","HEAD"]).stdout.strip()
        need(not self.command(["git","status","--porcelain"]).stdout.strip(),"working tree must be clean")
        if expected_sha:
            need(expected_sha.lower()==manifest_sha(),"unreviewed manifest SHA")
        shutil.copyfile(HERE/"manifest.json",self.out/"manifest.json")
        self.inputs=self.tracked()
        write(self.out/"inputs-before.json",self.inputs)
        write(self.out/"run.json",{"head":self.head,"mode":self.mode,"runId":self.run_id,
            "manifestSha256":manifest_sha(),"formalAcceptance":False})
        self.command([sys.executable,str(HERE/"test_model.py")])
        self.command([sys.executable,str(HERE/"test_verify.py")])
        need("Temurin-25.0.2+10" in self.command(["java","-version"]).stdout,"JDK baseline")
        need("Apache Maven 3.9.11" in self.command(["mvn","-version"]).stdout,"Maven baseline")
        need(self.command(["date","+%z"]).stdout.strip()=="+0000","host TZ")
        self.command(["timedatectl"])
        maven=["mvn","-B","-ntp","-f","order-lab/pom.xml"]
        self.command(maven+["clean","test"],timeout=900)
        self.command(maven+["-Dtest=QueryContractChecks","test"],timeout=900)
        cp=ROOT/"order-lab/target/exp13-classpath.txt"
        self.command(maven+["dependency:build-classpath","-Dmdep.outputFile="+str(cp)],timeout=900)
        self.command(maven+["dependency:tree"],timeout=900)
        for f in (ROOT/"order-lab/target/surefire-reports").glob("TEST-*.xml"):
            shutil.copyfile(f,self.out/f.name)
        jars=[Path(x) for x in cp.read_text().strip().split(os.pathsep)]
        need(all(p.is_file() for p in jars),"missing runtime JAR")
        hashes={p.name:hash_file(p) for p in jars}
        need(hashes.get("mysql-connector-j-26.10.0.jar")==DRIVER_SHA,"driver hash")
        write(self.out/"jars.json",hashes)
        self.cp=str(ROOT/"order-lab/target/classes")+os.pathsep+cp.read_text().strip()

    def check_inputs(self):
        need(self.head==self.command(["git","rev-parse","HEAD"]).stdout.strip(),"HEAD changed")
        need(not self.command(["git","status","--porcelain"]).stdout.strip(),"working tree changed")
        actual=self.tracked()
        write(self.out/"inputs-after.json",actual)
        need(actual==self.inputs,"controlled input changed")

    def setup(self):
        need(not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"external Docker override forbidden")
        need(self.command(["docker","context","inspect","--format","{{.Endpoints.docker.Host}}"]).stdout.strip()=="unix:///var/run/docker.sock","only local Docker")
        docker=self.command(["docker","version"]).stdout
        compose=self.command(["docker","compose","version"]).stdout
        need("29.5.2" in docker and "5.1.4" in compose,"Docker baseline")
        need(self.absent(),"m01 resources already present; do not delete or reuse")
        for port in (19001,19012,19013):
            port_free(port)
        image=json.loads(self.command(["docker","image","inspect",IMAGE]).stdout)[0]
        need(any(x.endswith("@"+IMAGE.split("@",1)[1]) for x in image["RepoDigests"]) and image["Architecture"]=="amd64","fixed image")
        self.started=True
        self.command(COMPOSE+["up","-d","--pull","never"],timeout=180)
        self.owned=self.resources()
        write(self.out/"owned.json",self.owned)
        need(self.owned["imageId"]==image["Id"],"actual image")
        end=time.monotonic()+120
        while True:
            p=self.sql("SELECT 1;",check=False)
            if p.returncode==0 and p.stdout.strip()=="1":
                break
            need(time.monotonic()<end,"MySQL readiness timeout")
            time.sleep(2)
        need(self.command(["docker","exec",NAME,"date","+%z"]).stdout.strip()=="+0000","container TZ")
        state=self.sql("SELECT VERSION(),@@system_time_zone,@@global.time_zone,@@server_uuid;").stdout.strip().split("\t")
        need(len(state)==4 and state[:3]==["8.4.11","UTC","SYSTEM"],"initial database baseline")
        self.uuid=state[3]
        self.sql("CREATE USER 'lab_exp10'@'%' IDENTIFIED BY '"+self.secret+"';\nGRANT SELECT, INSERT, UPDATE, DELETE ON datetime_lab.* TO 'lab_exp10'@'%';")
        self.sql((ROOT/"order-lab/sql/exp12-schema.sql").read_text())
        self.sql("SHOW GRANTS FOR 'lab_exp10'@'%';\nSHOW CREATE TABLE exp12_order_ts;\nSHOW CREATE TABLE exp12_order_dt;\nSHOW CREATE TABLE exp12_order_us;")
        write(self.out/"server.json",{"uuid":self.uuid,"version":state[0],"system":state[1],"initialGlobal":state[2]})

    def snapshot(self):
        need(all(p["process"].poll() is None for p in self.live.values()),"unexpected JVM exit")
        return {name:v["process"].pid for name,v in self.live.items()}

    def start(self,e,r):
        app=e["app"]
        need(app not in self.live and all(v["port"]!=e["port"] for v in self.live.values()),"JVM/port conflict")
        port_free(e["port"])
        log=self.out/("app-"+app+".log")
        java=["java","-Duser.timezone="+e["jvm"],"-cp",self.cp,
              "io.github.valuetodays.datetime.ordercross.Exp13Main","--server.port="+str(e["port"]),
              "--exp13.initial-global="+e["global"],"--exp13.expected-jvm-zone="+e["jvm"],
              "--exp13.control-mode="+e["mode"]]
        self.log("$ "+" ".join(java))
        with log.open("w",encoding="utf-8") as f:
            p=subprocess.Popen(java,cwd=ROOT,env=self.env,stdout=f,stderr=subprocess.STDOUT)
        self.live[app]={"process":p,"port":e["port"]}
        r.update(pid=p.pid,log=log.name,command=java,startedNs=time.monotonic_ns())
        deadline=time.monotonic()+90
        while True:
            need(p.poll() is None,"HTTP JVM exited: "+app)
            if any(line.startswith("EXP12\tBOOT\t") for line in log.read_text(encoding="utf-8",errors="replace").splitlines()):
                break
            need(time.monotonic()<deadline,"HTTP JVM readiness timeout: "+app)
            time.sleep(.25)
        r["readyNs"]=time.monotonic_ns()

    def stop(self,e,r):
        p=self.live[e["app"]]["process"]
        r["pid"]=p.pid
        p.terminate()
        p.wait(timeout=30)
        r.update(exitCode=p.returncode,stoppedNs=time.monotonic_ns())
        del self.live[e["app"]]
        need(p.returncode in (-15,143),"unexpected JVM exit code")

    def http(self,e,r,method,path,payload):
        app=self.live[e["app"]]
        body=None if payload is None else json.dumps(payload,separators=(",",":")).encode()
        headers={"Accept":"application/json","X-Exp12-Case":e["key"]}
        if body is not None:
            headers["Content-Type"]="application/json"
        req=Request("http://127.0.0.1:"+str(app["port"])+path,data=body,headers=headers,method=method)
        r.update(method=method,url=req.full_url,requestHeaders=headers,
                 requestBody=None if body is None else body.decode())
        try:
            raw=build_opener(ProxyHandler({})).open(req,timeout=20)
        except HTTPError as ex:
            raw=ex
        with raw:
            r.update(status=raw.status,responseHeaders=list(raw.headers.items()),responseBody=raw.read().decode("utf-8"))
        return json.loads(r["responseBody"])

    def observe(self,e,r):
        op=e["op"]
        if op=="global":
            q="SET GLOBAL time_zone='"+e["global"]+"';\nSELECT @@global.time_zone,@@server_uuid;"
            r.update(query=q,stdout=self.sql(q).stdout)
            need(r["stdout"].strip().split("\t")==[e["global"],self.uuid],"Global change")
        elif op=="start":
            self.start(e,r)
        elif op=="stop":
            self.stop(e,r)
        elif op=="http":
            body=self.http(e,r,*request(self.run_id,e))
            status,expected=response(self.run_id,e)
            actual={k:body.get(k) for k in expected} if e["action"]=="negative-write" else body
            need((r["status"],actual)==(status,expected),"HTTP semantic result: "+e["key"])
        elif op=="cli":
            q=cli_query(self.run_id,e)
            r.update(query=q,stdout=self.sql(q).stdout)
            rows=r["stdout"].strip().splitlines()
            need(len(rows) in (1,2),"CLI row count")
            st=rows[0].split("\t")
            need(len(st)==5 and st[0].isdigit() and st[1:]==[self.uuid,e["session"],e["global"],"UTC"],"CLI state")
            need((None if len(rows)==1 else rows[1].split("\t"))==physical(self.run_id,e),"physical row "+e["key"])
        elif op=="control":
            body=self.http(e,r,"POST","/internal/exp13/"+e["action"],None)
            need(r["status"]==200,"control failed")
            states=[body["state"]] if e["action"]=="state" else [body["before"],body["after"]]
            for role,session,state in zip(e["roles"],e["states"],states,strict=True):
                need(len(state)==16 and state[1:5]==[self.uuid,e["global"],session,"UTC"] and state[7]=="UTC","control state")
                need(self.roles.setdefault(role,state[0])==state[0],"physical connection changed: "+role)
            need(len(set(self.roles.values()))==len(self.roles),"different physical roles share ID")
        elif op=="native":
            q="SELECT CONNECTION_ID(),@@server_uuid,@@session.time_zone,@@global.time_zone,@@system_time_zone,CURRENT_USER();"
            r.update(query=q,stdout=self.sql(q,app=True).stdout)
            st=r["stdout"].strip().split("\t")
            need(len(st)==6 and st[1:]==[self.uuid,e["session"],e["global"],"UTC","lab_exp10@%"],"ordinary connection inheritance")
        elif op=="closed":
            old=self.roles[e["role"]]
            need(old.isdigit(),"invalid old connection ID")
            q="SELECT COUNT(*) FROM information_schema.PROCESSLIST WHERE ID="+old+";"
            r.update(query=q,attempts=[])
            deadline=time.monotonic()+10
            while True:
                raw=self.sql(q).stdout
                r["attempts"].append(raw)
                if raw.strip()=="0":
                    break
                need(time.monotonic()<deadline,"old physical connection still active")
                time.sleep(.2)
        else:
            raise ValueError("unknown manifest action")

    def execute(self):
        for e in actions(self.mode):
            r={"key":e["key"],"op":e["op"],"startNs":time.monotonic_ns()}
            try:
                r["activeBefore"]=self.snapshot()
                self.observe(e,r)
                r["activeAfter"]=self.snapshot()
            except Exception as ex:
                r["error"]=self.redact(repr(ex))
                raise
            finally:
                r["endNs"]=time.monotonic_ns()
                with (self.out/"events.jsonl").open("a",encoding="utf-8") as f:
                    f.write(self.redact(json.dumps(r,ensure_ascii=False))+"\n")
            if e["op"]=="stop":
                print("PASS",e["key"],flush=True)

    def cleanup(self):
        need(not self.live,"live JVMs remain")
        actual=self.resources()
        write(self.out/"owned-before-cleanup.json",actual)
        need(actual==self.owned,"resource ownership/lifecycle changed; cleanup refused")
        self.sql("SET GLOBAL time_zone='SYSTEM';")
        need(self.sql("SELECT @@global.time_zone,@@server_uuid;").stdout.strip().split("\t")==["SYSTEM",self.uuid],"Global restore or server identity")
        self.command(COMPOSE+["down","-v"],timeout=180)
        need(self.absent(),"owned resource cleanup incomplete")
        return {"status":"OK","owned":self.owned}

    def finish(self,status,error,cleanup):
        for app,v in list(self.live.items()):
            p=v["process"]
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
            self.log("FAILURE_CLEANUP_JVM "+app+" pid="+str(p.pid)+" exit="+str(p.returncode))
        # No credentials in archived text; preserve all other raw bytes.
        for path in self.out.glob("app-*.log"):
            raw=path.read_bytes()
            redacted=raw.replace(self.secret.encode(),b"<LAB_APP_PASSWORD>").replace(ROOT_PASSWORD.encode(),b"<LAB_ROOT_PASSWORD>")
            if redacted!=raw:
                path.write_bytes(redacted)
        write(self.out/"result.json",{"status":status,"error":error,"formalAcceptance":False})
        write(self.out/"cleanup.json",cleanup)
        external=self.out.with_name(self.out.name+"-cleanup.json")
        write(external,cleanup)
        write(self.out/"evidence-hashes.json",{p.name:hash_file(p) for p in sorted(self.out.iterdir()) if p.is_file() and p.name!="evidence-hashes.json"})
        archive=self.out.with_suffix(".zip")
        with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for p in sorted(self.out.iterdir()):
                if p.is_file():
                    z.write(p,p.name)
        digest=hash_file(archive)
        print(status,"\nHEAD:",self.head,"\nManifest SHA-256:",manifest_sha(),"\nArchive:",archive,"\nSHA-256:",digest,"\nCleanup:",external,flush=True)
        return archive,digest

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("mode",choices=("prepare","pilot","matrix"))
    ap.add_argument("--sha256")
    a=ap.parse_args()
    if a.mode!="prepare" and not a.sha256:
        ap.error("pilot/matrix require --sha256 reviewed manifest hash")
    x=Experiment(a.mode)
    status="PREPARE_FAIL" if a.mode=="prepare" else "RUNTIME_FAIL"
    error=None
    cleanup={"status":"NOT_ATTEMPTED"}
    try:
        x.prepare(a.sha256)
        if a.mode=="prepare":
            x.check_inputs()
            cleanup={"status":"NO_DATABASE_STARTED"}
            status="PREPARE_PASS"
        else:
            x.setup()
            x.execute()
            x.check_inputs()
            # Offline semantic replay before deleting owned database resources.
            from verify import verify
            files={p.name:p.read_bytes() for p in x.out.iterdir() if p.is_file()}
            provisional=verify(files,provisional=True)
            write(x.out/"pre-cleanup-verify.json",provisional)
            need(all(v=="PASS" for v in provisional["dimensions"].values()),"pre-cleanup semantic replay failed")
            cleanup=x.cleanup()
            status="RUNTIME_PASS"
    except Exception:
        error=x.redact(traceback.format_exc())
        print(error,file=sys.stderr)
        if x.started:
            cleanup={"status":"NOT_ATTEMPTED_OR_INCOMPLETE","owned":x.owned,
                     "reason":"failure: preserve resources and inspect evidence; do not manually delete"}
    archive,digest=x.finish(status,error,cleanup)
    if status=="RUNTIME_PASS":
        return subprocess.call([sys.executable,str(HERE/"verify.py"),str(archive),"--sha256",digest],cwd=ROOT,env=x.env)
    return 0 if status=="PREPARE_PASS" else 1

if __name__=="__main__":
    raise SystemExit(main())
