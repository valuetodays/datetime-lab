"""Independent EXP-09 G05/G06/G07 model. No measured value used as expected value."""
from datetime import timedelta,timezone,datetime
from model import JVM,GLOBALS,zone,dt,iso,text9,seconds,offsets

T=dt("T1");U=T+timedelta(seconds=60);B="Asia/Shanghai"
APP_SCENARIOS=("fresh","loaded","overwrite","explicit","disabled","wrong-zone","wrapper","custom","dynamic")
APP_UPDATES=("fresh","loaded","overwrite","wrapper","custom")
DB_SCENARIOS=("omit","explicit","null","now","utc","changed","noop","preserve","force","required")
DB_UPDATES=("changed","noop","preserve","force")
CONFIGS=("P01","P02","P03","P04","P05","P06","P07","P08","P02_FALSE")
REP=((JVM[0],GLOBALS[1]),(JVM[1],GLOBALS[2]),(JVM[2],GLOBALS[0]))
N="<NULL>"
def prefix(mode,j,g,s=None):
    return mode+"-%d-%d"%(JVM.index(j),GLOBALS.index(g))+("" if s is None else "-%d"%GLOBALS.index(s))
def audit_batches():
    return [{"mode":"app","jvm":j,"global":g,"session":"+00:00","prefix":prefix("app",j,g)}
            for g in GLOBALS for j in JVM]+[
            {"mode":"db","jvm":j,"global":g,"session":"+00:00","prefix":prefix("db",j,g,"+00:00")}
            for g in GLOBALS for j in JVM]+[
            {"mode":"db","jvm":j,"global":g,"session":s,"prefix":prefix("db",j,g,s)}
            for j,g,s in ((JVM[1],GLOBALS[2],"+08:00"),(JVM[2],GLOBALS[0],"-05:00"))]
def config_batches():
    return [{"jvm":j,"global":g,"prefix":prefix("cfg",j,g)} for j,g in REP]
def local(x,z):return text9(x.astimezone(zone(z)))
def addoffset(x,z):return x+ x.astimezone(zone(z)).utcoffset()
def suboffset(x,z):return x- x.astimezone(zone(z)).utcoffset()
def app_values(scenario,stage,j):
    if scenario=="dynamic":return None
    if scenario=="disabled":return ["a",N,N,N,N,N,N]
    c=T-timedelta(seconds=30) if scenario=="explicit" else T
    z=j if scenario=="wrong-zone" else B
    u=U if stage!="insert" and scenario in ("fresh","overwrite","custom") else T
    payload="a" if stage=="insert" else "c" if stage=="without" else "b"
    return [payload,iso(c),iso(u),local(c,z),local(u,z),N,N]
def db_values(scenario,stage,s,storage=False):
    # driver C=UTC and actual S is deliberately altered for non-UTC controls.
    if scenario=="dynamic":return None
    if scenario=="null":return ["a",N,N,N,N]
    c=T-timedelta(seconds=30) if scenario=="explicit" else T
    u=U if stage=="update" and scenario in ("changed","force") else c
    payload="b" if stage=="update" and scenario in ("changed","preserve") else "a"
    if scenario in ("utc","explicit"):
        ci,ui=(suboffset(c,s),suboffset(u,s)) if storage else (c,u)
    else:
        ci,ui=(c,u) if storage else (addoffset(c,s),addoffset(u,s))
    cl,ul=(local(c,"UTC"),local(u,"UTC")) if scenario=="utc" else (local(c,s),local(u,s))
    return [payload,iso(ci),iso(ui),cl,ul]
def config_state(p,j,g):
    # Returns C, S, raw property, force, preserve and effective encoder zone.
    c,s,raw,force={
        "P01":(j,g,"null","false"),"P02":("UTC","UTC","UTC","true"),
        "P03":("UTC","UTC","UTC","false"),"P04":("UTC",g,"UTC","false"),
        "P05":(g,g,"SERVER","false"),"P06":(j,j,"LOCAL","true"),
        "P07":("UTC","-05:00","UTC","true"),"P08":(g,"UTC","SERVER","false"),
        "P02_FALSE":("UTC","UTC","UTC","true")}[p]
    return c,s,raw,force,"false" if p=="P02_FALSE" else "true",j if p=="P02_FALSE" else c
def config_epoch(p,j,g,sample):
    c,s,raw,force,preserve,w=config_state(p,j,g);x=dt(sample)
    return seconds(x)+int((x.astimezone(zone(w)).utcoffset()-x.astimezone(zone(s)).utcoffset()).total_seconds())
def audit_keys():
    result=[]
    for b in audit_batches():
        p=b["prefix"];mode=b["mode"]
        if mode=="app":
            for s in APP_SCENARIOS:
                result.extend([p+"-"+s+"-insert",p+"-"+s+"-insert-memory"])
                if s in APP_UPDATES:result.append(p+"-"+s+"-update")
                if s=="custom":result.append(p+"-"+s+"-without")
        else:
            for s in DB_SCENARIOS:
                result.append(p+"-"+s+"-insert")
                if s in ("omit","explicit"):result.append(p+"-"+s+"-insert-memory")
                if s in DB_UPDATES:result.append(p+"-"+s+"-update")
            result.append(p+"-dynamic-insert")
    if len(result)!=len(set(result)):raise ValueError("duplicate audit key")
    return result

LIFE_CONFIGS=("P01","P02","P03","P04","P05")
def lifecycle_batches():
    return [{"jvm":j,"global":g,"prefix":prefix("life",j,g),"next":"-05:00" if g=="+08:00" else "+08:00"} for g in GLOBALS for j in JVM]
