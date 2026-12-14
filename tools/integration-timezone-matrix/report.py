"""Machine candidate report and objective-evidence mapping; never formal acceptance."""
from collections import Counter
import json
from model import need
from verify import DIMS

def make_report(mode,m,h,replay,fi,cleanup,head,archive_sha,timing,run_id):
    passed=(replay.get("status")=="REPLAY_CANDIDATE_PASS"
            and all(replay.get("dimensions",{}).get(d)=="PASS" for d in DIMS)
            and fi.get("status")=="FAULT_SUITE_PASS" and fi.get("originalUnchanged") is True
            and fi.get("originalSha256")==archive_sha and len(fi.get("cases",[]))==10
            and all(c.get("status")=="PASS" for c in fi["cases"]) and cleanup.get("status")=="OK")
    status=(mode.upper()+"_CANDIDATE_PASS") if passed else "FAIL"
    # A pilot is not evidence of full matrix coverage.
    state="CANDIDATE_EVIDENCE_AVAILABLE" if passed and mode=="matrix" else "PENDING"
    items={f"B{i}":dict(status=state,formalAcceptance=False,evidence=e) for i,e in zip(range(43,50),(
        "five actual JVM defaults", "three actual Global zones", "15 environments / 45 storage groups",
        "integrated same-row HTTP/SQL/Reader/order and report evidence",
        "real negatives + archived mutations + historical negatives",
        "independent oracle and same/cross-storage actual equivalence",
        "replay, fault suite, reports, timing and traceability"))}
    ac={}
    for k,v in h["objectiveMapping"].items():
        ac[k]=dict(v,status="PENDING_FINAL_REVIEW",formalAcceptance=False)
    obj={f"AC-{i:02}":dict(status="PENDING_FINAL_REVIEW",formalAcceptance=False,evidence=e) for i,e in enumerate((
        "OBJ-01-A and OBJ-01-B formal acceptance; both required",
        "RPT-05/RPT-10–13 plus EXP-14 actual equivalence",
        "RPT-01–13 plus EXP-14 independent oracle",
        "RPT-05/RPT-09/RPT-13 plus EXP-14 actual environment matrix, specified scope",
        "RPT-05–13 applicable real negatives and EXP-14 G02/G03",
        "RPT-05–13 tools and EXP-14 actual reproducible run/replay",
        "historical reference index, actual raw archive, hashes, manifest, review and timing",
        "traceable findings and limitations; engineering specification to be separately agreed"),1)}
    evidence=dict(experiment="EXP-14",runId=run_id,mode=mode,head=head,archiveSha256=archive_sha,
                  historicalAccepted={"OBJ-01-A":34,"OBJ-01-B":42,"OBJ-01":76},
                  historicalRawReverified=False,items=items,acB=ac,acObj=obj,
                  acB01="PENDING_EXECUTION_CONDITIONS_REVIEW",formalAcceptance=False)
    errors=replay.get("errors",{})
    groups=[]
    for env in m["environments"]:
        for g in env["groups"]:
            keys=[e["key"] for e in env["events"] if e["group"]==g]
            diagnostics=[x for es in errors.values() for x in es if g+"/" in x.get("key","")]
            groups.append(dict(group=g,jvm=env["jvm"],globalZone=env["globalZone"],
                plannedActions=len(keys),status="REPLAY_CANDIDATE_PASS" if passed else "FAIL_OR_NOT_ESTABLISHED",
                diagnostics=len(diagnostics)))
    result=dict(experiment="EXP-14",runId=run_id,mode=mode,head=head,archiveSha256=archive_sha,status=status,
                dimensions=replay.get("dimensions",{}),expected=m["counts"],observed=replay.get("counts",{}),
                negativeCoveragePlanned=m["negativeCoverage"],faultsPassed=sum(c.get("status")=="PASS" for c in fi.get("cases",[])),
                groups=groups,cleanup=cleanup,timing=timing,formalAcceptance=False)
    lines=["# EXP-14 machine candidate report","",f"- Mode: {mode}",f"- Status: {status}",f"- HEAD: {head}",
           f"- Archive SHA-256: {archive_sha}","- Formal acceptance: false","",
           "## Four dimensions","", "| Dimension | Result |","|---|---|"]
    lines.extend(f"| {d} | {result['dimensions'].get(d,'NOT_EVALUATED')} |" for d in DIMS)
    lines.extend(["","## Coverage counts (design vs observed)","","| Key | Design | Observed |","|---|---:|---:|"])
    for k,v in m["counts"].items():lines.append(f"| {k} | {v} | {result['observed'].get(k,'not independently counted')} |")
    lines.extend(["","## Environment/storage combinations","","| Group | JVM | Global | Planned actions | Candidate state |","|---|---|---|---:|---|"])
    for g in groups:lines.append(f"| {g['group']} | {g['jvm']} | {g['globalZone']} | {g['plannedActions']} | {g['status']} |")
    lines.extend(["","## Fault suite","",f"Passed {result['faultsPassed']}/10; original unchanged: {fi.get('originalUnchanged',False)}",
                  "","## Timing","",f"Core duration ns: {timing.get('durationNs','unknown')}. Full external execution.json includes archive, replay, FI and reporting.",
                  "","## Objective evidence","",
                  "Historical accepted: A34/34, B42/49, total 76/83. No formal status is changed.",
                  "Historical reference audit is not a fresh raw ZIP replay; AC-B01 awaits final execution-condition review.",
                  "Pilot cannot establish full B43–B49 coverage. Matrix candidate evidence requires independent review and RPT-14.",
                  "No claim beyond the fixed versions, five JVM defaults, three Global values, K3, Shanghai sample and three storage contracts.",
                  "No final production storage selection.",""])
    return result,evidence,"\n".join(lines)
