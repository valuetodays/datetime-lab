"""Frozen independent G02/G04 fixtures and integer epoch arithmetic."""
from dataclasses import dataclass,asdict
from datetime import datetime,timezone,timedelta
from model import PATHS,DEFAULTS,CUSTOM,JVM,GLOBALS,SAMPLES,zone,dt,seconds,text9,t9
from collections import defaultdict

T1=SAMPLES["T1"]
T4="2026-12-31T17:30:00.123456Z"
N="<NULL>"
COLS={"dt6":"DATETIME(6)","ts6":"TIMESTAMP(6)","day":"DATE","tm6":"TIME(6)","num":"BIGINT","dt0":"DATETIME(0)","dt3":"DATETIME(3)","ts0":"TIMESTAMP(0)","ts3":"TIMESTAMP(3)"}
BASE_COLS=("dt6","ts6","day","tm6","num")
CORE=dict(zip(DEFAULTS,("ts6","ts6","ts6","ts6","ts6","dt6","day","tm6","num")))
HCORE=dict(zip(CUSTOM,("ts6","ts6","dt6","num","num","dt6")))
SEED={"dt6":"2027-01-01 01:30:00.000000","ts6":"2026-12-31 17:30:00.000000","day":"2027-01-01","tm6":"01:30:00.000000","num":"1798738200000"}
MIN=-2**63;MAX=2**63-1
def ep(value):
    if value in ("MIN","MAX"):raise ValueError("use units")
    x=value.removeprefix("NY:")
    head,sep,tail=x[:-1].partition(".")
    d=datetime.fromisoformat(head).replace(tzinfo=timezone.utc)
    return seconds(d)*10**9+int((tail+"000000000")[:9])
def pair(n):return "%d:%09d"%divmod(n,10**9)
def from_nanos(n):return datetime.fromtimestamp(n//10**9,timezone.utc).replace(microsecond=(n%10**9)//1000)
def java_time(n):
    d=from_nanos(n);fraction=n%10**9
    return d.strftime("%Y-%m-%dT%H:%M:%S")+("" if not fraction else ".%03d"%(fraction//10**6) if fraction%10**6==0 else ".%06d"%(fraction//1000) if fraction%1000==0 else ".%09d"%fraction)+"Z"
def sql_time(n,fsp,z="UTC"):
    d=from_nanos(n).astimezone(zone(z));head=d.strftime("%Y-%m-%d %H:%M:%S")
    return head+("."+("%09d"%(n%10**9))[:fsp] if fsp else "")
def quant(n,fsp,mode):
    unit=10**(9-fsp)
    return ((n if mode=="truncate" else n+unit//2)//unit)*unit
def source_nanos(path,s):
    if s in ("MIN","MAX"):
        return (MIN if s=="MIN" else MAX)*(10**6 if path=="H04" else 1000)
    n=ep(s)
    return n//10**6*10**6 if path=="W03" else n
def norm_local(n,z):
    return text9(from_nanos(n).astimezone(zone(z)))
def semantic(path,s):
    if s=="NULL":return N
    n=source_nanos(path,s)
    if path in ("W06","H06"):return norm_local(n,"America/New_York" if s.startswith("NY:") else "Asia/Shanghai")
    b=from_nanos(n).astimezone(zone("Asia/Shanghai")) if path in ("W07","W08") else None
    if path=="W07":return b.date().isoformat()
    if path=="W08":return t9(b)
    if path=="W09":return str(n//10**6)
    # Extreme values are represented by the independent integer pair.
    if s in ("MIN","MAX"):return None
    return java_time(n)
@dataclass(frozen=True)
class MatrixCase:
    key:str
    mode:str
    protocol:str
    precision:str
    jvm:str
    op:str
    row:str
    path:str
    column:str
    sample:str
    category:str
    expected:str|None
    epoch:str|None=None
    stored:str|None=None
    consistency:str|None=None
    def wire(self):return "\t".join((self.key,self.op,self.row,self.path,self.column,self.sample))
def normal_write(p,c):
    if c==CORE[p]:
        n=ep(T1)
        return {"ts6":sql_time(n,6),"dt6":sql_time(n,6,"Asia/Shanghai"),"day":SEED["day"],"tm6":SEED["tm6"],"num":SEED["num"]}[c]
    if c=="dt6" and p in ("W01","W02","W03"):return sql_time(ep(T1),6)
    return None
def normal_read(p,c):
    if c==CORE[p]:
        return semantic(p,T1),pair(ep(T1)) if p in DEFAULTS[:5] else None
    if c=="dt6" and p in ("W01","W02","W03"):
        n=ep("2027-01-01T01:30:00Z")
        return java_time(n),pair(n)
    return None,None
def boundary_value(p,c,s,precision):
    if s=="NULL":return N,None,"NULL"
    n=source_nanos(p,s)
    if p in ("H04","H05","W09"):
        u=10**6 if p in ("H04","W09") else 1000
        value=n//u
        if value<MIN or value>MAX:return None,None,None
        return (str(value),None,str(value)) if p=="W09" else (None,pair(value*u),str(value))
    if c.startswith("ts"):
        f=int(c[-1]);n=quant(n,f,precision);return java_time(n),pair(n),sql_time(n,f)
    if c.startswith("dt"):
        f=int(c[-1]);n=quant(n,f,precision)
        if p=="H03":return java_time(n),pair(n),sql_time(n,f)
        z="America/New_York" if s.startswith("NY:") else "Asia/Shanghai"
        return norm_local(n,z),None,sql_time(n,f,z)
    if c=="day":return semantic(p,s),None,semantic(p,s)
    if c=="tm6":return semantic(p,s),None,semantic(p,s).replace("000","") if False else from_nanos(n).astimezone(zone("Asia/Shanghai")).strftime("%H:%M:%S")+".%06d"%((n%10**9)//1000)
    raise ValueError((p,c,s))
def cases():
    result=[]
    def add(mode,protocol,precision,j,op,row,p,c,s,category,expected=None,epoch=None,stored=None,group=None):
        key="-".join(("MX",mode,protocol,precision,str(JVM.index(j)),op,row,p,c))
        result.append(MatrixCase(key,mode,protocol,precision,j,op,row,p,c,s,category,expected,epoch,stored,group))
    for protocol in ("client","server"):
        for mode in ("mapper","raw"):
            for p in DEFAULTS:
                for c in BASE_COLS:
                    w=normal_write(p,c);r,epoch=normal_read(p,c)
                    add(mode,protocol,"round","UTC","W",f"survey-{mode}-{protocol}-{p}-{c}",p,c,T1,"RESULT" if w is not None else "OBSERVE",stored=w)
                    add(mode,protocol,"round","UTC","R","seed-"+c,p,c,T1,"RESULT" if r is not None else "OBSERVE",r,epoch,group="seed-"+p+"-"+c if r is not None else None)
            for c in BASE_COLS:
                if mode=="raw":add(mode,protocol,"round","UTC","I","seed-"+c,"W01",c,T1,"REJECT_INSTANT")
            for p in DEFAULTS:
                c=CORE[p];row=f"null-{mode}-{protocol}-{p}"
                add(mode,protocol,"round","UTC","W",row,p,c,"NULL","RESULT",stored="NULL")
                add(mode,protocol,"round","UTC","R",row,p,c,"NULL","RESULT",N,group="null-"+p)
        # The no-proxy control performs an actual mapped read/write of every default core path.
        for p in DEFAULTS:
            c=CORE[p];row=f"plain-{protocol}-{p}"
            w=normal_write(p,c);r,epoch=normal_read(p,c)
            add("plain",protocol,"round","UTC","W",row,p,c,T1,"RESULT",stored=w)
            add("plain",protocol,"round","UTC","R",row,p,c,T1,"RESULT",r,epoch,group="seed-"+p+"-"+c)
    for protocol in ("client","server"):
        for precision in ("round","truncate"):
            for p in ("H01","H02","H03","H06","W02","W03"):
                for f in (0,3,6):
                    c=("dt" if p in ("H03","H06") else "ts")+str(f)
                    for s in (T4,"2026-12-31T17:30:00.123789Z"):
                        row="prec-"+protocol+"-"+precision+"-"+p+"-"+c+"-"+("a" if s==T4 else "b")
                        r,epoch,w=boundary_value(p,c,s,precision)
                        group="precision-"+precision+"-"+p+"-"+c+"-"+("a" if s==T4 else "b")
                        add("mapper",protocol,precision,"UTC","W",row,p,c,s,"RESULT",stored=w)
                        add("mapper",protocol,precision,"UTC","R",row,p,c,s,"RESULT",r,epoch,group=group)
        for j in ("UTC","America/New_York"):
            for p in CUSTOM:
                c=HCORE[p]
                samples=["NULL","2024-02-29T17:30:00Z","2026-12-31T17:30:00.123456Z",
                         "2026-11-01T05:30:00Z","2026-11-01T06:30:00Z"]
                if p in ("H01","H02"):samples+=["1970-01-01T00:00:01Z","2038-01-19T03:14:07Z"]
                if p in ("H04","H05"):samples+=["1969-12-31T23:59:59.999999999Z","1969-12-31T23:59:58.876543211Z","1970-01-01T00:00:00Z","MIN","MAX"]
                if p=="H03":samples+=["1000-01-01T00:00:00Z","9999-12-31T23:59:59Z"]
                if p=="H06":samples+=["NY:2026-11-01T05:30:00Z","NY:2026-11-01T06:30:00Z"]
                for i,s in enumerate(samples):
                    row=f"bound-{protocol}-{JVM.index(j)}-{p}-{i}"
                    r,epoch,w=boundary_value(p,c,s,"round")
                    add("mapper",protocol,"round",j,"W",row,p,c,s,"RESULT",stored=w)
                    add("mapper",protocol,"round",j,"R",row,p,c,s,"RESULT",r,epoch,group=f"bound-{p}-{i}")
                if p in ("H01","H02"):
                    add("mapper",protocol,"round",j,"W",f"reject-ts-{protocol}-{JVM.index(j)}-{p}",p,c,"2038-01-19T03:14:08Z","REJECT_RANGE")
            for p in ("H04","H05"):
                add("mapper",protocol,"round",j,"W",f"reject-num-{protocol}-{JVM.index(j)}-{p}",p,"num","+1000000000-12-31T23:59:59.999999999Z","REJECT_OVERFLOW")
    # Read negative and 24h TIME seeds, and distinguish numeric zero from NULL.
    for protocol in ("client","server"):
        for mode in ("mapper","raw"):
            for row in ("seed-negative-time","seed-long-time"):
                add(mode,protocol,"round","UTC","R",row,"W08","tm6",T1,"REJECT_TIME")
            add(mode,protocol,"round","UTC","R","seed-zero","W09","num",T1,"RESULT","0",group="zero-long")
    if len(result)!=len({x.key for x in result}):raise ValueError("duplicate matrix case")
    return result
def batches():
    groups=defaultdict(list)
    for x in cases():groups[x.mode,x.protocol,x.precision,x.jvm].append(x)
    # All writes precede their dependent read; independent seeds already exist.
    return [(k,sorted(v,key=lambda x:0 if x.op=="W" else 1)) for k,v in sorted(groups.items())]
def manifest():
    return {"columns":COLS,"seeds":SEED,"cases":[asdict(x) for x in cases()]}
