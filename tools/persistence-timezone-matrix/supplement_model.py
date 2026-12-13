"""Independent frozen supplemental input and rules; do not derive expectations from Java output."""
from datetime import datetime,timezone
from model import JVM,GLOBALS,dt,seconds,zone
from audit_model import CONFIGS,REP,config_epoch

ZONES=("UTC","Asia/Shanghai","America/New_York","Europe/London","Asia/Kolkata","-05:00")
def cal_key(z):return "cal-"+ "".join(c if c.isascii() and c.isalnum() else "_" for c in z)
def cal_epoch(z,s):
    # Calendar UTC writes a local wall value; actual S interprets that value.
    x=dt(s)
    local=x.replace(tzinfo=None).replace(tzinfo=zone(z))
    return seconds(local)
def batches():
    out=[dict(module="mybatis-lab",main="SupplementNative",mode="registry",jvm="UTC",global_="+00:00",prefix="registry"),
         dict(module="mybatis-lab",main="SupplementNative",mode="calendar",jvm="Asia/Shanghai",global_="+00:00",prefix="calendar")]
    for i,(j,g) in enumerate(REP):
        for mode in ("epoch","audit","configs","dual","representative"):
            out.append(dict(module="mybatis-lab" if mode=="representative" else "mybatis-plus-lab" if mode in ("epoch","audit") else "connection-pool-lab",
               main="SupplementNative" if mode=="representative" else "SupplementMp" if mode in ("epoch","audit") else "SupplementPool",mode=mode,jvm=j,global_=g,prefix="sup-"+str(i)+"-"+mode))
    out.append(dict(module="connection-pool-lab",main="SupplementPool",mode="natural",jvm="UTC",global_="+00:00",prefix="sup-natural"))
    return out
def expected_rows(b):
    p=b["prefix"];m=b["mode"]
    if m=="representative":return {p+"-"+k+"-"+method+"-"+col+"-"+s:seconds(dt(s)) for k in ("K1","K2","K3") for method in ("mapper","raw") for col in ("ts6","dt6") for s in ("T1","T2")}
    if m=="calendar":return {cal_key(z)+"-"+s:cal_epoch(z,s) for z in ZONES for s in ("T1","T2")}
    if m=="configs":return {p+"-"+c+"-"+trace+"-"+s:config_epoch(c,b["jvm"],b["global_"],s)
        for c in CONFIGS for trace in ("trace","plain") for s in ("T1","T2")}
    if m=="dual":return {p+"-a":1798738200,p+"-b":1798738200}
    if m=="natural":return {p+"-life-final":1798738200,p+"-idle-final":1798738200}
    if m=="epoch":return {p+"-global":1798738200000,p+"-seed":1798738260000}
    if m=="audit":return {p+"-omit":1798738260,p+"-fill":1798738200,p+"-null":None}
    return {}
def manifest():
    return {"scope":"exp09-supplement-v1","batches":[dict(b,rows=expected_rows(b)) for b in batches()],
            "registry":[["only","InstantTypeHandler","OnlyBigint","InstantTypeHandler"],["both","Both","Both","Both"],
                         ["only-both","Both","Both","Both"],["both-only","Both","OnlyBigint","Both"]],
            "dateSeed":"2027-01-01","auditLocal":{"omit":"2026-12-31 17:31:00.000000","fill":"2027-01-01 01:30:00.000000","null":None},"natural":{"maxLifetimeMs":30000,"idleTimeoutMs":10000,"polls":45,"intervalMs":1000,"classification":"OBSERVE"},
            "representativeRule":"TS retains E, DT keeps wall(E, C); matching C/S under K1/K2/K3; both read E","formalAcceptance":False}
