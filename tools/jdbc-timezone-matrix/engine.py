"""EXP-08 JDBC/CLI orchestration with raw transcript replay.

All declared cases and connection specialties are replayed from raw evidence.
"""
from collections import defaultdict, Counter
from contextlib import ExitStack
from decimal import Decimal
from pathlib import Path
from base64 import b64decode
import json
import re

from core import ROOT, need
from scenario import Scenario
from transport import Session, APP_PASSWORD
from model import *

DB_FIELDS = {"dt0":"DATETIME(0)","dt3":"DATETIME(3)","dt6":"DATETIME(6)",
             "ts0":"TIMESTAMP(0)","ts3":"TIMESTAMP(3)","ts6":"TIMESTAMP(6)",
             "date":"DATE","time0":"TIME(0)","time3":"TIME(3)","time6":"TIME(6)","bigint":"BIGINT"}
PROBE = "io.github.valuetodays.datetime.jdbc.Probe"
WORK = "jdbc-lab/target/exp08-inputs"
CP = "jdbc-lab/target/classes:jdbc-lab/target/dependency/*"

def q(x):
    need(isinstance(x,str) and re.fullmatch(r"[A-Za-z0-9_. :+/\-\[\]]+",x) is not None,"unsafe fixture value")
    return "'"+x+"'"

def decode_events(raw):
    events=[]
    for line in raw.splitlines():
        if not line.startswith("EXP08\t"):
            # stdout is intentionally machine-only; no unrecognized output
            need(not line.strip(),f"unexpected probe stdout: {line[:200]}")
            continue
        pieces=line.split("\t")
        try:
            fields=[b64decode(x,validate=True).decode("utf-8") for x in pieces[2:]]
        except Exception as exc:raise ValueError("invalid base64 probe field") from exc
        events.append((pieces[1],fields))
    return events

def parse_probe(raw):
    events=decode_events(raw)
    need(len(events)>=2 and events[0][0]=="ENV" and events[-1][0]=="END" and all(k=="CASE" for k,_ in events[1:-1]),"invalid ENV/CASE/END sequence")
    return events

def alias(z):
    if z in ("UTC","Z","GMT","Etc/UTC","GMT+00:00","+00:00","-00:00"):return "UTC"
    if z.startswith("GMT") and re.fullmatch(r"[+-]\d\d:\d\d",z[3:]):return z[3:]
    return z

def equivalent(a,b):
    return alias(a)==alias(b)

def raw_zone_matches(config_id,raw):
    # Source-defined distinction: omitted C01 is null, explicit C02 is LOCAL.
    return raw==("<UNSET>" if config_id=="C01" else CONFIG[config_id][0])

def config_rejection_matches(key,stage,detail):
    if stage not in ("connect","detect"):return False
    detail=detail.lower()
    if key=="INVALID_ZONE":
        # Generic 08001 is insufficient: the actual invalid identifier and
        # a zone-related cause must be present in the diagnostic graph.
        return "lab/invalid_zone" in detail and ("zonerulesexception" in detail or
            "unknown time-zone" in detail or "unknown time zone" in detail or
            "invalid time-zone" in detail or "invalid time zone" in detail)
    if key=="NO_TABLE_NAMED":
        return "1298" in detail or "unknown or incorrect time zone" in detail
    return False

def epoch_sql(value):
    d=datetime.fromisoformat(value)
    diff=d.replace(tzinfo=timezone.utc)-EPOCH
    return Decimal(diff.days*86400+diff.seconds)+Decimal(diff.microseconds)/1000000

def independent_input(case):
    t,s=case.java_type,case.input
    if t=="null":return "<NULL>"
    if t in ("string","long","sqlDate","date"):return s
    if t in ("time","sqlTime"):
        return s.split(".")[0]+"."+((s.split(".")[1] if "." in s else "")+"000000000")[:9]
    if t=="ldt":
        return s.split(".")[0]+"."+((s.split(".")[1] if "." in s else "")+"000000000")[:9]
    if t=="duration":
        return {"PT36H30M":"131400:000000000","PT-90M":"-5400:000000000","PT12H30M0.123456S":"45000:123456000"}[s]
    match=re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?(Z|[+-]\d\d:\d\d)(?:\[([^\]]+)\])?",s)
    need(match is not None,"unrecognized temporal fixture: "+s)
    d,n,off,z=match.groups()
    sec=instant(datetime.fromisoformat(d),"UTC" if off=="Z" else off)
    nano=int(((n or "")+"000000000")[:9])
    if t=="sqlDateEpoch":return local(sec,case.jvm).date().isoformat()
    if t=="sqlTimeEpoch":return local(sec,case.jvm).time().isoformat(timespec="seconds")+".000000000"
    if t=="utilDate":nano=nano//1000000*1000000
    v=enc(sec,nano)
    if t in ("odt","zdt"):v+="|"+("Z" if off in ("+00:00","-00:00") else off)
    if t=="zdt":v+="|"+z
    need(t in ("timestamp","instant","utilDate","odt","zdt"),"unrecognized Java input type")
    return v

def normalize_zoned(v):
    head,sep,z=v.rpartition("|")
    return head+sep+alias(z) if sep else v

def diagnostic_matches(case,detail):
    if case.java_type=="instant" and case.direction=="R":
        return "conversion not supported" in detail and "java.time.instant" in detail
    if case.group=="G06_TIME":
        return "time" in detail and ("invalid" in detail or "illegal" in detail or "out of" in detail)
    if case.group=="G06_ZERO":
        return "zero" in detail and ("date" in detail or "timestamp" in detail)
    if case.group=="G06_RANGE":
        return any(w in detail for w in ("1292","1264","22007","22003","out of range","incorrect datetime","invalid timestamp"))
    return False

def timestamp_at(value,z):
    if value=="NULL":return value
    d=datetime.fromisoformat(value).replace(tzinfo=timezone.utc).astimezone(zone(z))
    digits=len(value.split(".",1)[1]) if "." in value else 0
    return d.replace(tzinfo=None).isoformat(sep=" ",timespec="seconds")+("." + f"{d.microsecond:06d}"[:digits] if digits else "")

def batch_key(case):
    return (case.jvm,case.config,case.server,case.mode,case.extra)

def batches(cases,g,d):
    result=defaultdict(list)
    for case in cases:
        if case.global_==g and case.direction==d:result[batch_key(case)].append(case)
    return sorted(result.items())

def input_files(cases,settings):
    c=cases[0]
    content="".join(x.wire()+"\n" for x in cases)
    properties="".join(k+"="+v+"\n" for k,v in sorted(props(c.config,c.server,c.mode,c.extra).items()))
    return content,properties

class CoreExperiment(Scenario):
    def __init__(self,driver,spec,baseline,archive,live):
        super().__init__(driver,spec,baseline)
        self.archive=archive;self.live=live
        self.cases,self.seeds=generate()
        self.events={};self.cli={};self.seed_cli={};self.issues=[];self.consistency_values=defaultdict(set)
        self.conn_ids=set();self.special_ids=set();self.config_results={};self.negative={};self.batch_no=0
        self.observations=[]
    def check(self,ok,msg):
        if not ok:self.issues.append(msg)
    def remember_id(self,cid):
        need(cid.isdigit() and int(cid)>0 and cid not in self.conn_ids,"connection ID repeated/invalid: "+cid)
        self.conn_ids.add(cid)
    def setup(self):
        # Existing EXP-06 helpers establish owned container, identity and time-zone tables.
        self.preflight()
        self.start("m01","UTC",True)
        with self.connection() as root:
            self.remember_id(str(root.id))
            # Only a fresh, loopback-bound, disposable container is allowed.
            root.exec("CREATE USER 'lab_jdbc'@'%' IDENTIFIED BY '"+APP_PASSWORD+"'")
            root.exec("GRANT SELECT, INSERT ON datetime_lab.* TO 'lab_jdbc'@'%'")
            for col,typ in DB_FIELDS.items():
                root.exec(f"CREATE TABLE exp08_{col} (id VARCHAR(120) NOT NULL PRIMARY KEY, v {typ} NULL) ENGINE=InnoDB")
                root.query(f"SHOW CREATE TABLE exp08_{col}")
            rows,_,_=root.query("SELECT TABLE_NAME,COLUMN_NAME,COLUMN_TYPE,IS_NULLABLE,COLUMN_KEY FROM information_schema.columns WHERE TABLE_SCHEMA='datetime_lab' AND LEFT(TABLE_NAME,6)='exp08_' ORDER BY TABLE_NAME,ORDINAL_POSITION")
            expected=set()
            for col,typ in DB_FIELDS.items():
                expected.add((f"exp08_{col}","id","varchar(120)","NO","PRI"))
                canonical=typ.lower().replace("(0)","")
                expected.add((f"exp08_{col}","v",canonical,"YES",""))
            need(set(tuple(r.split("\t")) for r in rows)==expected and len(rows)==len(expected),"EXP08 DDL mismatch")
            rows,_,_=root.query("SHOW GRANTS FOR 'lab_jdbc'@'%'")
            need(len(rows)==2 and any(re.search(r"GRANT SELECT, INSERT ON .*datetime_lab.* TO ",r) for r in rows),"TCP account grant mismatch")
            row,_=root.row("SELECT CONVERT_TZ('2026-07-01 17:30:00','UTC','Europe/London'), CONVERT_TZ('2026-07-01 17:30:00','UTC','America/New_York'), CONVERT_TZ('2026-12-31 17:30:00','UTC','America/New_York')")
            need(row==["2026-07-01 18:30:00","2026-07-01 13:30:00","2026-12-31 12:30:00"],"server zone rules differ")
    def prepare_group(self,g):
        with self.connection() as root:
            self.remember_id(str(root.id));self.set_global(root,g);self.set_zone(root,"+00:00")
            self.state(root,"+00:00",g)
            for col in DB_FIELDS:root.exec(f"DELETE FROM exp08_{col}")
            for (gg,col,row),value in sorted(self.seeds.items()):
                if gg!=g:continue
                if row.startswith("seed-zero-"):
                    root.exec("SET SESSION sql_mode='ONLY_FULL_GROUP_BY,NO_ENGINE_SUBSTITUTION'")
                root.exec(f"INSERT INTO exp08_{col} (id,v) VALUES ({q(row)},{value if value=='NULL' else q(FOLD_INPUTS.get(row,value))})")
                if row.startswith("seed-zero-"):
                    root.exec("SET SESSION sql_mode='"+MODE+"'")
    def run_batch(self,settings,items):
        self.batch_no+=1
        name=f"batch-{self.batch_no:04d}"
        j,c,server,mode,extra=settings;g=items[0].global_
        wire,properties=input_files(items,settings)
        work=ROOT/WORK
        paths=(f"{name}.tsv",f"{name}.properties")
        for p,value in zip(paths,(wire,properties)):
            archived=self.archive/"inputs"/p
            if self.live:
                archived.parent.mkdir(parents=True,exist_ok=True)
                archived.write_text(value,encoding="utf-8")
                work.mkdir(parents=True,exist_ok=True)
                (work/p).write_text(value,encoding="utf-8")
            need(archived.read_text(encoding="utf-8")==value,"batch input differs from trusted model: "+p)
        args=["java","-Duser.timezone="+j,"-cp",CP,PROBE,WORK+"/"+paths[0],WORK+"/"+paths[1],name]
        event=self.command(args,timeout=240)
        events=parse_probe(event["stdout"])
        env=events[0][1];end=events[-1][1]
        need(len(env)==28 and len(end)==11 and env[0]==end[0]==name,"probe environment field count/run ID")
        need(env[1]==j,"JVM zone mismatch")
        need(env[2]=="25.0.2" and env[3].startswith("25.0.2+10") and "Adoptium" in env[4] and env[5]=="2025b","JVM runtime baseline mismatch: "+str(env[2:6]))
        need("26.10.0" in env[6] and env[7]=="8.4.11","driver/server version mismatch")
        conn,sess,preserve=config(j,g,c)
        need(equivalent(env[8],conn),"driver connection zone mismatch: "+str(env[8]))
        label,force,_=CONFIG[c]
        need(raw_zone_matches(c,env[9]) and env[10:13]==[str(force).lower(),str(preserve).lower(),str(server).lower()],"raw JDBC config differs: "+str(env[9:13]))
        need(env[14]==g and equivalent(env[15],sess) and equivalent(env[16],"UTC") and set(env[17].split(","))==set(mode.split(",")) and env[18]=="1","server state mismatch")
        need(set(env[19].split(","))==set(mode.split(",")) and env[20]==props(c,server,mode,extra).get("sendFractionalSeconds","true"),"driver cached mode/precision config differs")
        actual_extra=dict(item.split("=",1) for item in env[21].split(";"))
        for item in extra.split(";") if extra else ():
            k,v=item.split("=",1);need(actual_extra.get(k)==v,"effective extra property mismatch: "+k)
        need(env[22:24]==["lab_jdbc@%",self.uuid],"JDBC account/server identity mismatch")
        need(env[24:28]==[str(offset_seconds(T[k],z)) for z in (j,conn) for k in ("T1","T2")],"actual JVM/driver sample offsets differ")
        self.remember_id(env[13])
        need(end[4:10]==env[13:19] and end[10]==env[8],"post-state differs")
        need(end[1]==str(len(items)) and len(events)==len(items)+2,"batch count mismatch")
        p,e=int(end[2]),int(end[3])
        need((p>0 and e>0) if server else (p==e==0),"actual prepared protocol counters differ")
        for case,(kind,fields) in zip(items,events[1:-1]):
            need(kind=="CASE" and len(fields)==20,"CASE shape mismatch")
            need(fields[:7]==case.wire().split("\t") and case.key not in self.events,"case key/input missing, duplicate or extra")
            status,stage,statement=fields[8:11]
            need(status in ("OK","SQL_ERROR"),"unexpected status")
            if status=="OK":
                need(not fields[16] and stage==("execute" if case.direction=="W" else "read"),"invalid success evidence")
                need(("ServerPreparedStatement" in statement) if server else ("ClientPreparedStatement" in statement and "ServerPreparedStatement" not in statement),"actual statement class differs")
            else:
                need(bool(fields[16]) and fields[16].split("|")[1] not in ("","null"),"missing SQL diagnostic")
                if statement:need(("ServerPreparedStatement" in statement) if server else ("ClientPreparedStatement" in statement and "ServerPreparedStatement" not in statement),"unexpected statement class")
            self.events[case.key]=fields
            if case.direction=="W":
                self.check(fields[7]==independent_input(case),case.key+": Java input differs from independent fixture")
            if case.category=="OBSERVE":
                self.observations.append({"key":case.key,"status":status,"stage":stage,"class":fields[11],"value":fields[12],"diagnostic":fields[16],"warnings":fields[15]})
            elif case.category=="REJECT":
                self.check(status=="SQL_ERROR" and stage in (("read",) if case.direction=="R" else ("bind","execute")) and diagnostic_matches(case,fields[16].lower()),case.key+": expected specific SQL rejection, actual "+fields[16])
            else:
                self.check(status=="OK" and not fields[15],case.key+": unexpected SQL failure/warning "+fields[16]+fields[15])
                if case.direction=="R" and status=="OK":
                    v=fields[12]
                    expected=case.expected
                    if case.java_type=="zdt" and v!="<NULL>":
                        v=normalize_zoned(v);expected=normalize_zoned(expected)
                    self.check(v==expected and fields[11]==case.expected_class and (case.category=="NULL_CONVERSION" or fields[14]==("true" if case.category=="NULL" else "false")),
                               case.key+": expected "+case.expected+"/"+case.expected_class+", actual "+v+"/"+fields[11])
                    if case.semantic_key:self.consistency_values[("R",case.semantic_key)].add(v)
    def observe(self,g):
        # Two independent physical CLI readers; both see the entire dataset.
        writes={(x.column,x.row):x for x in self.cases if x.global_==g and x.direction=="W"}
        seeds={(col,row):v for (gg,col,row),v in self.seeds.items() if gg==g}
        expected_rows=set(seeds)
        for key,x in writes.items():
            need(x.key in self.events,"missing write evidence")
            if self.events[x.key][8]=="OK":expected_rows.add(key)
        for z in ("+00:00","+08:00"):
            with self.connection("lab_app_b") as reader:
                self.remember_id(str(reader.id));self.set_zone(reader,z);self.state(reader,z,g)
                seen=set()
                for col in DB_FIELDS:
                    expr="id,v"+(", CAST(UNIX_TIMESTAMP(v) AS DECIMAL(20,6))" if col.startswith("ts") else "")
                    lines,_,_=reader.query(f"SELECT {expr} FROM exp08_{col} ORDER BY id")
                    for line in lines:
                        a=line.split("\t");need(len(a)==(3 if col.startswith("ts") else 2),"CLI field count mismatch")
                        key=(col,a[0]);need(key not in seen and key in expected_rows,"duplicate/unexpected CLI row: "+str(key));seen.add(key)
                        x=writes.get(key)
                        if x:
                            self.cli[(x.key,z)]=a[1:]
                            if x.category in ("OBSERVE","REJECT"):continue
                            value=x.expected
                        else:
                            value=seeds[key];self.seed_cli[(g,col,a[0],z)]=a[1:]
                        expected=timestamp_at(value,z) if col.startswith("ts") and not value.startswith("0000-") else value
                        self.check(a[1]==expected,f"{g}/{z}/{key}: expected {expected}, actual {a[1]}")
                        if col.startswith("ts") and not value.startswith("0000-"):
                            self.check(a[2]=="NULL" if value=="NULL" else Decimal(a[2])==epoch_sql(value),f"{g}/{z}/{key}: timestamp epoch mismatch")
                        if x and x.semantic_key and z=="+00:00":
                            self.consistency_values[("W",x.semantic_key)].add(a[1])
                need(seen==expected_rows,"missing CLI rows "+str(sorted(expected_rows-seen)[:10]))
                self.state(reader,z,g)
    def config_specialty(self,item):
        key,instance,j,g,action,extra,c,s,category=item
        need(instance==self.instance,"configuration instance mismatch")
        port={"m01":19001,"m05":19005,"m09":19009,"n01":19013,"n02":19014}[instance]
        p={"url":f"jdbc:mysql://127.0.0.1:{port}/datetime_lab"}
        for x in extra.split(";") if extra else ():
            k,v=x.split("=",1);p[k]=v
        content="".join(k+"="+v+"\n" for k,v in sorted(p.items()))
        name="config-"+key+".properties";archived=self.archive/"inputs"/name
        if self.live:
            archived.parent.mkdir(parents=True,exist_ok=True);archived.write_text(content,encoding="utf-8")
            (ROOT/WORK).mkdir(parents=True,exist_ok=True);(ROOT/WORK/name).write_text(content,encoding="utf-8")
        need(archived.read_text(encoding="utf-8")==content,"configuration input mismatch")
        args=["java","-Duser.timezone="+j,"-cp",CP,PROBE.rsplit(".",1)[0]+".ConfigProbe",WORK+"/"+name,key,action]
        ev=self.command(args,timeout=90);events=decode_events(ev["stdout"])
        need(len(events)>=2 and events[0][0]=="CONFIG_START","missing CONFIG_START")
        start=events[0][1]
        need(len(start)==6 and start[:3]==[key,j,"25.0.2"] and start[3].startswith("25.0.2+10") and "Adoptium" in start[4] and start[5]=="2025b","configuration JVM mismatch")
        need(all(a and a[0]==key for _,a in events),"configuration key mismatch")
        kinds=[k for k,_ in events]
        need(len(set(kinds))==len(kinds),"duplicate configuration evidence")
        data=dict(events)
        error=data.get("CONFIG_ERROR")
        if error:
            need(kinds[-1]=="CONFIG_ERROR" and len(error)==5 and error[2] and error[3],"incomplete connect diagnostics")
            if category=="REJECT":
                valid=config_rejection_matches(key,error[1]," ".join(error[2:]))
                self.check(valid,key+": wrong rejection cause "+str(error))
            elif category!="OBSERVE":self.check(False,key+": unexpected connection failure "+str(error))
            else:
                detail=" ".join(error[2:]).lower()
                self.check(error[1] in ("connect","detect") and any(x in detail for x in ("zone","timezone","timezone","property","ambiguous")),key+": unrelated infrastructure failure "+str(error))
            self.config_results[key]={"outcome":"SQL_ERROR","events":events}
            return
        expected_kinds=["CONFIG_START","CONFIG_ENV"]+([] if action=="inspect" else (["CONFIG_MUTATED"] if action=="mutate" else [])+["CONFIG_WRITE","CONFIG_READ"])+["CONFIG_END"]
        need(kinds==expected_kinds,"configuration event sequence differs: "+str(kinds))
        if category=="REJECT":self.check(False,key+": unexpected connection success")
        a=data["CONFIG_ENV"];b=data["CONFIG_END"]
        need(len(a)==len(b)==15,"configuration ENV/END shape")
        for x in (a,b):
            need(x[1].isdigit() and int(x[1])>0 and x[2]==g and x[4]==self.system_value and set(x[5].split(","))==set(MODE.split(",")) and x[6]=="1" and "26.10.0" in x[11] and x[12]=="8.4.11" and x[13]=="lab_jdbc@%" and x[14]==self.uuid,"configuration environment mismatch")
        cid=(instance,a[1]);need(cid not in self.special_ids,"repeated configuration connection ID");self.special_ids.add(cid)
        if instance=="m01":self.remember_id(a[1])
        if key=="NEG_ROUNDTRIP":self.check(a[8:11]==["<UNSET>","false","true"],key+": expected omitted raw zone/default booleans")
        if c!="?":self.check(equivalent(a[7],c),key+": unexpected driver zone")
        if s!="?":self.check(equivalent(a[3],s),key+": unexpected initial Session")
        if action=="mutate":
            modified=data["CONFIG_MUTATED"]
            need(len(modified)==15 and modified[1]==a[1] and modified[2]==g and modified[3]=="-05:00" and modified[14]==a[14],"manual Session change evidence")
            need(b==modified,"Session state changed again unexpectedly")
        else:need(a==b,"configuration post-state changed")
        observed=None
        if action!="inspect":
            wr=data["CONFIG_WRITE"];rd=data["CONFIG_READ"]
            need(len(wr)==len(rd)==4 and wr[3]==enc(T["T1"]) and not wr[1] and "ClientPreparedStatement" in wr[2] and not rd[3],"round-trip evidence invalid")
            with self.connection("lab_app_b") as cli:
                self.remember_id(str(cli.id));self.set_zone(cli,"+00:00");self.state(cli,"+00:00",g)
                observed,_=cli.row("SELECT v, CAST(UNIX_TIMESTAMP(v) AS DECIMAL(20,6)) FROM exp08_ts6 WHERE id="+q("config-"+key))
            if key=="NEG_ROUNDTRIP":
                self.check(rd[1]==enc(T["T1"]) and observed==["2027-01-01 06:30:00.000000","1798785000.000000"],"round-trip failed to reveal offset")
            # SESSION_CHANGE is a controlled real Session mutation. Driver
            # cached zone and resulting data are recorded, not assumed refreshed.
        self.config_results[key]={"outcome":"OK","events":events,"cli":observed}
    def configurations(self):
        for instance,system,tables in (("m01","UTC",True),("m05","Asia/Shanghai",True),("m09","America/New_York",True),("n01","UTC",False),("n02","UTC",True)):
            if instance!="m01":
                self.start(instance,system,tables)
                with self.connection() as root:
                    root.exec("CREATE USER 'lab_jdbc'@'%' IDENTIFIED BY '"+APP_PASSWORD+"'")
                    root.exec("GRANT SELECT, INSERT ON datetime_lab.* TO 'lab_jdbc'@'%'")
            g="-05:00" if instance=="m01" else "SYSTEM"
            with self.connection() as root:
                self.set_global(root,g);self.state(root,global_=g)
            # Keep an independent Session open during all connection attempts
            # and assert Force never changes it or the Global configuration.
            with self.connection("lab_app_b") as other:
                self.state(other,g,g)
                for item in CONFIG_CASES:
                    if item[1]!=instance:continue
                    self.config_specialty(item)
                    self.state(other,g,g)
        need(set(self.config_results)=={x[0] for x in CONFIG_CASES},"configuration specialty keys incomplete")
    def negatives(self):
        cases=self.cases;T1="2026-12-31T17:30:00Z"
        def check(name,ok):
            self.negative[name]=bool(ok);self.check(ok,name+": expected semantic difference not detected")
        def ws(predicate):
            a=[self.cli.get((c.key,"+00:00")) for c in cases if c.direction=="W" and predicate(c)]
            return a
        def rs(predicate):
            return [self.events[c.key] for c in cases if c.direction=="R" and predicate(c)]
        def standard(c,config):
            return c.group=="G01_02" and c.jvm=="Asia/Shanghai" and c.config==config and c.column=="ts6" and c.input==T1
        for name,conf,val in (("NEG-01","C01","1798785000.000000"),("NEG-02","C06","1798756200.000000"),("NEG-06","C11","1798767000.000000")):
            rows=ws(lambda c:standard(c,conf));check(name,len(rows)==1 and rows[0] is not None and rows[0][1]==val and Decimal(val)!=Decimal(T["T1"]))
        r=self.config_results["NEG_ROUNDTRIP"]
        read=dict(r["events"]).get("CONFIG_READ",[])
        check("NEG-03",r["outcome"]=="OK" and len(read)==4 and read[1]==enc(T["T1"]) and r.get("cli")==["2027-01-01 06:30:00.000000","1798785000.000000"])
        rows=ws(lambda c:c.group=="G03" and c.java_type=="ldt" and c.column=="ts6")
        check("NEG-04",len(rows)==1 and rows[0] is not None and rows[0][1]=="1798767000.000000")
        a=rs(lambda c:c.group=="G04" and c.java_type=="timestamp" and c.column=="dt6")
        check("NEG-05",len(a)==1 and a[0][8]=="OK" and a[0][12]==enc(T["T1"]+28800))
        rows=ws(lambda c:c.group=="G05_CAL" and c.api=="timestamp@Asia/Kolkata" and c.column=="ts6")
        check("NEG-07",len(rows)==4 and all(x and x[1]=="1798776000.000000" for x in rows))
        rows=ws(lambda c:c.group=="G06_NOFRAC" and c.column=="ts6" and ".123456000" in c.input)
        check("NEG-08",len(rows)==4 and all(x and x[1]=="1798738200.000000" for x in rows))
        folds=[]
        for tag,z,named,gap,fold,offsets in FOLDS:
            a=self.seed_cli.get(("+00:00","ts6",f"seed-fold-{tag}-0-ts","+00:00"))
            b=self.seed_cli.get(("+00:00","ts6",f"seed-fold-{tag}-1-ts","+00:00"))
            rows=rs(lambda c:c.group=="G06_DST" and c.config==named and c.java_type=="ldt" and c.column=="ts6")
            folds.append(bool(a and b and Decimal(b[1])-Decimal(a[1])==3600 and len(rows)==4 and all(x[8]=="OK" and x[12]==fold+".000000000" for x in rows)))
        check("NEG-09",all(folds) and len(folds)==2)
        sec=ws(lambda c:c.group=="G06_BIGINT" and c.input==str(T["T1"]))
        ms=ws(lambda c:c.group=="G06_BIGINT" and c.input==str(T["T1"]*1000))
        check("NEG-10",len(sec)==len(ms)==2 and all(x and int(x[0])==T["T1"] for x in sec) and all(x and int(x[0])==T["T1"]*1000 for x in ms))
        a=rs(lambda c:c.group=="G06_TIME" and c.java_type=="time" and c.category=="REJECT")
        check("NEG-11",len(a)==6 and all(x[8]=="SQL_ERROR" and x[9]=="read" for x in a))
        a=rs(lambda c:c.group=="G05_NULL" and c.api=="long" and c.category=="NULL")
        b=rs(lambda c:c.group=="G05_NULL" and c.api=="long" and c.category=="RESULT")
        check("NEG-12",len(a)==len(b)==2 and all(x[8]=="OK" and x[12]=="0" and x[14]=="true" for x in a) and all(x[8]=="OK" and x[12]=="0" and x[14]=="false" for x in b))
        need(len(self.negative)==12,"negative control keys incomplete")

    def execute_core(self):
        self.setup()
        for g in GLOBALS:
            self.prepare_group(g)
            for settings,items in batches(self.cases,g,"W"):self.run_batch(settings,items)
            self.observe(g)
            for settings,items in batches(self.cases,g,"R"):self.run_batch(settings,items)
        need(set(self.events)=={x.key for x in self.cases},"incomplete experiment case keys")
        self.configurations()
        self.negatives()
        stable=all(len(v)==1 for v in self.consistency_values.values())
        need(len(self.consistency_values)==36,"missing consistency groups")
        return {"scope":"formal-exp08-v1","coverage":True,"correctness":not self.issues,"consistency":stable,
                "issues":self.issues,"counts":{"cases":len(self.events),"writes":sum(x.direction=="W" for x in self.cases),
                "reads":sum(x.direction=="R" for x in self.cases),"cliWriteObservations":len(self.cli),"batches":self.batch_no,
                "observations":len(self.observations),"configCases":len(self.config_results),"negativeCases":len(self.negative)},"negative":self.negative,"configuration":self.config_results,"observations":self.observations}
