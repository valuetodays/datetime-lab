"""EXP-07 independent integer/calendar reference; no MySQL dependencies."""
from datetime import datetime, timedelta
from calendar import timegm
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "mysql-lab/expectations/exp-07-manifest.json"
M = 1000000
ORIGIN = datetime(1970, 1, 1)
SQL_MODE = "ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION"
MODES = {"SM01":SQL_MODE, "SM02":SQL_MODE+",TIME_TRUNCATE_FRACTIONAL",
         "SM03":"ONLY_FULL_GROUP_BY,NO_ENGINE_SUBSTITUTION"}

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def load():
    s = json.loads(MANIFEST.read_text(encoding="utf-8"))
    need(s["experiment"] == "EXP-07" and s["schema"] == 1, "manifest schema")
    need(Counter(b["kind"] for b in s["boundary"]) == {"OK":27,"E":28,"W":9,"O":9}, "boundary counts")
    need(len({b["id"] for b in s["boundary"]}) == 73, "boundary IDs")
    return s

def offset(z, epoch):
    if z == "America/New_York":
        d = ORIGIN + timedelta(seconds=epoch)
        need(d.year in (2026, 2027), "outside fixed NY reference")
        start,end = (datetime(2026,3,8,7),datetime(2026,11,1,6)) if d.year==2026 else (datetime(2027,3,14,7),datetime(2027,11,7,6))
        return -14400 if start <= d < end else -18000
    return {"UTC":0,"Asia/Shanghai":28800,"+00:00":0,"+08:00":28800,"-05:00":-18000,"+05:30":19800}[z]

def effective(session, system, global_):
    z = global_ if session is None else session
    return system if z == "SYSTEM" else z

def us(text):
    d = datetime.fromisoformat(text)
    need(d.tzinfo is None, "expected naive text")
    return timegm(d.timetuple())*M+d.microsecond

def dt(value, fsp=0):
    d = ORIGIN + timedelta(microseconds=value)
    base = f"{d.year:04d}-{d.month:02d}-{d.day:02d} {d.hour:02d}:{d.minute:02d}:{d.second:02d}"
    return base + (("." + f"{d.microsecond:06d}"[:fsp]) if fsp else "")

def local(epoch_us,z,fsp=0):
    return dt(epoch_us+offset(z,epoch_us//M)*M,fsp)

def decimal_epoch(n):
    sign = "-" if n < 0 else ""
    a=abs(n)
    return f"{sign}{a//M}.{a%M:06d}"

def time_us(text):
    sign=-1 if text.startswith("-") else 1
    h,m,s=text.lstrip("-").split(":")
    sec,_,frac=s.partition(".")
    return sign*((int(h)*3600+int(m)*60+int(sec))*M+int(frac.ljust(6,"0") or "0"))

def time_text(n,fsp):
    sign="-" if n<0 else ""
    n=abs(n)
    h,rem=divmod(n,3600*M)
    m,rem=divmod(rem,60*M)
    sec,f=divmod(rem,M)
    return f"{sign}{h:02d}:{m:02d}:{sec:02d}"+(("."+f"{f:06d}"[:fsp]) if fsp else "")

def quantize(n,fsp,truncate):
    q=10**(6-fsp); a=abs(n)
    result=(a//q if truncate else (2*a+q)//(2*q))*q
    return -result if n<0 else result

def pair(family,e,w,r,dt_epoch=True):
    if family in ("P01","F02"):
        d=dt(e*M); actual=e-offset(w,e)
    else:
        d=local(e*M,w); actual=e
    values=[d,local(actual*M,r),decimal_epoch(actual*M)]
    if dt_epoch:
        values.append(decimal_epoch(us(d)-offset(r,us(d)//M)*M))
    return values

def pair_input(family,e,w):
    if family=="P01": return dt(e*M)
    if family=="P02": return local(e*M,w)
    z={"P03":"+00:00","P04":"+08:00","P05":"-05:00"}[family]
    return local(e*M,z)+z

def precision_inputs(spec,t):
    base="17:30:30" if t=="time" else "2026-12-31 17:30:30"
    result=[base+"."+f for f in spec["fractions"]]
    return result+(["23:59:59.999999","-01:30:00.123456","-01:30:00.123500","-01:30:00.999999"] if t=="time"
                   else ["2026-12-31 23:59:59.999999","2024-02-29 23:59:59.999999"])

def precision(t,text,w,r,truncate):
    if t=="time":
        return [time_text(quantize(time_us(text),f,truncate),f) for f in range(7)]
    n=us(text)
    if t=="ts": n-=offset(w,n//M)*M
    values=[quantize(n,f,truncate) for f in range(7)]
    result=[local(v,r,f) if t=="ts" else dt(v,f) for f,v in enumerate(values)]
    return result+([decimal_epoch(v) for v in values] if t=="ts" else [])

class Checks:
    def __init__(self):
        self.issues=[]; self.seen=set(); self.expected=set(); self.buckets={}
        self.counts=Counter(); self.structural=[]; self.controls={}; self.actual={}
    def issue(self, msg):
        self.issues.append(msg)
    def check(self,key,actual,expected,stable=()):
        self.expected.add(key)
        if key in self.seen:
            self.structural.append("duplicate "+str(key))
        self.seen.add(key)
        self.actual[key]=actual
        if actual!=expected:
            self.issue(f"{key}: expected {expected!r}, actual {actual!r}")
        for i in stable:
            if i<len(actual) and i<len(expected):
                self.buckets.setdefault((key[0],i,expected[i]),set()).add(actual[i])
    def rows(self,table,tag,lines,expected,stable=()):
        rows={}
        for line in lines:
            parts=line.split("\t"); k=parts[0]
            if k in rows: self.structural.append(f"{tag}: duplicate row {k}")
            rows[k]=parts[1:]
        for k,v in expected.items():
            key=(table,tag,k); self.expected.add(key)
            if k in rows: self.check(key,rows[k],v,stable)
        for k in rows.keys()-expected.keys(): self.structural.append(f"{tag}: unexpected row {k}")
        self.counts["reads"]+=len(lines)
    def report(self):
        coverage=self.seen==self.expected and not self.structural
        correct=not self.issues and coverage
        consistent=all(len(v)==1 for v in self.buckets.values())
        return {"coverage":coverage,"correctness":correct,"consistency":consistent,
                "counts":dict(self.counts),"issues":self.issues+self.structural,
                "missing":len(self.expected-self.seen)}
