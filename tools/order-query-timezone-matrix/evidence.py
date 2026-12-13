"""EXP-11 positive slice: parse actual events; separate coverage from semantic comparison."""
from collections import defaultdict
from base64 import b64decode
from datetime import date, datetime, timezone
from hashlib import sha256
from io import StringIO
from model import instant,micros,iso,need,ZoneInfo

NS="io.github.valuetodays.datetime.orderquery.OrderQueryMapper."
HANDLER={"ts":"TimestampInstant","dt":"UtcDatetime","us":"EpochMicros"}
COL={"created":"created_at","paid":"paid_at","expired":"expired_at","settlement":"settlement_date"}
UTC={"UTC","GMT","Z","Etc/UTC","+00:00","GMT+00:00"}
SQL_MODE=set("ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION".split(","))

def parse(raw,include_reads=False):
    for line in StringIO(raw):
        line=line.rstrip("\r\n")
        if not line.startswith(("EXP11\t","EXP10\tTRACE\t")):
            continue
        parts=line.split("\t")
        need(len(parts)>=3,"malformed evidence")
        # Per-row READ events remain sealed in the raw transcript. MEMBER records carry the actual result.
        if not include_reads and parts[1]=="TRACE" and len(parts)>3 and parts[3]=="UkVBRA==":continue
        fields=[b64decode(v,validate=True).decode("utf-8") for v in parts[2:]]
        yield parts[1],fields

def sql(q,storage,op,literal=None):
    p=["?"]*4 if literal is None else literal
    where=f" FROM exp11_order_{storage} WHERE order_id LIKE {p[0]} AND {COL[q['field']]} >= {p[1]} AND {COL[q['field']]} < {p[2]}"
    if q["zoneFilter"] is not None:
        where+=f" AND business_time_zone={p[3]}"
    return ("SELECT order_id"+where+" ORDER BY order_id") if op=="ids" else ("SELECT COUNT(*)"+where)

def normalized_sql(s):
    return " ".join(s.split())

def value(field,storage,text):
    if field=="settlement":return date.fromisoformat(text).isoformat()
    if storage=="ts":
        return micros(datetime.fromisoformat(text.replace("Z","+00:00")))
    if storage=="dt":
        return micros(datetime.fromisoformat(text).replace(tzinfo=timezone.utc))
    return int(text)

def expected_bound(q,text):
    return text if q["field"]=="settlement" else micros(instant(text))

def canonical_range(q,text):
    return date.fromisoformat(text).isoformat() if q["field"]=="settlement" else micros(datetime.fromisoformat(text.replace("Z","+00:00")))

def verify_batch(stdout,requests,jvm,global_,server_uuid,external_ids):
    events=[]
    read_values=defaultdict(list)
    for k,v in parse(stdout,include_reads=True):
        if k=="TRACE" and v[1]=="READ":
            if v[2] in ("getString","getLong"):
                read_values[v[0].removesuffix("/A")].append((v[2],v[6]))
            continue
        events.append((k,v))
    env=[v for k,v in events if k=="ENV"]
    need(len(env)==1 and len(env[0])==4 and env[0][0]==jvm and env[0][1]=="25.0.2+10-LTS" and env[0][3]=="2025b","actual JVM/version/tzdb")
    states=[v for k,v in events if k=="STATE"]
    need(len(states)==2 and {v[0] for v in states}=={"A","J"},"connection roles")
    identities={}
    for role,*s in states:
        need(len(s)==16 and s[1]==server_uuid and s[2]==global_ and s[3] in UTC and s[4]=="UTC" and set(s[5].split(","))==SQL_MODE and s[6]=="lab_exp11@%" and s[7] in UTC and s[8:11]==["UTC","true","true"] and "26.10.0" in s[11] and s[12]=="8.4.11" and s[13:]==["false","true","false"],"actual session "+role)
        identities[role]=s[0]
    need(len(set(identities.values()))==2 and not (set(identities.values()) & set(external_ids)),"physical reader identity")
    end=[v for k,v in events if k=="END"]
    need(end==[[str(len(requests)),identities["A"],identities["J"]]],"batch end")
    by=defaultdict(list)
    for k,v in events:
        if k in ("ENV","STATE","END"):continue
        need(k in {"TRACE","RANGE","ZONE","COUNT","MEMBER","DONE","RAW_SQL","RAW_BIND","REPORT_BUCKET","REPORT_TOTAL"} and bool(v),"unknown/empty query event")
        key=v[0].removesuffix("/A") if k=="TRACE" else v[0]
        need(key in requests,"extra query "+key)
        by[key].append((k,v[1:]))
    need(set(by)==set(requests),"missing query keys")
    issues=[];actual={}
    def check(ok,msg):
        if not ok:issues.append(msg)
    for key,(q,storage,pattern) in requests.items():
        rows=by[key]
        roles={}
        for role in ("A","J"):
            rng=[v[1:] for k,v in rows if k=="RANGE" and v[0]==role]
            counts=[v[1:] for k,v in rows if k=="COUNT" and v[0]==role]
            done=[v[1:] for k,v in rows if k=="DONE" and v[0]==role]
            ids=[v[1] for k,v in rows if k=="MEMBER" and v[0]==role]
            need(len(rng)==len(counts)==len(done)==1 and len(rng[0])==2 and len(counts[0])==len(done[0])==1,"result coverage "+key+"/"+role)
            need(int(done[0][0])==len(ids),"member event count "+key+"/"+role)
            prefix=pattern[:-1]
            check(all(i.startswith(prefix) for i in ids),"scope "+key+"/"+role)
            ids=sorted(i[len(prefix):] if i.startswith(prefix) else i for i in ids)
            n=int(counts[0][0])
            expected=[expected_bound(q,q["start"]),expected_bound(q,q["end"])]
            got=[canonical_range(q,t) for t in rng[0]]
            check(got==expected,"range "+key+"/"+role)
            z=q["zone"] or q.get("offsetZone")
            zones=[v[1:] for k,v in rows if k=="ZONE" and v[0]==role]
            if z:
                need(len(zones)==1 and len(zones[0])==5,"offset evidence coverage "+key+"/"+role)
                za,zb=(instant(q[k]).astimezone(ZoneInfo(z)) for k in ("start","end"))
                o=zones[0]
                check(o[:3]==[z,str(int(za.utcoffset().total_seconds())),str(int(zb.utcoffset().total_seconds()))] and datetime.fromisoformat(o[3])==za.replace(tzinfo=None) and datetime.fromisoformat(o[4])==zb.replace(tzinfo=None),"actual offset/local boundary "+key+"/"+role)
            else:need(not zones,"unexpected offset evidence "+key)
            check(ids==q["members"],"members "+key+"/"+role)
            check(n==q["count"] and n==len(ids),"count "+key+"/"+role)
            roles[role]=(got,ids,n)
        # Real application MAP/SQL/BIND/EXEC evidence for both actual statements.
        trace=[v for k,v in rows if k=="TRACE"]
        maps=[v for v in trace if v[0]=="MAP"]
        sqls=[v for v in trace if v[0]=="SQL"]
        binds=[v for v in trace if v[0]=="BIND"]
        execs=[v for v in trace if v[0]=="EXEC"]
        count_params=3+(q["zoneFilter"] is not None)
        need(len(maps)==len(sqls)==len(execs)==2 and len(binds)==2*count_params,"mapper evidence coverage "+key)
        rawsql=[v for k,v in rows if k=="RAW_SQL"]
        rawbind=[v for k,v in rows if k=="RAW_BIND"]
        need(len(rawsql)==2 and len(rawbind)==2*count_params,"JDBC binding evidence "+key)
        for index,op in enumerate(("ids","count")):
            suffix=storage.capitalize()+q["field"].capitalize()
            check(maps[index][1]==NS+op+suffix,"statement "+key)
            expected_sql=sql(q,storage,op)
            # XML formatting can surround '=' with spaces, so compare tokenized punctuation.
            compact=lambda s:"".join(s.split())
            check(compact(maps[index][2])==compact(expected_sql) and compact(sqls[index][1])==compact(expected_sql),"mapper sql "+key)
            check(rawsql[index][0]==op and compact(rawsql[index][1])==compact(expected_sql),"raw sql "+key)
            handler="org.apache.ibatis.type.LocalDateTypeHandler" if q["field"]=="settlement" else "io.github.valuetodays.datetime.persistence.Handlers$"+HANDLER[storage]
            jdbc="DATE" if q["field"]=="settlement" else "BIGINT" if storage=="us" else "TIMESTAMP"
            mapping=maps[index][3].split(";")
            check(len(mapping)==count_params and mapping[1:3]==["start|"+jdbc+"|"+handler,"end|"+jdbc+"|"+handler],"mapper handler "+key)
            check(execs[index][-1]=="-" and "ClientPreparedStatement" in execs[index][-2],"actual execution/warning "+key)
            ab=binds[index*count_params:(index+1)*count_params]
            jb=rawbind[index*count_params:(index+1)*count_params]
            for pos in range(count_params):
                # Trace BIND: kind, method, signature, index, class, norm, mysqlType, calendar.
                # RAW_BIND: operation, index, method, class, norm, mysqlType.
                x,y=ab[pos],jb[pos]
                check(x[3]==str(pos+1) and y[0]==op and y[1]==str(pos+1),"parameter order "+key)
                if pos in (0,3):
                    wanted=pattern if pos==0 else q["zoneFilter"]
                    check(x[1]=="setString" and y[2]=="setString" and x[5]==y[4]==wanted,"scope binding "+key)
                else:
                    method="setObject" if q["field"]=="settlement" or storage=="dt" else "setTimestamp" if storage=="ts" else "setLong"
                    want=expected_bound(q,q["start" if pos==1 else "end"])
                    check(x[1]==method and y[2]==method and value(q["field"],storage,x[5])==value(q["field"],storage,y[4])==want,"actual endpoint bind "+key)
        physical=sorted(pattern[:-1]+i for i in roles["A"][1])
        reads=read_values.get(key,[])
        check(sorted(v for m,v in reads if m=="getString")==physical and [v for m,v in reads if m=="getLong"]==[str(roles["A"][2])],"actual ResultSet reads "+key)
        actual[key]=roles
    need(set(read_values)<=set(requests),"unexpected ResultSet query key")
    # Final Java report is assembled from real query results; verify against the independent calendar,
    # each frozen child, and actual application output. Digest is over sorted physical IDs (including duplicates).
    def digest(ids,prefix):
        return sha256("\n".join(sorted(prefix+x for x in ids)).encode("utf-8")).hexdigest()
    for key,(q,storage,pattern) in requests.items():
        rows=by[key]
        buckets=[v for k,v in rows if k=="REPORT_BUCKET"]
        totals=[v for k,v in rows if k=="REPORT_TOTAL"]
        if not q.get("report"):
            need(not buckets and not totals,"unexpected assembled report "+key)
            continue
        childkeys=q.get("buckets") or [q["key"]]
        p=pattern[:-1]
        need(len(totals)==1 and len(buckets)==len(childkeys),"assembled report shape "+key)
        want=[]
        for logical in childkeys:
            ck=storage+"/"+logical
            child,_,cp=requests[ck]
            got=actual[ck]["A"]
            check(cp==pattern,"child report scope "+key)
            check(got[1]==child["members"] and got[2]==child["count"],"assembled child actual "+ck)
            want.append([child["label"],str(child["count"]),str(len(child["members"])),digest(child["members"],p)])
        check(buckets==want,"assembled buckets "+key)
        check(totals==[[str(len(childkeys)),str(q["count"]),str(len(q["members"])),digest(q["members"],p),"true"]],"assembled total "+key)
    return actual,issues
