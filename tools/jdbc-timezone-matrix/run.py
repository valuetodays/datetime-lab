#!/usr/bin/env python3
"""EXP-08 formal experiment runner; PASS requires replay and fault injections."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import importlib.util
import os, json, shutil, subprocess, traceback, uuid, re
from datetime import datetime,timezone
from contextlib import contextmanager
HERE=Path(__file__).resolve().parent
sys.path.insert(1,str(HERE.parent/"mysql-timezone-matrix"))
from core import ROOT, need, load_spec
from transport import Live,Replay,redact,APP_PASSWORD
from model import manifest
from engine import CoreExperiment
spec=importlib.util.spec_from_file_location("exp06_helpers",HERE.parent/"mysql-timezone-matrix/run.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
dump,read,sha,seal,check_hashes=old.dump,old.read,old.sha,old.seal,old.check_hashes
BASELINE=ROOT/"mysql-lab/environment-baseline.json"

def snapshot():
    s=old.snapshot()
    paths=old.git("ls-files","-z","--","jdbc-lab","tools/jdbc-timezone-matrix","docs/experiments/EXP-08-jdbc-native-time.md","docs/experiments/EXP-08-jdbc-native-time-expectations.md").split("\0")
    s["inputs"].update({p:sha(ROOT/p) for p in paths if p})
    return s

def selftest(log=None):
    p=subprocess.run([sys.executable,"-m","unittest","discover","-s",str(HERE/"tests"),"-v"],cwd=ROOT,text=True,capture_output=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
    text=p.stdout+p.stderr
    if log:log.write_text(text,encoding="utf-8")
    print(text,end="",flush=True)
    m=re.search(r"Ran (\d+) tests? in ",text)
    need(p.returncode==0 and m and int(m[1])>0 and re.search(r"^OK$",text,re.M),"selftest failed")
    return int(m[1])

BUILD=["mvn","-B","-ntp","-f","jdbc-lab/pom.xml","clean","verify","dependency:copy-dependencies","-DincludeScope=runtime"]
VERSIONS=(["java","-version"],["mvn","-version"])

def build(driver,archive,live):
    for args in VERSIONS:
        event=driver.command(args)
        need(event["rc"]==0,"version command failed")
        text=event["stdout"]+event["stderr"]
        if args[0]=="java":need("25.0.2" in text,"Java baseline mismatch")
        else:need("Apache Maven 3.9.11" in text and "25.0.2" in text,"Maven/Java baseline mismatch")
    event=driver.command(BUILD,timeout=900)
    need(event["rc"]==0 and "BUILD SUCCESS" in event["stdout"],"Maven build failed")
    # Store complete Surefire reports and actual runtime artifact hashes, not just BUILD SUCCESS.
    if live:
        reports=ROOT/"jdbc-lab/target/surefire-reports"
        dest=archive/"surefire-reports";dest.mkdir()
        for path in sorted(reports.glob("*")):
            if path.is_file():shutil.copyfile(path,dest/path.name)
        deps=ROOT/"jdbc-lab/target/dependency"
        dump(archive/"dependency-hashes.json",{p.name:sha(p) for p in sorted(deps.glob("*.jar"))})
    import xml.etree.ElementTree as ET
    xml=sorted((archive/"surefire-reports").glob("TEST-*.xml"))
    need(bool(xml),"missing Surefire XML")
    tests=0
    for path in xml:
        r=ET.parse(path).getroot()
        need(r.tag=="testsuite" and all(int(r.attrib[x])==0 for x in ("failures","errors","skipped")),"test failure/skip")
        tests+=int(r.attrib["tests"])
    need(tests==5,"unexpected Java unit-test count")
    deps=read(archive/"dependency-hashes.json")
    need("mysql-connector-j-26.10.0.jar" in deps and all(re.fullmatch("[0-9a-f]{64}",v) for v in deps.values()),"driver dependency hash missing")
    check_artifacts(driver,archive)
    tree=driver.command(["mvn","-B","-ntp","-f","jdbc-lab/pom.xml","dependency:tree"],timeout=300)
    need(tree["rc"]==0 and "com.mysql:mysql-connector-j:jar:26.10.0" in tree["stdout"],"driver dependency tree mismatch")

def check_artifacts(driver,archive):
    expected=read(archive/"dependency-hashes.json")
    paths=["jdbc-lab/target/dependency/"+name for name in sorted(expected)]
    ev=driver.command(["sha256sum",*paths])
    need(ev["rc"]==0,"dependency hash command failed")
    actual={}
    for line in ev["stdout"].splitlines():
        digest,path=line.split(None,1)
        name=Path(path.strip()).name
        need(name not in actual,"duplicate artifact hash")
        actual[name]=digest
    need(actual==expected,"runtime artifact hash differs")

def verify(archive):
    try:
        check_hashes(archive)
        meta=read(archive/"run.json")
        need(meta["experiment"]=="EXP-08" and meta["scope"]=="formal-exp08-v1" and meta["execution"]=="COMPLETE","partial/incomplete evidence")
        need(old.comparable(meta["before"])==old.comparable(meta["after"])==old.comparable(snapshot()),"Git input mismatch")
        need(read(archive/"manifest.json")==manifest(),"independent manifest differs")
        need(sha(archive/"environment-baseline.json")==sha(BASELINE),"baseline differs")
        log=(archive/"selftest.log").read_text(encoding="utf-8")
        need(re.search(r"Ran "+str(meta["selftests"])+r" tests? in ",log) and re.search(r"^OK$",log,re.M),"selftest log mismatch")
    except Exception as e:return {"status":"FAIL","scope":"formal-exp08-v1","evidenceValid":False,"coverage":None,"correctness":None,"consistency":None,"issues":[str(e)]}
    try:
        driver=Replay(archive/"transcript.jsonl")
        build(driver,archive,False)
        result=CoreExperiment(driver,load_spec(),read(BASELINE),archive,False).execute_core()
        check_artifacts(driver,archive)
        driver.finish()
        result["evidenceValid"]=True
        result["status"]="PASS" if all(result[k] for k in ("coverage","correctness","consistency")) else "FAIL"
        return result
    except Exception as e:return {"status":"FAIL","scope":"formal-exp08-v1","evidenceValid":True,"coverage":False,"correctness":None,"consistency":None,"issues":[str(e)]}

def mutate(archive,kind):
    from base64 import b64decode,b64encode
    from model import generate
    path=archive/"transcript.jsonl"
    events=[json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    bykey={x.key:x for x in generate()[0]};changed=0
    for ev in events:
        if ev.get("op")!="command" or not ev.get("args") or ev["args"][0]!="java" or "-cp" not in ev["args"]:continue
        lines=ev["stdout"].splitlines()
        i=0
        while i<len(lines):
            bits=lines[i].split("\t")
            if len(bits)<3 or bits[0]!="EXP08":i+=1;continue
            typ=bits[1];a=[b64decode(v,validate=True).decode() for v in bits[2:]]
            def setfield(k,value):
                a[k]=value
                lines[i]="EXP08\t"+typ+"\t"+"\t".join(b64encode(v.encode()).decode() for v in a)
            if typ=="ENV" and kind in ("JVM","SESSION","PROTOCOL","CONNECTION"):
                idx={"JVM":1,"SESSION":15,"PROTOCOL":12,"CONNECTION":13}[kind]
                setfield(idx,"BAD" if kind!="CONNECTION" else "0");changed+=1;break
            if typ!="CASE":i+=1;continue
            case=bykey[a[0]]
            if kind in ("MISSING","DUPLICATE","EXTRA") and case.direction=="R":
                if kind=="MISSING":del lines[i]
                elif kind=="DUPLICATE":lines.insert(i,lines[i])
                else:setfield(0,"unexpected-case-key")
                changed+=1;break
            if kind in ("SINGLE_RESULT","ALL_RESULT","HASH") and case.direction=="R" and case.semantic_key=="timestamp.T1":
                setfield(12,"1798738201:000000000");changed+=1
                if kind!="ALL_RESULT":break
            if kind=="CONTROL" and case.direction=="R" and case.category=="CONTROL" and case.expected:
                setfield(12,"WRONG");changed+=1;break
            if kind=="UNIT" and case.direction=="R" and case.semantic_key=="long.T1":
                setfield(12,"1798738200");changed+=1;break
            if kind=="MICRO" and case.direction=="R" and case.group=="G06_PREC" and case.expected.endswith("123456000"):
                setfield(12,case.expected[:-3]+"001");changed+=1;break
            i+=1
        ev["stdout"]="\n".join(lines)+"\n"
        if changed and kind!="ALL_RESULT":break
    need(changed>0,"fault injection has no target: "+kind)
    if kind=="ALL_RESULT":
        need(changed==sum(x.direction=="R" and x.semantic_key=="timestamp.T1" for x in bykey.values()),"incomplete all-result mutation")
    path.write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in events),encoding="utf-8")
    if kind!="HASH":seal(archive)

def faults(archive):
    import tempfile
    result={}
    original=check_hashes(archive)
    for kind in ("MISSING","DUPLICATE","EXTRA","JVM","SESSION","PROTOCOL","CONNECTION","SINGLE_RESULT","ALL_RESULT","CONTROL","UNIT","MICRO","HASH"):
        with tempfile.TemporaryDirectory(prefix="exp08-core-fault-") as temp:
            dst=Path(temp)/"archive";shutil.copytree(archive,dst)
            mutate(dst,kind);actual=verify(dst)
            good=actual["status"]=="FAIL"
            if kind=="HASH":good=good and not actual["evidenceValid"]
            elif kind in ("MISSING","DUPLICATE","EXTRA","JVM","SESSION","PROTOCOL","CONNECTION"):
                good=good and actual["evidenceValid"] and actual["coverage"] is False
            else:
                good=good and actual["evidenceValid"] and actual["coverage"] and actual["correctness"] is False
                if kind=="ALL_RESULT":good=good and actual["consistency"] is True
                if kind=="SINGLE_RESULT":good=good and actual["consistency"] is False
            result[kind]={"passed":bool(good),"actual":{k:v for k,v in actual.items() if k!="observations"}}
    need(original==check_hashes(archive),"original evidence changed")
    return result

def run_formal():
    ident=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    archive=ROOT/"local-reports/EXP-08"/ident;archive.mkdir(parents=True,exist_ok=False)
    meta={"experiment":"EXP-08","scope":"formal-exp08-v1","execution":"INCOMPLETE","startedUtc":datetime.now(timezone.utc).isoformat()}
    driver=None;actual=None
    try:
        need(sys.platform.startswith("linux") and not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"local Linux Docker required")
        meta["before"]=snapshot()
        dump(archive/"manifest.json",manifest());shutil.copyfile(BASELINE,archive/"environment-baseline.json")
        meta["selftests"]=selftest(archive/"selftest.log")
        driver=Live(archive/"transcript.jsonl")
        os.environ["EXP08_JDBC_PASSWORD"]=APP_PASSWORD
        build(driver,archive,True)
        actual=CoreExperiment(driver,load_spec(),read(BASELINE),archive,True).execute_core()
        check_artifacts(driver,archive)
        driver.finish()
        meta["after"]=snapshot()
        need(old.comparable(meta["before"])==old.comparable(meta["after"]),"inputs changed during execution")
        meta["execution"]="COMPLETE"
    except Exception as e:
        meta["error"]=redact(str(e))
        (archive/"execution-error.txt").write_text(redact(traceback.format_exc()),encoding="utf-8")
        if driver and not driver.log.closed:driver.finish()
    finally:
        os.environ.pop("EXP08_JDBC_PASSWORD",None)
    meta["endedUtc"]=datetime.now(timezone.utc).isoformat();dump(archive/"run.json",meta);seal(archive)
    result=verify(archive)
    if actual and result.get("coverage"):
        for k in ("coverage","correctness","consistency","counts"):
            if result[k]!=actual[k]:
                result["status"]="FAIL";result["issues"].append("live/replay disagreement "+k)
    injections={}
    if result["status"]=="PASS":
        try:
            injections=faults(archive)
            if not all(x["passed"] for x in injections.values()):
                result["status"]="FAIL";result["issues"].append("fault injections failed")
        except Exception as e:
            result["status"]="FAIL";result["issues"].append("fault injection error: "+redact(str(e)))
    dump(archive/"fault-injection.json",injections)
    dump(archive/"validation.json",result)
    (archive/"report.md").write_text("# EXP-08 automatic evidence\n\n"+result["status"]+"\n\nNot RPT-08; independent acceptance still required.\n",encoding="utf-8")
    z=Path(shutil.make_archive(str(archive),"zip",root_dir=archive))
    print(f"{result['status']} archive: {archive}\nZIP: {z}\nSHA-256: {sha(z)}",flush=True)
    if result["status"]=="PASS":
        need(driver and set(driver.owned)==driver.created,"ownership missing")
        ok=old.cleanup(driver.owned,archive.with_name(ident+"-cleanup.json"))
        print("Cleanup:","OK" if ok else "FAILED");return 0 if ok else 2
    print("Resources retained on failure; share ZIP.");return 1

if __name__=="__main__":
    if len(sys.argv)==2 and sys.argv[1]=="selftest":selftest();raise SystemExit(0)
    if len(sys.argv)==1:raise SystemExit(run_formal())
    if len(sys.argv)==3 and sys.argv[1]=="verify":
        archive=Path(sys.argv[2]).resolve();result=verify(archive)
        if result["status"]=="PASS":
            injections=faults(archive);result["faults"]={k:v["passed"] for k,v in injections.items()}
            if not all(result["faults"].values()):result["status"]="FAIL"
        print(json.dumps(result,ensure_ascii=False,indent=2));raise SystemExit(0 if result["status"]=="PASS" else 1)
    raise SystemExit("usage: run.py [selftest | verify ARCHIVE]")
