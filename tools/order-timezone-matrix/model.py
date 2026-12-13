"""Independent EXP-10 model. Never derive expected values from Java/SQL output."""
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from collections import Counter
import json
HERE=Path(__file__).resolve().parent
MANIFEST=HERE/"manifest.json"
JVM=("UTC","Asia/Shanghai","America/New_York","Europe/London","Asia/Kolkata")
GLOBALS=("+00:00","+08:00","-05:00")
CONTRACTS=("ts","dt","us")
N="<NULL>"
T0="2026-12-31T17:30:00Z"
P0="2026-12-31T17:45:00Z"
D0="2026-12-31T18:00:00Z"
EPOCH=datetime(1970,1,1,tzinfo=timezone.utc)
FAULTS=("MISSING","DUPLICATE","EXTRA","JVM","GLOBAL","SESSION","READER_ID","COMMIT_ORDER","SQL_COLUMN","REJECT_MUTATION","SINGLE_RESULT","ALL_RESULT","UNIT","NULL_ZERO","PRECISION","SETTLEMENT","HASH","MAPPING","DST_OFFSET")
COVERAGE_FAULTS=set(FAULTS[:8])
SEMANTIC_FAULTS=set(FAULTS[10:16])
CREATE_ACTIONS={"CREATE","RECOVER","SHIFT","UNIT"}
PAY_ACTIONS={"PAY","PAY_JVM","PAY_CREATED","PAY_UTC","BAD_UPDATE"}
def need(ok,message):
    if not ok: raise ValueError(message)
def instant(text):
    need(isinstance(text,str) and text.endswith("Z"),"not UTC instant: "+str(text))
    frac=text.partition(".")[2].removesuffix("Z")
    need(not frac or (frac.isdigit() and (len(frac)<=6 or not any(x!="0" for x in frac[6:]))),"non-microsecond instant: "+text)
    return datetime.fromisoformat(text[:-1]+"+00:00")
def us(x):
    if isinstance(x,str):x=instant(x)
    d=x-EPOCH
    return (d.days*86400+d.seconds)*1000000+d.microseconds
def iso(x):
    if isinstance(x,int):x=EPOCH+timedelta(microseconds=x)
    return x.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00","Z")
def zone(z):
    if z in ("UTC","+00:00","GMT","Z","Etc/UTC","GMT+00:00"):return timezone.utc
    if z.startswith(("+","-")):
        return timezone((1 if z[0]=="+" else -1)*timedelta(hours=int(z[1:3]),minutes=int(z[4:6])))
    return ZoneInfo(z)
def expected(row,app=False):
    if row.get("missing"):return [N]*6
    c=us(row["c"]);e=c+1800000000
    p=N if row["paid"]==N else us(row["paid"])
    if row.get("shift") and not app:c+=row["shift"]*1000000;e+=row["shift"]*1000000
    if row.get("unit"):c//=1000000;e//=1000000
    if row.get("badCreate"):c=us(row["badCreate"])
    date=N if p==N else (EPOCH+timedelta(microseconds=p)).astimezone(ZoneInfo(row["zone"])).date().isoformat()
    if row.get("badDate"):date=row["badDate"]
    return [row["id"],c,e,p,date,row["zone"]]
def expected_app(row):
    status="MISSING" if row.get("missing") else "INVALID_SETTLEMENT" if row.get("badDate") else "OK"
    val=expected(row,True)
    b=[N]*3 if status!="OK" else ["false"]*3 if val[3]!=N else ["false","true","true"]
    return status,val,b
def normalize(values):
    need(len(values)==6,"row field count")
    return [values[0],*[N if v==N else us(v) for v in values[1:4]],*values[4:]]
def field(s,v,z):
    if v==N:return "NULL"
    if s=="us":return str(v)
    d=EPOCH+timedelta(microseconds=v)
    if s=="ts":d=d.astimezone(zone(z))
    return d.strftime("%Y-%m-%d %H:%M:%S.%f")
def cli_expected(row,z):
    if row.get("missing"):return []
    if row.get("quant"):
        v=us(row["quant"]);result=[row["id"],field(row["s"],v,z)]
        if row["s"]=="ts":result.append(str(v))
        return result
    r=expected(row)
    out=[r[0],*[field(row["s"],v,z) for v in r[1:4]],"NULL" if r[4]==N else r[4],r[5]]
    if row["s"]=="ts":out.extend("NULL" if v==N else str(v) for v in r[1:4])
    return out
def manifest():
    data=json.loads(MANIFEST.read_text(encoding="utf-8"));rows=data["rows"]
    need(data["schema"]==1 and data["experiment"]=="EXP-10" and tuple(data["jvm"])==JVM and tuple(data["globals"])==GLOBALS and tuple(data["contracts"])==CONTRACTS,"manifest axes")
    need(len(rows)==1551 and len({r["key"] for r in rows})==1551,"manifest total or duplicate keys")
    want_counts={"O":1035,"Q":225,"DST":36,"SEED":99,"NEG":119,"QUANT":36,"POOL":1}
    actual_counts=Counter("QUANT" if r["scenario"].startswith("QUANT_") else "Q" if r["scenario"].startswith("Q0") else next((p for p in ("O","DST","SEED","NEG","POOL") if r["scenario"].startswith(p)),"UNKNOWN") for r in rows)
    need(data["counts"]==want_counts and actual_counts==want_counts,"manifest count")
    groups=Counter()
    core=[("O01",T0,P0,"OK",P0),("O02",T0,N,"OK",N),("O03",T0,T0,"OK",T0),
          ("O04",T0,"2026-12-31T17:29:59.999999Z","WINDOW",N),
          ("O05",T0,"2026-12-31T17:59:59.999999Z","OK","2026-12-31T17:59:59.999999Z"),
          ("O06",T0,D0,"WINDOW",N),("O07",T0,"2026-12-31T18:00:00.000001Z","WINDOW",N),
          ("O08",T0,P0,"OK",P0),("O09","2026-12-31T15:50:00Z","2026-12-31T15:59:59.999999Z","OK","2026-12-31T15:59:59.999999Z"),
          ("O10","2026-12-31T15:50:00Z","2026-12-31T16:00:00Z","OK","2026-12-31T16:00:00Z"),
          ("O11","2026-07-01T17:30:00Z","2026-07-01T17:45:00Z","OK","2026-07-01T17:45:00Z")]
    by={x[0]:x[1:] for x in core}
    for r in rows:
        need(r["j"] in JVM and r["g"] in GLOBALS and r["s"] in CONTRACTS,"invalid axes")
        need(r["id"]==f'j{JVM.index(r["j"])}g{GLOBALS.index(r["g"])}-{r["s"]}-{r["scenario"]}' and r["key"]==r["id"]+"-"+r["stage"],"invalid key")
        if r["scenario"].startswith("O"):
            c,p,o,paid=by[r["scenario"]]
            need(r["zone"]=="Asia/Shanghai" and r["c"]==c,"core input")
            if r["stage"]=="C":want=("CREATE",N,N,"OK")
            elif r["stage"]=="F":want=("NOP" if r["scenario"]=="O02" else "PAY",p,paid,o)
            else:
                need(r["stage"]=="R" and r["scenario"]=="O08","extra core stage")
                want=("PAY","2026-12-31T17:46:00Z",P0,"DUPLICATE")
            need(tuple(r[k] for k in ("action","p","paid","outcome"))==want,"core input differs")
            groups[r["j"],r["g"],r["s"]]+=1
    need(len(groups)==45 and set(groups.values())=={23},"core coverage")
    need(Counter(r["outcome"] for r in rows if r["scenario"].startswith("O"))=={"OK":855,"WINDOW":135,"DUPLICATE":45},"core outcomes")
    need(sum(r["outcome"]=="PRECISION" for r in rows)==135,"precision coverage")
    need(sum(r.get("seed",False) for r in rows)==99 and sum(bool(r.get("quant")) for r in rows)==36,"special coverage")
    need(sum(r.get("negative",False) and r["action"]!="BAD_NULL" for r in rows)==60,"negative difference key count")
    need(sum(r["action"]=="BAD_NULL" for r in rows)==1,"NULL control")
    need(sum(r["scenario"]=="NEG10" and r["stage"]=="F" for r in rows)==45,"all-wrong control count")
    for r in rows:
        if r.get("quant"):
            need(r["action"] in ("QUANT_ROUND","QUANT_TRUNC") and us(r["quant"])%1000000==(0 if r["action"]=="QUANT_ROUND" else 999999),"quant expected")
        elif not r.get("missing"):
            expected(r);expected_app(r)
    return data
def wire(rows):
    return "".join("\t".join(r[k] for k in ("key","s","id","action","c","p","zone"))+"\n" for r in rows)
def batches(data):
    for g in GLOBALS:
        for j in JVM:
            selected=[r for r in data["rows"] if r["j"]==j and r["g"]==g]
            for stage in ("C","F","R","S","X"):
                normal=[r for r in selected if r["stage"]==stage and not r.get("badConfig") and r["action"]!="RECOVER"]
                if normal:yield j,g,"K3",normal
            for r in selected:
                if r.get("badConfig") or r["action"]=="RECOVER":yield j,g,"BAD" if r.get("badConfig") else "K3",[r]
