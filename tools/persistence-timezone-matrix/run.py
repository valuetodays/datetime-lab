#!/usr/bin/env python3
"""Initial implementation slice; intentionally cannot grant EXP-09 acceptance."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import importlib.util
import os,json,shutil,subprocess,traceback,uuid,re
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent
sys.path.insert(1,str(HERE.parent/"mysql-timezone-matrix"))
from core import ROOT,need,load_spec
from transport import Live,Replay,redact,APP_PASSWORD
from model import manifest
from engine import Engine
spec=importlib.util.spec_from_file_location("exp06_helpers",HERE.parent/"mysql-timezone-matrix/run.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
dump,read,sha,seal,check_hashes=old.dump,old.read,old.sha,old.seal,old.check_hashes
BASELINE=ROOT/"mysql-lab/environment-baseline.json"
SCOPE="exp09-core-slice-v1"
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
    e=driver.command(["mvn","-B","-ntp","-f","persistence-lab/pom.xml","clean","install","dependency:copy-dependencies","-DincludeScope=runtime"],timeout=900)
    need(e["rc"]==0 and "BUILD SUCCESS" in e["stdout"],"Maven build failed")
    modules=("mybatis-lab","mybatis-plus-lab","connection-pool-lab")
    for m in modules:
        p=f"persistence-lab/{m}/pom.xml"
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
    need(total==6,"unexpected Java test count")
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
        r["status"]="SLICE_PASS" if all(r[k] for k in ("coverage","correctness","consistency")) else "FAIL"
        return r
    except Exception as e:return {"status":"FAIL","scope":SCOPE,"formalAcceptance":False,"evidenceValid":True,"coverage":False,"correctness":None,"consistency":None,"issues":[str(e)]}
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
        d=Live(archive/"transcript.jsonl");os.environ["EXP09_PASSWORD"]=APP_PASSWORD
        build(d,archive,True);actual=Engine(d,load_spec(),read(BASELINE),archive,True).execute()
        d.finish();meta["after"]=snapshot()
        need(old.comparable(meta["before"])==old.comparable(meta["after"]),"inputs changed")
        meta["execution"]="COMPLETE"
    except Exception as e:
        meta["error"]=redact(str(e));(archive/"execution-error.txt").write_text(redact(traceback.format_exc()),encoding="utf-8")
        if d and not d.log.closed:d.finish()
    finally:os.environ.pop("EXP09_PASSWORD",None)
    meta["endedUtc"]=datetime.now(timezone.utc).isoformat();dump(archive/"run.json",meta);seal(archive)
    result=verify(archive)
    if actual and result.get("coverage"):
        for k in ("coverage","correctness","consistency","counts"):
            if result[k]!=actual[k]:result["status"]="FAIL";result["issues"].append("live/replay mismatch "+k)
    dump(archive/"validation.json",result)
    (archive/"report.md").write_text("# EXP-09 core slice\n\n"+result["status"]+"\n\nNOT formal EXP-09 acceptance.\n",encoding="utf-8")
    z=Path(shutil.make_archive(str(archive),"zip",root_dir=archive))
    print(f"{result['status']} archive: {z}\nSHA-256: {sha(z)}",flush=True)
    if result["status"]=="SLICE_PASS":
        need(d and set(d.owned)==d.created,"ownership missing")
        ok=old.cleanup(d.owned,archive.with_name(ident+"-cleanup.json"))
        print("Cleanup:","OK" if ok else "FAILED");return 0 if ok else 2
    print("Resources retained on failure; share ZIP.");return 1
if __name__=="__main__":
    if sys.argv[1:]==["selftest"]:selftest()
    elif sys.argv[1:]==["manifest"]:print(json.dumps(manifest(),ensure_ascii=False,indent=2))
    elif sys.argv[1:]==["core-slice"]:raise SystemExit(run_slice())
    elif len(sys.argv)==3 and sys.argv[1]=="verify":
        r=verify(Path(sys.argv[2]).resolve());print(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(0 if r["status"]=="SLICE_PASS" else 1)
    else:raise SystemExit("EXP-09 formal runner NOT IMPLEMENTED. Usage: run.py [selftest | manifest | core-slice | verify ARCHIVE]")
