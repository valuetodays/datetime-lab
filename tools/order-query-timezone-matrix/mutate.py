"""Real archive copy mutation checks. Original archive remains untouched.

Invoke only on an already verified complete matrix archive; each copy is deleted
after checking. Replays execute no database/Java commands. May be disk/time intensive.
"""
import base64
import json
import os
from pathlib import Path
import shutil
import tempfile
from freeze import MUTATIONS
from model import need

TARGET="paid/day/2027-01-01/Shanghai/-"
SAME="SAMECOUNT/"+TARGET
DST="CAL-NY/paid/instant/dst-fold-a/-/-"
SPARSE="SPARSE-Shanghai/paid/month/2027-01/Shanghai/-"

def dec(line):
    a=line.rstrip("\r\n").split("\t")
    if len(a)<3 or a[0] not in ("EXP11","EXP10"):return None
    if a[0]=="EXP10" and a[1]!="TRACE":return None
    return a[:2],[base64.b64decode(x,validate=True).decode() for x in a[2:]]

def enc(head,fields):
    return "\t".join(head+[base64.b64encode(x.encode()).decode() for x in fields])+"\n"

def positive_command(event):
    args=event.get("args",[])
    return event.get("op")=="command" and any(x.endswith(".OrderQueryMain") for x in args)

def patch_special(event,case,already):
    if already or event.get("op")!="command" or not any(x.endswith(".QuerySpecialMain") for x in event.get("args",[])):return 0
    if case not in ("SEED_VALUE","WRONG_DATE","COMMIT_ORDER","PRECISION"):return 0
    lines=event["stdout"].splitlines(keepends=True)
    hits=0
    for i,line in enumerate(lines):
        parsed=dec(line)
        if not parsed:continue
        head,v=parsed;k=head[1]
        if case=="SEED_VALUE" and k=="FULL" and v[0]=="A":
            v[3]="2001-01-01T00:00:00Z"
        elif case=="WRONG_DATE" and k=="FULL" and v[0]=="A" and v[6]!="<NULL>":
            v[6]="1999-01-01"
        elif case=="PRECISION" and k=="PREC_RANGE" and v[0]=="ts/ceil-0":
            v[1]="2027-01-01T12:00:00.123456Z"
        elif case=="COMMIT_ORDER" and k=="COMMIT":
            lines.append(lines.pop(i));hits=1;break
        else:continue
        lines[i]=enc(head,v);hits=1;break
    if hits:event["stdout"]="".join(lines)
    return hits

def patch_java(event,case,already):
    if not positive_command(event):return patch_special(event,case,already)
    count=0;lines=[]
    for line in event["stdout"].splitlines(keepends=True):
        parsed=dec(line)
        if not parsed or (already+count and case!="ALL_RESULT"):
            lines.append(line);continue
        head,v=parsed;k=head[1]
        key=v[0] if v else ""
        target=key=="ts/"+SAME
        trace=key=="ts/"+SAME+"/A"
        any_same=any(key==s+"/"+SAME for s in ("ts","dt","us"))
        edited=False;remove=False;duplicate=False;extra=None
        if case=="MISSING_QUERY" and k=="COUNT" and target and v[1]=="A":remove=edited=True
        elif case=="DUPLICATE_QUERY" and k=="COUNT" and target and v[1]=="A":duplicate=edited=True
        elif case=="EXTRA_QUERY" and k=="COUNT" and target and v[1]=="A":
            extra=enc(head,["unexpected/"+key,*v[1:]]);edited=True
        elif case=="WRONG_JVM" and k=="ENV":v[0]="Unexpected/Zone";edited=True
        elif case=="WRONG_GLOBAL" and k=="STATE" and v[0]=="A":v[3]="INVALID";edited=True
        elif case=="WRONG_SESSION" and k=="STATE" and v[0]=="A":v[4]="+08:00";edited=True
        elif case=="WRONG_READER_ID" and k=="END":v[2]=v[1];edited=True
        elif case=="RANGE_BOUND" and k=="RANGE" and target and v[1]=="A":v[2]="2026-12-31T16:00:00.000001Z";edited=True
        elif case=="WRONG_HANDLER" and k=="TRACE" and trace and v[1]=="MAP":
            v[4]=v[4].replace("TimestampInstant","UtcDatetime");edited=True
        elif case=="UNEXPECTED_DML" and k=="TRACE" and trace and v[1]=="SQL":
            v[2]="DELETE FROM exp11_order_ts";edited=True
        elif case=="SQL_OPERATOR" and k=="TRACE" and trace and v[1]=="SQL":
            v[2]=v[2].replace(" < "," <= ");edited=True
        elif case=="PARAM_UNIT" and k=="TRACE" and key=="us/"+SAME+"/A" and v[1]=="BIND" and v[4]=="2":
            v[6]=str(int(v[6])//1000000);edited=True
        elif case=="DST_OFFSET" and k=="ZONE" and key=="ts/"+DST and v[1]=="A":
            v[3]="0";edited=True
        elif case in ("SINGLE_MEMBER","SAME_COUNT_WRONG_IDS","ALL_RESULT") and k=="MEMBER" and v[1]=="A" and v[2].endswith("-A") and (any_same if case=="ALL_RESULT" else target):
            v[2]=v[2][:-1]+("Z" if case=="SINGLE_MEMBER" else "D");edited=True
        elif case=="SINGLE_COUNT" and k=="COUNT" and target and v[1]=="A":
            v[2]=str(int(v[2])+1);edited=True
        elif case in ("MISSING_BUCKET","DUPLICATE_BUCKET","EXTRA_BUCKET","ZERO_FILL_WRONG") and k=="REPORT_BUCKET" and key=="ts/"+SPARSE and v[1]=="2027-01-02":
            edited=True
            if case=="MISSING_BUCKET":remove=True
            elif case=="DUPLICATE_BUCKET":duplicate=True
            elif case=="EXTRA_BUCKET":extra=enc(head,[v[0],"2027-02-01",*v[2:]])
            else:v[2]="1"
        if edited:
            count+=1
            if not remove:lines.append(enc(head,v))
            if duplicate:lines.append(line)
            if extra:lines.append(extra)
        else:lines.append(line)
    if count:event["stdout"]="".join(lines)
    return count

def patch_sql(event,case,already):
    if case not in ("SPARSE_MISSING_NONZERO","GROUP_LABEL") or already or event.get("op")!="sql":return 0
    sql=event.get("sql","")
    if not ("SELECT DATE_FORMAT(local_value" in sql and "GROUP BY bucket" in sql and
            "ts-SPARSE-Shanghai-%" in sql and "paid_at" in sql and "2027-01-01" in sql and "2027-02-01" in sql):
        return 0
    lines=event["raw"].splitlines(keepends=True)
    if case=="GROUP_LABEL":
        result=[l.replace("2027-01-03\t1","2027-01-04\t1") for l in lines]
        n=sum(a!=b for a,b in zip(lines,result))
    else:
        result=[l for l in lines if l.rstrip("\r\n")!="2027-01-03\t1"]
        n=len(lines)-len(result)
    if n:event["raw"]="".join(result)
    return n

def mutate_transcript(src,dst,case):
    hits=0
    with src.open(encoding="utf-8") as fi,dst.open("x",encoding="utf-8") as fo:
        for line in fi:
            if hits and case!="ALL_RESULT":
                fo.write(line);continue
            event=json.loads(line)
            n=patch_java(event,case,hits)+patch_sql(event,case,hits)
            if n:fo.write(json.dumps(event,ensure_ascii=False,allow_nan=False)+"\n")
            else:fo.write(line)
            hits+=n
    need(hits==(45 if case=="ALL_RESULT" else 1),"unexpected mutation target count "+case+"/"+str(hits))
    return hits

def fault_suite(original,verify,seal,read,write):
    original=original.resolve()
    initial=verify(original,True)
    need(initial["status"]=="POSITIVE_PASS","fault suite requires an unmodified complete passing matrix")
    expected=read(original/"manifest.json")["mutations"]
    need(set(expected)==set(MUTATIONS),"unfrozen mutation keys")
    results={}
    for case in MUTATIONS:
        with tempfile.TemporaryDirectory(prefix="exp11-mut-",dir=original.parent) as temp:
            copy=Path(temp)/"archive";copy.mkdir()
            # Hardlink only unchanged immutable files; never edit a linked file.
            for p in original.rglob("*"):
                rel=p.relative_to(original);dest=copy/rel
                if p.is_dir():dest.mkdir(exist_ok=True)
                elif rel.as_posix() not in ("transcript.jsonl","evidence-hashes.json","validation.json"):
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    try:os.link(p,dest)
                    except OSError:shutil.copy2(p,dest)
            if case=="HASH":
                shutil.copyfile(original/"transcript.jsonl",copy/"transcript.jsonl")
                with (copy/"transcript.jsonl").open("ab") as f:f.write(b"\n")
                shutil.copyfile(original/"evidence-hashes.json",copy/"evidence-hashes.json")
                hits=1
            else:
                hits=mutate_transcript(original/"transcript.jsonl",copy/"transcript.jsonl",case)
                seal(copy)
            result=verify(copy,True)
            dimensions={k:result.get(k) for k in expected[case]}
            results[case]={"hits":hits,"expected":expected[case],"actual":dimensions,
                           "passed":result["status"]=="FAIL" and dimensions==expected[case],
                           "issues":result.get("issues",[])[:10]}
        print("Mutation",case,"PASS" if results[case]["passed"] else "FAIL",flush=True)
    final=verify(original,True)
    need(final==initial,"original archive changed during fault suite")
    return {"passed":all(x["passed"] for x in results.values()),"cases":results,"formalAcceptance":False}
