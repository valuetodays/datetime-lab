"""Independent expected values and real EXP-11 APP, full-read, precision and guard verification."""
from collections import defaultdict,Counter
from datetime import datetime
from model import CONTRACTS,micros,from_us,iso,instant,need,members
from evidence import parse,UTC,SQL_MODE,value,sql
from engine import prefix
NIL="<NULL>"
MAIN="io.github.valuetodays.datetime.orderquery.QuerySpecialMain"
REJECTS={"null-start":"RANGE_REQUIRED","null-end":"RANGE_REQUIRED","reversed":"RANGE_REVERSED",
         "nano-start":"PRECISION_UNSUPPORTED","nano-end":"PRECISION_UNSUPPORTED","nano-equal":"PRECISION_UNSUPPORTED"}

def precision_cases():
    x="2027-01-01T12:00:00."
    def pair(a,b):return (x+a+"Z",x+b+"Z")
    return {"ceil-0":pair("123457","123458"),"ceil-1":pair("123456","123458"),
            "ceil-2":pair("123457","123457"),"ceil-3":pair("123457","123457"),
            "ceil-4":pair("123457","123458"),
            "ceil-5":("2027-01-02T00:00:00.000000Z","2027-01-02T00:00:00.000002Z"),
            "floor-0":pair("123456","123458"),"floor-1":pair("123456","123457"),"round-4":pair("123456","123458")}

def app_wire(data,run,group):
    lines=[]
    for s in CONTRACTS:
        for x in data["seeds"]["APP"]:
            lines.append("\t".join([s,prefix(run,s,"APP",group)+x["id"],iso(from_us(x["created"])),
                         NIL if x["paid"] is None else iso(from_us(x["paid"])),x["zone"]]))
    return ("\n".join(lines)+"\n").encode()

def normalize_row(row):
    oid,c,e,p,d,z=row
    return (oid,micros(datetime.fromisoformat(c.replace("Z","+00:00"))),
            micros(datetime.fromisoformat(e.replace("Z","+00:00"))),
            None if p==NIL else micros(datetime.fromisoformat(p.replace("Z","+00:00"))),
            None if d==NIL else d,z)

def verify_special(stdout,data,run,group,jvm,global_,uuid,previous_ids):
    events=list(parse(stdout))
    need([v for k,v in events if k=="SPECIAL_ENV"]==[[jvm,"25.0.2+10-LTS"]],"special JVM")
    need([v for k,v in events if k=="SPECIAL_END"]==[["OK"]],"special termination")
    states={}
    for k,v in events:
        if k!="STATE":continue
        role,*s=v
        need(role not in states and len(s)==16 and s[1:3]==[uuid,global_] and s[4]=="UTC"
             and set(s[5].split(","))==SQL_MODE and s[6]=="lab_exp11@%" and s[8:11]==["UTC","true","true"]
             and "26.10.0" in s[11] and s[12]=="8.4.11" and s[13:]==["false","true","false"],"special state "+role)
        need((s[3]=="-05:00" if role=="GUARD_BAD" else s[3] in UTC) and s[7] in UTC,"special actual session "+role)
        states[role]=s
    need(set(states)=={"W","FA","FJ","P","GUARD0","GUARD_BAD","GUARD1"},"special roles")
    w,a,j=(states[r][0] for r in ("W","FA","FJ"))
    ids={v[0] for v in states.values()}
    need(len({w,a,j})==3 and not ids & previous_ids,"special physical identity")
    need(states["GUARD0"][0]==states["GUARD_BAD"][0]==states["GUARD1"][0],"guard same connection")
    need([v for k,v in events if k=="PROTECT"]==[[states["GUARD_BAD"][0],"REFUSED"]],"guard refusal")
    commits=[(i,v) for i,(k,v) in enumerate(events) if k=="COMMIT"]
    need(len(commits)==1 and commits[0][1]==[w,str(3*len(data["seeds"]["APP"]))],"APP commit")
    first_full=next(i for i,(k,v) in enumerate(events) if k=="FULL")
    need(commits[0][0]<first_full and all(i<commits[0][0] for i,(k,v) in enumerate(events) if k=="WRITE"),"commit order")
    issues=[]
    def check(ok,msg):
        if not ok:issues.append(msg)
    expected_writes=[]
    for s in CONTRACTS:
        for x in data["seeds"]["APP"]:
            oid=prefix(run,s,"APP",group)+x["id"]
            expected_writes.append([s,oid,"INSERT","1"])
            if x["paid"] is not None:expected_writes.append([s,oid,"PAY","1"])
    check([v for k,v in events if k=="WRITE"]==expected_writes,"APP writes")
    for s in CONTRACTS:
        for row in data["seeds"]["APP"]:
            oid=prefix(run,s,"APP",group)+row["id"]
            trace=[v[1:] for k,v in events if k=="TRACE" and v[0]=="WRITE/"+oid]
            maps=[v for v in trace if v[0]=="MAP"];execs=[v for v in trace if v[0]=="EXEC"]
            expected=["insert"+s.capitalize()]+(["pay"+s.capitalize()] if row["paid"] is not None else [])
            need(len(maps)==len(execs)==len(expected),"APP write statement coverage "+oid)
            check([v[1].rsplit(".",1)[-1] for v in maps]==expected and all(v[-1]=="-" for v in execs),"APP actual write statements "+oid)
            check(all("exp11_order_"+s in v[2] and "settlement|DATE|org.apache.ibatis.type.LocalDateTypeHandler" in v[3] for v in maps),"APP table/DATE binding "+oid)
    full=defaultdict(list);ends={}
    for k,v in events:
        if k=="FULL":
            role,s,*row=v;need(role in ("A","J") and s in CONTRACTS,"full read role")
            full[role,s].append(normalize_row(row))
        elif k=="FULL_END":
            role,s,n=v;need((role,s) not in ends,"duplicate full end")
            ends[role,s]=int(n)
    need(set(ends)=={(r,s) for r in ("A","J") for s in CONTRACTS},"full read coverage")
    for s in CONTRACTS:
        expected=sorted((prefix(run,s,d,group)+x["id"],x["created"],x["expired"],x["paid"],x["settlement"],x["zone"])
                        for d,rows in data["seeds"].items() for x in rows)
        for r in ("A","J"):
            check(ends[r,s]==len(full[r,s]) and sorted(full[r,s])==expected,"full actual rows "+r+"/"+s)
        trace=[v[1:] for k,v in events if k=="TRACE" and v[0]=="FULL/"+s]
        maps=[v for v in trace if v[0]=="MAP"]
        sqls=[v for v in trace if v[0]=="SQL"]
        execs=[v for v in trace if v[0]=="EXEC"]
        need(len(maps)==len(sqls)==len(execs)==1,"full mapped evidence "+s)
        expected_sql="SELECT order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone FROM exp11_order_"+s+" ORDER BY order_id"
        check(" ".join(sqls[0][1].split())==expected_sql and maps[0][1].endswith(".all"+s.capitalize()),"full mapped SQL "+s)
        check(execs[0][-1]=="-","full warnings "+s)
        check([v for k,v in events if k=="FULL_SQL" and v[:2]==["J",s]]==[["J",s,expected_sql]],"full raw SQL "+s)
    rejects={}
    ranges={};counts={};actual=defaultdict(list);traces=defaultdict(list)
    for k,v in events:
        if k in ("REJECT","PREC_RANGE","PREC_COUNT"):
            key,*rest=v
            target={"REJECT":rejects,"PREC_RANGE":ranges,"PREC_COUNT":counts}[k]
            need(key not in target,"duplicate special result "+key)
            target[key]=rest
        elif k=="PREC_MEMBER":
            key,oid=v;actual[key].append(oid)
        elif k=="TRACE":
            key,*rest=v;traces[key].append(rest)
    expected_rejects={s+"/"+name:[code] for s in CONTRACTS for name,code in REJECTS.items()}
    need(set(rejects)==set(expected_rejects),"reject coverage")
    check(rejects==expected_rejects,"specific rejection codes")
    check(all(not traces[k] for k in rejects) and not traces["GUARD_REJECT"],"SQL or binding occurred before rejection")
    cases=precision_cases()
    expected_keys={s+"/"+k for s in CONTRACTS for k in cases}
    need(set(ranges)==set(counts)==expected_keys|{"ts/mismatch"} and set(actual)<=expected_keys|{"ts/mismatch"},"precision coverage")
    signatures={}
    for key in sorted(expected_keys):
        s,name=key.split("/")
        a,b=cases[name]
        expected=[micros(instant(a)),micros(instant(b))]
        observed=[micros(datetime.fromisoformat(t.replace("Z","+00:00"))) for t in ranges[key]]
        check(observed==expected,"precision bound "+key)
        p=prefix(run,s,"PREC",group)
        wanted=members(data["seeds"]["PREC"],"paid",*expected)
        obs=sorted(x[len(p):] if x.startswith(p) else x for x in actual[key])
        n,size=map(int,counts[key])
        check(all(x.startswith(p) for x in actual[key]) and obs==wanted and n==size==len(obs),"precision actual "+key)
        trace=traces[key]
        need(sum(v[0]=="MAP" for v in trace)==sum(v[0]=="SQL" for v in trace)==sum(v[0]=="EXEC" for v in trace)==2,"precision SQL evidence "+key)
        binds=[v for v in trace if v[0]=="BIND"]
        need(len(binds)==6,"precision bindings "+key)
        method={"ts":"setTimestamp","dt":"setObject","us":"setLong"}[s]
        check(all(binds[i][1]=="setString" and binds[i][5]==p+"%" for i in (0,3)),"precision scope bind "+key)
        for i in (1,2,4,5):
            check(binds[i][1]==method and value("paid",s,binds[i][5])==expected[(i-1)%3],"precision actual bind "+key)
        signatures[key]=(tuple(observed),tuple(obs),n)
    for s in CONTRACTS:
        check(signatures[s+"/floor-0"][1]!=signatures[s+"/ceil-0"][1],"floor-start negative "+s)
        check(signatures[s+"/floor-1"][1]!=signatures[s+"/ceil-1"][1],"floor-end negative "+s)
        check(signatures[s+"/round-4"][1]!=signatures[s+"/ceil-4"][1],"round-start negative "+s)
    k="ts/mismatch"
    check([micros(datetime.fromisoformat(t.replace("Z","+00:00"))) for t in ranges[k]]==
          [micros(instant(t)) for t in ("2026-12-31T16:00:00Z","2027-01-01T16:00:00Z")],"mismatch requested bound")
    p=prefix(run,"ts","SAMECOUNT",group)
    check(sorted(actual[k])==[p+x for x in "BCD"] and counts[k]==["3","3"],"actual TS mismatch wrong members")
    need(sum(v[0]=="MAP" for v in traces[k])==sum(v[0]=="EXEC" for v in traces[k])==2,"mismatch actual query")
    return ids,signatures,issues
