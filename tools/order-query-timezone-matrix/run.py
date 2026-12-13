#!/usr/bin/env python3
"""EXP-11 stage 4: review preparation and matrix/fault-suite tooling; not formal acceptance."""
import sys
sys.dont_write_bytecode=True
import argparse, importlib.util, json, os, re, shutil, subprocess, traceback, uuid, time
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
sys.path.insert(1,str(HERE.parent/"mysql-timezone-matrix"))
from core import ROOT,load_spec,need
from transport import Live,Replay,APP_PASSWORD,redact
from model import manifest,positive_slice,positive_matrix,canonical,tz_evidence
from engine import Engine
from matrix import Matrix,Pilot
from freeze import make_manifest
from mutate import fault_suite

spec=importlib.util.spec_from_file_location("exp06_helpers",HERE.parent/"mysql-timezone-matrix/run.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
BASELINE=ROOT/"mysql-lab/environment-baseline.json"
SCOPE="exp11-positive-slice-v3"
MATRIX_SCOPE="exp11-matrix-review-v3"

def design(matrix):return make_manifest() if matrix else positive_slice(manifest())
def scope(matrix,pilot=False):return "exp11-full-corpus-pilot-v1" if pilot else MATRIX_SCOPE if matrix else SCOPE
def pass_status(matrix,pilot=False):return "PILOT_PASS" if pilot else "POSITIVE_PASS" if matrix else "SLICE_PASS"

class StreamingReplay(Replay):
    def __init__(self,path):
        # Avoid loading the entire full-matrix transcript into memory.
        self.stream=path.open(encoding="utf-8")
        self.events=(json.loads(line) for line in self.stream)
        self.clients=set();self.created=set();self.owned={}
    def finish(self):
        try:super().finish()
        finally:self.stream.close()
DRIVER_SHA="cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e"
JARS=("spring-boot-3.5.16.jar","mybatis-plus-spring-boot3-starter-3.5.19.jar","mybatis-plus-core-3.5.19.jar",
      "mybatis-3.5.19.jar","mybatis-spring-3.0.6.jar","HikariCP-6.3.3.jar","mysql-connector-j-26.10.0.jar","protobuf-java-4.36.1.jar")
def write(path,x):
    path.write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
def read(path):return json.loads(path.read_text(encoding="utf-8"))
def digest(path):
    h=sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()
def snapshot():
    s=old.snapshot()
    paths=old.git("ls-files","-z","--","order-lab","tools/order-query-timezone-matrix",
                  "tools/order-timezone-matrix","docs/experiments/EXP-11-order-time-query-statistics.md",
                  "docs/experiments/EXP-11-order-time-query-statistics-expectations.md",
                  "java-lab","spring-boot-lab","persistence-lab").split("\0")
    for rel in filter(None,paths):
        p=ROOT/rel;need(p.is_file() and not p.is_symlink(),"invalid input "+rel);s["inputs"][rel]=digest(p)
    return s
def hashes(path):
    out={}
    for p in sorted(path.rglob("*")):
        need(not p.is_symlink(),"symlink in evidence")
        if p.is_file() and p.name not in ("evidence-hashes.json","validation.json"):
            out[p.relative_to(path).as_posix()]=digest(p)
    return out
def seal(path):write(path/"evidence-hashes.json",hashes(path))
def selftest(log=None):
    p=subprocess.run([sys.executable,"-m","unittest","discover","-s",str(HERE/"tests"),"-v"],
                     cwd=ROOT,text=True,capture_output=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
    out=p.stdout+p.stderr
    if log:log.write_text(out,encoding="utf-8")
    print(out,end="",flush=True)
    m=re.search(r"Ran (\d+) tests? in ",out)
    need(p.returncode==0 and m and int(m[1])>0 and re.search(r"^OK$",out,re.M),"Python selftest")
    return int(m[1])
def build(d,archive,live):
    e=d.command(["git","diff","--name-status","f92ebf0e6b543297369b1e49faa834b1cd570c71","HEAD","--","order-lab","tools/order-timezone-matrix"])
    need(e["rc"]==0,"historical source audit failed")
    for line in e["stdout"].splitlines():
        status,path=line.split("\t",1)
        allowed=(path=="order-lab/README.md" and status=="M") or (status=="A" and ("/orderquery/" in path or "/resources/exp11/" in path or path=="order-lab/sql/query-schema.sql"))
        need(allowed,"unexpected change to EXP-10 controlled source "+line)
    for args,want in ((["java","-version"],"25.0.2"),(["mvn","-version"],"Apache Maven 3.9.11"),(["python3","--version"],"Python 3.12.3")):
        e=d.command(args);need(e["rc"]==0 and want in e["stdout"]+e["stderr"],"version "+str(args))
    for goals in (["clean","package"],["-Dtest=QueryContractChecks","test"],["dependency:copy-dependencies","-DincludeScope=runtime"],["dependency:tree"],["help:effective-pom"]):
        e=d.command(["mvn","-B","-ntp","-f","order-lab/pom.xml",*goals],timeout=900)
        need(e["rc"]==0 and "BUILD SUCCESS" in e["stdout"],"Maven "+str(goals))
        if goals==["dependency:tree"]:
            for artifact in ("org.mybatis:mybatis:jar:3.5.19","org.mybatis:mybatis-spring:jar:3.0.6","com.zaxxer:HikariCP:jar:6.3.3","com.mysql:mysql-connector-j:jar:26.10.0","com.baomidou:mybatis-plus-spring-boot3-starter:jar:3.5.19","com.google.protobuf:protobuf-java:jar:4.36.1","org.springframework.boot:spring-boot:jar:3.5.16"):
                need(artifact in e["stdout"],"dependency "+artifact)
    src=ROOT/"order-lab/target";dst=archive/"artifacts"
    if live:
        dst.mkdir()
        write(dst/"jars.json",{p.name:digest(p) for p in sorted((src/"dependency").glob("*.jar"))})
        for f in sorted((src/"surefire-reports").glob("TEST-*.xml")):shutil.copyfile(f,dst/f.name)
    jars=read(dst/"jars.json")
    need(all(n in jars for n in JARS) and jars["mysql-connector-j-26.10.0.jar"]==DRIVER_SHA,"runtime JAR mismatch")
    e=d.command(["sha256sum",*["order-lab/target/dependency/"+n for n in sorted(jars)]])
    need(e["rc"]==0,"JAR hash command")
    actual={Path(line.split(None,1)[1].strip()).name:line.split()[0] for line in e["stdout"].splitlines()}
    need(actual==jars,"actual JAR hashes")
    tests={}
    for p in dst.glob("TEST-*.xml"):
        root=ET.parse(p).getroot()
        need(all(int(root.attrib[k])==0 for k in ("failures","errors","skipped")),"Java test failure")
        tests[root.attrib["name"].rsplit(".",1)[-1]]=int(root.attrib["tests"])
    need(tests=={"OrderContractTest":5,"OrderMapperContractTest":1,"QueryContractChecks":6},"unexpected Java methods "+str(tests))
def invalid(e,evidence,coverage=None,matrix=False,pilot=False):
    return {"status":"FAIL","scope":scope(matrix,pilot),"formalAcceptance":False,"evidenceValid":evidence,
            "coverage":coverage,"correctness":None,"consistency":None,"issues":[str(e)]}
def verify(archive,matrix=False,require_cleanup=True,pilot=False):
    try:
        need(hashes(archive)==read(archive/"evidence-hashes.json"),"evidence hash mismatch")
        meta=read(archive/"run.json")
        need(meta["scope"]==scope(matrix,pilot),"scope mismatch")
        if meta["execution"]!="COMPLETE":return invalid("incomplete execution",True,False,matrix=matrix,pilot=pilot)
        need(old.comparable(meta["before"])==old.comparable(meta["after"])==old.comparable(snapshot()),"HEAD/input mismatch")
        data=design(matrix)
        raw=canonical(data)
        need((archive/"manifest.json").read_bytes()==raw and sha256(raw).hexdigest()==meta["manifestSha256"],"slice manifest mismatch")
        need(read(archive/"python-tz.json")==tz_evidence(),"Python TZif mismatch")
        need(digest(archive/"environment-baseline.json")==digest(BASELINE),"baseline mismatch")
        log=(archive/"selftest.log").read_text()
        need(re.search(r"Ran "+str(meta["selftests"])+r" tests? in ",log) and re.search(r"^OK$",log,re.M),"selftest evidence")
        if require_cleanup:need((archive/"cleanup.json").is_file(),"missing sealed cleanup record")
        if (archive/"cleanup.json").exists():
            c=read(archive/"cleanup.json")
            need(c.get("rc")==0 or (c.get("rc") is None and c.get("status")=="NOT_ATTEMPTED"),"cleanup evidence invalid")
    except Exception as e:return invalid(e,False,matrix=matrix,pilot=pilot)
    d=None
    try:
        d=StreamingReplay(archive/"transcript.jsonl")
        build(d,archive,False)
        result=(Pilot if pilot else Matrix if matrix else Engine)(d,load_spec(),read(BASELINE),archive,False,meta["runId"],data).execute()
        d.finish()
        result.update(scope=scope(matrix,pilot),formalAcceptance=False,evidenceValid=True)
        result["status"]=pass_status(matrix,pilot) if all(result[k] for k in ("coverage","correctness","consistency")) else "FAIL"
        if require_cleanup and read(archive/"cleanup.json").get("rc")!=0:
            result["status"]="FAIL";result["issues"].append("cleanup not successful")
        return result
    except Exception as e:
        if d and not d.stream.closed:d.stream.close()
        return invalid(e,True,False,matrix=matrix,pilot=pilot)
def cleanup(owned,path):
    try:
        need(set(owned)=={"m01"},"missing owned resource")
        name="datetime-lab-m01"
        label=subprocess.check_output(["docker","network","inspect","--format",'{{index .Labels "com.docker.compose.project"}}',name+"_default"],cwd=ROOT,text=True).strip()
        need(label==name,"network ownership mismatch")
        temp=path.with_suffix(".compose.json")
        ok=old.cleanup(owned,temp);compose_result=read(temp);temp.unlink()
        checks={}
        for label,args,exact in (("containers",["docker","ps","-a","--format","{{.Names}}"],name),
            ("volumes",["docker","volume","ls","--format","{{.Name}}"],name+"-data"),
            ("networks",["docker","network","ls","--format","{{.Name}}"],name+"_default")):
            p=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,timeout=30)
            checks[label]={"rc":p.returncode,"absent":p.returncode==0 and exact not in p.stdout.splitlines()}
        ok=ok and all(x["absent"] for x in checks.values())
        write(path,{"rc":0 if ok else 1,"compose":compose_result,"postChecks":checks})
        return ok
    except Exception as e:
        write(path,{"rc":1,"error":redact(str(e))});return False
FROZEN_MANIFEST_SHA256="2ecb4f4274e270c53243eea66fd4c88fe8272140b1b41a9610f4578ab177be1a"
MIN_CANDIDATE_FREE=20*1024**3

def candidate():
    """Full frozen matrix stage; faults and independent formal acceptance remain separate."""
    free=shutil.disk_usage(ROOT).free
    print("EXP-11 candidate free disk GiB:",round(free/1024**3,2),flush=True)
    need(free>=MIN_CANDIDATE_FREE,"candidate requires at least 20 GiB free in repository filesystem")
    return run_positive(FROZEN_MANIFEST_SHA256,matrix=True)

def run_positive(expected_sha,matrix=False,pilot=False):
    # Explicit opt-in; matrix success alone never constitutes formal acceptance.
    need(sys.platform.startswith("linux") and sys.version_info[:3]==(3,12,3)
         and not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"fixed VM/local Docker required")
    data=design(matrix);raw=canonical(data)
    need(re.fullmatch(r"[0-9a-f]{64}",expected_sha) and sha256(raw).hexdigest()==expected_sha,"pre-reviewed positive manifest hash required")
    ident=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    archive=ROOT/"local-reports/EXP-11"/ident;archive.mkdir(parents=True,exist_ok=False)
    meta={"experiment":"EXP-11","scope":scope(matrix,pilot),"runId":ident,"execution":"INCOMPLETE","manifestSha256":expected_sha,
          "startedUtc":datetime.now(timezone.utc).isoformat()}
    d=None;actual=None
    try:
        meta["before"]=snapshot()
        (archive/"manifest.json").write_bytes(raw)
        write(archive/"python-tz.json",tz_evidence());shutil.copyfile(BASELINE,archive/"environment-baseline.json")
        meta["selftests"]=selftest(archive/"selftest.log")
        d=Live(archive/"transcript.jsonl");os.environ["EXP10_PASSWORD"]=APP_PASSWORD
        build(d,archive,True)
        actual=(Pilot if pilot else Matrix if matrix else Engine)(d,load_spec(),read(BASELINE),archive,True,ident,data).execute()
        d.finish();meta["after"]=snapshot()
        need(old.comparable(meta["before"])==old.comparable(meta["after"]),"input drift")
        meta["execution"]="COMPLETE"
    except Exception as e:
        meta["error"]=redact(str(e));(archive/"execution-error.txt").write_text(redact(traceback.format_exc()))
        if d and not d.log.closed:d.finish()
    finally:os.environ.pop("EXP10_PASSWORD",None)
    meta["endedUtc"]=datetime.now(timezone.utc).isoformat();write(archive/"run.json",meta);seal(archive)
    print("EXP-11: offline transcript replay",flush=True)
    replay_start=time.monotonic()
    r=verify(archive,matrix,require_cleanup=False,pilot=pilot)
    replay_seconds=time.monotonic()-replay_start
    if actual and r.get("evidenceValid") and r.get("coverage") is not None:
        for k in ("coverage","correctness","consistency","counts","negativeSameWrong"):
            if k not in actual and k not in r:continue
            if actual[k]!=r[k]:r["status"]="FAIL";r["issues"].append("live/replay mismatch "+k)
    cleanup_path=archive.with_name(ident+"-cleanup.json")
    if r["status"]==pass_status(matrix,pilot):
        ok=cleanup(d.owned,cleanup_path)
        r["cleanup"]="OK" if ok else "FAILED"
        if not ok:r["status"]="FAIL";r["issues"].append("cleanup failure")
    else:
        write(cleanup_path,{"rc":None,"status":"NOT_ATTEMPTED","owned":d.owned if d else {},"reason":"failed positive run, resources retained"})
        r["cleanup"]="NOT_ATTEMPTED"
    shutil.copyfile(cleanup_path,archive/"cleanup.json")
    if pilot:
        t=archive/"transcript.jsonl"
        metrics={"transcriptBytes":t.stat().st_size if t.exists() else 0,
                 "archiveInputBytes":sum(p.stat().st_size for p in archive.rglob("*") if p.is_file()),
                 "executionSeconds":(datetime.fromisoformat(meta["endedUtc"])-datetime.fromisoformat(meta["startedUtc"])).total_seconds(),
                 "replaySeconds":replay_seconds}
        write(archive/"pilot-capacity.json",metrics)
        print("Pilot capacity:",json.dumps(metrics),flush=True)
    seal(archive);write(archive/"validation.json",r)
    z=Path(shutil.make_archive(str(archive),"zip",root_dir=archive))
    print(f"{r['status']} archive: {z}\nSHA-256: {digest(z)}\nCleanup: {r['cleanup']}\nCleanup JSON: {cleanup_path}",flush=True)
    return 0 if r["status"]==pass_status(matrix,pilot) else 1
def prepare():
    """No Docker or database operations. Produce a review archive even on failure."""
    ident="prepare-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    archive=ROOT/"local-reports/EXP-11"/ident
    archive.mkdir(parents=True,exist_ok=False)
    meta={"experiment":"EXP-11","scope":"pre-execution-review","formalAcceptance":False,"status":"FAIL",
          "runId":ident,"startedUtc":datetime.now(timezone.utc).isoformat()}
    d=None
    try:
        need(sys.platform.startswith("linux") and sys.version_info[:3]==(3,12,3),"fixed Ubuntu/Python environment required")
        meta["before"]=snapshot()
        print("EXP-11 preparation: Python independent tests",flush=True)
        meta["selftests"]=selftest(archive/"selftest.log")
        print("EXP-11 preparation: deterministic review manifest",flush=True)
        data=make_manifest();raw=canonical(data)
        (archive/"manifest.json").write_bytes(raw)
        meta["manifestSha256"]=sha256(raw).hexdigest()
        meta["counts"]=data["counts"]
        meta["semanticKeys"]=data["coveragePlan"]["semanticKeys"]
        meta["mutationCases"]=len(data["mutations"])
        write(archive/"python-tz.json",tz_evidence())
        shutil.copyfile(BASELINE,archive/"environment-baseline.json")
        print("EXP-11 preparation: Maven build and Java checks (no database)",flush=True)
        d=Live(archive/"transcript.jsonl")
        build(d,archive,True)
        d.finish();meta["after"]=snapshot()
        need(old.comparable(meta["before"])==old.comparable(meta["after"]),"input drift")
        meta["status"]="REVIEW_READY"
    except Exception as e:
        meta["error"]=redact(str(e));(archive/"execution-error.txt").write_text(redact(traceback.format_exc()))
        if d and not d.log.closed:d.finish()
    meta["endedUtc"]=datetime.now(timezone.utc).isoformat()
    write(archive/"run.json",meta);seal(archive)
    z=Path(shutil.make_archive(str(archive),"zip",root_dir=archive))
    print(json.dumps({k:v for k,v in meta.items() if k not in ("before","after")},ensure_ascii=False,indent=2))
    print(f"Review archive: {z}\nSHA-256: {digest(z)}",flush=True)
    return 0 if meta["status"]=="REVIEW_READY" else 1

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("selftest")
    sub.add_parser("candidate",help="execute frozen full matrix; fault suite remains separate")
    sub.add_parser("prepare",help="no-database build, tests and independent manifest for review")
    f=sub.add_parser("fault-suite");f.add_argument("archive",type=Path)
    m=sub.add_parser("manifest");modes=m.add_mutually_exclusive_group();modes.add_argument("--slice",action="store_true");modes.add_argument("--matrix",action="store_true");m.add_argument("--full-json",action="store_true")
    for action in ("positive-slice","positive-matrix","pilot"):
        s=sub.add_parser(action);s.add_argument("--sha256",required=True)
    for action in ("verify-slice","verify-matrix","verify-pilot"):
        v=sub.add_parser(action);v.add_argument("archive",type=Path)
    a=p.parse_args()
    if a.action=="selftest":selftest();return 0
    if a.action=="prepare":return prepare()
    if a.action=="candidate":return candidate()
    if a.action=="fault-suite":
        archive=a.archive.resolve();out=archive.with_name(archive.name+"-fault-suite.json")
        need(not out.exists(),"fault-suite report already exists")
        r=fault_suite(archive,verify,seal,read,write);write(out,r)
        print("Fault-suite report:",out,flush=True);return 0 if r["passed"] else 1
    if a.action=="manifest":
        data=make_manifest() if a.matrix else manifest()
        if a.slice:data=positive_slice(data)
        raw=canonical(data)
        if a.full_json:sys.stdout.buffer.write(raw+b"\n")
        else:print(json.dumps({"stage":data["stage"],"counts":data["counts"],"sha256":sha256(raw).hexdigest(),
                               "formalAcceptance":False},ensure_ascii=False,indent=2))
        return 0
    if a.action in ("verify-slice","verify-matrix","verify-pilot"):
        pilot=a.action=="verify-pilot";matrix=a.action!="verify-slice"
        r=verify(a.archive.resolve(),matrix,pilot=pilot);print(json.dumps(r,ensure_ascii=False,indent=2));return 0 if r["status"]==pass_status(matrix,pilot) else 1
    if a.action in ("positive-slice","positive-matrix","pilot"):return run_positive(a.sha256,a.action!="positive-slice",pilot=a.action=="pilot")
    raise AssertionError("unreachable")
if __name__=="__main__":raise SystemExit(main())
