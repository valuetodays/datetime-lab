"""Phase-1 JDBC/CLI orchestration with raw transcript replay.

This only evaluates the explicitly enumerated core matrix, never all EXP-08.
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

def parse_probe(raw):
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
    need(len(events)>=2 and events[0][0]=="ENV" and events[-1][0]=="END" and all(k=="CASE" for k,_ in events[1:-1]),"invalid ENV/CASE/END sequence")
    return events

def alias(z):
    if z in ("UTC","Z","GMT","Etc/UTC","GMT+00:00","+00:00","-00:00"):return "UTC"
    if z.startswith("GMT") and re.fullmatch(r"[+-]\d\d:\d\d",z[3:]):return z[3:]
    return z

def equivalent(a,b):
    return alias(a)==alias(b)

def epoch_sql(value):
    d=datetime.fromisoformat(value)
    diff=d.replace(tzinfo=timezone.utc)-EPOCH
    return Decimal(diff.days*86400+diff.seconds)+Decimal(diff.microseconds)/1000000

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
        self.conn_ids=set();self.batch_no=0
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
        need(len(env)==22 and len(end)==11 and env[0]==end[0]==name,"probe environment field count/run ID")
        need(env[1]==j,"JVM zone mismatch")
        need(env[2]=="25.0.2" and env[3].startswith("25.0.2+10") and "Adoptium" in env[4] and env[5]=="2025b","JVM runtime baseline mismatch: "+str(env[2:6]))
        need("26.10.0" in env[6] and env[7]=="8.4.11","driver/server version mismatch")
        conn,sess,preserve=config(j,g,c)
        need(equivalent(env[8],conn),"driver connection zone mismatch: "+str(env[8]))
        label,force,_=CONFIG[c]
        need(env[9:13]==[label,str(force).lower(),str(preserve).lower(),str(server).lower()],"effective JDBC config differs")
        need(env[14]==g and equivalent(env[15],sess) and equivalent(env[16],"UTC") and set(env[17].split(","))==set(mode.split(",")) and env[18]=="1","server state mismatch")
        need(set(env[19].split(","))==set(mode.split(",")) and env[20]==props(c,server,mode,extra).get("sendFractionalSeconds","true"),"driver cached mode/precision config differs")
        actual_extra=dict(item.split("=",1) for item in env[21].split(";"))
        for item in extra.split(";") if extra else ():
            k,v=item.split("=",1);need(actual_extra.get(k)==v,"effective extra property mismatch: "+k)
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
            if case.category=="OBSERVE":
                self.observations.append({"key":case.key,"status":status,"stage":stage,"class":fields[11],"value":fields[12],"diagnostic":fields[16],"warnings":fields[15]})
            elif case.category=="REJECT":
                self.check(status=="SQL_ERROR" and stage in (("read",) if case.direction=="R" else ("bind","execute")),case.key+": expected SQL rejection")
            else:
                self.check(status=="OK" and not fields[15],case.key+": unexpected SQL failure/warning "+fields[16]+fields[15])
                if case.direction=="R" and status=="OK":
                    v=fields[12]
                    if case.java_type=="zdt" and v.endswith(("|GMT","|Z","|Etc/UTC")):v=v.rsplit("|",1)[0]+"|UTC"
                    self.check(v==case.expected and fields[11]==case.expected_class and (case.category=="NULL_CONVERSION" or fields[14]==("true" if case.category=="NULL" else "false")),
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
    def execute_core(self):
        self.setup()
        for g in GLOBALS:
            self.prepare_group(g)
            for settings,items in batches(self.cases,g,"W"):self.run_batch(settings,items)
            self.observe(g)
            for settings,items in batches(self.cases,g,"R"):self.run_batch(settings,items)
        need(set(self.events)=={x.key for x in self.cases},"incomplete experiment case keys")
        stable=all(len(v)==1 for v in self.consistency_values.values())
        need(len(self.consistency_values)==36,"missing consistency groups")
        return {"scope":"development-expanded-not-formal","coverage":True,"correctness":not self.issues,"consistency":stable,
                "issues":self.issues,"counts":{"cases":len(self.events),"writes":sum(x.direction=="W" for x in self.cases),
                "reads":sum(x.direction=="R" for x in self.cases),"cliWriteObservations":len(self.cli),"batches":self.batch_no,
                "observations":len(self.observations)},"observations":self.observations}
