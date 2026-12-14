"""Historical report references and EXP-05 source continuity. No historical execution."""
import json
import re
from pathlib import Path
import subprocess
from model import canonical, need, sha

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
INDEX=HERE/"historical-evidence.json"
HEX40=re.compile(r"[0-9a-f]{40}")
HEX64=re.compile(r"[0-9a-f]{64}")

def validate_index(raw):
    h=json.loads(raw)
    need(h["schemaVersion"]==1 and h["formalAcceptance"] is False,"history schema")
    reports=h["reports"]
    need([r["reportId"] for r in reports]==[f"RPT-{i:02}" for i in range(5,14)],"history report coverage")
    items=[]
    for r in reports:
        need(r["historicalAcceptance"]=="FORMALLY_ACCEPTED" and r["referenceStatus"]=="REFERENCE_VERIFIED"
             and r["rawEvidenceStatus"]=="NOT_REVERIFIED_THIS_ROUND","history state")
        need(HEX40.fullmatch(r["testedHead"]) and HEX40.fullmatch(r["reportBlob"]),"history identity")
        need(bool(r["archives"]) and bool(r["limits"]),"history references")
        need(r["manifestReferences"] or r["manifestMissingReason"],"manifest reference gap")
        for a in r["archives"]+r.get("companions",[]):
            need(HEX64.fullmatch(a["sha256"]) and HEX40.fullmatch(a["testedHead"]),"archive reference")
        for m in r["manifestReferences"]:
            need(HEX64.fullmatch(m["sha256"]),"manifest reference")
        items+=r["acceptedItems"]
    need(items==[f"A{i:02}" for i in range(1,35)]+[f"B{i:02}" for i in range(1,43)],"historical item coverage")
    need(sum(len(r["archives"]) for r in reports)==12,"archive coverage")
    need(set(h["objectiveMapping"])=={f"AC-B{i:02}" for i in range(1,17)},"AC coverage")
    ids={r["reportId"] for r in reports}
    for v in h["objectiveMapping"].values():
        need(set(v["historical"])<=ids and v["formalStatus"]=="PENDING_COMPOSITE_REVIEW","AC mapping")
    c=h["continuity"]
    need(c["acB01"]=="PENDING_COMPOSITE_REVIEW" and len(c["baselineFiles"])==57,"continuity scope")
    need(len({x["path"] for x in c["baselineFiles"]})==57 and all(HEX40.fullmatch(x["blob"]) for x in c["baselineFiles"]),"continuity files")
    return h

def continuity_diff(historical,current,allowed):
    """Maps path -> (mode, blob). Only the explicit README exception may differ."""
    changes=[]
    for p in sorted(historical.keys()|current.keys()):
        if historical.get(p)!=current.get(p):
            kind="added" if p not in historical else "deleted" if p not in current else "modified"
            changes.append(dict(path=p,kind=kind,before=historical.get(p),after=current.get(p),
                                allowed=kind=="modified" and p==allowed and historical[p][0]==current[p][0]))
    return dict(historicalCount=len(historical),currentCount=len(current),identical=sum(
        current.get(p)==x for p,x in historical.items()),changes=changes,
        sourceContinuous=all(x["allowed"] for x in changes))

def audit(raw,head,command):
    """command(args) returns actual stdout and logs the invocation; runs only local Git reads."""
    h=validate_index(raw)
    need(command(["git","rev-parse",head]).strip()==head,"actual HEAD")
    need(command(["git","rev-parse",h["reviewedAtCommit"]]).strip()==h["reviewedAtCommit"],"review anchor")
    def tree(ref,roots):
        result={}
        for line in command(["git","ls-tree","-rz",ref,"--",*roots]).split("\0"):
            if line:
                meta,path=line.split("\t",1);mode,kind,blob=meta.split()
                need(kind=="blob" and path not in result,"git tree shape")
                result[path]=(mode,blob)
        return result
    reports=[]
    for r in h["reports"]:
        path=r["path"]
        need(command(["git","rev-parse",head+":"+path]).strip()==r["reportBlob"],"report blob mismatch "+r["reportId"])
        need(command(["git","rev-parse",h["reviewedAtCommit"]+":"+path]).strip()==r["reportBlob"],"reference anchor mismatch")
        content=command(["git","show",head+":"+path])
        tested={r["testedHead"]}|{a["testedHead"] for a in r["archives"]+r.get("companions",[])}
        for commit in tested:
            need(command(["git","rev-parse",commit+"^{commit}"]).strip()==commit,"missing historical commit")
            need(commit in content,"tested commit not in formal report")
        for a in r["archives"]+r.get("companions",[]):
            need(a["sha256"] in content and (a["file"] in content or a["file"].removesuffix(".zip") in content),"archive reference mismatch")
        for m in r["manifestReferences"]:
            need(m["sha256"] in content,"manifest reference mismatch")
        reports.append(dict(reportId=r["reportId"],blob=r["reportBlob"],testedHeads=sorted(tested),
                            referenceStatus="REFERENCE_VERIFIED",rawEvidenceStatus="NOT_REVERIFIED_THIS_ROUND"))
    c=h["continuity"]
    baseline={x["path"]:(x["mode"],x["blob"]) for x in c["baselineFiles"]}
    need(tree(c["historicalHead"],c["roots"])==baseline,"historical source baseline mismatch")
    actual=tree(head,c["roots"])
    comparison=continuity_diff(baseline,actual,c["allowedDocumentationChange"])
    need(comparison["sourceContinuous"],"EXP-05 historical implementation changed")
    old_ignore=command(["git","show",c["historicalHead"]+":.gitignore"]).strip()
    new_ignore=command(["git","show",head+":.gitignore"]).strip()
    need(new_ignore==old_ignore+"\n\n# Local experiment evidence (never commit)\n/local-reports/","root ignore changed beyond reviewed rule")
    need(not tree(head,["pom.xml",".mvn","mvnw","mvnw.cmd","gradle","gradlew","build.gradle","settings.gradle"]),"unexpected root build configuration")
    return dict(status="REFERENCE_AND_SOURCE_CONTINUITY_VERIFIED",head=head,indexSha256=sha(raw),
                reports=reports,continuity=comparison,executionConditions="PENDING_FINAL_REVIEW",
                acB01="PENDING_COMPOSITE_REVIEW",rawEvidenceReverified=False,formalAcceptance=False)
