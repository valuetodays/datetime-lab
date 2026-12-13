"""EXP-07 orchestration; uses existing EXP-06 environment/transport without changing them."""
from contextlib import ExitStack
import re
from model import *
from scenario import Scenario as Base
from transport import decode_sql

def q(v):
    return "'" + v.replace("'","''") + "'"

def col_expr(table, extra=True):
    if table in ("pair","default"):
        return "dt, ts, CAST(UNIX_TIMESTAMP(ts) AS DECIMAL(20,6))"+(", CAST(UNIX_TIMESTAMP(dt) AS DECIMAL(20,6))" if extra else "")
    if table=="business_date": return "fixed_date, generated_date"
    if table.startswith("precision_"):
        cols=[f"f{i}" for i in range(7)]
        return ", ".join(cols+([f"CAST(UNIX_TIMESTAMP({x}) AS DECIMAL(20,6))" for x in cols] if table.endswith("_ts") else []))
    return "v"

def diagnostic(s,sql):
    # One transport frame, SHOW WARNINGS before the transport's SELECT marker.
    s.seq+=1
    event=s.driver.sql(s.name,sql+";\nSHOW WARNINGS",s.seq)
    cid,errors,data=decode_sql(event,s.seq)
    need(cid==s.id and event["before"]<=event["after"], "diagnostic connection/clock changed")
    rows=[]; warnings=[]
    for line in data:
        parts=line.split("\t",2)
        if len(parts)==3 and parts[0] in ("Note","Warning","Error") and parts[1].isdigit():
            warnings.append((parts[0],int(parts[1]),parts[2]))
        else: rows.append(line)
    return errors,warnings,rows

# MySQL 8.4.11 sql/field.cc Field_temporal::set_warnings maps range/zero-date
# flags to ER_WARN_DATA_OUT_OF_RANGE (1264). Only these fixed cases use the
# exact revised code; other error/diagnostic expectations are unchanged.
RANGE_WARNING_KEYS = {"BD03-DATE-0", "BD03-DATE-1", "BT03-DATETIME0-0", "BS03-TIMESTAMP0-0"}

def adjustment_warning_ok(key, type_, errors, warnings):
    if key in RANGE_WARNING_KEYS:
        return not errors and warnings == [("Warning",1264,"Out of range value for column 'v' at row 1")]
    allowed={1264} if type_=="BIGINT" else {1264,1265,1292} if type_.startswith("TIME(") else {1265,1292}
    return not errors and bool(warnings) and all(
        level=="Warning" and code in allowed and bool(message)
        for level,code,message in warnings)

class Experiment(Base):
    def __init__(self,driver,old_spec,baseline,spec):
        super().__init__(driver,old_spec,baseline)
        self.fixture=spec; self.checks=Checks(); self.g=""; self.global_="SYSTEM"
    def state07(self,s,session,mode="SM01"):
        row,_=s.row("SELECT @@session.time_zone, @@global.time_zone, @@system_time_zone, @@session.sql_mode, @@autocommit")
        expected=self.global_ if session is None else session
        need(row[:3]==[expected,self.global_,self.system_value] and set(row[3].split(","))==set(MODES[mode].split(",")) and row[4]=="1",f"EXP07 session state: {row}")
    def prepare(self,s,session,mode="SM01"):
        # Do not SET time_zone for S0; prove inheritance first.
        self.state07(s,None)
        if session is not None: self.set_zone(s,session)
        if mode!="SM01":
            e,w,rows=diagnostic(s,"SET SESSION sql_mode="+q(MODES[mode]))
            need(not e and not rows,"SET SQL mode failed")
        self.state07(s,session,mode)
        self.grants(s)
    def ddl(self):
        path=ROOT/"mysql-lab/sql/exp-07.sql"
        with self.connection() as admin:
            for sql in path.read_text(encoding="utf-8").split(";"):
                if sql.strip(): admin.exec(sql.strip())
            lines,_,_=admin.query("SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COALESCE(COLUMN_DEFAULT,'NULL'), EXTRA, COLUMN_KEY FROM information_schema.columns WHERE TABLE_SCHEMA='datetime_lab' AND LEFT(TABLE_NAME,6)='exp07_' ORDER BY TABLE_NAME, ORDINAL_POSITION")
            expected={}
            # Independently assert names/types/defaults rather than relying on DDL echo.
            types={"pair":[("dt","datetime"),("ts","timestamp")],"default":[("dt","datetime"),("ts","timestamp")],"date":[("v","date")],"time":[("v","time(6)")],"bigint":[("v","bigint")],"business_date":[("fixed_date","date"),("generated_date","date")]}
            for t,k in [("datetime","dt"),("timestamp","ts"),("time","time")]:
                types["precision_"+k]=[(f"f{i}",t+(f"({i})" if i else "")) for i in range(7)]
            for t in ["date","datetime0","datetime6","timestamp0","timestamp6","time0","time6","bigint"]:
                tp=t[:-1] if t.endswith(("0","6")) else t
                types["bound_"+t]=[("v",tp+("(6)" if t.endswith("6") else ""))]
            for name,cols in types.items():
                expected[("exp07_"+name,"id")]=["varchar(100)","NO","NULL","","PRI"]
                for col,typ in cols:
                    expected[("exp07_"+name,col)]=[typ,"NO","CURRENT_TIMESTAMP" if name=="default" else "NULL","DEFAULT_GENERATED" if name=="default" else "",""]
                admin.query("SHOW CREATE TABLE exp07_"+name)
            actual={}
            for line in lines:
                parts=line.split("\t"); actual[tuple(parts[:2])]=parts[2:]
            need(actual==expected,f"EXP07 DDL mismatch: {actual}")
    def insert(self,s,table,key,values,columns=None,kind="OK",type_="",expected_warning=None):
        cols="id"+(","+",".join(columns) if columns else "")
        stmt=f"INSERT INTO exp07_{table} ({cols}) VALUES ("+q(key)+(","+",".join(values) if values else "")+")"
        err,warn,rows=diagnostic(s,stmt)
        need(not rows,"unexpected insert result rows")
        if kind=="OK":
            if err or warn: self.checks.issue(f"{key}: unexpected diagnostic {err}/{warn}")
        elif kind=="E":
            allowed={(1264,"22003")} if type_=="BIGINT" else {(1292,"22007"),(1264,"22003")} if type_.startswith("TIME(") else {(1292,"22007")}
            if len(err)!=1 or err[0] not in allowed or not any(x[0]=="Error" and x[1]==err[0][0] for x in warn):
                self.checks.issue(f"{key}: expected rejection, actual {err}/{warn}")
        elif kind=="W":
            if not adjustment_warning_ok(key,type_,err,warn):
                self.checks.issue(f"{key}: expected adjustment warning, actual {err}/{warn}")
        if kind!="O": self.checks.counts["insertAttempts"]+=1
        if kind in ("OK","W") and not err: self.checks.counts["successfulInserts"]+=1
        if kind=="E" and err: self.checks.counts["rejectedInserts"]+=1
        return err,warn
    def read(self,s,table,tag,expected,extra=True,stable=(),count=True):
        if not expected:return
        sql=f"SELECT id, {col_expr(table,extra)} FROM exp07_{table} WHERE id IN ("+",".join(q(k) for k in expected)+") ORDER BY id"
        lines,_,_=s.query(sql)
        self.checks.rows(table,tag,lines,expected,stable)
        if not count:self.checks.counts["reads"]-=len(lines)
    def group(self,g,global_):
        self.g=g; self.global_=global_
        with self.connection() as admin:
            self.set_global(admin,global_)
            self.state(admin,global_=global_)
        ss=self.fixture["sessions"]; zones=[effective(x,self.system,global_) for x in ss]
        with ExitStack() as stack:
            writers=[stack.enter_context(self.connection("lab_app_a")) for _ in ss]
            readers=[stack.enter_context(self.connection("lab_app_b")) for _ in ss]
            need(len({s.id for s in writers+readers})==12,"non-distinct connections")
            for s,z in zip(writers+readers,ss+ss): self.prepare(s,z)
            data={t:[] for t in ["pair","date","time","bigint"]}
            for i,(s,w) in enumerate(zip(writers,zones)):
                for tid,e in self.fixture["samples"].items():
                    for fam in ["P01","P02","P03"]+(["P04","P05"] if g=="M01" else []):
                        k=f"{g}-S{i}-{fam}-{tid}"; val=q(pair_input(fam,e,w))
                        self.insert(s,"pair",k,[val,val],["dt","ts"])
                        data["pair"].append((k,fam,e,w))
                for t,items in [("date",self.fixture["dates"]),("time",self.fixture["times"]),("bigint",self.fixture["integers"])]:
                    for j,value in enumerate(items):
                        k=f"{g}-S{i}-{t}-{j}"
                        self.insert(s,t,k,[value if t=="bigint" else q(value)],["v"])
                        data[t].append((k,time_text(time_us(value),6) if t=="time" else value))
            self.checks.counts["writes"]+=sum(map(len,data.values()))
            for j,(s,z) in enumerate(zip(readers,zones)):
                for t,items in data.items():
                    expected={x[0]:pair(*x[1:],z) if t=="pair" else [x[1]] for x in items}
                    self.read(s,t,f"{g}-R{j}",expected,stable=(2,) if t=="pair" else (0,))
                self.state07(s,ss[j])
            for s,z in zip(writers,ss): self.state07(s,z)
        self.checks.counts["groups"]+=1
    def fixed(self):
        e=self.fixture["samples"]["T1"]
        with ExitStack() as stack:
            readers=[stack.enter_context(self.connection("lab_app_b")) for _ in self.fixture["sessions"]]
            for s,z in zip(readers,self.fixture["sessions"]): self.prepare(s,z)
            rows=[]; dates=[]
            for i,z in enumerate(self.fixture["sessions"][2:],2):
                with self.connection("lab_app_a") as s:
                    self.prepare(s,z)
                    s.exec(f"SET SESSION timestamp={e}")
                    row,_=s.row("SELECT NOW(), UTC_TIMESTAMP(), UNIX_TIMESTAMP()")
                    need(row==[local(e*M,z),dt(e*M),str(e)],f"fixed clock: {row}")
                    for fam,expr in [("F01","NOW()"),("F02","UTC_TIMESTAMP()"),("F03",None),("F04","DEFAULT")]:
                        key=f"{self.instance}-S{i}-{fam}"
                        self.insert(s,"default",key,[expr,expr] if expr else [],["dt","ts"] if expr else [])
                        rows.append((key,fam,e,z))
                    if self.instance=="m01":
                        key=f"business-S{i}"
                        self.insert(s,"business_date",key,[q("2027-01-01"),"DATE(NOW())"],["fixed_date","generated_date"])
                        dates.append((key,["2027-01-01",local(e*M,z)[:10]]))
                    s.exec("SET SESSION timestamp=DEFAULT")
                    self.state07(s,z)
            self.checks.counts["writes"]+=len(rows)+len(dates)
            for j,(s,r) in enumerate(zip(readers,self.fixture["sessions"])):
                zone=effective(r,self.system,self.global_)
                self.read(s,"default",f"{self.instance}-fixed-R{j}",{k:pair(f,e,w,zone) for k,f,e,w in rows},stable=(2,))
                self.read(s,"business_date",f"business-R{j}",dict(dates),stable=(0,))
    def named(self):
        items=[]
        for zone in ["America/New_York","-05:00"]:
            with self.connection("lab_app_a") as s:
                self.prepare(s,zone)
                for tid,e in self.fixture["samples"].items():
                    for fam in ["P01","P02","P03"]:
                        k=f"named-{zone}-{tid}-{fam}"; v=q(pair_input(fam,e,zone))
                        self.insert(s,"pair",k,[v,v],["dt","ts"]);items.append((k,fam,e,zone))
        for zone in ["+00:00","America/New_York","-05:00"]:
            with self.connection("lab_app_b") as s:
                self.prepare(s,zone)
                self.read(s,"pair","named-"+zone,{k:pair(f,e,w,zone) for k,f,e,w in items},stable=(2,))
        self.checks.counts["writes"]+=len(items)
        with self.connection("lab_app_a") as s:
            self.prepare(s,"America/New_York")
            for i,off in enumerate(["-04:00","-05:00"]):
                v=q("2026-11-01 01:30:00"+off)
                self.insert(s,"pair",f"dst-{i}",[v,v],["dt","ts"])
            for i,v in enumerate(["2026-03-08 02:30:00","2026-11-01 01:30:00"]):
                k=f"dst-obs-{i}"
                err,warn=self.insert(s,"bound_timestamp0",k,[q(v)],["v"],kind="O")
                self.checks.controls[k]={"errors":err,"warnings":warn}
                self.checks.counts["dstObserve"]+=1
        for zone in ["+00:00","America/New_York"]:
            with self.connection("lab_app_b") as s:
                self.prepare(s,zone)
                self.read(s,"pair","dst-"+zone,{f"dst-{i}":["2026-11-01 01:30:00",local(e*M,zone),decimal_epoch(e*M)] for i,e in enumerate([1793511000,1793514600])},extra=False,stable=(2,))
                for i in range(2):
                    k=f"dst-obs-{i}"
                    lines,_,_=s.query("SELECT v, UNIX_TIMESTAMP(v) FROM exp07_bound_timestamp0 WHERE id="+q(k))
                    self.checks.controls[k][zone]=lines
        self.checks.counts["writes"]+=2
    def precisions(self):
        for zone in ["+00:00","+08:00"]:
            for mode in ["SM01","SM02"]:
                with self.connection("lab_app_a") as s:
                    self.prepare(s,zone,mode)
                    for t in ["dt","ts","time"]:
                        vals=precision_inputs(self.fixture,t); table="precision_"+t
                        keys=[f"prec-{zone}-{mode}-{t}-{i}" for i in range(len(vals))]
                        for k,v in zip(keys,vals): self.insert(s,table,k,[q(v)]*7,[f"f{i}" for i in range(7)])
                        self.checks.counts["writes"]+=len(vals)
                        for r in ["+00:00","+08:00"]:
                            with self.connection("lab_app_b") as rd:
                                self.prepare(rd,r)
                                need(rd.id!=s.id,"same precision reader")
                                self.read(rd,table,f"precision-{zone}-{mode}-{r}",{k:precision(t,v,zone,r,mode=="SM02") for k,v in zip(keys,vals)},stable=tuple(range(7,14)) if t=="ts" else ())
                    self.state07(s,zone,mode)
        with self.connection() as admin:
            for t in ["DATETIME","TIMESTAMP","TIME"]:
                name="exp07_invalid_"+t.lower()
                e,w,rows=diagnostic(admin,f"CREATE TABLE {name} (v {t}(7))")
                if e!=[(1426,"42000")] or not any(x[:2]==("Error",1426) for x in w) or rows:self.checks.issue(f"invalid fsp {t}: {e}/{w}")
                row,_=admin.row("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='datetime_lab' AND table_name="+q(name))
                if row!=["0"]:self.checks.issue("invalid fsp table exists")
                self.checks.counts["invalidFsp"]+=1
    def boundaries(self):
        for b in self.fixture["boundary"]:
            t=b["type"]; table="bound_"+t.lower().replace("(","").replace(")","")
            z=b.get("zone","+00:00"); key=b["id"]; k=b["kind"]
            with self.connection("lab_app_a") as s:
                self.prepare(s,z,b["mode"])
                err,warn=self.insert(s,table,key,[b["input"] if t=="BIGINT" else q(b["input"])],["v"],k,t)
                self.state07(s,z,b["mode"])
            with self.connection("lab_app_b") as rd:
                self.prepare(rd,"+00:00")
                lines,_,_=rd.query(f"SELECT v FROM exp07_{table} WHERE id="+q(key))
                if k=="O": self.checks.controls[key]={"errors":err,"warnings":warn,"rows":lines}
                elif lines!=([] if k=="E" else [b["value"]]):self.checks.issue(f"{key}: boundary stored rows {lines}")
                self.checks.actual[("boundary",key)]={"errors":err,"warnings":warn,"rows":lines}
                if k in ("OK","W") and lines and t.startswith("TIMESTAMP") and not b["value"].startswith("0000"):
                    row,_=rd.row(f"SELECT CAST(UNIX_TIMESTAMP(v) AS DECIMAL(20,6)) FROM exp07_{table} WHERE id="+q(key))
                    if row!=[decimal_epoch(us(b["value"]))]:self.checks.issue(f"{key}: boundary epoch {row}")
            self.checks.counts["boundaries"]+=1
    def functions07(self):
        for z in ["+00:00","+08:00"]:
            with self.connection("lab_app_b") as s:
                self.prepare(s,z)
                for sql,expected in [
                    ("FROM_UNIXTIME(1798738200)",local(1798738200*M,z)),
                    ("FROM_UNIXTIME(1798738200.123456)",local(1798738200123456,z,6)),
                    ("FROM_UNIXTIME(2147483648)",local(2147483648*M,z)),
                    ("UNIX_TIMESTAMP('2100-01-01 00:00:00')",str(4102444800-offset(z,4102444800))),
                    ("UNIX_TIMESTAMP('1969-12-31 23:59:59')","0"),
                    ("FROM_UNIXTIME(-1)",None)]+([("FROM_UNIXTIME(32536771199.999999)",None),("FROM_UNIXTIME(32536771200)",None)] if z=="+00:00" else []):
                    e,w,rows=diagnostic(s,"SELECT "+sql)
                    if expected is None:self.checks.controls[z+sql]={"errors":e,"warnings":w,"rows":rows}
                    elif e or rows!=[expected]:self.checks.issue(f"{z}/{sql}: {e}/{w}/{rows}")
                    self.checks.counts["functions"]+=1
    def execute(self):
        self.preflight()
        for i,(instance,system) in enumerate(zip(self.fixture["groups"],self.fixture["systems"])):
            self.start(instance,system,True)
            self.ddl()
            for j,global_ in enumerate(self.fixture["globals"]):
                self.group(f"M{i*4+j+1:02d}",global_)
            with self.connection() as admin:self.set_global(admin,"SYSTEM")
            self.global_="SYSTEM"
            self.fixed()
            if instance=="m01":
                self.named(); self.precisions(); self.boundaries(); self.functions07()
            self.command(["docker","logs","datetime-lab-"+instance])
        expected={"groups":12,"writes":2090,"reads":11984,"boundaries":73,"functions":14,"invalidFsp":3,"dstObserve":2,"insertAttempts":2154,"successfulInserts":2126,"rejectedInserts":28}
        for k,v in expected.items():
            if self.checks.counts[k]!=v:self.checks.structural.append(f"{k}: expected {v}, actual {self.checks.counts[k]}")
        report=self.checks.report()
        # Use the actual recorded row values, never just the expected model.
        a=self.checks.actual
        def get(table,tag,key):
            return a.get((table,tag,key),[])
        def neg_check(fn):
            try:return bool(fn())
            except (KeyError,IndexError,ValueError,TypeError):return False
        e=1798738200
        p1=get("pair","M01-R2","M01-S3-P01-T1")
        p2=get("pair","M01-R2","M01-S3-P02-T1")
        p3=get("pair","M01-R2","M01-S3-P03-T1")
        same=get("pair","M01-R3","M01-S3-P01-T1")
        f1=get("default","m01-fixed-R2","m01-S3-F01")
        f2=get("default","m01-fixed-R2","m01-S3-F02")
        bi=get("bigint","M01-R2","M01-S2-bigint-3")
        micro=get("bigint","M01-R2","M01-S2-bigint-4")
        future=get("bigint","M01-R2","M01-S2-bigint-7")
        round_=get("precision_dt","precision-+00:00-SM01-+00:00","prec-+00:00-SM01-dt-8")
        trunc=get("precision_dt","precision-+00:00-SM02-+00:00","prec-+00:00-SM02-dt-8")
        duration=get("time","M01-R2","M01-S2-time-4")
        negative=get("time","M01-R2","M01-S2-time-5")
        business=get("business_date","business-R2","business-S2")
        rejection=a.get(("boundary","BS02-TIMESTAMP0-2"),{})
        predicates=[
            lambda:p1[2]==decimal_epoch((e-28800)*M),
            lambda:us(p2[0])==(e+28800)*M,
            lambda:same[0]==same[1] and p1[0]!=p1[1],
            lambda:f2[2]==decimal_epoch((e-28800)*M) and f1[2]==decimal_epoch(e*M),
            lambda:p3[0]=="2027-01-01 01:30:00",
            lambda:int(bi[0])*1000==1798738200123000 and int(bi[0])*M!=1798738200123000 and int(micro[0])==1798738200123456,
            lambda:round_[3]=="2027-01-01 00:00:00.000" and trunc[3]=="2026-12-31 23:59:59.999",
            lambda:bool(rejection["errors"]) and not rejection["rows"] and int(future[0])==2147483648,
            lambda:time_us(duration[0])>86400*M and time_us(negative[0])<0,
            lambda:business==["2027-01-01","2026-12-31"],
        ]
        neg=[neg_check(fn) for fn in predicates]
        report["negativeReference"]={f"NEG-{i+1:02d}":bool(v) for i,v in enumerate(neg)}
        report["observations"]=self.checks.controls
        if not all(neg):report["correctness"]=False
        return report
