"""EXP-11 independent, deterministic design model. No database/application dependencies."""
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo, TZPATH
import calendar
import json

JVM = ("UTC", "Asia/Shanghai", "America/New_York", "Europe/London", "Asia/Kolkata")
GLOBALS = ("+00:00", "+08:00", "-05:00")
CONTRACTS = ("ts", "dt", "us")
SHORT = dict(zip(JVM, ("UTC", "Shanghai", "NY", "London", "Kolkata")))
UTC = timezone.utc
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
US = timedelta(microseconds=1)
VALIDITY = timedelta(minutes=30)
T0 = datetime.fromisoformat("2026-12-31T17:30:00+00:00")
FIELDS = ("created", "paid", "expired", "settlement")
BASE_DAYS = ("2027-01-01", "2026-12-31", "2027-01-02", "2026-02-28",
             "2028-02-28", "2028-02-29", "2028-03-01", "2026-07-01")
BASE_MONTHS = ("2026-02", "2027-01", "2027-04", "2028-02", "2026-03", "2026-11", "2026-10")
BASE_YEARS = ("2026", "2027", "2028")
DST = {
    "America/New_York": {
        "2026-03-08": ("2026-03-08T05:00:00Z", "2026-03-09T04:00:00Z", 23, -18000, -14400),
        "2026-11-01": ("2026-11-01T04:00:00Z", "2026-11-02T05:00:00Z", 25, -14400, -18000)},
    "Europe/London": {
        "2026-03-29": ("2026-03-29T00:00:00Z", "2026-03-29T23:00:00Z", 23, 0, 3600),
        "2026-10-25": ("2026-10-24T23:00:00Z", "2026-10-26T00:00:00Z", 25, 3600, 0)}
}
DST_EVENTS = {
    "America/New_York": (
        ("gap-before", "2026-03-08T06:59:59.999999Z", "2026-03-08T01:59:59.999999", -18000),
        ("gap-after", "2026-03-08T07:00:00Z", "2026-03-08T03:00:00.000000", -14400),
        ("fold-a", "2026-11-01T05:30:00Z", "2026-11-01T01:30:00.000000", -14400),
        ("fold-b", "2026-11-01T06:30:00Z", "2026-11-01T01:30:00.000000", -18000)),
    "Europe/London": (
        ("gap-before", "2026-03-29T00:59:59.999999Z", "2026-03-29T00:59:59.999999", 0),
        ("gap-after", "2026-03-29T01:00:00Z", "2026-03-29T02:00:00.000000", 3600),
        ("fold-a", "2026-10-25T00:30:00Z", "2026-10-25T01:30:00.000000", 3600),
        ("fold-b", "2026-10-25T01:30:00Z", "2026-10-25T01:30:00.000000", 0))
}
def need(ok, message):
    if not ok:
        raise ValueError(message)

def instant(s):
    need(s.endswith("Z"), "explicit UTC required")
    frac = s.partition(".")[2].removesuffix("Z")
    need(not frac or (frac.isdigit() and len(frac) <= 6), "microsecond input required")
    return datetime.fromisoformat(s[:-1] + "+00:00")

def iso(t):
    return t.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")

def micros(t):
    d = t - EPOCH
    return (d.days * 86400 + d.seconds) * 1000000 + d.microseconds

def from_us(n):
    return EPOCH + timedelta(microseconds=n)

def ceil_us(nanos):
    n = -(-nanos // 1000)
    need(-(2**63) <= n < 2**63, "epoch micros overflow")
    return n

def month_next(d):
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)

def date_range(kind, label):
    if kind == "day":
        d = date.fromisoformat(label)
        return d, d + timedelta(days=1)
    if kind == "month":
        d = date.fromisoformat(label + "-01")
        return d, month_next(d)
    need(kind == "year", "period kind")
    d = date(int(label), 1, 1)
    return d, date(d.year + 1, 1, 1)

def start(d, z):
    return datetime.combine(d, time.min, ZoneInfo(z)).astimezone(UTC)

def bounds(kind, label, z):
    d, e = date_range(kind, label)
    return start(d, z), start(e, z)

def buckets(kind, label):
    d, e = date_range(kind, label)
    if kind == "month":
        return [("day", (d + timedelta(days=i)).isoformat()) for i in range((e-d).days)]
    if kind == "year":
        return [("month", f"{d.year:04d}-{m:02d}") for m in range(1, 13)]
    return []

def periods(z):
    days = set(BASE_DAYS)
    for v in DST.get(z, {}):
        d = date.fromisoformat(v)
        days.update((d+timedelta(days=i)).isoformat() for i in (-1, 0, 1))
    return sorted([("day", d) for d in days]+[("month", m) for m in BASE_MONTHS]+[("year", y) for y in BASE_YEARS])

def order(id, z, c, p=None):
    e = c+VALIDITY
    need(p is None or c <= p < e, "invalid payment window "+id)
    return dict(id=id, zone=z, created=micros(c), expired=micros(e),
                paid=None if p is None else micros(p),
                settlement=None if p is None else p.astimezone(ZoneInfo(z)).date().isoformat())

def at(id, z, t, field):
    if field == "created":
        return order(id,z,t,t+timedelta(minutes=10))
    if field == "paid":
        return order(id,z,t-timedelta(minutes=10),t)
    need(field == "expired", "field")
    return order(id,z,t-VALIDITY)

def data_sets():
    out = {}
    z = "Asia/Shanghai"
    s,e = instant("2027-01-01T00:00:00Z"),instant("2027-01-02T00:00:00Z")
    pts = [s-US,s,s+US,e-US,e,e+US]
    for f, short in (("created","C"),("paid","P"),("expired","E")):
        prefix = "R-"+short+"-"
        rows = [at(prefix+str(i),z,t,f) for i,t in enumerate(pts)]
        rows += [at(prefix+"MID-"+x,z,s+timedelta(hours=12),f) for x in ("A","B")]
        # RANGE-E specifically has paid=created+10min; CAL-E remains unpaid.
        if f == "expired":
            rows = [order(r["id"],z,from_us(r["created"]),from_us(r["created"])+timedelta(minutes=10)) for r in rows]
        if f == "paid":
            rows.append(order(prefix+"NULL",z,s+timedelta(hours=12)))
        out["RANGE-"+short] = rows
    for z in JVM:
        points=set()
        for kind,label in periods(z):
            a,b=bounds(kind,label,z)
            points.add(micros(a)+(micros(b)-micros(a))//2)
            for k,l in [(kind,label)]+buckets(kind,label):
                for t in bounds(k,l,z):
                    points.update(micros(t)+i for i in (-1,0,1))
        rows=[]
        for i,t in enumerate(sorted(points)):
            for f,short in (("created","C"),("paid","P"),("expired","E")):
                rows.append(at(f"{short}-{i:05d}",z,from_us(t),f))
        for id in ("O-CROSS","O-CROSS2"):
            rows.append(order(id,z,T0,T0+timedelta(minutes=15)))
        midnight=start(date(2027,1,1),z)
        for i,p in enumerate((midnight,midnight-US)):
            rows.append(order("O-MID-"+str(i),z,midnight-timedelta(minutes=10),p))
        for name,t,_,_ in DST_EVENTS.get(z,()):
            rows.append(at("DST-"+name,z,instant(t),"paid"))
        out["CAL-"+SHORT[z]]=rows
        rows=[]
        for day,ids in ((1,("SP-01-A","SP-01-B")),(3,("SP-03",)),(5,("SP-05",))):
            t=start(date(2027,1,day),z)+timedelta(hours=12)
            rows += [at(id,z,t,"paid") for id in ids]
        rows.append(order("SP-02-U",z,start(date(2027,1,2),z)+timedelta(hours=12)))
        out["SPARSE-"+SHORT[z]]=rows
    out["MIX"]=[order("M-"+SHORT[z],z,T0,T0+timedelta(minutes=15)) for z in JVM]
    out["MIX"].append(order("M-U","Asia/Shanghai",T0))
    out["SAMECOUNT"]=[at(id,"Asia/Shanghai",instant(t),"paid") for id,t in zip("ABCD",(
        "2026-12-31T16:00:00Z","2027-01-01T00:00:00Z","2027-01-01T08:00:00Z","2027-01-01T20:00:00Z"))]
    out["PREC"]=[at("P"+str(i+1),"Asia/Shanghai",instant("2027-01-01T12:00:00."+f"{456+i+123000:06d}"+"Z"),"paid") for i in range(3)]
    out["PREC"] += [at("MID-"+str(i),"Asia/Shanghai",instant(t),"paid") for i,t in enumerate(("2027-01-01T23:59:59.999999Z","2027-01-02T00:00:00Z","2027-01-02T00:00:00.000001Z","2027-01-02T00:00:00.000002Z"))]
    c=instant("2026-12-31T15:50:00Z")
    out["APP"]=[order("APP-T0","Asia/Shanghai",T0,T0+timedelta(minutes=15)),
                order("APP-U","Asia/Shanghai",T0),
                order("APP-O09","Asia/Shanghai",c,instant("2026-12-31T15:59:59.999999Z")),
                order("APP-O10","Asia/Shanghai",c,instant("2026-12-31T16:00:00Z"))]
    for name, rows in out.items():
        need(len({r["id"] for r in rows})==len(rows),"duplicate seed "+name)
    return out

def members(rows, field, a, b, zone_filter=None):
    need(field in FIELDS and a <= b, "invalid predicate")
    return sorted(r["id"] for r in rows if (zone_filter is None or r["zone"]==zone_filter)
                  and r[field] is not None and a <= r[field] < b)

def label_members(rows, field, kind, label, z, zone_filter=None):
    d,e=date_range(kind,label)
    def local(r):
        return date.fromisoformat(r[field]) if field=="settlement" else from_us(r[field]).astimezone(ZoneInfo(z)).date()
    return sorted(r["id"] for r in rows if (zone_filter is None or r["zone"]==zone_filter)
                  and r[field] is not None and d <= local(r) < e)

def logical_queries(seeds):
    qs={}
    def add(dataset,field,kind,label,z,a,b,filter_=None):
        key="/".join((dataset,field,kind,label,SHORT[z] if z else "-",SHORT[filter_] if filter_ else "-"))
        if key in qs:
            return qs[key]
        ids=members(seeds[dataset],field,a,b,filter_)
        if kind!="instant":
            need(ids==label_members(seeds[dataset],field,kind,label,z,filter_),"independent calendar disagreement "+key)
        q=dict(key=key,dataset=dataset,field=field,kind=kind,label=label,zone=z,zoneFilter=filter_,
               start=a if field=="settlement" else iso(from_us(a)),end=b if field=="settlement" else iso(from_us(b)),
               members=ids,count=len(ids))
        qs[key]=q
        return q
    def period(dataset,field,kind,label,z,filter_=None,expand=True):
        if field=="settlement":
            a,b=(x.isoformat() for x in date_range(kind,label))
            z=None
        else:
            a,b=map(micros,bounds(kind,label,z))
        q=add(dataset,field,kind,label,z,a,b,filter_)
        if expand:q["report"]=True
        children=[period(dataset,field,k,l,z,filter_,False) for k,l in buckets(kind,label)] if expand else []
        if children:
            allids=sorted(i for c in children for i in c["members"])
            need(allids==q["members"] and len(set(allids))==len(allids),"bucket partition "+q["key"])
            q["buckets"]=[c["key"] for c in children]
        return q
    s,e=map(instant,("2027-01-01T00:00:00Z","2027-01-02T00:00:00Z"))
    m=s+timedelta(hours=12)
    ranges=[("main",s,e),("first",s,s+US),("last",e-US,e),("same",m,m+US),("empty",s,s),
            ("none",instant("2030-01-01T00:00:00Z"),instant("2030-01-02T00:00:00Z"))]
    for dataset in ("RANGE-C","RANGE-P","RANGE-E"):
        for f in FIELDS[:3]:
            for label,a,b in ranges:
                add(dataset,f,"instant",label,None,micros(a),micros(b))
    for z in JVM:
        for dataset, ps in (("CAL-"+SHORT[z],periods(z)+[("day","2030-06-01"),("month","2030-06"),("year","2030")]),
                            ("SPARSE-"+SHORT[z],[("day","2027-01-04"),("month","2027-01"),("year","2027"),
                                                ("day","2030-06-01"),("month","2030-06"),("year","2030")])):
            for kind,label in ps:
                for f in ("created","paid","settlement"):
                    period(dataset,f,kind,label,z)
        for name,t,_,_ in DST_EVENTS.get(z,()):
            v=instant(t)
            add("CAL-"+SHORT[z],"paid","instant","dst-"+name,None,micros(v),micros(v+US))["offsetZone"]=z
        for kind,labels in (("day",("2026-12-31","2027-01-01")),("month",("2026-12","2027-01")),("year",("2026","2027"))):
            for label in labels:
                for f in ("created","paid"):
                    period("MIX",f,kind,label,z)
                period("MIX","settlement",kind,label,None)
                period("MIX","paid",kind,label,z,z)
                period("MIX","settlement",kind,label,None,z)
    for f in ("paid","settlement"):
        period("SAMECOUNT",f,"day","2027-01-01","Asia/Shanghai")
    period("SAMECOUNT","paid","day","2027-01-01","UTC")
    for d in ("2026-12-31","2027-01-01"):
        for f in ("created","paid","settlement"):
            period("APP",f,"day",d,"Asia/Shanghai")
    return [qs[k] for k in sorted(qs)]

def assert_anchors():
    for z, ds in DST.items():
        for label,(a,b,h,off_a,off_b) in ds.items():
            x,y=bounds("day",label,z)
            need((x,y)==(instant(a),instant(b)) and y-x==timedelta(hours=h),"DST day "+z+label)
            need((int(x.astimezone(ZoneInfo(z)).utcoffset().total_seconds()),int(y.astimezone(ZoneInfo(z)).utcoffset().total_seconds()))==(off_a,off_b),"DST offsets")
        for name,t,local,offset in DST_EVENTS[z]:
            v=instant(t).astimezone(ZoneInfo(z))
            need(v.replace(tzinfo=None).isoformat(timespec="microseconds")==local and v.utcoffset()==timedelta(seconds=offset),"DST event "+name)
    expected=("2027-01-01T00:00:00Z","2026-12-31T16:00:00Z","2027-01-01T05:00:00Z","2027-01-01T00:00:00Z","2026-12-31T18:30:00Z")
    for z,s in zip(JVM,expected):
        a,b=bounds("day","2027-01-01",z)
        need(a==instant(s) and b-a==timedelta(days=1),"baseline day "+z)

def manifest():
    assert_anchors()
    seeds=data_sets()
    queries=logical_queries(seeds)
    return {"schema":1,"experiment":"EXP-11","stage":"positive-design-slice",
            "axes":{"jvm":JVM,"global":GLOBALS,"storage":CONTRACTS,"business":JVM},
            "seeds":seeds,"queries":queries,
            "counts":{"datasets":len(seeds),"logicalSeeds":sum(map(len,seeds.values())),
                      "logicalQueries":len(queries),"physicalSeedRows":45*sum(map(len,seeds.values())),
                      "queryExecutionsPerReader":45*len(queries),
                      "queryKinds":dict(Counter(q["kind"] for q in queries))}}

def canonical(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")

def tz_evidence():
    result={}
    for z in JVM:
        p=next((Path(root)/z for root in TZPATH if (Path(root)/z).is_file()),None)
        need(p is not None,"missing TZif source "+z)
        result[z]={"path":str(p),"sha256":sha256(p.read_bytes()).hexdigest()}
    return result

def positive_slice(data):
    """Explicit representative slice, not all B36-B38 coverage or a frozen final manifest."""
    chosen=[]
    for q in data["queries"]:
        d=q["dataset"]
        if (d.startswith("RANGE-") or d=="SAMECOUNT"
                or (d=="MIX" and q["kind"]=="day")
                or (d=="SPARSE-Shanghai" and (
                    q["label"]=="2027" or q["label"].startswith("2027-")
                    or q["label"]=="2030" or q["label"].startswith("2030-")))
                or (d in ("CAL-NY","CAL-London") and (
                    q["label"].startswith("dst-") or
                    q["label"] in DST["America/New_York" if d=="CAL-NY" else "Europe/London"]))):
            chosen.append(q)
    keys={q["key"] for q in chosen}
    for q in chosen:
        need(set(q.get("buckets",[]))<=keys,"slice omits bucket "+q["key"])
    datasets={q["dataset"] for q in chosen}
    seeds={d:data["seeds"][d] for d in sorted(datasets)}
    return {"schema":1,"experiment":"EXP-11","stage":"positive-slice",
            "axes":{"jvm":["UTC"],"global":["+00:00"],"storage":list(CONTRACTS)},
            "seeds":seeds,"queries":chosen,
            "counts":{"datasets":len(seeds),"logicalSeeds":sum(map(len,seeds.values())),
                      "logicalQueries":len(chosen),"physicalSeedRows":3*sum(map(len,seeds.values())),
                      "queryExecutionsPerReader":3*len(chosen)}}

def positive_matrix(data):
    """Positive matrix plus explicit APP and precision supplements."""
    queries=data["queries"]
    seeds=data["seeds"]
    need({q["dataset"] for q in queries}<=set(seeds),"unseeded query")
    keys={q["key"] for q in queries}
    need(all(set(q.get("buckets",[]))<=keys for q in queries),"missing child")
    reports=[q for q in queries if q.get("report")]
    need(all(q["kind"]!="instant" for q in reports),"invalid report")
    return {"schema":2,"experiment":"EXP-11","stage":"positive-matrix-specials",
            "axes":{"jvm":list(JVM),"global":list(GLOBALS),"storage":list(CONTRACTS),"business":list(JVM)},
            "seeds":seeds,"queries":queries,
            "counts":{"environments":15,"storageCombinations":45,"businessCombinations":225,
                      "datasets":len(seeds),"logicalSeeds":sum(map(len,seeds.values())),
                      "logicalQueries":len(queries),"logicalReportsB":len(reports),
                      "physicalSeedRows":45*sum(map(len,seeds.values())),
                      "queryExecutionsPerReader":45*len(queries),
                      "reportExecutionsB":45*len(reports),"appWrites":45*len(seeds["APP"]),"precisionRejects":45*6,"precisionQueries":45*9}}
