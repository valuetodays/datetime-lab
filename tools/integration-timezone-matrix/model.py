"""EXP-14 independent oracle. Standard library only; never reads Java or DB results."""
from __future__ import annotations
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import hashlib
import json
import re

HERE = Path(__file__).resolve().parent
UTC = timezone.utc
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
J = ("UTC", "Asia/Shanghai", "America/New_York", "Europe/London", "Asia/Kolkata")
G = ("+00:00", "+08:00", "-05:00")
S = ("ts", "dt", "us")
ZONE = "Asia/Shanghai"
T0 = 1798738200123456
P0 = 1798739100654321
E0 = 1798740000123456
SHIFT = 18000000000
ORDERS = tuple(f"O{i:02}" for i in range(1, 7))
PAY = dict(zip(ORDERS, (
    "2027-01-01T01:30:00.123456+08:00",
    "2026-12-31T17:45:00.654321Z",
    "2026-12-31T12:45:00.654321-05:00",
    "2026-12-31T18:00:00.123455Z",
    None,
    "2026-12-31T18:00:00.123456Z",
)))
ASOF = (E0 - 1, E0, E0 + 1)
FIELDS = ("created", "paid", "settlement", "expired")
PERIODS = (
    ("day", "2026-12-31"), ("day", "2027-01-01"), ("day", "2027-01-02"),
    ("month", "2026-12"), ("month", "2027-01"),
    ("year", "2026"), ("year", "2027"),
)
RANGES = (
    ("Q01", "created", T0, T0+1), ("Q02", "created", T0-1, T0),
    ("Q03", "paid", T0, E0), ("Q04", "paid", T0, P0),
    ("Q05", "paid", P0, E0), ("Q06", "paid", P0, P0+1),
    ("Q07", "paid", E0-1, E0), ("Q08", "paid", E0, E0+1),
    ("Q09", "paid", P0, P0), ("Q10", "expired", E0, E0+1),
    ("Q11", "settlement", "2027-01-01", "2027-01-02"),
)

def need(condition, message):
    if not condition:
        raise ValueError(message)

def micros(value):
    need(isinstance(value, datetime) and value.tzinfo is not None
         and value.utcoffset() is not None, "aware datetime required")
    delta = value.astimezone(UTC) - EPOCH
    return (delta.days*86400+delta.seconds)*1000000+delta.microseconds

def parse(value):
    return micros(datetime.fromisoformat(value))

def instant(value):
    need(type(value) is int, "integer micros required")
    return EPOCH + timedelta(microseconds=value)

def iso(value):
    return instant(value).isoformat(timespec="microseconds").replace("+00:00", "Z")

def settlement(paid):
    return None if paid is None else instant(paid).astimezone(ZoneInfo(ZONE)).date().isoformat()

def order(order_id, final=True):
    need(order_id in ORDERS, "unknown logical order")
    paid = parse(PAY[order_id]) if final and PAY[order_id] is not None else None
    if paid is not None and not T0 <= paid < E0:
        paid = None
    return dict(orderId=order_id, created=T0, expired=E0, paid=paid,
                settlement=settlement(paid), zone=ZONE)

def cohort():
    return [order(o) for o in ORDERS]

def wrong_order():
    return dict(orderId="N1", created=T0+SHIFT, expired=E0+SHIFT,
                paid=P0+SHIFT, settlement=settlement(P0), zone=ZONE)

def expiry(row, now):
    need(type(now) is int, "integer now required")
    return row["paid"] is None and now >= row["expired"]

def physical(row, storage, session):
    if row is None:
        return None
    need(storage in S and session in G[:2], "CLI contract")
    tz = timezone(timedelta(hours=8)) if storage == "ts" and session == "+08:00" else UTC
    def value(n):
        if n is None:
            return None
        if storage == "us":
            return n
        return instant(n).astimezone(tz).strftime("%Y-%m-%d %H:%M:%S.%f")
    result = dict(orderId=row["orderId"], created=value(row["created"]),
                  expired=value(row["expired"]), paid=value(row["paid"]),
                  settlement=row["settlement"], zone=row["zone"])
    if storage == "ts":
        result["epochMicros"] = [row[k] for k in ("created","expired","paid")]
    return result

def select(rows, field, start, end, inclusive_end=False):
    need(field in FIELDS and type(start) is type(end), "invalid range")
    need(type(start) is (str if field == "settlement" else int), "invalid boundary type")
    if field == "settlement":
        need(all(date.fromisoformat(x).isoformat()==x for x in (start,end)), "invalid date")
    need(start <= end, "reversed range")
    result = sorted(row["orderId"] for row in rows if row[field] is not None
                    and start <= row[field] and (row[field] <= end if inclusive_end else row[field] < end))
    return dict(start=start, end=end, members=result, count=len(result))

def next_month(d):
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)

def dates(kind, label):
    if kind == "day":
        start = date.fromisoformat(label)
        end = start + timedelta(days=1)
    elif kind == "month":
        start = date.fromisoformat(label+"-01")
        end = next_month(start)
    elif kind == "year":
        start = date.fromisoformat(label+"-01-01")
        end = date(start.year+1,1,1)
    else:
        raise ValueError("invalid period")
    return start, end

def bounds(field, kind, label, zone=ZONE):
    start, end = dates(kind, label)
    if field == "settlement":
        return start.isoformat(),end.isoformat()
    z = ZoneInfo(zone)
    return tuple(micros(datetime.combine(d,datetime.min.time(),z)) for d in (start,end))

def children(kind, label):
    start,end=dates(kind,label)
    if kind=="day":
        return []
    out=[]
    while start < end:
        if kind=="month":
            out.append(("day",start.isoformat()))
            start+=timedelta(days=1)
        else:
            out.append(("month",start.isoformat()[:7]))
            start=next_month(start)
    return out

def report(rows, field, kind, label, zone=ZONE):
    return select(rows,field,*bounds(field,kind,label,zone))

def scope(run_id, group):
    need(re.fullmatch(r"[A-Za-z0-9-]{1,64}",run_id) is not None,"invalid run ID")
    need(re.fullmatch(r"(?:J[0-4]G[0-2]|J0G0-NEG)-(?:ts|dt|us)",group) is not None,"invalid group")
    return "EXP14-"+run_id+"-"+group+"-"

def physical_id(run_id, group, logical):
    need(logical in (*ORDERS,"N1"),"invalid logical ID")
    need((logical=="N1")==("-NEG-" in group),"wrong cohort")
    return scope(run_id,group)+logical

def logical_id(run_id,group,value):
    prefix=scope(run_id,group)
    need(value.startswith(prefix),"wrong cohort ID")
    logical=value[len(prefix):]
    need(physical_id(run_id,group,logical)==value,"wrong logical ID")
    return logical

def http_request(run_id, action):
    group,storage,o=action["group"],action["storage"],action["order"]
    oid=physical_id(run_id,group,o)
    base="/api/exp12/"+storage+"/orders"
    kind=action["operation"]
    if kind=="create":
        return "POST",base,{"orderId":oid}
    if kind=="pay":
        return "POST",base+"/"+oid+"/payment",{"paidAt":PAY[o]}
    need(kind=="get","HTTP operation")
    return "GET",base+"/"+oid,None

def http_expected(run_id, action):
    status,body=action["expected"]["status"],dict(action["expected"]["body"])
    if "orderId" in body:
        body["orderId"]=physical_id(run_id,action["group"],body["orderId"])
    return status,body

def response(row):
    return dict(orderId=row["orderId"],createdAt=iso(row["created"]),
                expiredAt=iso(row["expired"]),paidAt=None if row["paid"] is None else iso(row["paid"]),
                settlementDate=row["settlement"],businessTimeZone=row["zone"])

def wire(run_id, action):
    need(action["op"]=="reader","not a Reader action")
    args=list(action["args"])
    if action["operation"]=="wrong-default-day":
        args[0]=physical_id(run_id,action["group"],args[0])
    return "\t".join([action["key"],action["operation"],action["storage"],scope(run_id,action["group"]),*args])

def action(group, key, op, operation, expected, **extra):
    storage=group.rsplit("-",1)[-1]
    return dict(key=group+"/"+key, group=group, storage=storage,
                op=op,operation=operation,expected=expected,**extra)

def http(group,o,phase):
    final=phase=="final"
    kind="get" if phase in ("unpaid","final") else phase
    row=order(o,final)
    if kind=="create":
        status,body,sql,tx=201,dict(orderId=o,status="CREATED"),["INSERT"],"COMMIT"
    elif kind=="pay":
        if o=="O06":
            status,body,sql,tx=400,dict(code="INVALID_ARGUMENT",message="Payment must be within the order validity window"),["SELECT"],"ROLLBACK"
        else:
            status,body,sql,tx=200,dict(orderId=o,status="PAID"),["SELECT","UPDATE"],"COMMIT"
    else:
        status,body,sql,tx=200,response(row),["SELECT"],"COMMIT"
    return action(group,f"HTTP/{o}/{phase}","http",kind,dict(status=status,body=body,sql=sql,transaction=tx),
                  order=o,checkpoint=phase,role="HTTP")

def cli(group,o,phase,row,session):
    return action(group,f"CLI/{o}/{phase}/{session}","cli","observe",physical(row,group.rsplit("-",1)[-1],session),
                  order=o,checkpoint=phase,session=session,role="CLI")

def reader(group,key,operation,args,expected,category):
    return action(group,key,"reader",operation,expected,args=list(args),category=category,role="READER")

def range_action(group,key,field,start,end,rows,category="range",operation="range"):
    args=[field,start,end] if field=="settlement" else [field,iso(start),iso(end)]
    if operation=="wrong-between":
        args=args[1:]
    return reader(group,key,operation,args,dict(field=field,**select(rows,field,start,end,operation=="wrong-between")),category)

def period_action(group,key,field,kind,label,rows,category,zone=ZONE):
    return reader(group,key,"period",[field,kind,label],
                  dict(field=field,kind=kind,label=label,zone="DATE" if field=="settlement" else zone,
                       **report(rows,field,kind,label,zone)),category)

def snapshot(group,rows,category="snapshot"):
    return reader(group,"SNAPSHOT","snapshot",map(iso,ASOF),
                  dict(rows=rows,expiry=[dict(orderId=r["orderId"],at=t,expired=expiry(r,t)) for r in rows for t in ASOF]),category)

def positive(group):
    events=[]
    for o in ORDERS:
        events += [cli(group,o,"initial",None,"+00:00"),http(group,o,"create")]
        events += [cli(group,o,"created",order(o,False),session) for session in G[:2]]
        events += [http(group,o,"unpaid")]
    for o in ORDERS:
        if PAY[o] is not None:
            events += [http(group,o,"pay")]
            events += [cli(group,o,"after-pay",order(o),session) for session in G[:2]]
        events += [http(group,o,"final")]
        events += [cli(group,o,"final",order(o),session) for session in G[:2]]
    rows=cohort()
    events.append(snapshot(group,rows))
    events += [range_action(group,key,field,start,end,rows) for key,field,start,end in RANGES]
    for kind,label in PERIODS:
        for field in FIELDS:
            prefix=f"REPORT/{kind}/{label}/{field}"
            events.append(period_action(group,prefix+"/total",field,kind,label,rows,"total"))
            for child_kind,child_label in children(kind,label):
                events.append(period_action(group,prefix+"/bucket/"+child_label,field,child_kind,child_label,rows,"bucket"))
    return events

def negative(j,g,groups):
    events=[]
    rows=cohort()
    if g==0:
        group=f"J{j}G0-ts"
        wrong=instant(P0).astimezone(ZoneInfo(J[j])).date().isoformat()
        events.append(reader(group,"NEG01","wrong-default-day",["O02"],
                    dict(field="paid",wrongDate=wrong,jvm=J[j],**report(rows,"paid","day",wrong)),"negative"))
    if (j,g)!=(0,0):
        return events
    group="J0G0-NEG-ts"
    wrong=[wrong_order()]
    events += [cli(group,"N1","initial",None,"+00:00"),
               action(group,"NEG02/WRITE","negative-writer","write",
                      dict(row=wrong[0],driver="UTC",session="-05:00",guard="EXP13_SESSION_CONTRACT",
                           sqlState="08004",binds=[T0,E0,P0],transaction="COMMIT"),order="N1",role="NEGATIVE_WRITER")]
    events += [cli(group,"N1","wrong",wrong[0],session) for session in G[:2]]
    events += [snapshot(group,wrong,"negative"),
               range_action(group,"NEG02/ORIGINAL","paid",P0,P0+1,wrong,"negative"),
               range_action(group,"NEG02/SHIFTED","paid",P0+SHIFT,P0+SHIFT+1,wrong,"negative"),
               period_action(group,"NEG02/DAY","paid","day","2027-01-01",wrong,"negative")]
    for group in groups:
        for field in ("created","paid","expired"):
            events.append(reader(group,"NEG03/"+field,"wrong-utc-day",[field,"2027-01-01"],
                                 dict(field=field,zone="UTC",**report(rows,field,"day","2027-01-01","UTC")),"negative"))
        for i,(start,end) in enumerate(((T0,P0),(P0,E0)),1):
            events.append(range_action(group,f"NEG04/{i}","paid",start,end,rows,"negative","wrong-between"))
    return events

PASS="PASS"
FAIL="FAIL"
NE="NOT_EVALUATED"
def faults():
    target="J0G0-ts/HTTP/O02/final"
    return [
        dict(id="FI-01",target=target,mutation="delete_http",diagnostic="MISSING_KEY",hits=1,dimensions=[FAIL,NE,NE,FAIL]),
        dict(id="FI-02",target=target,mutation="duplicate_http",diagnostic="DUPLICATE_KEY",hits=1,dimensions=[FAIL,NE,NE,FAIL]),
        dict(id="FI-03",target="J0G0/HTTP/ENV",mutation="wrong_jvm",diagnostic="ENVIRONMENT_MISMATCH",hits=1,dimensions=[FAIL,NE,NE,FAIL]),
        dict(id="FI-04",target=target,mutation="paid_plus_1us",diagnostic="WRONG_VALUE",hits=1,dimensions=[PASS,FAIL,FAIL,PASS]),
        dict(id="FI-05",target="*/HTTP/O02/final",mutation="paid_plus_1us_all_groups",diagnostic="WRONG_VALUE",hits=45,dimensions=[PASS,FAIL,PASS,PASS]),
        dict(id="FI-06",target="J0G0-ts/Q06",mutation="O03_to_O04",diagnostic="WRONG_MEMBER",hits=1,dimensions=[PASS,FAIL,FAIL,PASS]),
        dict(id="FI-07",target="J0G0-ts/REPORT/month/2027-01/paid/bucket/2027-01-01",mutation="wrong_count",diagnostic="WRONG_BUCKET",hits=1,dimensions=[PASS,FAIL,FAIL,PASS]),
        dict(id="FI-08",target=target,mutation="wrong_session",diagnostic="SESSION_CONTRACT",hits=1,dimensions=[PASS,PASS,PASS,FAIL]),
        dict(id="FI-09",target="RPT-13",mutation="wrong_historical_head",diagnostic="HISTORICAL_REFERENCE",hits=1,dimensions=[PASS,PASS,PASS,FAIL]),
        dict(id="FI-10",target="sealed_nonsemantic_file",mutation="append_whitespace_without_reseal",diagnostic="HASH_MISMATCH",hits=1,dimensions=[NE,NE,NE,FAIL]),
    ]

def counts(events):
    c=Counter(e["op"] for e in events)
    pos=[e for e in events if "-NEG-" not in e["group"] and e.get("category")!="negative"]
    h=[e for e in pos if e["op"]=="http"]
    r=[e for e in pos if e["op"]=="reader"]
    return dict(actions=len(events),http=len(h),created=sum(e["operation"]=="create" for e in h),
                paid=sum(e["operation"]=="pay" and e["expected"]["status"]==200 for e in h),
                rejected=sum(e["expected"]["status"]==400 for e in h),
                cli=c["cli"],reader=c["reader"],negativeWriter=c["negative-writer"],
                positiveReader=len(r),expiry=sum(len(e["expected"]["expiry"]) for e in r if e["category"]=="snapshot"),
                ranges=sum(e["category"]=="range" for e in r),
                totals=sum(e["category"]=="total" for e in r),buckets=sum(e["category"]=="bucket" for e in r),
                negativeReader=c["reader"]-len(r),httpBusinessSql=sum(len(e["expected"]["sql"]) for e in h),
                readerSelects=sum(1 if e["operation"]=="snapshot" else 3 if e["operation"]=="wrong-default-day" else 2 for e in events if e["op"]=="reader"))

def manifest(mode="matrix"):
    need(mode in ("matrix","pilot"),"unsupported mode")
    envs=[]
    for j,jvm in enumerate(J):
        for g,global_ in enumerate(G):
            if mode=="pilot" and (j,g)!=(0,0):
                continue
            eid=f"J{j}G{g}"
            groups=[eid+"-"+s for s in S]
            per=[e for group in groups for e in positive(group)]
            neg=negative(j,g,groups)
            # HTTP and CLI first, then isolated writer, then one independent Reader batch.
            http_cli=[e for e in per if e["op"]!="reader"]
            neg_nonreader=[e for e in neg if e["op"]!="reader"]
            read=[e for e in per+neg if e["op"]=="reader"]
            envs.append(dict(id=eid,jvm=jvm,globalZone=global_,groups=groups,
                             roles=["HTTP"]+(["NEGATIVE_WRITER"] if neg_nonreader else [])+["READER"],
                             events=http_cli+neg_nonreader+read))
    events=[e for env in envs for e in env["events"]]
    need(len({e["key"] for e in events})==len(events),"duplicate action key")
    fi=faults()
    if mode=="pilot":
        fi=[dict(x,hits=3,target="J0G0-*/HTTP/O02/final") if x["id"]=="FI-05" else x for x in fi]
    result=dict(schemaVersion=1,experiment="EXP-14",mode=mode,status="CANDIDATE_NOT_FROZEN",
                scope=[f"B{i}" for i in range(43,50)],fixed=dict(T0=T0,P0=P0,E0=E0,asOf=ASOF,zone=ZONE,
                validityMicros=1800000000,paymentInputs=PAY),environments=envs,counts=counts(events),
                negativeCoverage=12 if mode=="matrix" else 8,faults=fi,
                cleanup=dict(requireOwnedResources=True,restoreGlobal=True,retainFailureEvidence=True),
                evidence=dict(requiresActualSession=True,requiresIndependentCli=True,requiresInputHashes=True,
                              requiresHistoricalIndex=True,requiresOfflineReplay=True))
    return result

def canonical(data):
    return (json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf-8")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load_candidate(path,mode):
    raw=Path(path).read_bytes()
    need(raw==canonical(manifest(mode)),"candidate differs from independent model")
    return json.loads(raw),sha(raw)
