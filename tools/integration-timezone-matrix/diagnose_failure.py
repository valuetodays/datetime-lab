"""Read-only diagnostic replay of a sealed failed runtime. Never approves a Pilot."""
import argparse
import json
import subprocess
from pathlib import Path
from gate import checked_bytes
from model import canonical, need
from timing import Timing
from verify import read_archive, sealed, verify
from run import heartbeat, ROOT

def main():
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path)
    for name in ("manifest","history","output"):p.add_argument("--"+name,type=Path,required=True)
    for name in ("sha256","manifest-sha256","history-sha256","head"):p.add_argument("--"+name,required=True)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    t=Timing(a.output,"failure-diagnostic")
    status="DIAGNOSTIC_ERROR"
    try:
        with t.stage("input-check"),heartbeat("input-check"):
            m=checked_bytes(a.manifest,a.manifest_sha256)
            h=checked_bytes(a.history,a.history_sha256)
            files=read_archive(a.archive,a.sha256)
            need(sealed(files),"original seal")
            r=json.loads(files["run.json"])
            need(r["head"]==a.head and json.loads(files["result.json"])["status"]=="RUNTIME_FAIL","only failed runtime")
            need(json.loads(files["cleanup.json"])["status"]=="PRESERVED_FAILURE","only preserved-failure evidence")
            verifier_head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        with t.stage("diagnostic-replay"),heartbeat("diagnostic-replay"):
            # Cleanup is deliberately not evaluated for the failed run. Archive seal
            # and externally pinned inputs were checked above; no files are changed.
            replay=verify(files,m,h,a.head,provisional=True)
            status="DIAGNOSTIC_PASS" if replay["status"]=="REPLAY_CANDIDATE_PASS" else "DIAGNOSTIC_FAIL"
            result=dict(status=status,originalRunStatus="RUNTIME_FAIL",testedHead=a.head,verifierHead=verifier_head,
                        originalArchiveSha256=a.sha256,manifestSha256=a.manifest_sha256,
                        historySha256=a.history_sha256,cleanupEvaluated=False,
                        faultInjectionExecuted=False,formalAcceptance=False,pilotApproved=False,replay=replay)
            (a.output/"diagnostic.json").write_bytes(canonical(result))
            print(status,json.dumps(replay["dimensions"]),flush=True)
    except Exception as e:
        t.message(repr(e))
        raise
    finally:
        t.finish_core(status)
    return 0 if status=="DIAGNOSTIC_PASS" else 1

if __name__=="__main__":raise SystemExit(main())
