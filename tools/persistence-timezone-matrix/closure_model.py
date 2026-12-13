"""Frozen final evidence-only matrix; does not change candidate/supplement contracts."""
from datetime import datetime, timezone, timedelta

T="2026-12-31T17:30:00Z"
POLLUTED="2026-12-31T22:30:00Z"
E=1798738200
ROWS={
    "date":("day","DATE","java.util.Date","DateOnlyTypeHandler","setDate","getDate","DATE","2026-12-31T00:00:00Z","2026-12-31"),
    "time":("tm","TIME","java.util.Date","TimeOnlyTypeHandler","setTime","getTime","TIME","1970-01-01T17:30:00Z","17:30:00.000000"),
    "hint":("ts","DATE","java.time.Instant","InstantTypeHandler","setTimestamp","getTimestamp","TIMESTAMP",T,"2026-12-31 17:30:00.000000"),
    "exact":("ts","TIMESTAMP","java.time.Instant","Handlers$CalendarInstant","setTimestamp","getTimestamp","TIMESTAMP",T,"2026-12-31 17:30:00.000000"),
}
PROTOCOLS=("client","server")
XML_ENVS=(("UTC","+00:00"),("Asia/Shanghai","-05:00"))
POOL_KEYS=tuple("pool-"+mechanism+"-"+mode for mechanism in ("evict","kill") for mode in ("trace","plain"))
def batches():
    return [
        *[dict(module="mybatis-lab",main="ClosureNative",jvm="UTC",global_="+00:00",arg=p,mode="native") for p in PROTOCOLS],
        *[dict(module="mybatis-plus-lab",main="ClosureMp",jvm=j,global_=g,arg="xml-"+str(i),mode="xml") for i,(j,g) in enumerate(XML_ENVS)],
        dict(module="connection-pool-lab",main="ClosurePool",jvm="Asia/Shanghai",global_="-05:00",arg="pool",mode="pool"),
    ]
def manifest():
    return {"scope":"exp09-closure-v1","batches":batches(),"native":{k:list(v) for k,v in ROWS.items()},
            "serverCounterDelta":{"client":[0,0,0],"server":[8,8,8]},
            "xml":{"seed":{"ts":T,"epoch_ms":E*1000,"utc_dt":"2026-12-31 17:30:00.000000"},"normal":"OK","automatic":"22018","explicit":"OK"},
            "pool":{"keys":list(POOL_KEYS),"pollutedEpoch":E+18000,"replacementEpoch":E,
                    "pollutedReadback":T,"independentPollutedReadback":POLLUTED,"visibilityPolls":30},
            "formalAcceptance":False}
