#!/usr/bin/env python3
"""Explicit recovery of this failed EXP-10 run only; never alter its archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile
from run import cleanup, ROOT, need

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--sha256",required=True)
    a=p.parse_args()
    archive=a.archive.resolve()
    need(not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"external Docker endpoint prohibited")
    need(subprocess.check_output(["docker","context","inspect","--format","{{.Endpoints.docker.Host}}"],text=True).strip().startswith("unix://"),"local Docker endpoint required")
    need(hashlib.sha256(archive.read_bytes()).hexdigest()==a.sha256,"ZIP hash mismatch")
    with zipfile.ZipFile(archive) as z:
        hashes=json.loads(z.read("evidence-hashes.json"))
        need(all(hashlib.sha256(z.read(k)).hexdigest()==v for k,v in hashes.items()),"original file hash mismatch")
        need("cleanup.json" in hashes and "run.json" in hashes,"missing sealed ownership evidence")
        meta=json.loads(z.read("run.json")); record=json.loads(z.read("cleanup.json"))
        need(meta["experiment"]=="EXP-10" and re.fullmatch(r"\d{8}T\d{6}Z-[a-f0-9]{8}",meta["runId"]),"invalid run")
        need(archive.name==meta["runId"]+".zip","archive identity mismatch")
        need(record["status"]=="NOT_ATTEMPTED" and record["rc"] is None,"not a retained failure")
        need(set(record["owned"])=={"m01"} and re.fullmatch(r"[a-f0-9]{64}",record["owned"]["m01"]),"invalid owned identity")
    # Independently verify the exact live identity before any cleanup invocation.
    identity=subprocess.check_output(["docker","inspect","--format",'{{.Id}} {{index .Config.Labels "com.docker.compose.project"}}',"datetime-lab-m01"],text=True).strip().split()
    need(identity==[record["owned"]["m01"],"datetime-lab-m01"],"live container is not the failed run's resource")
    out=archive.with_name(meta["runId"]+"-recovery-cleanup.json")
    need(not out.exists(),"recovery record already exists; inspect it first")
    ok=cleanup(record["owned"],out)
    print("Recovery cleanup:", "OK" if ok else "FAILED",out)
    return 0 if ok else 1
if __name__=="__main__":
    raise SystemExit(main())
