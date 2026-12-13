"""EXP-08 phase 1 deterministic matrix, independent of Java probe.

No observations are used to generate expected values. Explicit OBSERVE cells
still get a unique case key. This module is not a formal full EXP-08 manifest.
"""
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from collections import Counter
from itertools import product
import json

JVM = ("UTC","Asia/Shanghai","America/New_York","Europe/London","Asia/Kolkata")
GLOBALS = ("+00:00","+08:00","-05:00")
T = {"T1":1798738200,"T2":1782927000}
FIELDS = ("dt6","ts6","date","time6","bigint")
TYPES = ("utilDate","sqlDate","sqlTime","timestamp","instant","ldt","odt","zdt","date","time","long")
CLASS = dict(zip(TYPES,("java.util.Date","java.sql.Date","java.sql.Time","java.sql.Timestamp","java.time.Instant","java.time.LocalDateTime","java.time.OffsetDateTime","java.time.ZonedDateTime","java.time.LocalDate","java.time.LocalTime","java.lang.Long")))
CONFIG = {
"C01":("LOCAL",False,True),"C02":("LOCAL",False,True),
"C03":("LOCAL",True,True),"C04":("SERVER",False,True),
"C05":("SERVER",True,True),"C06":("UTC",False,True),
"C07":("UTC",True,True),"C08":("Asia/Shanghai",False,True),
"C09":("Asia/Shanghai",True,True),"C10":("+05:30",True,True),
"C11":("UTC",True,False),"C12":("UTC",False,False),
"C13":("LOCAL",False,False),"C14":("SERVER",False,False),
"C15":("LOCAL",True,False),
}
MODE = "ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION"
CONTRACTS = {"K1":"C04","K2":"C03","K3":"C07"}
EPOCH = datetime(1970,1,1,tzinfo=timezone.utc)

def zone(z):
    if z.startswith(("+","-")):
        sign = 1 if z[0]=="+" else -1
        h,m=map(int,z[1:].split(":"))
        return timezone(sign*timedelta(hours=h,minutes=m))
    return ZoneInfo(z)

def local(e,z):
    return (EPOCH+timedelta(seconds=e)).astimezone(zone(z)).replace(tzinfo=None)

def instant(d,z):
    v=d.replace(tzinfo=zone(z)).astimezone(timezone.utc)-EPOCH
    return v.days*86400+v.seconds

def iso(e,z="UTC"):
    return local(e,z).isoformat(timespec="seconds")

def enc(e,nano=0):
    return f"{e}:{nano:09d}"

def ldt(d):
    return d.isoformat(timespec="seconds")+".000000000"

def sqltime(s):
    return s+".000000"

def sql_dt(d):
    return d.isoformat(sep=" ",timespec="seconds")+".000000"

def config(j,g,c):
    label,force,preserve=CONFIG[c]
    conn=j if label=="LOCAL" else g if label=="SERVER" else label
    session=conn if force and label!="SERVER" else g
    return conn,session,preserve

def props(c,server=False,mode=MODE):
    p={"url":"jdbc:mysql://127.0.0.1:19001/datetime_lab","useServerPrepStmts":str(server).lower(),
       "emulateUnsupportedPstmts":"false","lab.sqlMode":mode}
    if c!="C01":
        label,f,preserve=CONFIG[c]
        p.update(connectionTimeZone=label,forceConnectionTimeZoneToSession=str(f).lower(),preserveInstants=str(preserve).lower())
    return p

@dataclass(frozen=True)
class Case:
    key:str
    group:str
    jvm:str
    global_:str
    config:str
    server:bool
    direction:str
    column:str
    row:str
    java_type:str
    api:str
    input:str
    category:str
    expected:str
    expected_class:str=""
    semantic_key:str=""
    mode:str=MODE
    # expected for W is independent CLI UTC text, not JDBC output.
    # expected for R is normalized Java result.
    def wire(self):
        return "\t".join((self.key,self.direction,self.column,self.row,self.java_type,self.api,self.input))

def seed(field,e):
    if field=="ts6":return sql_dt(local(e,"UTC"))
    if field=="dt6":return sql_dt(local(e,"UTC"))
    raise ValueError(field)

def input_for(t,e):
    u=iso(e)+"Z"; b=iso(e,"Asia/Shanghai")
    return {"utilDate":u,"timestamp":u,"instant":u,"odt":b+"+08:00",
      "zdt":b+"+08:00[Asia/Shanghai]","ldt":b,
      "date":b[:10],"time":b[11:],"long":str(e*1000)}[t]

def core_expected(t,e):
    if t in ("utilDate","timestamp","instant","odt","zdt"):return enc(e),"java.time.Instant"
    if t=="ldt":return ldt(local(e,"Asia/Shanghai")),CLASS[t]
    if t=="date":return iso(e,"Asia/Shanghai")[:10],CLASS[t]
    if t=="time":return iso(e,"Asia/Shanghai")[11:]+".000000000",CLASS[t]
    if t=="long":return str(e*1000),CLASS[t]
    raise ValueError(t)

def generate():
    cases=[]; seeds={}
    def add(group,j,g,c,server,d,col,row,t,api,inp,cat,expected,cl="",semantic="",suffix="",mode=MODE):
        key=f"{group}.{len(cases)+1:05d}"+suffix
        if d=="W" and row=="":row=key
        item=Case(key,group,j,g,c,server,d,col,row,t,api,inp,cat,expected,cl,semantic,mode)
        cases.append(item)
        return item
    def s(g,col,row,value):
        k=(g,col,row)
        if k in seeds and seeds[k]!=value:raise ValueError("seed collision")
        seeds[k]=value
    # G01/02: 180 writes and 180 independent seeded reads.
    for j,g in (("UTC","+08:00"),("Asia/Shanghai","-05:00"),("America/New_York","+00:00")):
        for c,(sample,e),col in product(CONFIG,T.items(),("dt6","ts6")):
            conn,sess,preserve=config(j,g,c)
            w=conn if preserve else j
            sent=local(e,w)
            actual=local(instant(sent,sess),"UTC") if col=="ts6" else sent
            category="CONTROL" if col=="ts6" and instant(sent,sess)!=e else "RESULT"
            add("G01_02",j,g,c,False,"W",col,"","timestamp","timestamp",iso(e)+"Z",category,sql_dt(actual))
            row="seed-config-"+col+"-"+sample
            s(g,col,row,seed(col,e))
            visible=local(e,sess if col=="ts6" else "UTC")
            read_e=instant(visible,w)
            cat="CONTROL" if col=="ts6" and read_e!=e else "RESULT"
            add("G01_02",j,g,c,False,"R",col,row,"timestamp","timestamp","",cat,enc(read_e),CLASS["timestamp"])
    # G03/G04, independently seeded. R/E/O are set before actual execution.
    j="UTC";g="+00:00";c="C02"; e=T["T1"]
    wi={"sqlDate":"2027-01-01","sqlTime":"09:30:00","time":"09:30:00"}
    core={"utilDate","timestamp","instant","odt","zdt"}
    rs={"dt6":"2027-01-01 01:30:00.000000","ts6":seed("ts6",e),
        "date":"2027-01-01","time6":"09:30:00.000000","bigint":str(e*1000)}
    for col,val in rs.items():s(g,col,"seed-map-"+col,val)
    for t,col in product(TYPES,FIELDS):
        inp=wi[t] if t in wi else input_for(t,e)
        wcat="OBSERVE";wval=""
        if t in core and col in ("dt6","ts6"):wcat="RESULT";wval=seed(col,e)
        elif t=="ldt" and col in ("dt6","ts6"):wcat="CONTROL" if col=="ts6" else "RESULT";wval=sql_dt(local(e,"Asia/Shanghai"))
        elif t in ("sqlDate","date") and col=="date":wcat="RESULT";wval=rs[col]
        elif t in ("sqlTime","time") and col=="time6":wcat="RESULT";wval=rs[col]
        elif t=="long" and col=="bigint":wcat="RESULT";wval=rs[col]
        add("G03",j,g,c,False,"W",col,"",t,"object",inp,wcat,wval)
        rcat="OBSERVE";rval="";cl=""
        if t=="instant":rcat="REJECT"
        elif t in core-{"instant"} and col in ("dt6","ts6"):
            rcat="RESULT";rval=enc(e if col=="ts6" else e+28800);cl=CLASS[t]
            if t=="odt":rval+="|Z"
            if t=="zdt":rval+="|Z|UTC" # actual UTC/GMT identity equivalence explicitly normalized by verifier
        elif t=="ldt" and col in ("dt6","ts6"):
            rcat="RESULT";rval=ldt(local(e,"UTC" if col=="ts6" else "Asia/Shanghai"));cl=CLASS[t]
        elif t in ("date","sqlDate") and col=="date":rcat="RESULT";rval=rs[col];cl=CLASS[t]
        elif t in ("time","sqlTime") and col=="time6":rcat="RESULT";rval="09:30:00.000000000";cl=CLASS[t]
        elif t=="long" and col=="bigint":rcat="RESULT";rval=rs[col];cl=CLASS[t]
        add("G04",j,g,c,False,"R",col,"seed-map-"+col,t,"typed","",rcat,rval,cl)
    for col,t in zip(FIELDS,("ldt","timestamp","sqlDate","sqlTime","long")):
        val={"dt6":ldt(local(e,"Asia/Shanghai")),"ts6":enc(e),"date":rs["date"],"time6":"09:30:00.000000000","bigint":rs["bigint"]}[col]
        add("G04",j,g,c,False,"R",col,"seed-map-"+col,t,"object","","RESULT",val,CLASS[t])
    # G05 Calendar, both actual prepared statement modes.
    j="Asia/Shanghai";g="-05:00"
    for c,server,cal,col in product(("C06","C12"),(False,True),("","UTC","Asia/Shanghai","Asia/Kolkata","-05:00"),("dt6","ts6")):
        conn,sess,preserve=config(j,g,c); w=cal or (conn if preserve else j)
        api="timestamp"+("@"+cal if cal else "")
        d=local(e,w)
        actual=local(instant(d,sess),"UTC") if col=="ts6" else d
        add("G05_CAL",j,g,c,server,"W",col,"","timestamp",api,iso(e)+"Z","CONTROL",sql_dt(actual))
        row="seed-calendar-"+col;s(g,col,row,seed(col,e))
        r=instant(local(e,sess if col=="ts6" else "UTC"),w)
        add("G05_CAL",j,g,c,server,"R",col,row,"timestamp",api,"","CONTROL",enc(r),CLASS["timestamp"])
    # G07: same fixed contract across all five independent writer/reader JVMs.
    paths=(("timestamp","ts6","timestamp"),("instant","ts6","object"),("utilDate","ts6","object"),
           ("odt","ts6","object"),("zdt","ts6","object"),("ldt","dt6","object"),("date","date","object"),
           ("time","time6","object"),("long","bigint","long"))
    for g,j,(k,c),(t,col,api),(sample,e) in product(GLOBALS,JVM,CONTRACTS.items(),paths,T.items()):
        inp=input_for(t,e); val,cl=core_expected(t,e)
        if col=="ts6":db=seed(col,e);rapi="instantViaTimestamp";rt="instant"
        elif col=="dt6":db=sql_dt(local(e,"Asia/Shanghai"));rapi="typed";rt=t
        elif col=="date":db=inp;rapi="typed";rt=t
        elif col=="time6":db=inp+".000000";rapi="typed";rt=t
        else:db=inp;rapi="long";rt=t
        sk=f"{t}.{sample}"
        w=add("G07_W",j,g,c,False,"W",col,"",t,api,inp,"RESULT",db,semantic=sk)
        for reader in JVM:
            add("G07_R",reader,g,c,False,"R",col,w.row,rt,rapi,"","RESULT",val,cl,semantic=sk)
        if g=="+08:00" and sample=="T1":
            if j=="Asia/Shanghai" and k=="K2":
                add("G07_X","UTC",g,"C07",False,"R",col,w.row,rt,rapi,"","RESULT",val,cl,semantic=sk)
            elif j=="UTC" and k=="K3":
                add("G07_X","Asia/Shanghai",g,"C03",False,"R",col,w.row,rt,rapi,"","RESULT",val,cl,semantic=sk)
    counts=Counter(x.group for x in cases)
    expected={"G01_02":360,"G03":55,"G04":60,"G05_CAL":80,"G07_W":810,"G07_R":4050,"G07_X":18}
    if counts!=expected or len({x.key for x in cases})!=len(cases):
        raise ValueError(f"matrix drift: {counts}")
    return cases,seeds

def manifest():
    cases,seeds=generate()
    return {"experiment":"EXP-08","scope":"phase1-core-not-formal",
            "cases":[asdict(c) for c in cases],
            "seeds":[{"global":g,"column":col,"row":row,"value":v} for (g,col,row),v in sorted(seeds.items())]}

if __name__=="__main__":
    print(json.dumps(manifest(),ensure_ascii=False,indent=2))
