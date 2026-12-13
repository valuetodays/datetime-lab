#!/usr/bin/env python3
"""Executable EXP-09 candidate; formal research acceptance requires complete evidence and independent review."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import importlib.util
import os,json,shutil,subprocess,traceback,uuid,re
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent
sys.path.insert(1,str(HERE.parent/"mysql-timezone-matrix"))
from core import ROOT,need,load_spec
from transport import Live,Replay,redact,APP_PASSWORD,ROOT_PASSWORD
from model import manifest
from engine import Engine
spec=importlib.util.spec_from_file_location("exp06_helpers",HERE.parent/"mysql-timezone-matrix/run.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
dump,read,sha,seal,check_hashes=old.dump,old.read,old.sha,old.seal,old.check_hashes
BASELINE=ROOT/"mysql-lab/environment-baseline.json"
SCOPE="exp09-candidate-v1"
def snapshot():
    s=old.snapshot()
    paths=old.git("ls-files","-z","--","persistence-lab","tools/persistence-timezone-matrix","docs/experiments/EXP-09-persistence-framework-time.md","docs/experiments/EXP-09-persistence-framework-time-expectations.md").split("\0")
    s["inputs"].update({p:sha(ROOT/p) for p in paths if p})
    return s
def selftest(log=None):
    p=subprocess.run([sys.executable,"-m","unittest","discover","-s",str(HERE/"tests"),"-v"],cwd=ROOT,text=True,capture_output=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
    out=p.stdout+p.stderr
    if log:log.write_text(out,encoding="utf-8")
    print(out,end="",flush=True)
    m=re.search(r"Ran (\d+) tests? in ",out)
    need(p.returncode==0 and m and int(m[1])>0 and re.search(r"^OK$",out,re.M),"selftest failure")
    return int(m[1])
def build(driver,archive,live):
    for args,expected in ((["java","-version"],"25.0.2"),(["mvn","-version"],"Apache Maven 3.9.11")):
        e=driver.command(args);need(e["rc"]==0 and expected in e["stdout"]+e["stderr"],"build version mismatch")
    e=driver.command(["mvn","-B","-ntp","-f","persistence-lab/pom.xml","clean","install"],timeout=900)
    need(e["rc"]==0 and "BUILD SUCCESS" in e["stdout"],"Maven build failed")
    modules=("mybatis-lab","mybatis-plus-lab","connection-pool-lab")
    for m in modules:
        p=f"persistence-lab/{m}/pom.xml"
        copy=driver.command(["mvn","-B","-ntp","-f",p,"dependency:copy-dependencies","-DincludeScope=runtime"],timeout=600)
        need(copy["rc"]==0 and "BUILD SUCCESS" in copy["stdout"],"runtime dependency copy failed")
        for goal in ("dependency:tree","help:effective-pom"):
            e=driver.command(["mvn","-B","-ntp","-f",p,goal],timeout=300)
            need(e["rc"]==0 and "BUILD SUCCESS" in e["stdout"],"dependency metadata failed")
            if goal=="dependency:tree":
                need("org.mybatis:mybatis:jar:3.5.19" in e["stdout"] and "com.mysql:mysql-connector-j:jar:26.10.0" in e["stdout"],"dependency versions differ")
                if m!="mybatis-lab":need("com.zaxxer:HikariCP:jar:6.3.3" in e["stdout"],"pool version differs")
                if m=="mybatis-plus-lab":need("com.baomidou:mybatis-plus-spring-boot3-starter:jar:3.5.19" in e["stdout"] and "org.mybatis:mybatis-spring:jar:3.0.6" in e["stdout"],"MP dependency differs")
        dest=archive/"artifacts"/m;source=ROOT/f"persistence-lab/{m}/target"
        if live:
            dest.mkdir(parents=True)
            jars=sorted((source/"dependency").glob("*.jar"))
            dump(dest/"jars.json",{j.name:sha(j) for j in jars})
            for f in sorted((source/"surefire-reports").glob("TEST-*.xml")):shutil.copyfile(f,dest/f.name)
        expected=read(dest/"jars.json")
        need("mysql-connector-j-26.10.0.jar" in expected and "mybatis-3.5.19.jar" in expected,"missing actual artifact")
        need(expected["mysql-connector-j-26.10.0.jar"]=="cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e","driver hash differs from RPT-08")
        e=driver.command(["sha256sum",*[f"persistence-lab/{m}/target/dependency/"+n for n in sorted(expected)]])
        need(e["rc"]==0,"artifact hash command failed")
        actual={Path(line.split(None,1)[1].strip()).name:line.split()[0] for line in e["stdout"].splitlines()}
        need(actual==expected,"runtime artifact hashes differ")
    import xml.etree.ElementTree as ET
    reports=list((archive/"artifacts"/"mybatis-lab").glob("TEST-*.xml"));need(bool(reports),"missing Surefire evidence")
    total=0
    for p in reports:
        r=ET.parse(p).getroot();need(all(int(r.attrib[k])==0 for k in ("failures","errors","skipped")),"Java selftest failed");total+=int(r.attrib["tests"])
    need(total==13,"unexpected Java test count")
def verify(archive):
    try:
        check_hashes(archive);m=read(archive/"run.json")
        need(m["scope"]==SCOPE and m["execution"]=="COMPLETE","partial/incomplete slice")
        need(old.comparable(m["before"])==old.comparable(m["after"])==old.comparable(snapshot()),"input/HEAD mismatch")
        need(read(archive/"manifest.json")==manifest(),"manifest mismatch")
        need(sha(archive/"environment-baseline.json")==sha(BASELINE),"environment baseline differs")
        log=(archive/"selftest.log").read_text(encoding="utf-8")
        need(re.search(r"Ran "+str(m["selftests"])+r" tests? in ",log) and re.search(r"^OK$",log,re.M),"selftest evidence mismatch")
    except Exception as e:return {"status":"FAIL","scope":SCOPE,"formalAcceptance":False,"evidenceValid":False,"coverage":None,"correctness":None,"consistency":None,"issues":[str(e)]}
    try:
        d=Replay(archive/"transcript.jsonl");build(d,archive,False)
        r=Engine(d,load_spec(),read(BASELINE),archive,False).execute();d.finish()
        r.update(scope=SCOPE,formalAcceptance=False,evidenceValid=True)
        r["status"]="CANDIDATE_PASS" if all(r[k] for k in ("coverage","correctness","consistency")) else "FAIL"
        return r
    except Exception as e:return {"status":"FAIL","scope":SCOPE,"formalAcceptance":False,"evidenceValid":True,"coverage":False,"correctness":None,"consistency":None,"issues":[str(e)]}
# Candidate replay faults, including the precision equality-group mutation.
FAULTS=("MISSING","DUPLICATE","EXTRA","JVM","SESSION","PROTOCOL","CONNECTION",
        "SINGLE_RESULT","ALL_RESULT","CONTROL","UNIT","HASH","HANDLER","JDBC_API",
        "PHYSICAL_ID","POOL_ORDER","INIT_EVENT","SQL_COLUMN","FILL_EVENT","MICRO")
COVERAGE_FAULTS={"MISSING","DUPLICATE","EXTRA","JVM","SESSION","PROTOCOL","CONNECTION",
                 "PHYSICAL_ID","POOL_ORDER","INIT_EVENT","SQL_COLUMN","FILL_EVENT"}
def mutate(archive,kind):
    from base64 import b64decode,b64encode
    from model import generate
    bykey={a.key:a for a in generate()}
    from matrix_model import cases as matrix_cases
    mx={a.key:a for a in matrix_cases()}
    path=archive/"transcript.jsonl"
    events=[json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]
    changed=0
    for ev in events:
        if ev.get("op")!="command" or not ev.get("args") or ev["args"][0]!="java" or "-cp" not in ev["args"]:continue
        lines=ev["stdout"].splitlines()
        i=0
        while i<len(lines):
            line=lines[i]
            if not line.startswith("EXP09\t"):i+=1;continue
            p=line.split("\t");event=p[1];v=[b64decode(x,validate=True).decode() for x in p[2:]]
            def replace(index,value):
                v[index]=value
                lines[i]="EXP09\t"+event+"\t"+"\t".join(b64encode(x.encode()).decode() for x in v)
            hit=False
            if event=="ENV" and kind=="JVM":replace(0,"WRONG");hit=True
            elif event=="STATE" and kind in ("SESSION","CONNECTION"):
                replace(3 if kind=="SESSION" else 0,"WRONG" if kind=="SESSION" else "0");hit=True
            elif event=="TRACE":
                a=bykey.get(v[0])
                if kind=="PROTOCOL" and v[1]=="EXEC":replace(3,"WrongStatement");hit=True
                elif kind=="JDBC_API" and v[1]=="BIND" and a and a.op=="W" and v[4]=="2":
                    replace(2,"setString");hit=True
                elif kind=="SQL_COLUMN" and v[1]=="SQL" and a:
                    from model import PATHS
                    replace(2,v[2].replace(PATHS[a.path][0],"wrong_column"));hit=True
            elif event=="CASE":
                a=bykey[v[0]]
                if kind in ("MISSING","DUPLICATE","EXTRA") and a.op=="R":
                    if kind=="MISSING":del lines[i]
                    elif kind=="DUPLICATE":lines.insert(i,line)
                    else:replace(0,"unexpected-case")
                    hit=True
                elif kind in ("SINGLE_RESULT","ALL_RESULT","HASH") and a.op=="R" and a.path=="W01" and a.sample=="T1":
                    replace(9,"2026-12-31T17:30:01Z");hit=True
                elif kind=="UNIT" and a.op=="R" and a.path=="W09":replace(9,"1798738200");hit=True
                elif kind=="HANDLER" and a.op=="W":replace(6,"wrong.Handler");hit=True
            elif event=="MATRIX_CASE" and kind=="MICRO":
                a=mx[v[0]]
                if a.consistency=="precision-round-H01-ts6-a":
                    replace(10,"2026-12-31T17:30:00.123457Z");replace(14,"1798738200:123457000");hit=True
            elif event=="FILL" and kind=="FILL_EVENT":
                del lines[i];hit=True
            elif event=="POOL":
                if kind=="PHYSICAL_ID" and v[0]=="evicted":
                    first=next(x for x in lines if x.startswith("EXP09\tPOOL\t"))
                    replace(1,b64decode(first.split("\t")[3]).decode());hit=True
                elif kind=="POOL_ORDER" and v[0]=="reborrow":replace(0,"evicted");hit=True
                elif kind=="INIT_EVENT" and v[0]=="evicted":replace(len(v)-1,"changed");hit=True
            elif event=="POOL_READ" and kind=="CONTROL":replace(1,"2026-12-31T17:30:01Z");hit=True
            if hit:
                changed+=1
                if kind not in ("ALL_RESULT","MICRO"):break
            i+=1
        ev["stdout"]="\n".join(lines)+"\n"
        if changed and kind not in ("ALL_RESULT","MICRO"):break
    need(changed>0,"fault mutation has no target "+kind)
    if kind=="ALL_RESULT":
        need(changed==sum(a.op=="R" and a.path=="W01" and a.sample=="T1" for a in bykey.values()),"incomplete all-result mutation")
    if kind=="MICRO":need(changed==2,"incomplete MICRO equality-group mutation")
    path.write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in events),encoding="utf-8")
    if kind!="HASH":seal(archive)

def faults(archive):
    import tempfile
    original=check_hashes(archive)
    result={}
    for kind in FAULTS:
        with tempfile.TemporaryDirectory(prefix="exp09-core-fault-") as t:
            dst=Path(t)/"archive";shutil.copytree(archive,dst)
            mutate(dst,kind);r=verify(dst)
            ok=r["status"]=="FAIL"
            if kind=="HASH":ok=ok and r["evidenceValid"] is False
            elif kind in COVERAGE_FAULTS:ok=ok and r["evidenceValid"] and r["coverage"] is False
            else:
                ok=ok and r["evidenceValid"] and r["coverage"] and r["correctness"] is False
                if kind in ("ALL_RESULT","MICRO"):ok=ok and r["consistency"] is True
                elif kind=="SINGLE_RESULT":ok=ok and r["consistency"] is False
            result[kind]={"passed":bool(ok),"actual":{k:v for k,v in r.items() if k!="issues"},"issues":r.get("issues",[])[:3]}
    need(original==check_hashes(archive),"fault injection modified original")
    return result

def run_slice():
    ident=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    archive=ROOT/"local-reports/EXP-09"/ident;archive.mkdir(parents=True,exist_ok=False)
    meta={"experiment":"EXP-09","scope":SCOPE,"execution":"INCOMPLETE","startedUtc":datetime.now(timezone.utc).isoformat()}
    d=None;actual=None
    try:
        need(sys.platform.startswith("linux") and sys.version_info[:3]==(3,12,3) and not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"original Linux/Python/local Docker baseline required")
        meta["before"]=snapshot()
        dump(archive/"manifest.json",manifest());shutil.copyfile(BASELINE,archive/"environment-baseline.json")
        meta["selftests"]=selftest(archive/"selftest.log")
        d=Live(archive/"transcript.jsonl");os.environ["EXP09_PASSWORD"]=APP_PASSWORD;os.environ["EXP09_ROOT_PASSWORD"]=ROOT_PASSWORD
        build(d,archive,True);actual=Engine(d,load_spec(),read(BASELINE),archive,True).execute()
        d.finish();meta["after"]=snapshot()
        need(old.comparable(meta["before"])==old.comparable(meta["after"]),"inputs changed")
        meta["execution"]="COMPLETE"
    except Exception as e:
        meta["error"]=redact(str(e));(archive/"execution-error.txt").write_text(redact(traceback.format_exc()),encoding="utf-8")
        if d and not d.log.closed:d.finish()
    finally:
        for k in ("EXP09_PASSWORD","EXP09_ROOT_PASSWORD","EXP09_OWNED_M01"):os.environ.pop(k,None)
    meta["endedUtc"]=datetime.now(timezone.utc).isoformat();dump(archive/"run.json",meta);seal(archive)
    result=verify(archive)
    if actual and result.get("coverage"):
        for k in ("coverage","correctness","consistency","counts","negatives","observations"):
            if result[k]!=actual[k]:result["status"]="FAIL";result["issues"].append("live/replay mismatch "+k)
    injections={}
    if result["status"]=="CANDIDATE_PASS":
        try:
            injections=faults(archive)
            if not all(v["passed"] for v in injections.values()):result["status"]="FAIL";result["issues"].append("slice fault injections failed")
        except Exception as e:result["status"]="FAIL";result["issues"].append("slice fault injection error: "+redact(str(e)))
    dump(archive/"fault-injection.json",injections)
    dump(archive/"validation.json",result)
    (archive/"report.md").write_text("# EXP-09 candidate\n\n"+result["status"]+"\n\nCandidate execution only; not formal EXP-09 acceptance.\n",encoding="utf-8")
    z=Path(shutil.make_archive(str(archive),"zip",root_dir=archive))
    print(f"{result['status']} archive: {z}\nSHA-256: {sha(z)}",flush=True)
    if result["status"]=="CANDIDATE_PASS":
        need(d and set(d.owned)==d.created,"ownership missing")
        ok=old.cleanup(d.owned,archive.with_name(ident+"-cleanup.json"))
        print("Cleanup:","OK" if ok else "FAILED");return 0 if ok else 2
    print("Resources retained on failure; share ZIP.");return 1
if __name__=="__main__":
    if sys.argv[1:]==["selftest"]:selftest()
    elif sys.argv[1:]==["manifest"]:print(json.dumps(manifest(),ensure_ascii=False,indent=2))
    elif sys.argv[1:] in ([],["core-slice"],["candidate"]):raise SystemExit(run_slice())
    elif len(sys.argv)==3 and sys.argv[1]=="verify":
        archive=Path(sys.argv[2]).resolve();r=verify(archive)
        if r["status"]=="CANDIDATE_PASS":
            injections=faults(archive);r["faults"]={k:v["passed"] for k,v in injections.items()}
            if not all(r["faults"].values()):r["status"]="FAIL"
        print(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(0 if r["status"]=="CANDIDATE_PASS" else 1)
    else:raise SystemExit("Usage: run.py [selftest | manifest | candidate | verify ARCHIVE]")
