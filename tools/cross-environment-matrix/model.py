"""Independent model, frozen ordered actions and integer-microsecond values. No Java imports."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import json
from collections import Counter
from zoneinfo import ZoneInfo
import hashlib
import re

HERE = Path(__file__).resolve().parent
UTC = timezone.utc
J = ("UTC", "Asia/Shanghai", "America/New_York", "Europe/London", "Asia/Kolkata")
G = ("+00:00", "+08:00", "-05:00")
S = ("ts", "dt", "us")
T0 = datetime.fromisoformat("2026-12-31T17:30:00.123456+00:00")
E0 = T0 + timedelta(minutes=30)
PAY_INPUT = "2027-01-01T01:45:00.654321+08:00"
P0 = datetime.fromisoformat(PAY_INPUT).astimezone(UTC)
ZONE = "Asia/Shanghai"
DATE = P0.astimezone(ZoneInfo(ZONE)).date().isoformat()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def micros(t):
    delta = t - datetime(1970, 1, 1, tzinfo=UTC)
    return (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds

def iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")

def oid(run_id, order):
    value = "EXP13-" + run_id + "-" + order
    need(re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value), "invalid order id")
    return value

def response(run_id, e):
    id_ = oid(run_id, e["order"])
    kind = e["expected"]
    if kind == "created":
        return 201, {"orderId":id_, "status":"CREATED"}
    if kind == "paid":
        return 200, {"orderId":id_, "status":"PAID"}
    if kind == "rejected":
        return 409, {"code":"EXP13_SESSION_CONTRACT","message":"actual JDBC Session violates the K3 contract"}
    if kind == "negative-written":
        return 200, {"orderId":id_,"status":"NEGATIVE_WRITTEN"}
    t,e0 = (T0 + timedelta(hours=5), E0 + timedelta(hours=5)) if kind == "wrong" else (T0,E0)
    return 200, {"orderId":id_, "createdAt":iso(t), "expiredAt":iso(e0),
                 "paidAt":iso(P0) if kind=="P" else None,
                 "settlementDate":DATE if kind=="P" else None, "businessTimeZone":ZONE}

def physical(run_id, e):
    kind = e["expected"]
    if kind == "absent":
        return None
    id_ = oid(run_id,e["order"])
    t,e0 = (T0+timedelta(hours=5), E0+timedelta(hours=5)) if kind=="wrong" else (T0,E0)
    times = [t,e0,P0 if kind=="P" else None]
    storage=e["storage"]
    zone=timezone(timedelta(hours=8)) if storage=="ts" and e["session"]=="+08:00" else UTC
    values = ["NULL" if x is None else str(micros(x)) if storage=="us" else x.astimezone(zone).strftime("%Y-%m-%d %H:%M:%S.%f") for x in times]
    row = [id_, *values, DATE if kind=="P" else "NULL", ZONE]
    if storage=="ts":
        row += ["NULL" if x is None else str(micros(x)) for x in times]
    return row

def business_sql(e):
    if e["expected"]=="rejected":
        return []
    return {"create":["INSERT"],"pay":["SELECT","UPDATE"],"get":["SELECT"],"negative-write":["INSERT"]}[e["action"]]

def request(run_id,e):
    id_ = oid(run_id,e["order"])
    if e["action"]=="negative-write":
        return "POST","/internal/exp13/negative-write",{"orderId":id_}
    path="/api/exp12/"+e["storage"]+"/orders"
    if e["action"]=="create":
        return "POST",path,{"orderId":id_}
    if e["action"]=="pay":
        return "POST",path+"/"+id_+"/payment",{"paidAt":PAY_INPUT}
    return "GET",path+"/"+id_,None

def cli_query(run_id,e):
    s=e["storage"]; session=e["session"]
    need(s in S and session in G[:2],"invalid CLI contract")
    fields="order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone"
    if s=="ts":
        fields += ",CAST(UNIX_TIMESTAMP(created_at)*1000000 AS SIGNED),CAST(UNIX_TIMESTAMP(expired_at)*1000000 AS SIGNED),CAST(UNIX_TIMESTAMP(paid_at)*1000000 AS SIGNED)"
    return ("SET SESSION time_zone='"+session+"';\n"
            "SELECT CONNECTION_ID(),@@server_uuid,@@session.time_zone,@@global.time_zone,@@system_time_zone;\n"
            "SELECT "+fields+" FROM exp12_order_"+s+" WHERE order_id='"+oid(run_id,e["order"])+"';")

def load_manifest():
    m=json.loads((HERE/"manifest.json").read_text())
    need(m["schemaVersion"]==1 and m["scope"]==["B41","B42"],"manifest version/scope")
    need(m["fixed"]==dict(created=iso(T0),expired=iso(E0),paid=iso(P0),paymentInput=PAY_INPUT,businessZone=ZONE,settlement=DATE),"fixed values")
    need([micros(x) for x in (T0,E0,P0)]==[1798738200123456,1798740000123456,1798739100654321],"fixed epoch anchors")
    need(micros(P0)-micros(T0)==900530865 and T0<=P0<E0,"payment range")
    expected={(j,g) for j in J for g in G}
    paths=m["paths"]
    need(len(paths)==15 and {tuple(p["A"]) for p in paths}=={tuple(p["B"]) for p in paths}==expected,"role coverage")
    need(all(p["A"][0]!=p["B"][0] and p["A"][1]!=p["B"][1] for p in paths),"cross environment path")
    need(len({(p["A"][0],p["B"][0]) for p in paths})==15 and len({(p["A"][1],p["B"][1]) for p in paths})==6,"pair coverage")
    events=m["events"]
    need(len(events)==len({e["key"] for e in events}),"duplicate action")
    groups={p["id"] for p in paths}|{"G02","NEG01"}
    need({e["group"] for e in events}==groups,"group coverage")
    for group in groups:
        v=[e for e in events if e["group"]==group]
        c=Counter(e["op"] for e in v)
        if group.startswith("X"):
            need((c["start"],c["stop"],c["http"],c["cli"])==(3,3,12,15),"G01 action counts "+group)
            need(sum(len(business_sql(e)) for e in v if e["op"]=="http")==15,"G01 SQL count")
        elif group=="G02":
            need((c["start"],c["stop"],c["http"],c["cli"],c["control"],c["closed"],c["native"])==(2,2,33,36,23,2,1),"G02 action counts")
            need(sum(len(business_sql(e)) for e in v if e["op"]=="http")==36,"G02 SQL count")
        else:
            need((c["start"],c["stop"],c["http"],c["cli"])==(2,2,2,3),"negative action counts")
    return m

def actions(mode):
    m=load_manifest()
    need(mode in ("pilot","matrix"),"unsupported mode")
    return [e for e in m["events"] if mode=="matrix" or e["group"] in m["pilotGroups"]]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def manifest_sha():
    return sha((HERE/"manifest.json").read_bytes())
