#!/usr/bin/env python3
"""Supplemental SINGLE_BUCKET mutation at the exact historical candidate HEAD.

Never modify the original archive or the historical verifier. No database operations.
"""
import sys
sys.dont_write_bytecode=True
import argparse,base64,json,os,shutil,subprocess,tempfile,zipfile
from pathlib import Path
from run import ROOT,read,write,digest,hashes,seal,need
from closure_run import load

def command(args,cwd=ROOT):
    return subprocess.run(args,cwd=cwd,text=True,capture_output=True)

def event_line(key,role,count):
    return "EXP11\tCOUNT\t"+"\t".join(base64.b64encode(str(x).encode()).decode() for x in (key,role,count))

def mutate(src,dest,m):
    hits=0
    before=event_line(m["target"],m["role"],m["oldCount"])
    after=event_line(m["target"],m["role"],m["newCount"])
    # Binary streaming for unchanged records; decode exactly one large Java output.
    with src.open("rb") as fi,dest.open("xb") as fo:
        for line in fi:
            if not hits and b".OrderQueryMain" in line[:1000] and ("exp11-"+m["group"]+".tsv").encode() in line[:2000]:
                event=json.loads(line)
                need(event["op"]=="command" and event["args"][-1].endswith("exp11-"+m["group"]+".tsv"),"mutation group")
                text=event["stdout"]
                old=before+"\n";new=after+"\n"
                need(text.count(old)==1,"exact SINGLE_BUCKET target not found")
                event["stdout"]=text.replace(old,new,1)
                fo.write((json.dumps(event,ensure_ascii=False,allow_nan=False)+"\n").encode())
                hits+=1
            else:fo.write(line)
    need(hits==m["hits"],"mutation hit count")
    return hits

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("archive",type=Path)
    a=p.parse_args();original=a.archive.resolve();m,_=load();target=m["mutation"]
    zpath=original.with_suffix(".zip");prior=original.with_name(original.name+"-fault-suite.json")
    output=original.with_name(original.name+"-closure-fault.json")
    need(not output.exists(),"closure report already exists")
    need(digest(zpath)==m["originalZipSha256"] and digest(prior)==m["originalFaultReportSha256"],"original ZIP or 28-fault report mismatch")
    meta=read(original/"run.json")
    need(meta["before"]["head"]==meta["after"]["head"]==m["originalHead"] and
         meta["manifestSha256"]==m["originalManifestSha256"],"original identity")
    with zipfile.ZipFile(zpath) as z:
        need(z.read("evidence-hashes.json")== (original/"evidence-hashes.json").read_bytes() and
             z.read("validation.json")== (original/"validation.json").read_bytes(),"original sealed record mismatch")
    original_hashes=hashes(original)
    need(original_hashes==read(original/"evidence-hashes.json"),"original evidence hashes")
    report=read(prior);manifest=read(original/"manifest.json")
    need(report["passed"] and len(report["cases"])==28 and
         {k:v["expected"] for k,v in report["cases"].items()}==manifest["mutations"] and
         all(v["actual"]==v["expected"] and v["passed"] for v in report["cases"].values()),"original frozen faults")
    need(digest(original/"manifest.json")==m["originalManifestSha256"],"original manifest digest")
    need(read(original/"validation.json")["status"]=="POSITIVE_PASS","original candidate status")
    need(shutil.disk_usage(original.parent).free>=(original/"transcript.jsonl").stat().st_size+2*1024**3,"insufficient copy workspace")
    with tempfile.TemporaryDirectory(prefix="exp11-closure-fault-",dir=original.parent) as temp:
        base=Path(temp);copy=base/"mutated";copy.mkdir();historical=base/"historical"
        for f in original.rglob("*"):
            rel=f.relative_to(original);dest=copy/rel
            if f.is_dir():dest.mkdir(exist_ok=True)
            elif rel.as_posix() not in ("transcript.jsonl","evidence-hashes.json","validation.json"):
                dest.parent.mkdir(parents=True,exist_ok=True)
                try:os.link(f,dest)
                except OSError:shutil.copy2(f,dest)
        print("EXP-11 closure fault: copy and mutate SINGLE_BUCKET",flush=True)
        hits=mutate(original/"transcript.jsonl",copy/"transcript.jsonl",target)
        seal(copy)
        mutated_digest=digest(copy/"transcript.jsonl")
        cp=command(["git","worktree","add","--detach",str(historical),m["originalHead"]])
        need(cp.returncode==0,"historical checkout: "+cp.stderr)
        try:
            head=command(["git","rev-parse","HEAD"],historical)
            need(head.returncode==0 and head.stdout.strip()==m["originalHead"],"historical HEAD")
            print("EXP-11 closure fault: historical offline verifier",flush=True)
            cp=command([sys.executable,"-B","tools/order-query-timezone-matrix/run.py","verify-matrix",str(copy)],historical)
            try:r=json.loads(cp.stdout)
            except Exception:r={"status":"INVALID_OUTPUT","stdout":cp.stdout,"stderr":cp.stderr}
        finally:
            removed=command(["git","worktree","remove",str(historical)])
            need(removed.returncode==0,"remove owned historical worktree: "+removed.stderr)
    need(hashes(original)==original_hashes and digest(zpath)==m["originalZipSha256"] and digest(prior)==m["originalFaultReportSha256"],"original changed")
    dimensions={k:r.get(k) for k in target["expected"]}
    passed=cp.returncode==1 and r.get("status")=="FAIL" and dimensions==target["expected"]
    result={"case":target["name"],"target":target,"hits":hits,"originalHead":m["originalHead"],
            "originalZipSha256":m["originalZipSha256"],"originalManifestSha256":m["originalManifestSha256"],
            "originalFaultReportSha256":m["originalFaultReportSha256"],"mutatedTranscriptSha256":mutated_digest,
            "expected":target["expected"],"actual":dimensions,"verifierReturnCode":cp.returncode,
            "issues":r.get("issues",[])[:20],"originalUnchanged":True,"passed":passed,"formalAcceptance":False}
    write(output,result)
    print("Mutation SINGLE_BUCKET","PASS" if passed else "FAIL",flush=True)
    print("Closure fault report:",output,flush=True)
    print("SHA-256:",digest(output),flush=True)
    return 0 if passed else 1
if __name__=="__main__":raise SystemExit(main())
