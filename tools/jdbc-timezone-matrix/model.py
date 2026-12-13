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
BASE_CONFIGS = tuple(CONFIG)
CONFIG.update(DNY=("America/New_York",True,True), DLON=("Europe/London",True,True))
CONTRACTS = {"K1":"C04","K2":"C03","K3":"C07"}
TRUNCATE = MODE + ",TIME_TRUNCATE_FRACTIONAL"
NANOS = (1,123000000,123456000,123456499,123456500,123456999,123499500,999999499,999999500,999999999)
FOLDS = (
 ("ny","America/New_York","DNY","2026-03-08T02:30:00","2026-11-01T01:30:00",("-04:00","-05:00")),
 ("lon","Europe/London","DLON","2026-03-29T01:30:00","2026-10-25T01:30:00",("+01:00","+00:00")),
)
FOLD_INPUTS = {f"seed-fold-{tag}-{i}-ts":fold.replace("T"," ")+off
               for tag,z,c,gap,fold,offsets in FOLDS for i,off in enumerate(offsets)}
EPOCH = datetime(1970,1,1,tzinfo=timezone.utc)

def zone(z):
    if z.startswith(("+","-")):
        sign = 1 if z[0]=="+" else -1
        h,m=map(int,z[1:].split(":"))
        return timezone(sign*timedelta(hours=h,minutes=m))
    return ZoneInfo(z)

def local(e,z):
    return (EPOCH+timedelta(seconds=e)).astimezone(zone(z)).replace(tzinfo=None)

def offset_seconds(e,z):
    return int((EPOCH+timedelta(seconds=e)).astimezone(zone(z)).utcoffset().total_seconds())

def offset_text(e,z):
    seconds=offset_seconds(e,z)
    if not seconds:return "Z"
    return ("+" if seconds>0 else "-")+f"{abs(seconds)//3600:02d}:{abs(seconds)%3600//60:02d}"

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

def props(c,server=False,mode=MODE,extra=""):
    p={"url":"jdbc:mysql://127.0.0.1:19001/datetime_lab","useServerPrepStmts":str(server).lower(),
       "emulateUnsupportedPstmts":"false","lab.sqlMode":mode}
    if c!="C01":
        label,f,preserve=CONFIG[c]
        p.update(connectionTimeZone=label,forceConnectionTimeZoneToSession=str(f).lower(),preserveInstants=str(preserve).lower())
    if extra:
        for item in extra.split(';'):
            k,v=item.split('=',1);p[k]=v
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
    extra:str=""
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

def quantize(n,fsp,truncate):
    q=10**(9-fsp)
    return (n//q if truncate else (2*n+q)//(2*q))*q

def precision_value(base,n,fsp):
    d=base+timedelta(seconds=n//10**9)
    return d.isoformat(sep=" ",timespec="seconds")+("." + f"{n%10**9:09d}"[:fsp] if fsp else "")

def precision_candidates(base,n,fsp,truncate):
    # A connector can receive actual column decimals or default to six.
    direct=quantize(n,fsp,truncate)
    first=quantize(n,6,truncate)
    two=quantize(first,fsp,truncate)
    return tuple(sorted({precision_value(base,x,fsp) for x in (direct,two)}))

def typed_sql(t,v):
    d=datetime.fromisoformat(v)
    if t=="timestamp":return enc(instant(d,"UTC"),d.microsecond*1000)
    if t=="ldt":return d.isoformat(timespec="seconds")+f".{d.microsecond*1000:09d}"
    raise ValueError(t)


def generate():
    cases=[]; seeds={}
    def add(group,j,g,c,server,d,col,row,t,api,inp,cat,expected,cl="",semantic="",suffix="",mode=MODE,extra=""):
        key=f"{group}.{len(cases)+1:05d}"+suffix
        if d=="W" and row=="":row=key
        item=Case(key,group,j,g,c,server,d,col,row,t,api,inp,cat,expected,cl,semantic,mode,extra)
        cases.append(item)
        return item
    def s(g,col,row,value):
        k=(g,col,row)
        if k in seeds and seeds[k]!=value:raise ValueError("seed collision")
        seeds[k]=value
    # G01/02: 180 writes and 180 independent seeded reads.
    for j,g in (("UTC","+08:00"),("Asia/Shanghai","-05:00"),("America/New_York","+00:00")):
        for c,(sample,e),col in product(BASE_CONFIGS,T.items(),("dt6","ts6")):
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
    # G05 API, explicitly bound SQL type, text and NULL. Fixed Shanghai JVM and UTC C/S.
    j="Asia/Shanghai";g="+00:00";c="C07";e=T["T1"]
    for server,t,col,api in product((False,True),("timestamp","ldt"),("dt6","ts6"),("object","objectIntTimestamp","objectSqlTimestamp","objectMysqlDatetime")):
        value=local(e,"Asia/Shanghai") if t=="ldt" or api=="objectMysqlDatetime" else local(e,"UTC")
        add("G05_API",j,g,c,server,"W",col,"",t,api,input_for(t,e),"RESULT",sql_dt(value))
    for server,col,value in product((False,True),("dt6","ts6"),("2026-12-31 17:30:00","2027-01-01 01:30:00","2027-01-01 01:30:00+08:00")):
        val="2026-12-31 17:30:00" if value.endswith("+08:00") else value
        add("G05_TEXT",j,g,c,server,"W",col,"","string","string",value,"RESULT",val+".000000")
    for server,(col,val,expected) in product((False,True),(("date","2027-01-01","2027-01-01"),("time6","09:30:00","09:30:00.000000"),("bigint",str(e*1000),str(e*1000)))):
        add("G05_TEXT",j,g,c,server,"W",col,"","string","string",val,"RESULT",expected)
    for server in (False,True):
        add("G05_LONG",j,g,c,server,"W","bigint","","long","long",str(e*1000),"RESULT",str(e*1000))
        for col in FIELDS:
            w=add("G05_NULL",j,g,c,server,"W",col,"","null","null","","RESULT","NULL")
            # Read NULL from an independently seeded NULL row, not the JDBC-written row.
            row="seed-null-"+col
            s(g,col,row,"NULL")
            getter={"dt6":"timestamp","ts6":"timestamp","date":"date","time6":"time","bigint":"long"}[col]
            for api in ("object","string",getter):
                v="0" if api=="long" else "<NULL>"
                cl="java.lang.Long" if api=="long" else "<NULL>"
                add("G05_NULL",j,g,c,server,"R",col,row,"long" if api=="long" else "string",api,"","NULL",v,cl)
            if col=="bigint":
                s(g,col,"seed-non-null-zero","0")
                add("G05_NULL",j,g,c,server,"R",col,"seed-non-null-zero","long","long","","RESULT","0","java.lang.Long")
    # Date/Time calendar paths. Direct field-write semantics are fixed by source.
    # Read of legacy objects through a Calendar may project into a different JVM local
    # field; preserve the exact underlying millis, class and local value as OBSERVE.
    for server,t,cal,construction in product((False,True),("sqlDate","sqlTime"),("","UTC","Asia/Shanghai"),("epoch","local")):
        col="date" if t=="sqlDate" else "time6";api=("date" if t=="sqlDate" else "time")+("@"+cal if cal else "")
        typ=t+"Epoch" if construction=="epoch" else t
        if construction=="epoch":
            inp=iso(e)+"Z";instant_e=e
        else:
            inp="2027-01-01" if t=="sqlDate" else "09:30:00"
            d=datetime(2027,1,1) if t=="sqlDate" else datetime(1970,1,1,9,30)
            instant_e=instant(d,j)
        d=local(instant_e,cal or j)
        expected=d.date().isoformat() if col=="date" else d.time().isoformat(timespec="seconds")+".000000"
        add("G05_LEGACY",j,g,c,server,"W",col,"",typ,api,inp,"RESULT",expected)
        if construction=="local":
            row="seed-legacy-"+col;s(g,col,row,"2027-01-01" if col=="date" else "09:30:00.000000")
            add("G05_LEGACY",j,g,c,server,"R",col,row,t,api,"","OBSERVE","")
    # G06 precision: freeze both direct and two-step outcomes. Differing
    # candidates are OBSERVE rather than choosing a truth from actual output.
    j="UTC";g="+00:00";c="C07"
    precision_bases=((datetime(2026,12,31,23,59,59),NANOS),(datetime(2024,2,29,23,59,59),(999999500,)))
    for base_dt,ns in precision_bases:
        for server,mode,t,family,fsp,n in product((False,True),(MODE,TRUNCATE),("timestamp","ldt"),("dt","ts"),(0,3,6),ns):
            if base_dt.year==2024 and (t,family) not in (("timestamp","ts"),("ldt","dt")):continue
            col=family+str(fsp);inp=base_dt.isoformat(timespec="seconds")+f".{n:09d}"+("Z" if t=="timestamp" else "")
            candidates=precision_candidates(base_dt,n,fsp,mode==TRUNCATE)
            cat="RESULT" if len(candidates)==1 else "OBSERVE"
            add("G06_PREC",j,g,c,server,"W",col,"",t,"timestamp" if t=="timestamp" else "object",inp,cat,candidates[0] if cat=="RESULT" else "",mode=mode)
            # Both possible values get independently generated read seeds.
            for candidate in candidates:
                row="seed-prec-"+str(len(seeds)+1)
                s(g,col,row,candidate)
                add("G06_PREC",j,g,c,server,"R",col,row,t,"typed","", "RESULT",typed_sql(t,candidate),CLASS[t],mode=mode)
    for server,mode,t,n in product((False,True),(MODE,TRUNCATE),("timestamp","ldt"),(123456000,999999500)):
        base_dt=datetime(2026,12,31,17,30,0) if n==123456000 else datetime(2026,12,31,23,59,59);col="ts6" if t=="timestamp" else "dt6"
        inp=base_dt.isoformat(timespec="seconds")+f".{n:09d}"+("Z" if t=="timestamp" else "")
        add("G06_NOFRAC",j,g,c,server,"W",col,"",t,"timestamp" if t=="timestamp" else "object",inp,"RESULT",precision_value(base_dt,0,6),mode=mode,extra="sendFractionalSeconds=false")
    # TIME and Duration. LocalTime has a distinct domain; preserve unsupported
    # legacy behavior as observation rather than accepting data loss.
    times=(("00:00:00",0),("09:30:00",34200),("23:59:59",86399),("24:00:00",86400),("36:30:00",131400),("-01:30:00",-5400),("12:30:00.123456",45000))
    for server,(v,seconds) in product((False,True),times):
        db=v if "." in v else v+".000000";row="seed-duration-"+str(seconds)
        s(g,"time6",row,db)
        for t,api in (("string","string"),("sqlTime","time"),("time","typed"),("duration","typed")):
            if t=="duration":cat="RESULT";expected=enc(seconds,123456000 if "." in v else 0);cl="java.time.Duration"
            elif t=="time" and 0<=seconds<86400:cat="RESULT";expected=db+"000";cl=CLASS[t]
            elif t=="time":cat="REJECT";expected="";cl=""
            else:cat="OBSERVE";expected="";cl=""
            add("G06_TIME",j,g,c,server,"R","time6",row,t,api,"",cat,expected,cl)
    for server,(v,db) in product((False,True),(("PT36H30M","36:30:00.000000"),("PT-90M","-01:30:00.000000"),("PT12H30M0.123456S","12:30:00.123456"))):
        add("G06_DURATION",j,g,c,server,"W","time6","","duration","object",v,"RESULT",db)
    for server,number in product((False,True),(1798738200,1798738200000,1798738200000000,1798738200123456,0,-1,2147483648,-2**63,2**63-1)):
        v=str(number);row="seed-int-"+v;s(g,"bigint",row,v)
        add("G06_BIGINT",j,g,c,server,"W","bigint","","long","long",v,"RESULT",v)
        for api in ("long","typed"):add("G06_BIGINT",j,g,c,server,"R","bigint",row,"long",api,"","RESULT",v,CLASS["long"])
    # R/E baseline mapping in genuine server prepared statements. Reuse
    # independent seeds, never a successful JDBC insert as a read fixture.
    for x in tuple(cases):
        if x.group in ("G03","G04") and x.category!="OBSERVE":
            add("G05_BINARY",x.jvm,x.global_,x.config,True,x.direction,x.column,
                "" if x.direction=="W" else x.row,x.java_type,x.api,x.input,x.category,x.expected,x.expected_class)
    # Range contracts. Column bounds are from RPT-07, not learned from JDBC.
    j="UTC";g="+00:00";c="C07"
    for server,t,col,sec in product((False,True),("timestamp","instant"),("ts0","ts6"),(-1,0,1,2147483647,2147483648,4102444800)):
        inp=iso(sec)+"Z"
        legal=1<=sec<=2147483647
        val=precision_value(local(sec,"UTC"),0,int(col[-1]))
        add("G06_RANGE",j,g,c,server,"W",col,"",t,"timestamp" if t=="timestamp" else "object",inp,"RESULT" if legal else "REJECT",val if legal else "")
        if legal:
            row="seed-range-"+col+"-"+str(sec);s(g,col,row,val)
            add("G06_RANGE",j,g,c,server,"R",col,row,"timestamp","timestamp","","RESULT",enc(sec),CLASS["timestamp"])
    for server,t,n in product((False,True),("timestamp","instant"),(499999000,999999000)):
        sec=2147483647
        inp=iso(sec)+f".{n:09d}Z"
        val=precision_value(local(sec,"UTC"),n,6)
        add("G06_RANGE",j,g,c,server,"W","ts6","",t,"timestamp" if t=="timestamp" else "object",inp,"RESULT" if n==499999000 else "OBSERVE",val if n==499999000 else "")
    for server,col,day in product((False,True),("dt0","dt6"),("1000-01-01","9999-12-31","2100-01-01","0999-12-31","+10000-01-01")):
        inp=day+"T00:00:00";legal=day[:4] in ("1000","9999","2100")
        val=day+" 00:00:00"+(".000000" if col=="dt6" else "")
        add("G06_RANGE",j,g,c,server,"W",col,"","ldt","object",inp,"RESULT" if legal else "OBSERVE",val if legal else "")
        if legal:
            row="seed-range-"+col+"-"+day;s(g,col,row,val)
            add("G06_RANGE",j,g,c,server,"R",col,row,"ldt","typed","","RESULT",day+"T00:00:00.000000000",CLASS["ldt"])
    # DST: two environments per region; explicit offset CLI seeds retain
    # distinct instants even when the Session presentation is identical.
    for tag,z,named,gap,fold,offsets in FOLDS:
        for j,c in (("UTC",named),(z,"C07")):
            conn,sess,preserve=config(j,g,c)
            for server,col,value in product((False,True),("dt6","ts6"),(gap,fold)):
                cat="RESULT" if col=="dt6" else "OBSERVE" if c==named else "CONTROL"
                v=value.replace("T"," ")+".000000"
                add("G06_DST",j,g,c,server,"W",col,"","ldt","object",value,cat,v if cat!="OBSERVE" else "")
            for i,off in enumerate(offsets):
                fd=datetime.fromisoformat(fold)
                sec=instant(fd,off)
                inputs={"timestamp":iso(sec)+"Z","instant":iso(sec)+"Z","odt":fold+off,"zdt":fold+off+"["+z+"]"}
                for server,col,t in product((False,True),("dt6","ts6"),inputs):
                    cat="RESULT"
                    if (col=="ts6" and c==named) or (j==z and t!="timestamp"):cat="OBSERVE"
                    v=sql_dt(local(sec,conn)) if col=="dt6" else sql_dt(local(sec,"UTC"))
                    add("G06_DST",j,g,c,server,"W",col,"",t,"timestamp" if t=="timestamp" else "object",inputs[t],cat,v if cat=="RESULT" else "")
                tsrow=f"seed-fold-{tag}-{i}-ts";s(g,"ts6",tsrow,sql_dt(local(sec,"UTC")))
                dtrow=f"seed-fold-{tag}-{i}-dt";s(g,"dt6",dtrow,fold.replace("T"," ")+".000000")
                for server,col,t in product((False,True),("dt6","ts6"),("timestamp","ldt","odt","zdt","instant")):
                    row=tsrow if col=="ts6" else dtrow
                    visible=local(sec,sess) if col=="ts6" else fd
                    cat="RESULT";api="instantViaTimestamp" if t=="instant" else "typed"
                    if t=="ldt":v=ldt(visible)
                    elif c==named:cat="OBSERVE";v=""
                    else:
                        re=instant(visible,"UTC");v=enc(re)
                        if t=="odt":v+="|Z"
                        if t=="zdt":v+="|Z|UTC"
                    add("G06_DST",j,g,c,server,"R",col,row,t,api,"",cat,v,CLASS[t] if cat=="RESULT" else "")
    # Additional driver options, isolated from the primary configuration matrix.
    j="UTC";g="+00:00";c="C07"
    for server,treat in product((False,True),("false","true")):
        extra="treatMysqlDatetimeAsTimestamp="+treat
        row="seed-map-dt6"
        cl="ldt" if treat=="false" else "timestamp"
        val=ldt(local(e,"Asia/Shanghai")) if cl=="ldt" else enc(e+28800)
        add("G06_PROP",j,g,c,server,"R","dt6",row,cl,"object","","RESULT",val,CLASS[cl],extra=extra)
        add("G06_PROP",j,g,c,server,"R","dt6",row,"ldt","typed","","RESULT",ldt(local(e,"Asia/Shanghai")),CLASS["ldt"],extra=extra)
        for col in ("dt6","ts6"):
            add("G06_PROP",j,g,c,server,"W",col,"","utilDate","object",iso(e)+"Z","RESULT" if treat=="true" else "OBSERVE",seed(col,e) if treat=="true" else "",extra="treatUtilDateAsTimestamp="+treat)
        for col in ("dt6","ts6","time6"):
            add("G06_PROP",j,g,c,server,"R",col,"seed-map-"+col,"string","string","","OBSERVE","",extra="noDatetimeStringSync="+treat)
    for server,col,frac,ftime,t in product((False,True),("time0","time3","time6"),("false","true"),("false","true"),("sqlTimeEpoch","time")):
        inp="1970-01-01T09:30:00.123Z" if t=="sqlTimeEpoch" else "09:30:00.123456500"
        add("G06_TIME_PREC",j,g,c,server,"W",col,"",t,"time" if t=="sqlTimeEpoch" else "object",inp,"OBSERVE","",
            extra="sendFractionalSeconds="+frac+";sendFractionalSecondsForTime="+ftime)
    # Zero temporal literals are independently seeded only in an explicitly
    # non-strict CLI Session. They are not SQL NULL. ROUND for the legacy
    # Calendar-based Timestamp has a separate observed epoch, not a guessed
    # proleptic-Gregorian value.
    for col,t in (("date","sqlDate"),("dt6","timestamp"),("ts6","timestamp")):
        row="seed-zero-"+col;zero="0000-00-00"+(" 00:00:00.000000" if col!="date" else "")
        s(g,col,row,zero)
        for server,behavior in product((False,True),("EXCEPTION","CONVERT_TO_NULL","ROUND")):
            cat="REJECT" if behavior=="EXCEPTION" else "NULL_CONVERSION" if behavior=="CONVERT_TO_NULL" else "OBSERVE"
            add("G06_ZERO",j,g,c,server,"R",col,row,t,"typed","",cat,"<NULL>" if cat=="NULL_CONVERSION" else "","<NULL>" if cat=="NULL_CONVERSION" else "",extra="zeroDateTimeBehavior="+behavior)
            if behavior=="ROUND":
                modern="date" if col=="date" else "ldt"
                expected="0001-01-01" if modern=="date" else "0001-01-01T00:00:00.000000000"
                add("G06_ZERO",j,g,c,server,"R",col,row,modern,"typed","","RESULT",expected,CLASS[modern],extra="zeroDateTimeBehavior=ROUND")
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
        if t in ("odt","zdt"):
            # A separate typed read from another JVM for every core ODT/ZDT row.
            reader=JVM[(JVM.index(j)+1)%len(JVM)]
            conn,_,_=config(reader,g,c)
            typed_value=enc(e)+"|"+offset_text(e,conn)
            if t=="zdt":typed_value+="|"+conn
            add("G07_TYPED",reader,g,c,False,"R",col,w.row,t,"typed","","RESULT",typed_value,CLASS[t])
        if g=="+08:00" and sample=="T1":
            if j=="Asia/Shanghai" and k=="K2":
                add("G07_X","UTC",g,"C07",False,"R",col,w.row,rt,rapi,"","RESULT",val,cl,semantic=sk)
            elif j=="UTC" and k=="K3":
                add("G07_X","Asia/Shanghai",g,"C03",False,"R",col,w.row,rt,rapi,"","RESULT",val,cl,semantic=sk)
    counts=Counter((x.group,x.direction) for x in cases)
    expected={("G01_02","W"):180,("G01_02","R"):180,("G03","W"):55,("G04","R"):60,
      ("G05_CAL","W"):40,("G05_CAL","R"):40,("G05_API","W"):32,("G05_TEXT","W"):18,("G05_LONG","W"):2,
      ("G05_NULL","W"):10,("G05_NULL","R"):32,("G05_LEGACY","W"):24,("G05_LEGACY","R"):12,
      ("G06_PREC","W"):504,("G06_PREC","R"):512,("G06_NOFRAC","W"):16,("G06_TIME","R"):56,
      ("G06_DURATION","W"):6,("G06_BIGINT","W"):18,("G06_BIGINT","R"):36,
      ("G05_BINARY","W"):17,("G05_BINARY","R"):25,("G06_RANGE","W"):76,("G06_RANGE","R"):28,
      ("G06_DST","W"):160,("G06_DST","R"):160,("G06_PROP","W"):8,("G06_PROP","R"):20,
      ("G06_TIME_PREC","W"):48,("G06_ZERO","R"):24,("G07_W","W"):810,("G07_R","R"):4050,("G07_X","R"):18,("G07_TYPED","R"):180}
    if counts!=expected or len({x.key for x in cases})!=len(cases) or len(cases)!=7457:
        raise ValueError(f"matrix drift: {counts}")
    mode_counts=Counter((x.group,x.direction,x.mode) for x in cases if x.group in ("G06_PREC","G06_NOFRAC"))
    fixed_modes={("G06_PREC","W",MODE):252,("G06_PREC","W",TRUNCATE):252,
                 ("G06_PREC","R",MODE):260,("G06_PREC","R",TRUNCATE):252,
                 ("G06_NOFRAC","W",MODE):8,("G06_NOFRAC","W",TRUNCATE):8}
    if mode_counts!=fixed_modes:raise ValueError(f"precision SQL mode coverage drift: {mode_counts}")
    return cases,seeds

# Configuration-specialty cases do not rely on the ordinary Probe completing
# a connection. Their success/rejection and mutation evidence is separate.
CONFIG_CASES = (
 ("ALIAS_ONLY","m01","Asia/Shanghai","-05:00","inspect","serverTimezone=UTC;forceConnectionTimeZoneToSession=false;preserveInstants=true","UTC","-05:00","OK"),
 ("ALIAS_SAME","m01","Asia/Shanghai","-05:00","inspect","connectionTimeZone=UTC;serverTimezone=UTC;forceConnectionTimeZoneToSession=false;preserveInstants=true","UTC","-05:00","OK"),
 ("ALIAS_CONFLICT","m01","Asia/Shanghai","-05:00","inspect","connectionTimeZone=UTC;serverTimezone=Asia/Shanghai","?","?","OBSERVE"),
 ("INVALID_ZONE","m01","UTC","-05:00","inspect","connectionTimeZone=Lab/Invalid_Zone","?","?","REJECT"),
 ("FORCE_ISOLATION","m01","Asia/Shanghai","-05:00","inspect","connectionTimeZone=LOCAL;forceConnectionTimeZoneToSession=true;preserveInstants=true","Asia/Shanghai","Asia/Shanghai","OK"),
 ("NEG_ROUNDTRIP","m01","Asia/Shanghai","-05:00","roundtrip","","Asia/Shanghai","-05:00","OK"),
 ("SESSION_CHANGE","m01","Asia/Shanghai","-05:00","mutate","connectionTimeZone=UTC;forceConnectionTimeZoneToSession=true;preserveInstants=true","UTC","UTC","OK"),
 ("SESSION_RECONNECT","m01","Asia/Shanghai","-05:00","inspect","connectionTimeZone=UTC;forceConnectionTimeZoneToSession=true;preserveInstants=true","UTC","UTC","OK"),
 ("SERVER_SYSTEM_SH","m05","UTC","SYSTEM","inspect","connectionTimeZone=SERVER;forceConnectionTimeZoneToSession=true;preserveInstants=true","?","SYSTEM","OBSERVE"),
 ("SERVER_SYSTEM_NY","m09","UTC","SYSTEM","inspect","connectionTimeZone=SERVER;forceConnectionTimeZoneToSession=false;preserveInstants=true","?","SYSTEM","OBSERVE"),
 ("NO_TABLE_NAMED","n01","UTC","SYSTEM","inspect","connectionTimeZone=Asia/Shanghai;forceConnectionTimeZoneToSession=true;preserveInstants=true","?","?","REJECT"),
 ("NO_TABLE_FIXED","n01","UTC","SYSTEM","inspect","connectionTimeZone=+05:30;forceConnectionTimeZoneToSession=true;preserveInstants=true","+05:30","+05:30","OK"),
 ("TABLE_NAMED","n02","UTC","SYSTEM","inspect","connectionTimeZone=Asia/Shanghai;forceConnectionTimeZoneToSession=true;preserveInstants=true","Asia/Shanghai","Asia/Shanghai","OK"),
)

def manifest():
    cases,seeds=generate()
    return {"experiment":"EXP-08","scope":"formal-exp08-v1",
            "cases":[asdict(c) for c in cases],
            "configCases":[list(x) for x in CONFIG_CASES],
            "seeds":[{"global":g,"column":col,"row":row,"value":v,"input":FOLD_INPUTS.get(row,v)} for (g,col,row),v in sorted(seeds.items())]}

if __name__=="__main__":
    print(json.dumps(manifest(),ensure_ascii=False,indent=2))
