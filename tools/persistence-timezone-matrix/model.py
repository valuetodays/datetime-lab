"""EXP-09 initial core slice. Independent model; no Java output is an oracle."""
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from collections import Counter
from dataclasses import dataclass, asdict

JVM=("UTC","Asia/Shanghai","America/New_York","Europe/London","Asia/Kolkata")
GLOBALS=("+00:00","+08:00","-05:00")
ENGINES=("mybatis","mp")
SAMPLES={"T1":"2026-12-31T17:30:00Z","T2":"2026-07-01T17:30:00Z"}
EPOCH=datetime(1970,1,1,tzinfo=timezone.utc)
DEFAULTS=tuple("W%02d"%n for n in range(1,10))
CUSTOM=tuple("H%02d"%n for n in range(1,7))
# column, SQL declaration, Java object class, handler simple name, actual bind API/type, read API
PATHS={
"W01":("v_instant","TIMESTAMP(6)","java.time.Instant","InstantTypeHandler","setTimestamp","TIMESTAMP","getTimestamp"),
"W02":("v_timestamp","TIMESTAMP(6)","java.sql.Timestamp","SqlTimestampTypeHandler","setTimestamp","TIMESTAMP","getTimestamp"),
"W03":("v_date","TIMESTAMP(6)","java.util.Date","DateTypeHandler","setTimestamp","TIMESTAMP","getTimestamp"),
"W04":("v_offset","TIMESTAMP(6)","java.time.OffsetDateTime","OffsetDateTimeTypeHandler","setObject","TIMESTAMP","getObject"),
"W05":("v_zoned","TIMESTAMP(6)","java.time.ZonedDateTime","ZonedDateTimeTypeHandler","setObject","TIMESTAMP","getObject"),
"W06":("v_local","DATETIME(6)","java.time.LocalDateTime","LocalDateTimeTypeHandler","setObject","DATETIME","getObject"),
"W07":("v_day","DATE","java.time.LocalDate","LocalDateTypeHandler","setObject","DATE","getObject"),
"W08":("v_time","TIME(6)","java.time.LocalTime","LocalTimeTypeHandler","setObject","TIME","getObject"),
"W09":("v_long","BIGINT","java.lang.Long","LongTypeHandler","setLong","BIGINT","getLong"),
"H01":("h_timestamp","TIMESTAMP(6)","java.time.Instant","TimestampInstant","setTimestamp","TIMESTAMP","getTimestamp"),
"H02":("h_calendar","TIMESTAMP(6)","java.time.Instant","CalendarInstant","setTimestamp","TIMESTAMP","getTimestamp"),
"H03":("h_datetime","DATETIME(6)","java.time.Instant","UtcDatetime","setObject","DATETIME","getObject"),
"H04":("h_millis","BIGINT","java.time.Instant","EpochMillis","setLong","BIGINT","getLong"),
"H05":("h_micros","BIGINT","java.time.Instant","EpochMicros","setLong","BIGINT","getLong"),
"H06":("h_business","DATETIME(6)","java.time.LocalDateTime","BusinessLocal","setObject","DATETIME","getObject"),
}
def zone(z):
    if z.startswith("GMT") and len(z)>3:z=z[3:]
    if z in ("Z","UTC","GMT","+00:00","-00:00","Etc/UTC"):return timezone.utc
    if z[0] in "+-" and len(z)==6:
        return timezone((1 if z[0]=="+" else -1)*timedelta(hours=int(z[1:3]),minutes=int(z[4:6])))
    return ZoneInfo(z)
def offsets(z):
    return tuple(int(dt(s).astimezone(zone(z)).utcoffset().total_seconds()) for s in SAMPLES)
def zone_match(a,b):
    try:
        if a==b:return True
        # Fixed offset aliases only; require named zone if its rules vary.
        if a in ("Z","GMT","UTC","Etc/UTC","GMT+00:00","+00:00","-00:00") and b in ("Z","GMT","UTC","Etc/UTC","GMT+00:00","+00:00","-00:00"):return True
        ao,bo=offsets(a),offsets(b)
        return ao==bo and ao[0]==ao[1] and (a.startswith(("+","-","GMT")) or b.startswith(("+","-","GMT")))
    except Exception:return False
def dt(s):return datetime.fromisoformat(SAMPLES.get(s,s).replace("Z","+00:00"))
def seconds(x):
    d=x.astimezone(timezone.utc)-EPOCH
    return d.days*86400+d.seconds
def text9(x):return x.strftime("%Y-%m-%dT%H:%M:%S")+".%06d000"%x.microsecond
def t9(x):return x.strftime("%H:%M:%S")+".%06d000"%x.microsecond
def iso(x):return x.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def semantic(path,s):
    x=dt(s);b=x.astimezone(ZoneInfo("Asia/Shanghai"))
    if path in ("W06","H06"):return text9(b)
    if path=="W07":return b.date().isoformat()
    if path=="W08":return t9(b)
    if path=="W09":return str(seconds(x)*1000)
    return iso(x)
def stored(path,s,reader="+00:00"):
    x=dt(s);b=x.astimezone(ZoneInfo("Asia/Shanghai"));typ=PATHS[path][1]
    if typ.startswith("TIMESTAMP"):return x.astimezone(zone(reader)).strftime("%Y-%m-%d %H:%M:%S")+".000000"
    if typ.startswith("DATETIME"):
        v=x if path=="H03" else b
        return v.strftime("%Y-%m-%d %H:%M:%S")+".000000"
    if typ=="DATE":return b.date().isoformat()
    if typ.startswith("TIME"):return b.strftime("%H:%M:%S")+".000000"
    if typ=="BIGINT":return str(seconds(x)*(1000000 if path=="H05" else 1000))
    raise ValueError(path)
@dataclass(frozen=True)
class Case:
    key:str
    group:str
    engine:str
    jvm:str
    global_:str
    contract:str
    path:str
    sample:str
    op:str
    row:str
    def wire(self):
        return "\t".join((self.key,self.op,self.row,self.path,SAMPLES[self.sample]))
def generate():
    writes=[];reads=[];rows={}
    def w(group,engine,j,g,k,p,s):
        key="-".join((group,engine,str(JVM.index(j)),str(GLOBALS.index(g)),k,p,s))
        if key in rows:raise ValueError("duplicate writer")
        a=Case(key+"-W",group,engine,j,g,k,p,s,"W",key);writes.append(a);rows[key]=a;return a
    def r(a,engine,j,k,tag):
        reads.append(Case("-".join((a.row,"R",tag,engine,str(JVM.index(j)),k)),a.group,engine,j,a.global_,k,a.path,a.sample,"R",a.row))
    main={}
    for g in GLOBALS:
        for j in JVM:
            for e in ENGINES:
                for p in DEFAULTS:
                    for s in SAMPLES:
                        a=w("G09",e,j,g,"K3",p,s);main[e,j,g,p,s]=a
                        for reader in JVM:r(a,e,reader,"K3","same")
            for p in CUSTOM:
                for s in SAMPLES:
                    a=w("G04","mybatis",j,g,"K3",p,s)
                    for reader in JVM:r(a,"mybatis",reader,"K3","same")
    extra={}
    for j,g in ((JVM[0],GLOBALS[1]),(JVM[1],GLOBALS[2]),(JVM[2],GLOBALS[0])):
        for k in ("K1","K2"):
            for e in ENGINES:
                for p in DEFAULTS:
                    for s in SAMPLES:
                        a=w("G09",e,j,g,k,p,s);extra[e,j,g,k,p,s]=a
                        r(a,e,JVM[(JVM.index(j)+1)%len(JVM)],k,"target")
    j,g=JVM[1],GLOBALS[2]
    for e in ENGINES:
        for p in DEFAULTS:
            r(main[e,j,g,p,"T1"],ENGINES[1-ENGINES.index(e)],JVM[0],"K3","crossframework")
            for k in ("K1","K2"):
                r(extra[e,j,g,k,p,"T1"],e,JVM[0],"K3","crosscontract")
                r(main[e,JVM[0],g,p,"T1"],e,j,k,"crosscontract")
    cases=writes+reads
    if len({a.key for a in cases})!=len(cases):raise ValueError("duplicate case key")
    if Counter((a.group,a.op) for a in cases)!=Counter({("G09","W"):756,("G09","R"):3006,("G04","W"):180,("G04","R"):900}):raise ValueError("matrix count")
    return cases
def manifest():
    from audit_model import audit_batches,audit_keys,config_batches,CONFIGS,lifecycle_batches,LIFE_CONFIGS
    from matrix_model import manifest as matrix_manifest
    from audit_model import REP,prefix
    special_batches=lambda:[{"jvm":j,"global":g,"prefix":prefix("sp",j,g)} for j,g in REP]
    return {"scope":"exp09-candidate-v1","matrix":matrix_manifest(),"mpSpecialtyBatches":special_batches(),"negativeControls":["NEG%02d"%i for i in range(1,18)],"cases":[asdict(a) for a in generate()],
            "auditBatches":audit_batches(),"auditKeys":audit_keys(),"configBatches":config_batches(),"configs":list(CONFIGS),"lifecycleBatches":lifecycle_batches(),"lifecycleConfigs":list(LIFE_CONFIGS),
            "pool":[{"jvm":j,"global":g,"id":"pool-%d-%d"%(JVM.index(j),GLOBALS.index(g))} for g in GLOBALS for j in JVM],
            "formalAcceptance":False}
def contract(c):
    return {"K1":(c.global_,c.global_,"SERVER","false"),"K2":(c.jvm,c.jvm,"LOCAL","true"),"K3":("UTC","UTC","UTC","true")}[c.contract]
