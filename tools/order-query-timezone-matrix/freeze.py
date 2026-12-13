"""Deterministic pre-execution logical manifest for EXP-11; no database output inputs."""
from collections import Counter
from hashlib import sha256
from model import JVM,GLOBALS,CONTRACTS,canonical,need,micros,instant,members,positive_matrix,manifest
from specials import REJECTS,precision_cases
from negatives import specs

MUTATIONS={
    "HASH": (False,None,None,None),
    "MISSING_QUERY": (True,False,None,None),
    "DUPLICATE_QUERY": (True,False,None,None),
    "EXTRA_QUERY": (True,False,None,None),
    "MISSING_BUCKET": (True,False,None,None),
    "DUPLICATE_BUCKET": (True,False,None,None),
    "EXTRA_BUCKET": (True,False,None,None),
    "WRONG_GLOBAL": (True,False,None,None),
    "COMMIT_ORDER": (True,False,None,None),
    "SEED_VALUE": (True,True,False,True),
    "WRONG_DATE": (True,True,False,True),
    "UNEXPECTED_DML": (True,True,False,True),
    "PRECISION": (True,True,False,False),
    "GROUP_LABEL": (True,True,False,False),
    "WRONG_JVM": (True,False,None,None),
    "WRONG_SESSION": (True,False,None,None),
    "WRONG_READER_ID": (True,False,None,None),
    "RANGE_BOUND": (True,True,False,True),
    "WRONG_HANDLER": (True,True,False,True),
    "SQL_OPERATOR": (True,True,False,True),
    "PARAM_UNIT": (True,True,False,True),
    "DST_OFFSET": (True,True,False,True),
    "SINGLE_MEMBER": (True,True,False,False),
    "SINGLE_COUNT": (True,True,False,False),
    "SAME_COUNT_WRONG_IDS": (True,True,False,False),
    "ALL_RESULT": (True,True,False,True),
    "ZERO_FILL_WRONG": (True,True,False,True),
    "SPARSE_MISSING_NONZERO": (True,True,False,False),
}
def make_manifest():
    d=positive_matrix(manifest())
    # Explicit logical expectations (not generated from observed results).
    p=d["seeds"]["PREC"]
    precision={}
    for key,(start,end) in sorted(precision_cases().items()):
        lo=micros(instant(start))
        hi=micros(instant(end))
        precision[key]={"start":start,"end":end,"members":members(p,"paid",lo,hi)}
    d["specials"]={
        "rejects":dict(REJECTS),
        "precision":precision,
        "guard":{"rejected":"SESSION_CONTRACT","wrongMembers":["B","C","D"],"correctMembers":["A","B","C"],"count":3},
        "negativeCases":{j:{s:specs(d,j,s) for s in CONTRACTS} for j in JVM},
        "fold":{"NY":{"rows":2,"distinct":1},"London":{"rows":2,"distinct":1}},
        "badDate":{"actual":"2026-12-31","expected":"2027-01-01","afterRollback":0},
        "omittedBucket":{"raw":[["2027-01-01",2],["2027-01-05",1]]},
        "sameWrong":{"coverage":45,"correctMembers":["A","B","C"],"wrongMembers":["B","C","D"],"count":3},
    }
    d["mutations"]={k:dict(zip(("evidenceValid","coverage","correctness","consistency"),v))
                    for k,v in MUTATIONS.items()}
    d["schema"]=3
    d["stage"]="review-manifest"
    d["coveragePlan"]=coverage_plan(d)
    return d

def logical_keys(d,jvm,global_):
    """Enumerate every semantic result key; axis compression preserves the full Cartesian product."""
    for s in CONTRACTS:
        for role in ("CLI0-before","CLI8-before","A-full","J-full","CLI0-after","CLI8-after"):
            for dataset,rows in sorted(d["seeds"].items()):
                for row in rows:
                    yield "/".join((s,role,dataset,row["id"]))
        for row in d["seeds"]["APP"]:
            yield s+"/APP/"+row["id"]+"/INSERT"
            if row["paid"] is not None:yield s+"/APP/"+row["id"]+"/PAY"
        for k in sorted(REJECTS):yield s+"/REJECT/"+k
        for k in sorted(precision_cases()):yield s+"/PREC/"+k
        for q in d["queries"]:
            for r in ("A","J","CLI0","CLI8"):yield s+"/"+r+"/"+q["key"]
            if q.get("report"):
                yield s+"/B/"+q["key"]
                yield s+"/JAVA-REPORT/"+q["key"]
                for k in q.get("buckets") or [q["key"]]:
                    yield s+"/B-BUCKET/"+q["key"]+"/"+k
                    yield s+"/JAVA-BUCKET/"+q["key"]+"/"+k
        for n in d["specials"]["negativeCases"][jvm][s]:yield s+"/NEG/"+n["name"]
        for k in ("NY","London"):yield s+"/NEG12/"+k
        for k in ("badDate","omittedBucket"):yield s+"/NEG16/"+k
    yield "TS/mismatch"
    yield "GUARD"
    yield "APP/COMMIT"
    for r in ("W","FA","FJ","P","GUARD0","GUARD_BAD","GUARD1","A","J"):
        yield "STATE/"+r

def coverage_plan(d):
    groups={}
    total=0
    for ji,j in enumerate(JVM):
        for gi,g in enumerate(GLOBALS):
            name=f"j{ji}g{gi}"
            keys=list(logical_keys(d,j,g))
            need(len(set(keys))==len(keys),"duplicate semantic key "+name)
            h=sha256()
            for k in keys:h.update((name+"/"+k+"\n").encode())
            groups[name]={"jvm":j,"global":g,"count":len(keys),"keysSha256":h.hexdigest()}
            total+=len(keys)
    return {"format":"group/key LF UTF-8 in logical_keys order","groups":groups,"semanticKeys":total,
            "note":"semantic keys, not SQL statement/trace-event count; full expected inputs compressed by group axes"}
