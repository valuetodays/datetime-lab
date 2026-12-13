#!/usr/bin/env python3
"""Recover only the exact owned EXP-11 failed-run resources; never alter the ZIP."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path,PurePosixPath
import re
import subprocess
import zipfile
from run import cleanup,ROOT,need,digest

def member_hash(z,name):
    h=sha256()
    with z.open(name) as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def inspect_archive(path,expected):
    need(re.fullmatch(r"[a-f0-9]{64}",expected) and digest(path)==expected,"ZIP hash mismatch")
    with zipfile.ZipFile(path) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        need(len(names)==len(set(names)) and all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts and "\\" not in n for n in names),"unsafe archive names")
        hashes=json.loads(z.read("evidence-hashes.json"))
        need(set(names)==set(hashes)|{"evidence-hashes.json","validation.json"},"archive file set mismatch")
        need(all(member_hash(z,k)==v for k,v in hashes.items()),"original file hash mismatch")
        need({"run.json","cleanup.json"}<=set(hashes),"missing ownership evidence")
        meta=json.loads(z.read("run.json"));record=json.loads(z.read("cleanup.json"))
        run=meta["runId"]
        need(meta["experiment"]=="EXP-11" and re.fullmatch(r"\d{8}T\d{6}Z-[a-f0-9]{8}",run) and path.name==run+".zip","run identity")
        need(record.get("status")=="NOT_ATTEMPTED" and record.get("rc") is None,"not a retained failure")
        owned=record["owned"]
        need(set(owned)=={"m01"} and re.fullmatch(r"[a-f0-9]{64}",owned["m01"]),"invalid owned identity")
        return run,owned

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path);p.add_argument("--sha256",required=True);a=p.parse_args()
    need(not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"external Docker endpoint prohibited")
    need(subprocess.check_output(["docker","context","inspect","--format","{{.Endpoints.docker.Host}}"],cwd=ROOT,text=True).strip().startswith("unix://"),"local Docker endpoint required")
    archive=a.archive.resolve();run,owned=inspect_archive(archive,a.sha256)
    identity=subprocess.check_output(["docker","inspect","--format",'{{.Id}} {{index .Config.Labels "com.docker.compose.project"}}',"datetime-lab-m01"],cwd=ROOT,text=True).strip().split()
    need(identity==[owned["m01"],"datetime-lab-m01"],"live container is not the failed run's resource")
    out=archive.with_name(run+"-recovery-cleanup.json")
    need(not out.exists(),"recovery record already exists; review manually")
    ok=cleanup(owned,out)
    need(digest(archive)==a.sha256,"original ZIP changed")
    print("Recovery cleanup:","OK" if ok else "FAILED",out)
    return 0 if ok else 1
if __name__=="__main__":raise SystemExit(main())
