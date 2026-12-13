"""Actual isolated SQL negative controls; no fabricated database results.

Normal application contracts are never weakened for these observations.
"""
from datetime import timedelta
from model import CONTRACTS, bounds, micros, instant, members, ZoneInfo, from_us, SHORT, need
from engine import prefix,quote,field
from evidence import COL

def specs(data,jvm,storage):
    # All values are independent logical conditions. Negative controls must actually differ.
    s,e=map(instant,("2027-01-01T00:00:00Z","2027-01-02T00:00:00Z"))
    sh_a,sh_b=bounds("day","2027-01-01","Asia/Shanghai")
    def case(name,d,f,good_a,good_b,bad_a,bad_b,operator="<",wrongfield=None):
        return dict(name=name,dataset=d,field=f,good=(micros(good_a),micros(good_b)),
                    bad=(micros(bad_a),micros(bad_b)),operator=operator,wrongfield=wrongfield or f)
    rows=[case("NEG02-UTC","SAMECOUNT","paid",sh_a,sh_b,s,e),
          case("NEG03-inclusive","RANGE-P","paid",s,e,s,e,"<="),
          case("NEG04-last-second","RANGE-P","paid",s,e,s,e-timedelta(seconds=1)),
          case("NEG11-created","RANGE-P","paid",s,e,s,e,wrongfield="created")]
    if jvm!="Asia/Shanghai":
        a,b=bounds("day","2027-01-01",jvm)
        rows.append(case("NEG01-JVM","SAMECOUNT","paid",sh_a,sh_b,a,b))
    for z,days in (("America/New_York",("2026-03-08","2026-11-01")),
                   ("Europe/London",("2026-03-29","2026-10-25"))):
        for d in days:
            a,b=bounds("day",d,z)
            rows.append(case("NEG05-"+SHORT[z]+"-"+d,"CAL-"+SHORT[z],"paid",a,b,a,a+timedelta(days=1)))
    for m in ("2026-02","2028-02","2027-01"):
        a,b=bounds("month",m,"Asia/Shanghai")
        rows.append(case("NEG06-"+m,"CAL-Shanghai","paid",a,b,a,a+timedelta(days=30)))
    a,b=bounds("year","2028","Asia/Shanghai")
    rows.append(case("NEG07-leap","CAL-Shanghai","paid",a,b,a,a+timedelta(days=365)))
    if storage=="us":
        r=case("NEG08-seconds","RANGE-P","paid",s,e,s,e)
        r["bad"]=(micros(s)//1000000,micros(e)//1000000)
        rows.append(r)
    if storage=="dt":
        rows.append(case("NEG10-local-datetime","SAMECOUNT","paid",sh_a,sh_b,sh_a+timedelta(hours=8),sh_b+timedelta(hours=8)))
    for x in rows:
        seed=data["seeds"][x["dataset"]]
        x["correct"]=members(seed,x["field"],*x["good"])
        lo,hi=x["bad"];f=x["wrongfield"]
        x["wrong"]=sorted(r["id"] for r in seed if r[f] is not None and lo<=r[f] and
                          (r[f]<=hi if x["operator"]=="<=" else r[f]<hi))
        need(x["correct"]!=x["wrong"],"negative fixture has no distinction "+x["name"])
    return rows

def actual(r,s,pattern,column,lo,hi,op="<"):
    cond=" FROM exp11_order_"+s+" WHERE order_id LIKE "+quote(pattern)+" AND "+COL[column]+" >= "+quote(field(s,lo,0))+" AND "+COL[column]+" "+op+" "+quote(field(s,hi,0))
    ids,_,_=r.query("SELECT order_id"+cond+" ORDER BY order_id")
    count,_=r.row("SELECT COUNT(*)"+cond)
    p=pattern[:-1]
    need(all(x.startswith(p) for x in ids),"negative scope")
    return sorted(x[len(p):] for x in ids),int(count[0])

def run_negatives(r,data,run,group,jvm,check):
    same=[]
    for s in CONTRACTS:
        for x in specs(data,jvm,s):
            p=prefix(run,s,x["dataset"],group)+"%"
            correct,n=actual(r,s,p,x["field"],*x["good"])
            wrong,m=actual(r,s,p,x["wrongfield"],*x["bad"],x["operator"])
            check(correct==x["correct"] and n==len(correct),"negative baseline "+s+"/"+x["name"])
            check(wrong==x["wrong"] and m==len(wrong) and wrong!=correct,"negative actual "+s+"/"+x["name"])
            if x["name"]=="NEG02-UTC":
                check(correct==list("ABC") and wrong==list("BCD") and n==m==3,"same count wrong members")
                same.append((s,tuple(wrong),m))
        # Fold negative: SQL DISTINCT on local wall-clock labels incorrectly merges the two real rows.
        for z,date_ in (("America/New_York","2026-11-01"),("Europe/London","2026-10-25")):
            from grouping import local_expression
            p=prefix(run,s,"CAL-"+SHORT[z],group)+"DST-fold-%"
            expr=local_expression(s,"paid",z)
            condition=" FROM exp11_order_"+s+" WHERE order_id LIKE "+quote(p)
            ids,_,_=r.query("SELECT order_id"+condition+" ORDER BY order_id")
            counts,_=r.row("SELECT COUNT(*),COUNT(DISTINCT "+expr+")"+condition)
            expected=[p[:-1]+"a",p[:-1]+"b"]
            check(ids==expected and counts==["2","1"],"NEG12 fold dedup "+s+"/"+z)
        # Actual omitted nonempty bucket: deliberately filter out Jan 3 before grouping.
        p=prefix(run,s,"SPARSE-Shanghai",group)+"%"
        from grouping import local_expression
        expr="DATE("+local_expression(s,"paid","Asia/Shanghai")+")"
        raw,_,_=r.query("SELECT "+expr+" AS bucket,COUNT(*) FROM exp11_order_"+s+
                        " WHERE order_id LIKE "+quote(p)+" AND "+expr+" >= '2027-01-01' AND "+expr+" < '2027-02-01' AND "+expr+" <> '2027-01-03' GROUP BY bucket ORDER BY bucket")
        check(raw==["2027-01-01\t2","2027-01-05\t1"],"NEG16 missing nonempty bucket "+s)
    need(len(same)==3,"same-wrong coverage")
    return same
