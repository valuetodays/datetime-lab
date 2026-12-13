#!/usr/bin/env python3
"""EXP-07 runner; independent archive namespace and offline replay."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import importlib.util
import os, json, shutil, tempfile, subprocess, traceback, uuid, re
from datetime import datetime, timezone
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"mysql-timezone-matrix"))
from core import load_spec
from transport import Live, Replay, redact
from model import ROOT, MANIFEST, load, need
from experiment import Experiment
spec=importlib.util.spec_from_file_location("exp06_runner_helpers",HERE.parent/"mysql-timezone-matrix/run.py")
old=importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
BASELINE=ROOT/"mysql-lab/environment-baseline.json"
dump,read,sha,seal,check_hashes=old.dump,old.read,old.sha,old.seal,old.check_hashes

def snapshot():
    s=old.snapshot()
    paths=old.git("ls-files","-z","--","tools/mysql-field-type-matrix","docs/experiments/EXP-07-mysql-field-types.md","docs/experiments/EXP-07-mysql-field-types-expectations.md").split("\0")
    s["inputs"].update({p:sha(ROOT/p) for p in paths if p})
    return s

def selftest(log=None):
    p=subprocess.run([sys.executable,"-m","unittest","discover","-s",str(HERE/"tests"),"-v"],cwd=ROOT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"),capture_output=True,text=True)
    text=p.stdout+p.stderr
    if log:log.write_text(text,encoding="utf-8")
    print(text,end="",flush=True)
    match=re.search(r"Ran (\d+) tests? in ",text)
    need(p.returncode==0 and match and int(match[1])>0 and re.search(r"^OK$",text,re.M),"EXP07 selftest failed")
    return int(match[1])

def verify(archive):
    try: mapping=check_hashes(archive)
    except Exception as exc:return {"status":"FAIL","evidenceValid":False,"coverage":None,"correctness":None,"consistency":None,"issues":[str(exc)]}
    try:
        meta=read(archive/"run.json")
        need(meta["experiment"]=="EXP-07" and meta["schema"]==1 and meta["execution"]=="COMPLETE","incomplete execution")
        need(old.comparable(meta["before"])==old.comparable(meta["after"])==old.comparable(snapshot()),"Git inputs differ")
        need(sha(archive/"manifest.json")==sha(MANIFEST) and sha(archive/"environment-baseline.json")==sha(BASELINE),"trusted input mismatch")
        log=(archive/"selftest.log").read_text(encoding="utf-8")
        need(re.search(r"Ran "+str(meta["selftests"])+r" tests? in ",log) and re.search(r"^OK$",log,re.M),"selftest evidence invalid")
    except Exception as exc:return {"status":"FAIL","evidenceValid":False,"coverage":None,"correctness":None,"consistency":None,"issues":[str(exc)]}
    try:
        driver=Replay(archive/"transcript.jsonl")
        result=Experiment(driver,load_spec(),read(BASELINE),load()).execute()
        driver.finish()
        result["evidenceValid"]=True
        result["status"]="PASS" if all(result[k] for k in ("coverage","correctness","consistency")) else "FAIL"
        return result
    except Exception as exc:return {"status":"FAIL","evidenceValid":True,"coverage":False,"correctness":None,"consistency":None,"issues":[str(exc)]}

def mutate(archive,kind):
    path=archive/"transcript.jsonl"
    events=[json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    changed=0
    for ev in events:
        if ev.get("op")!="sql":continue
        sql=ev["sql"]; lines=ev["raw"].splitlines(keepends=True)
        if kind=="READER_SESSION" and "SELECT @@session.time_zone, @@global.time_zone, @@system_time_zone, @@session.sql_mode" in sql and ev["name"].endswith("lab_app_b"):
            lines[0]="BAD"+lines[0][lines[0].index("\t"):];changed+=1
        elif kind=="DIAGNOSTIC" and "INSERT INTO exp07_bound_" in sql:
            for i,l in enumerate(lines):
                if l.startswith("Warning\t"):
                    del lines[i];changed+=1;break
        elif sql.startswith("SELECT id,"):
            for i,l in enumerate(lines):
                parts=l.rstrip("\n").split("\t")
                if len(parts)<2 or parts[0].startswith("__EXP06_END__"):continue
                k=parts[0]
                if kind in ("SINGLE_RESULT","ALL_RESULT","HASH","MISSING","DUPLICATE") and k.endswith("-date-0"):
                    if kind=="MISSING":del lines[i]
                    elif kind=="DUPLICATE":lines.insert(i,l)
                    else:parts[1]="2027-01-02";lines[i]="\t".join(parts)+"\n"
                elif kind=="CONTROL" and "-P01-" in k:parts[1]="2026-12-30 00:00:00";lines[i]="\t".join(parts)+"\n"
                elif kind=="MICRO" and k.startswith("prec-") and "-dt-" in k:
                    parts[7]=parts[7][:-1]+("1" if parts[7][-1]!="1" else "2");lines[i]="\t".join(parts)+"\n"
                elif kind=="UNIT" and k.endswith("-bigint-3"):parts[1]="1798738200";lines[i]="\t".join(parts)+"\n"
                else:continue
                changed+=1
                if kind!="ALL_RESULT":break
        ev["raw"]="".join(lines)
        if changed and kind!="ALL_RESULT":break
    need(changed>0 and (kind!="ALL_RESULT" or changed==432),f"fault target count {kind}: {changed}")
    path.write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in events),encoding="utf-8")
    if kind!="HASH":seal(archive)

def faults(archive):
    results={}
    for kind in ("SINGLE_RESULT","ALL_RESULT","CONTROL","HASH","MISSING","DUPLICATE","MICRO","READER_SESSION","DIAGNOSTIC","UNIT"):
        with tempfile.TemporaryDirectory(prefix="exp07-fault-") as tmp:
            dst=Path(tmp)/"archive"; shutil.copytree(archive,dst)
            mutate(dst,kind); r=verify(dst)
            ok=r["status"]=="FAIL"
            if kind=="HASH":ok=ok and not r["evidenceValid"]
            elif kind in ("MISSING","DUPLICATE","READER_SESSION"):ok=ok and r["evidenceValid"] and not r["coverage"]
            else:
                ok=ok and r["evidenceValid"] and r["coverage"] and r["correctness"] is False
                if kind in ("ALL_RESULT","CONTROL"):ok=ok and r["consistency"] is True
                if kind=="SINGLE_RESULT":ok=ok and r["consistency"] is False
            results[kind]={"passed":bool(ok),"actual":{k:v for k,v in r.items() if k!="observations"}}
    return results

def full_verify(archive):
    before=check_hashes(archive); result=verify(archive); injections={}
    if result["status"]=="PASS":
        injections=faults(archive)
        if not all(v["passed"] for v in injections.values()):
            result["status"]="FAIL";result["issues"].append("fault injections failed")
    need(before==check_hashes(archive),"original evidence changed")
    return result,injections

def run():
    ident=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    archive=ROOT/"local-reports/EXP-07"/ident;archive.mkdir(parents=True,exist_ok=False)
    meta={"experiment":"EXP-07","schema":1,"execution":"INCOMPLETE","startedUtc":datetime.now(timezone.utc).isoformat(),"runId":ident}
    driver=None; live=None
    try:
        need(sys.platform.startswith("linux") and not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"local Linux Docker required")
        meta["before"]=snapshot()
        shutil.copyfile(MANIFEST,archive/"manifest.json");shutil.copyfile(BASELINE,archive/"environment-baseline.json")
        meta["selftests"]=selftest(archive/"selftest.log")
        driver=Live(archive/"transcript.jsonl")
        live=Experiment(driver,load_spec(),read(BASELINE),load()).execute()
        driver.finish()
        meta["after"]=snapshot()
        need(old.comparable(meta["before"])==old.comparable(meta["after"]),"input changed during run")
        meta["execution"]="COMPLETE"
    except Exception as exc:
        meta["error"]=redact(str(exc))
        (archive/"execution-error.txt").write_text(redact(traceback.format_exc()),encoding="utf-8")
        if driver and not driver.log.closed:driver.finish()
    meta["endedUtc"]=datetime.now(timezone.utc).isoformat();dump(archive/"run.json",meta);seal(archive)
    try:
        result,injections=full_verify(archive)
        if live and meta["execution"]=="COMPLETE" and result.get("coverage") is not None:
            need(all(live[k]==result[k] for k in ("coverage","correctness","consistency","counts")),"live/replay differs")
    except Exception as exc:result={"status":"FAIL","issues":[redact(str(exc))]};injections={}
    if meta["execution"]!="COMPLETE" and (not driver or not driver.created):result["status"]="BLOCKED"
    dump(archive/"validation.json",result);dump(archive/"fault-injection.json",injections)
    (archive/"report.md").write_text("# EXP-07 automatic evidence\n\n"+result["status"]+"\n\nNot RPT-07.\n",encoding="utf-8")
    z=Path(shutil.make_archive(str(archive),"zip",root_dir=archive))
    print(f"{result['status']} archive: {archive}\nZIP: {z}\nSHA-256: {sha(z)}",flush=True)
    if result["status"]=="PASS":
        need(driver and set(driver.owned)==driver.created,"missing ownership")
        ok=old.cleanup(driver.owned,archive.with_name(ident+"-cleanup.json"))
        print("Cleanup:","OK" if ok else "FAILED");return 0 if ok else 2
    print("Resources retained on failure; share ZIP.");return 1

if __name__=="__main__":
    if len(sys.argv)==2 and sys.argv[1]=="selftest":selftest();raise SystemExit(0)
    if len(sys.argv)==3 and sys.argv[1]=="verify":
        result,_=full_verify(Path(sys.argv[2]).resolve());print(json.dumps(result,ensure_ascii=False,indent=2));raise SystemExit(0 if result["status"]=="PASS" else 1)
    if len(sys.argv)!=1:raise SystemExit("usage: run.py [selftest | verify ARCHIVE]")
    raise SystemExit(run())
