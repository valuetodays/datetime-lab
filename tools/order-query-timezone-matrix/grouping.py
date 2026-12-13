"""Independent SQL grouping path B. Database labels, not application boundaries."""
from collections import defaultdict
from datetime import date
from model import date_range,from_us,ZoneInfo,need
from evidence import COL

def quote(v):
    return "'"+v.replace("'","''")+"'"

def local_expression(storage,field,zone):
    col=COL[field]
    if field=="settlement":
        return col
    if storage=="us":
        # Integer quotient/remainder; works for negative values too. No double conversion.
        col=("TIMESTAMPADD(MICROSECOND, MOD("+col+",1000000), "
             "TIMESTAMPADD(SECOND, "+col+" DIV 1000000, "
             "CAST('1970-01-01 00:00:00.000000' AS DATETIME(6))))")
    elif storage not in ("ts","dt"):
        raise ValueError("unknown storage")
    need(zone is not None,"report zone required")
    return "CONVERT_TZ("+col+",'+00:00',"+quote(zone)+")"

def source(storage,q,pattern):
    cond="order_id LIKE "+quote(pattern)
    if q["zoneFilter"] is not None:
        cond+=" AND business_time_zone="+quote(q["zoneFilter"])
    expr=local_expression(storage,q["field"],q["zone"])
    return ("SELECT order_id, "+COL[q["field"]]+" IS NULL AS source_null, "+expr+
            " AS local_value FROM exp11_order_"+storage+" WHERE "+cond)

def compare_conversion(r,storage,q,pattern,seeds,check):
    src=source(storage,q,pattern)
    # Validate every input, including NULL and records outside the requested report.
    fmt="%Y-%m-%d" if q["field"]=="settlement" else "%Y-%m-%dT%H:%i:%s.%f"
    sql=("SELECT order_id, source_null, DATE_FORMAT(local_value,'"+fmt+"') FROM ("+src+
         ") AS converted ORDER BY order_id")
    rows,_,_=r.query(sql)
    prefix=pattern[:-1]
    want=[]
    for x in seeds:
        if q["zoneFilter"] is not None and x["zone"]!=q["zoneFilter"]:continue
        v=x[q["field"]]
        if v is None:
            label="NULL"
        elif q["field"]=="settlement":
            label=v
        else:
            label=from_us(v).astimezone(ZoneInfo(q["zone"])).replace(tzinfo=None).isoformat(timespec="microseconds")
        want.append("\t".join([prefix+x["id"],"1" if v is None else "0",label]))
    check(sorted(rows)==sorted(want),"B conversion "+q["key"]+"/"+storage)
    # Null-conversion diagnostics are a separate database aggregate, not filtering NULL silently.
    nulls,_=r.row("SELECT COUNT(*) FROM ("+src+") AS converted WHERE source_null=0 AND local_value IS NULL")
    check(nulls==["0"],"B unexpected NULL conversion "+q["key"]+"/"+storage)

def report(r,storage,q,pattern,queries,check):
    src=source(storage,q,pattern)
    a,b=date_range(q["kind"],q["label"])
    # Filter by the database-derived local date, not by the application instant bounds.
    where=" FROM ("+src+") AS converted WHERE local_value >= "+quote(a.isoformat())+" AND local_value < "+quote(b.isoformat())
    bucket_fmt="%Y-%m" if q["kind"]=="year" else "%Y-%m-%d"
    expr="DATE_FORMAT(local_value,'"+bucket_fmt+"')"
    raw,_,_=r.query("SELECT "+expr+" AS bucket, COUNT(*)"+where+" GROUP BY bucket ORDER BY bucket")
    member_rows,_,_=r.query("SELECT "+expr+" AS bucket, order_id"+where+" ORDER BY bucket,order_id")
    total,_=r.row("SELECT COUNT(*)"+where)
    members=defaultdict(list)
    prefix=pattern[:-1]
    for line in member_rows:
        label,oid=line.split("\t")
        check(oid.startswith(prefix),"B scope "+q["key"])
        members[label].append(oid[len(prefix):] if oid.startswith(prefix) else oid)
    # Preserve duplicate and out-of-order raw buckets; verify before zero fill.
    raw_pairs=[(label,int(n)) for label,n in (line.split("\t") for line in raw)]
    children=[queries[k] for k in q.get("buckets",[])] or [q]
    wanted=[(x["label"],x["count"]) for x in children if x["count"]>0]
    check(raw_pairs==wanted,"B sparse count/order "+q["key"]+"/"+storage)
    check(set(members)=={k for k,n in raw_pairs} and len({k for k,n in raw_pairs})==len(raw_pairs),
          "B bucket membership shape "+q["key"]+"/"+storage)
    check(all(k in {x["label"] for x in children} for k in members),"B extra label "+q["key"])
    raw_counts=dict(raw_pairs)
    filled=[]
    for child in children:
        label=child["label"]
        ids=sorted(members.get(label,[]));n=raw_counts.get(label,0)
        check(ids==child["members"] and n==child["count"] and n==len(ids),
              "B bucket "+child["key"]+"/"+storage)
        filled.append((label,tuple(ids),n))
    union=sorted(i for xs in members.values() for i in xs)
    n=int(total[0])
    check(n==q["count"] and union==q["members"] and len(set(union))==len(union) and sum(x[2] for x in filled)==n,
          "B total/partition "+q["key"]+"/"+storage)
    return (tuple(raw_pairs),tuple(filled),tuple(union),n)
