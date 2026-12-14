"""EXP-14 mutations of raw archive copies. Never writes or alters original ZIP."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import zipfile
from model import canonical, sha, iso, parse, need, physical_id
from verify import (verify, read_archive, rows, jsonl, decode_line, encode_line, seal, DIMS)
from run import hash_file

def edit_jsonl(files,name,fn):
    old=rows(files[name]);new,hits=fn(old)
    files[name]=jsonl(new)
    return hits

def edit_trace(files,name,fn):
    out=[];hits=0
    for line in files[name].decode().splitlines(keepends=True):
        if not line.startswith("EXP12\t"):
            out.append(line);continue
        kind,f=decode_line(line.rstrip("\r\n"))
        value=fn(kind,f)
        if value is None:out.append(line)
        else:
            hits+=1
            out.append(encode_line(kind,value)+"\n")
    files[name]="".join(out).encode()
    return hits

def mutate(original,fi,manifest):
    files=dict(original)
    target=fi["target"];fid=fi["id"];rid=json.loads(files["run.json"])["runId"]
    if fid in ("FI-01","FI-02"):
        def change(records):
            result=[];hits=0
            for r in records:
                if r["key"]==target:
                    hits+=1
                    if fid=="FI-02":result.extend((r,r))
                else:result.append(r)
            return result,hits
        hits=edit_jsonl(files,"http.jsonl",change)
    elif fid=="FI-03":
        def change(kind,f):
            if kind=="ENV":
                return ["Asia/Shanghai",*f[1:]]
        hits=edit_trace(files,"jvm-logs/J0G0-HTTP.log",change)
    elif fid in ("FI-04","FI-05"):
        keys={a["key"] for e in manifest["environments"] for a in e["events"]
              if a["key"].endswith("/HTTP/O02/final") and (fid=="FI-05" or a["key"]==target)}
        changed={}
        def change(records):
            result=[];n=0
            for r in records:
                if r["key"] in keys:
                    body=json.loads(r["responseBody"])
                    body["paidAt"]=iso(parse(body["paidAt"])+1)
                    raw=json.dumps(body,ensure_ascii=False,separators=(",",":"))
                    r=dict(r,responseBody=raw);changed[r["key"]]=raw;n+=1
                result.append(r)
            return result,n
        hits=edit_jsonl(files,"http.jsonl",change)
        def events(records):
            n=0;result=[]
            for r in records:
                if r["key"] in changed:r=dict(r,responseBody=changed[r["key"]]);n+=1
                result.append(r)
            return result,n
        need(edit_jsonl(files,"events.jsonl",events)==hits,"HTTP events mutation association")
        def trace(kind,f):
            if kind=="HTTP" and f[0] in changed:return [*f[:-1],changed[f[0]]]
        trace_hits=sum(edit_trace(files,n,trace) for n in files if n.startswith("jvm-logs/") and n.endswith("-HTTP.log"))
        need(trace_hits==hits,"HTTP server mutation association")
    elif fid=="FI-06":
        old=physical_id(rid,"J0G0-ts","O03");new=physical_id(rid,"J0G0-ts","O04")
        def change(kind,f):
            if kind=="EXP14_MEMBER" and f==[target,old]:return [target,new]
        hits=edit_trace(files,"jvm-logs/J0G0-READER.log",change)
    elif fid=="FI-07":
        def change(kind,f):
            if kind=="EXP14_COUNT" and f[0]==target:return [target,str(int(f[1])+1)]
        hits=edit_trace(files,"jvm-logs/J0G0-READER.log",change)
    elif fid=="FI-08":
        def change(kind,f):
            if kind=="STATE" and len(f)==2 and f[0]==target:
                s=f[1].split("|");s[3]="-05:00";return [target,"|".join(s)]
        hits=edit_trace(files,"jvm-logs/J0G0-HTTP.log",change)
    elif fid=="FI-09":
        h=json.loads(files["historical-evidence.json"]);hits=0
        for r in h["reports"]:
            if r["reportId"]=="RPT-13":
                r["testedHead"]="0"*40;hits+=1
        files["historical-evidence.json"]=canonical(h)
    elif fid=="FI-10":
        files["console.log"]+=b"\n";hits=1
    else:raise ValueError("unknown FI")
    need(hits==fi["hits"],"wrong mutation hit count "+fid+" "+str(hits))
    if fid!="FI-10":seal(files)
    return files,hits

def suite(archive,digest,trusted_manifest,trusted_history,head,out):
    original=read_archive(archive,digest)
    baseline=verify(original,trusted_manifest,trusted_history,head)
    need(baseline["status"]=="REPLAY_CANDIDATE_PASS","FI requires replay-pass baseline")
    m=json.loads(trusted_manifest)
    out.mkdir(parents=True,exist_ok=False)
    results=[]
    for fi in m["faults"]:
        try:
            changed,hits=mutate(original,fi,m)
            path=out/(fi["id"]+".zip")
            with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED) as z:
                for n,v in sorted(changed.items()):z.writestr(n,v)
            copy_sha=hash_file(path)
            actual=verify(read_archive(path,copy_sha),trusted_manifest,trusted_history,head)
            codes={e["code"] for es in actual["errors"].values() for e in es}
            passed=(actual["status"]=="FAIL" and [actual["dimensions"][d] for d in DIMS]==fi["dimensions"]
                    and fi["diagnostic"] in codes)
            result=dict(id=fi["id"],hits=hits,expectedDimensions=fi["dimensions"],expectedCode=fi["diagnostic"],
                        actual=actual,copySha256=copy_sha,status="PASS" if passed else "FAIL")
        except Exception as ex:
            result=dict(id=fi["id"],status="FAIL",error=repr(ex))
        results.append(result)
        print(result["status"],fi["id"],flush=True)
        (out/(fi["id"]+".json")).write_bytes(canonical(result))
    unchanged=hash_file(archive)==digest
    result=dict(status="FAULT_SUITE_PASS" if unchanged and all(r["status"]=="PASS" for r in results) else "FAIL",
                originalSha256=digest,originalUnchanged=unchanged,cases=results,formalAcceptance=False)
    (out/"fault-suite.json").write_bytes(canonical(result))
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path);p.add_argument("--sha256",required=True)
    p.add_argument("--manifest",required=True,type=Path);p.add_argument("--history",required=True,type=Path)
    p.add_argument("--head",required=True);p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    result=suite(a.archive,a.sha256,a.manifest.read_bytes(),a.history.read_bytes(),a.head,a.output)
    print(result["status"],flush=True)
    return 0 if result["status"]=="FAULT_SUITE_PASS" else 1

if __name__=="__main__":raise SystemExit(main())
