#!/usr/bin/env python3
"""Closure-only EXP-09 execution. Existing candidate archive stays bound to its original commit."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import os,json,re,shutil,uuid,traceback,tempfile,base64
from datetime import datetime,timezone
from run import (ROOT,BASELINE,old,build,selftest,snapshot,dump,read,sha,seal,check_hashes,
                 Live,Replay,redact,APP_PASSWORD,load_spec,need)
from closure_model import manifest
from closure_engine import Closure
SCOPE="exp09-closure-v1"
def verify(archive):
    try:
        check_hashes(archive);m=read(archive/"run.json")
        need(m["scope"]==SCOPE and m["execution"]=="COMPLETE","incomplete closure")
        need(old.comparable(m["before"])==old.comparable(m["after"])==old.comparable(snapshot()),"input/HEAD mismatch")
        need(read(archive/"manifest.json")==manifest(),"manifest mismatch")
        need(sha(archive/"environment-baseline.json")==sha(BASELINE),"environment baseline differs")
        log=(archive/"selftest.log").read_text(encoding="utf-8")
        need(re.search(r"Ran "+str(m["selftests"])+r" tests? in ",log) and re.search(r"^OK$",log,re.M),"selftest evidence mismatch")
    except Exception as e:return {"status":"FAIL","scope":SCOPE,"formalAcceptance":False,"evidenceValid":False,"coverage":None,"correctness":None,"consistency":None,"issues":[str(e)]}
    try:
        d=Replay(archive/"transcript.jsonl");build(d,archive,False)
        r=Closure(d,load_spec(),read(BASELINE)).execute();d.finish()
        r.update(scope=SCOPE,formalAcceptance=False,evidenceValid=True)
        r["status"]="CLOSURE_PASS" if all(r[k] for k in ("coverage","correctness","consistency")) else "FAIL"
        return r
    except Exception as e:return {"status":"FAIL","scope":SCOPE,"formalAcceptance":False,"evidenceValid":True,"coverage":False,"correctness":None,"consistency":None,"issues":[str(e)]}
def faults(archive):
    original=check_hashes(archive);result={}
    for fault in ("MISSING_MAPPING","WRONG_COUNTER","WRONG_XML","WRONG_UTC_READER","POOL_ORDER","HASH"):
        with tempfile.TemporaryDirectory(prefix="exp09-closure-") as tmp:
            dst=Path(tmp)/"archive";shutil.copytree(archive,dst);path=dst/"transcript.jsonl"
            events=[json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            changed=0
            for ev in events:
                if ev.get("op")!="command" or not ev.get("args") or ev["args"][0]!="java" or "-cp" not in ev["args"]:continue
                lines=ev["stdout"].splitlines()
                for i,line in enumerate(lines):
                    if not line.startswith("EXP09\t"):continue
                    p=line.split("\t");kind=p[1];v=[base64.b64decode(x,validate=True).decode() for x in p[2:]]
                    if fault=="MISSING_MAPPING" and kind=="FINAL_MAPPING":del lines[i]
                    elif fault=="WRONG_COUNTER" and kind=="FINAL_COUNTER" and v[:2]==["server","after"]:
                        v[2]=str(int(v[2])+1);lines[i]="EXP09\t"+kind+"\t"+"\t".join(base64.b64encode(x.encode()).decode() for x in v)
                    elif fault=="WRONG_XML" and kind=="FINAL_XML_VALUE" and v[0].endswith("-explicit"):
                        v[-1]="wrong";lines[i]="EXP09\t"+kind+"\t"+"\t".join(base64.b64encode(x.encode()).decode() for x in v)
                    elif fault=="WRONG_UTC_READER" and kind=="FINAL_INDEPENDENT" and v[0].endswith("-polluted"):
                        v[1]="2026-12-31T17:30:00Z";lines[i]="EXP09\t"+kind+"\t"+"\t".join(base64.b64encode(x.encode()).decode() for x in v)
                    elif fault=="POOL_ORDER" and kind=="FINAL_PRESENT":
                        # Move present evidence before the preceding independent-reader event.
                        if i==0 or not lines[i-1].startswith("EXP09\tFINAL_INDEPENDENT\t"):continue
                        lines[i-1],lines[i]=lines[i],lines[i-1]
                    elif fault=="HASH" and kind=="FINAL_MAPPING":lines[i]=line+"x"
                    else:continue
                    changed+=1;break
                if changed:ev["stdout"]="\n".join(lines)+"\n";break
            need(changed==1,"closure injection target "+fault)
            path.write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in events),encoding="utf-8")
            if fault!="HASH":seal(dst)
            r=verify(dst);ok=r["status"]=="FAIL"
            if fault=="HASH":ok=ok and r["evidenceValid"] is False
            elif fault in ("MISSING_MAPPING","POOL_ORDER"):ok=ok and r["evidenceValid"] and r["coverage"] is False
            else:ok=ok and r["evidenceValid"] and r["coverage"] and r["correctness"] is False
            result[fault]={"passed":bool(ok),"actual":{k:r.get(k) for k in ("status","coverage","correctness","consistency","evidenceValid")},"issues":r.get("issues",[])[:2]}
    need(original==check_hashes(archive),"closure injection modified original")
    return result
def run():
    ident=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]+"-closure"
    a=ROOT/"local-reports/EXP-09"/ident;a.mkdir(parents=True,exist_ok=False)
    meta={"experiment":"EXP-09","scope":SCOPE,"execution":"INCOMPLETE","startedUtc":datetime.now(timezone.utc).isoformat()}
    d=None;actual=None
    try:
        need(sys.platform.startswith("linux") and sys.version_info[:3]==(3,12,3) and not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"original Linux/Python/local Docker baseline required")
        meta["before"]=snapshot();dump(a/"manifest.json",manifest());shutil.copyfile(BASELINE,a/"environment-baseline.json")
        meta["selftests"]=selftest(a/"selftest.log");d=Live(a/"transcript.jsonl")
        os.environ["EXP09_PASSWORD"]=APP_PASSWORD
        build(d,a,True);actual=Closure(d,load_spec(),read(BASELINE)).execute();d.finish()
        meta["after"]=snapshot();need(old.comparable(meta["before"])==old.comparable(meta["after"]),"inputs changed")
        meta["execution"]="COMPLETE"
    except Exception as e:
        meta["error"]=redact(str(e));(a/"execution-error.txt").write_text(redact(traceback.format_exc()),encoding="utf-8")
        if d and not d.log.closed:d.finish()
    finally:os.environ.pop("EXP09_PASSWORD",None)
    meta["endedUtc"]=datetime.now(timezone.utc).isoformat();dump(a/"run.json",meta);seal(a)
    r=verify(a);injections={}
    if actual and r.get("coverage"):
        for k in ("coverage","correctness","consistency","counts","observations"):
            if actual[k]!=r[k]:r["status"]="FAIL";r["issues"].append("live/replay mismatch "+k)
    if r["status"]=="CLOSURE_PASS":
        try:
            injections=faults(a)
            if not all(v["passed"] for v in injections.values()):r["status"]="FAIL";r["issues"].append("closure fault injection failed")
        except Exception as e:r["status"]="FAIL";r["issues"].append("closure fault injection error: "+redact(str(e)))
    dump(a/"validation.json",r);dump(a/"fault-injection.json",injections)
    (a/"report.md").write_text("# EXP-09 closure\n\n"+r["status"]+"\n\nNo automatic formal acceptance.\n",encoding="utf-8")
    z=Path(shutil.make_archive(str(a),"zip",root_dir=a));print(f"{r['status']} archive: {z}\nSHA-256: {sha(z)}",flush=True)
    if r["status"]=="CLOSURE_PASS":
        need(d and set(d.owned)==d.created,"ownership missing")
        ok=old.cleanup(d.owned,a.with_name(ident+"-cleanup.json"));print("Cleanup:","OK" if ok else "FAILED");return 0 if ok else 2
    print("Resources retained on failure; share ZIP.");return 1
if __name__=="__main__":
    if not sys.argv[1:]:raise SystemExit(run())
    if sys.argv[1:]==["manifest"]:print(json.dumps(manifest(),ensure_ascii=False,indent=2))
    elif len(sys.argv)==3 and sys.argv[1]=="verify":
        a=Path(sys.argv[2]).resolve();r=verify(a)
        if r["status"]=="CLOSURE_PASS":
            f=faults(a);r["faults"]={k:v["passed"] for k,v in f.items()}
            if not all(r["faults"].values()):r["status"]="FAIL"
        print(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(0 if r["status"]=="CLOSURE_PASS" else 1)
    else:raise SystemExit("Usage: closure_run.py [manifest | verify ARCHIVE]")
