#!/usr/bin/env python3
"""EXP-10 real environment runner; machine result is not research acceptance."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import argparse,importlib.util,os,json,shutil,subprocess,traceback,uuid,re,tempfile
from datetime import datetime,timezone
from base64 import b64decode,b64encode
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent
sys.path.insert(1,str(HERE.parent/"mysql-timezone-matrix"))
from core import ROOT,need,load_spec
from transport import Live,Replay,redact,APP_PASSWORD,ROOT_PASSWORD
from model import manifest,MANIFEST,FAULTS,COVERAGE_FAULTS,SEMANTIC_FAULTS
from engine import Engine,parse
spec=importlib.util.spec_from_file_location("exp06_helpers",HERE.parent/"mysql-timezone-matrix/run.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
dump,read,sha,seal,check_hashes=old.dump,old.read,old.sha,old.seal,old.check_hashes
BASELINE=ROOT/"mysql-lab/environment-baseline.json"
SCOPE="exp10-order-v2"
EXPECTED_JARS=("spring-boot-3.5.16.jar","mybatis-plus-spring-boot3-starter-3.5.19.jar","mybatis-plus-core-3.5.19.jar","mybatis-3.5.19.jar","mybatis-spring-3.0.6.jar","HikariCP-6.3.3.jar","mysql-connector-j-26.10.0.jar","protobuf-java-4.36.1.jar")
DRIVER_SHA="cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e"
def snapshot():
    s=old.snapshot()
    paths=old.git("ls-files","-z","--","order-lab","tools/order-timezone-matrix","docs/experiments/EXP-10-order-time-persistence.md","docs/experiments/EXP-10-order-time-persistence-expectations.md","java-lab","persistence-lab","spring-boot-lab").split("\0")
    for rel in filter(None,paths):
        p=ROOT/rel;need(p.is_file() and not p.is_symlink(),"invalid input "+rel);s["inputs"][rel]=sha(p)
    return s
def provenance():
    import hashlib
    result=[]
    for row in read(ROOT/"order-lab/source-provenance.json"):
        original=subprocess.check_output(["git","show",row["ref"]+":"+row["path"]],cwd=ROOT)
        digest=subprocess.check_output(["git","rev-parse",row["ref"]+":"+row["path"]],cwd=ROOT,text=True).strip()
        need(digest==row["blob"],"source blob mismatch")
        copy=(ROOT/row["destination"]).read_bytes()
        if row["mode"]=="verbatim":need(original==copy,"domain/handler copy drift "+row["destination"])
        result.append({**row,"sourceSha256":hashlib.sha256(original).hexdigest(),"destinationSha256":hashlib.sha256(copy).hexdigest()})
    return result
def selftest(log=None):
    p=subprocess.run([sys.executable,"-m","unittest","discover","-s",str(HERE/"tests"),"-v"],cwd=ROOT,text=True,capture_output=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
    out=p.stdout+p.stderr
    if log:log.write_text(out,encoding="utf-8")
    print(out,end="",flush=True)
    m=re.search(r"Ran (\d+) tests? in ",out)
    need(p.returncode==0 and m and int(m[1])>0 and re.search(r"^OK$",out,re.M),"selftest failure")
    return int(m[1])
def build(d,archive,live):
    for args,want in ((["java","-version"],"25.0.2"),(["mvn","-version"],"Apache Maven 3.9.11"),(["python3","--version"],"Python 3.12.3")):
        e=d.command(args);need(e["rc"]==0 and want in e["stdout"]+e["stderr"],"version mismatch "+str(args))
    for goals in (["clean","package"],["dependency:copy-dependencies","-DincludeScope=runtime"],["dependency:tree"],["help:effective-pom"]):
        e=d.command(["mvn","-B","-ntp","-f","order-lab/pom.xml",*goals],timeout=900)
        need(e["rc"]==0 and "BUILD SUCCESS" in e["stdout"],"Maven failed "+str(goals))
        if goals==["dependency:tree"]:
            for x in ("org.mybatis:mybatis:jar:3.5.19","org.mybatis:mybatis-spring:jar:3.0.6","com.zaxxer:HikariCP:jar:6.3.3","com.mysql:mysql-connector-j:jar:26.10.0","com.baomidou:mybatis-plus-spring-boot3-starter:jar:3.5.19","com.google.protobuf:protobuf-java:jar:4.36.1","org.springframework.boot:spring-boot:jar:3.5.16"):
                need(x in e["stdout"],"missing fixed dependency "+x)
    dest=archive/"artifacts";source=ROOT/"order-lab/target"
    if live:
        dest.mkdir()
        dump(dest/"jars.json",{p.name:sha(p) for p in sorted((source/"dependency").glob("*.jar"))})
        for f in sorted((source/"surefire-reports").glob("TEST-*.xml")):shutil.copyfile(f,dest/f.name)
    jars=read(dest/"jars.json")
    need(all(a in jars for a in EXPECTED_JARS) and jars["mysql-connector-j-26.10.0.jar"]==DRIVER_SHA,"fixed runtime artifact missing/hash mismatch")
    for prefix in ("spring-boot-","mybatis-","mybatis-spring-","HikariCP-","mysql-connector-j-","protobuf-java-"):
        # exact artifact version checked above; distinguish sibling artifacts from versions.
        expected=[x for x in EXPECTED_JARS if x.startswith(prefix)]
        for x in expected:
            stem=x.rsplit("-",1)[0]+"-"
            need([a for a in jars if a.startswith(stem) and re.fullmatch(r"\d[\w.+-]*\.jar",a[len(stem):])]==[x],"multiple versions "+stem)
    e=d.command(["sha256sum",*["order-lab/target/dependency/"+n for n in sorted(jars)]])
    need(e["rc"]==0,"artifact hash command failed")
    actual={Path(line.split(None,1)[1].strip()).name:line.split()[0] for line in e["stdout"].splitlines()}
    need(actual==jars,"actual JAR hashes differ")
    reports=list(dest.glob("TEST-*.xml"));need(bool(reports),"missing Java tests")
    total=0
    for p in reports:
        r=ET.parse(p).getroot();need(all(int(r.attrib[k])==0 for k in ("failures","errors","skipped")),"Java test failure")
        total+=int(r.attrib["tests"])
    need(total==6,"Java test count "+str(total))
def result_fail(e,evidence,coverage=None):
    return {"status":"FAIL","scope":SCOPE,"formalAcceptance":False,"evidenceValid":evidence,"coverage":coverage,"correctness":None,"consistency":None,"issues":[str(e)]}
def verify(archive):
    try:
        check_hashes(archive);meta=read(archive/"run.json")
        need(meta["scope"]==SCOPE and meta["execution"]=="COMPLETE","incomplete run")
        need(old.comparable(meta["before"])==old.comparable(meta["after"])==old.comparable(snapshot()),"HEAD/input mismatch")
        need(read(archive/"manifest.json")==manifest() and sha(archive/"manifest.json")==sha(MANIFEST),"frozen manifest differs")
        need(sha(archive/"environment-baseline.json")==sha(BASELINE),"environment baseline differs")
        need(read(archive/"source-provenance.json")==provenance(),"source provenance differs")
        if (archive/"cleanup.json").exists():need(read(archive/"cleanup.json").get("rc")==0,"cleanup evidence failure")
        log=(archive/"selftest.log").read_text(encoding="utf-8")
        need(re.search(r"Ran "+str(meta["selftests"])+r" tests? in ",log) and re.search(r"^OK$",log,re.M),"selftest evidence")
    except Exception as e:return result_fail(e,False)
    try:
        d=Replay(archive/"transcript.jsonl");build(d,archive,False)
        r=Engine(d,load_spec(),read(BASELINE),archive,False).execute();d.finish()
        r.update(scope=SCOPE,formalAcceptance=False,evidenceValid=True)
        r["status"]="CANDIDATE_PASS" if all(r[k] for k in ("coverage","correctness","consistency")) else "FAIL"
        return r
    except Exception as e:return result_fail(e,True,False)
def encode(kind,v):
    return "EXP10\t"+kind+"\t"+"\t".join(b64encode(x.encode()).decode() for x in v)
def mutate(archive,kind):
    path=archive/"transcript.jsonl"
    events=[json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]
    changed=0;rows={r["key"]:r for r in manifest()["rows"]}
    targets=set(read(HERE/"fault-targets.json")[kind]);mutated=set()
    for ev in events:
        if ev.get("op")!="command" or not ev.get("args") or ev["args"][0]!="java" or "-cp" not in ev["args"]:continue
        batch_events=parse(ev["stdout"])
        batch_keys={v[0] for k,v in batch_events if k in ("OP","QUANT")}
        if not batch_keys & targets:continue
        lines=ev["stdout"].splitlines()
        # Mutation targets actual original events, never fabricated pass summaries.
        for i,line in enumerate(lines):
            if not line.startswith("EXP10\t"):continue
            parts=line.split("\t");k=parts[1];v=[b64decode(x,validate=True).decode() for x in parts[2:]]
            row=rows.get(v[0].split("/")[0])
            core=row and row["scenario"]=="O01" and row["stage"]=="F"
            if k!="ENV" and v[0].split("/")[0] not in targets:continue
            hit=False
            if kind=="JVM" and k=="ENV":v[0]="WRONG";hit=True
            elif kind in ("GLOBAL","SESSION") and k=="STATE" and v[1]=="W":
                v[4 if kind=="GLOBAL" else 5]="WRONG";hit=True
            elif kind=="READER_ID" and k=="STATE" and v[1]=="A":
                # Find this checkpoint's actual writer ID in original batch.
                w=next(x for t,x in parse(ev["stdout"]) if t=="STATE" and x[:2]==[v[0],"W"])
                v[2]=w[2];hit=True
            elif kind=="COMMIT_ORDER" and k=="TX" and core:
                pos=next(a for a in range(i+1,len(lines)) if lines[a].startswith("EXP10\tAPP\t") and b64decode(lines[a].split("\t")[2]).decode()==v[0])
                lines[i],lines[pos]=lines[pos],line;hit=True
            elif kind in ("MISSING","DUPLICATE","EXTRA") and k=="APP" and core:
                if kind=="MISSING":del lines[i]
                elif kind=="DUPLICATE":lines.insert(i,line)
                else:v[0]+="-EXTRA";lines[i]=encode(k,v)
                hit=True
            elif kind=="MAPPING" and k=="TRACE" and v[1]=="MAP":
                v[2]="wrong.MappedStatement";hit=True
            elif kind=="DST_OFFSET" and k=="DST":
                v[2]="0";hit=True
            elif kind=="SQL_COLUMN" and k=="TRACE" and core and v[1]=="SQL" and v[2].strip().upper().startswith("UPDATE"):
                v[2]=v[2].replace("paid_at","wrong_paid_at");hit=True
            elif kind=="REJECT_MUTATION" and k=="OP" and row and row["outcome"]=="WINDOW":
                v[3]="1";hit=True
            elif k=="APP" and row:
                if kind in ("SINGLE_RESULT","ALL_RESULT","HASH") and core:
                    v[3]="2026-12-31T17:30:01Z";hit=True
                elif kind=="UNIT" and core and row["s"]=="us":v[3]="1970-01-01T00:29:58.738200Z";hit=True
                elif kind=="NULL_ZERO" and row["scenario"]=="O02" and row["stage"]=="F":
                    v[5]="1970-01-01T00:00:00Z";hit=True
                elif kind=="PRECISION" and row["scenario"]=="O05" and row["stage"]=="F":
                    v[5]="2026-12-31T18:00:00Z";hit=True
                elif kind=="SETTLEMENT" and core:v[6]="2026-12-31";hit=True
            if hit:
                if kind not in ("MISSING","DUPLICATE","EXTRA","COMMIT_ORDER"):lines[i]=encode(k,v)
                changed+=1
                mutated.add(next(iter(batch_keys & targets)) if k=="ENV" else row["key"])
                if kind!="ALL_RESULT":break
        ev["stdout"]="\n".join(lines)+"\n"
        if changed and kind!="ALL_RESULT":break
    need(changed==len(targets) and mutated==targets,"fault target coverage "+kind+" "+str(changed))
    path.write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in events),encoding="utf-8")
    if kind!="HASH":seal(archive)
def faults(archive):
    result={};original=check_hashes(archive)
    for kind in FAULTS:
        with tempfile.TemporaryDirectory(prefix="exp10-fault-") as t:
            dst=Path(t)/"archive";shutil.copytree(archive,dst);mutate(dst,kind);r=verify(dst)
            ok=r["status"]=="FAIL"
            if kind=="HASH":ok=ok and r["evidenceValid"] is False
            elif kind in COVERAGE_FAULTS:ok=ok and r["evidenceValid"] and r["coverage"] is False
            else:
                ok=ok and r["evidenceValid"] and r["coverage"] and r["correctness"] is False
                if kind in ("ALL_RESULT","MAPPING","DST_OFFSET"):ok=ok and r["consistency"] is True
                elif kind in SEMANTIC_FAULTS:ok=ok and r["consistency"] is False
            result[kind]={"passed":bool(ok),"targets":read(HERE/"fault-targets.json")[kind],"actual":{k:v for k,v in r.items() if k!="issues"},"issues":r.get("issues",[])[:4]}
    need(check_hashes(archive)==original,"original archive mutated")
    return result
def full_verify(archive):
    r=verify(archive);injections={}
    if r["status"]=="CANDIDATE_PASS":
        injections=faults(archive)
        if not all(x["passed"] for x in injections.values()):
            r["status"]="FAIL";r["issues"].append("fault injection failed")
    return r,injections
def cleanup(owned,path):
    need(set(owned)=={"m01"},"missing owned m01 identity")
    name="datetime-lab-m01"
    try:
        label=subprocess.check_output(["docker","network","inspect","--format",'{{index .Labels "com.docker.compose.project"}}',name+"_default"],cwd=ROOT,text=True).strip()
        need(label==name,"network ownership mismatch")
        ok=old.cleanup(owned,path)
        result=read(path)
        checks={}
        for label,args,exact in (("containers",["docker","ps","-a","--format","{{.Names}}"],name),("volumes",["docker","volume","ls","--format","{{.Name}}"],name+"-data"),("networks",["docker","network","ls","--format","{{.Name}}"],name+"_default")):
            p=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,timeout=30)
            checks[label]={"rc":p.returncode,"absent":p.returncode==0 and exact not in p.stdout.splitlines()}
        ok=ok and all(x["absent"] for x in checks.values())
        dump(path,{"rc":0 if ok else 1,"compose":result,"postChecks":checks})
        return ok
    except Exception as e:
        dump(path,{"rc":1,"error":redact(str(e))});return False
def run():
    ident=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    archive=ROOT/"local-reports/EXP-10"/ident;archive.mkdir(parents=True,exist_ok=False)
    meta={"experiment":"EXP-10","scope":SCOPE,"runId":ident,"execution":"INCOMPLETE","startedUtc":datetime.now(timezone.utc).isoformat()}
    d=None;actual=None
    try:
        need(sys.platform.startswith("linux") and sys.version_info[:3]==(3,12,3) and not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"original Linux/Python/local Docker baseline required")
        meta["before"]=snapshot();manifest();shutil.copyfile(MANIFEST,archive/"manifest.json");shutil.copyfile(BASELINE,archive/"environment-baseline.json")
        dump(archive/"source-provenance.json",provenance())
        meta["selftests"]=selftest(archive/"selftest.log")
        d=Live(archive/"transcript.jsonl");os.environ["EXP10_PASSWORD"]=APP_PASSWORD;os.environ["EXP10_ROOT_PASSWORD"]=ROOT_PASSWORD
        build(d,archive,True);actual=Engine(d,load_spec(),read(BASELINE),archive,True).execute()
        d.finish();meta["after"]=snapshot();need(old.comparable(meta["before"])==old.comparable(meta["after"]),"inputs changed")
        meta["execution"]="COMPLETE"
    except Exception as e:
        meta["error"]=redact(str(e));(archive/"execution-error.txt").write_text(redact(traceback.format_exc()),encoding="utf-8")
        if d and not d.log.closed:d.finish()
    finally:
        for k in ("EXP10_PASSWORD","EXP10_ROOT_PASSWORD"):os.environ.pop(k,None)
    meta["endedUtc"]=datetime.now(timezone.utc).isoformat();dump(archive/"run.json",meta);seal(archive)
    try:
        r,injections=full_verify(archive)
        if actual and r.get("coverage"):
            for k in ("coverage","correctness","consistency","counts"):
                if r[k]!=actual[k]:r["status"]="FAIL";r["issues"].append("live/replay mismatch "+k)
    except Exception as e:r,injections=result_fail(e,False),{}
    cleanup_path=archive.with_name(ident+"-cleanup.json")
    if r["status"]=="CANDIDATE_PASS":
        ok=cleanup(d.owned,cleanup_path)
        if not ok:r["status"]="FAIL";r["issues"].append("cleanup failed")
        r["cleanup"]="OK" if ok else "FAILED"
    else:
        dump(cleanup_path,{"rc":None,"status":"NOT_ATTEMPTED","owned":d.owned if d else {},"reason":"failure/incomplete run; resources retained"})
        r["cleanup"]="NOT_ATTEMPTED"
    shutil.copyfile(cleanup_path,archive/"cleanup.json");seal(archive)
    dump(archive/"validation.json",r);dump(archive/"fault-injection.json",injections)
    (archive/"report.md").write_text("# EXP-10 automatic report\n\n"+r["status"]+"\n\nMachine evidence only; formal research acceptance=false.\n\n"+ "\n".join("- "+k+": "+str(v) for k,v in r.items())+"\n",encoding="utf-8")
    z=Path(shutil.make_archive(str(archive),"zip",root_dir=archive))
    print(f"{r['status']} archive: {z}\nSHA-256: {sha(z)}\nCleanup: {r['cleanup']}\nCleanup JSON: {cleanup_path}",flush=True)
    return 0 if r["status"]=="CANDIDATE_PASS" else 1
def main():
    p=argparse.ArgumentParser(description=__doc__);subs=p.add_subparsers(dest="action")
    for a in ("selftest","manifest","candidate"):subs.add_parser(a)
    v=subs.add_parser("verify");v.add_argument("archive",type=Path)
    a=p.parse_args()
    if a.action=="selftest":selftest();return 0
    if a.action=="manifest":print(json.dumps(manifest(),ensure_ascii=False,indent=2));return 0
    if a.action=="verify":
        r,f=full_verify(a.archive.resolve());r["faults"]={k:x["passed"] for k,x in f.items()}
        print(json.dumps(r,ensure_ascii=False,indent=2));return 0 if r["status"]=="CANDIDATE_PASS" else 1
    # No implicit formal acceptance; candidate is an explicit execution entry.
    if a.action=="candidate":return run()
    p.error("use candidate for the first real VM run; see README")
if __name__=="__main__":raise SystemExit(main())
