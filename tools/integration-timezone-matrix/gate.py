"""External review gate. No command issues its own approval."""
from pathlib import Path
import json
import re
from model import need, sha, canonical, manifest
from history import validate_index

HEX=re.compile(r"[0-9a-f]{64}")

def checked_bytes(path,digest):
    need(digest is not None and HEX.fullmatch(digest),"external SHA-256 required")
    raw=Path(path).read_bytes()
    need(sha(raw)==digest,"external input hash mismatch: "+str(path))
    return raw

def check_review(raw,mode,head,manifest_hash,history_hash,prepare_sha,pilot_sha=None):
    review=json.loads(raw)
    need(review.get("schemaVersion")==1 and review.get("experiment")=="EXP-14"
         and review.get("decision")=="APPROVED_FOR_"+mode.upper()
         and review.get("reviewer") and review.get("reviewNotes"),"explicit stage review required")
    need(review.get("testedHead")==head and review.get("manifestSha256")==manifest_hash
         and review.get("historySha256")==history_hash and review.get("prepareSha256")==prepare_sha,
         "review identity mismatch")
    if mode=="matrix":
        need(pilot_sha and review.get("pilotExecutionSha256")==pilot_sha,"reviewed Pilot identity required")
    return review

def check_prepare(files,head,mode,manifest_raw,history_raw):
    need(json.loads(files["result.json"])["status"]=="PREPARE_CANDIDATE","Prepare not successful")
    need(json.loads(files["run.json"])["head"]==head,"Prepare HEAD mismatch")
    need(files["inputs/candidate-"+mode+".json"]==manifest_raw,"Prepare manifest mismatch")
    need(files["historical-evidence.json"]==history_raw,"Prepare history mismatch")
    need(json.loads(files["historical-review.json"])["status"]=="REFERENCE_AND_SOURCE_CONTINUITY_VERIFIED",
         "Prepare history review missing")
    timing=json.loads(files["timing.json"])
    need(timing["status"]=="PREPARE_CANDIDATE" and all(s["status"]=="SUCCESS" for s in timing["stages"]),
         "Prepare stages incomplete")
    need(json.loads(files["cleanup.json"])["status"]=="NO_DATABASE_STARTED","Prepare started database")

def check_pilot(execution,head,history_hash,prepare_sha,verified,fi,archive_sha):
    need(execution["mode"]=="pilot" and execution["status"]=="PILOT_CANDIDATE_PASS"
         and execution["head"]==head and execution["historySha256"]==history_hash
         and execution["prepareSha256"]==prepare_sha
         and execution["manifestSha256"]==sha(canonical(manifest("pilot")))
         and execution["archiveSha256"]==archive_sha,"Pilot execution identity")
    need(verified["status"]=="REPLAY_CANDIDATE_PASS" and fi["status"]=="FAULT_SUITE_PASS"
         and fi["originalUnchanged"] is True and fi["originalSha256"]==archive_sha
         and len(fi["cases"])==10 and all(c["status"]=="PASS" for c in fi["cases"]),"Pilot checks incomplete")

def authorize(args,head):
    from verify import read_archive, sealed
    m=checked_bytes(args.manifest,args.sha256)
    h=checked_bytes(args.history,args.history_sha256)
    need(m==canonical(manifest(args.mode)),"manifest independent model mismatch")
    validate_index(h)
    from history import INDEX
    need(h==INDEX.read_bytes(),"historical index must match tracked reviewed input")
    raw=checked_bytes(args.review,args.review_sha256)
    review=check_review(raw,args.mode,head,sha(m),sha(h),args.prepare_sha256,
                        args.pilot_execution_sha256 if args.mode=="matrix" else None)
    prep=read_archive(args.prepare_archive,args.prepare_sha256)
    need(sealed(prep),"Prepare seal mismatch")
    check_prepare(prep,head,args.mode,m,h)
    if args.mode=="matrix":
        p=checked_bytes(args.pilot_execution,args.pilot_execution_sha256)
        execution=json.loads(p)
        directory=Path(args.pilot_execution).resolve().parent
        companions=execution["companions"]
        def companion(key):
            x=companions[key]
            need(Path(x["file"]).name==x["file"],"companion path")
            return json.loads(checked_bytes(directory/x["file"],x["sha256"]))
        verified=companion("verify");fi=companion("faultSuite")
        archive=execution["archive"]
        need(Path(archive).name==archive,"Pilot archive path")
        files=read_archive(directory/archive,execution["archiveSha256"])
        need(sealed(files),"Pilot seal mismatch")
        check_pilot(execution,head,sha(h),args.prepare_sha256,verified,fi,execution["archiveSha256"])
    return m,h,raw,review
