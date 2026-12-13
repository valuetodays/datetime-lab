"""Run/replay the initial core slice using the same historical CLI transport."""
from collections import defaultdict
from pathlib import Path
from base64 import b64decode
import hashlib
import re
from model import *
from core import ROOT, need
from scenario import Scenario, SQL_MODE
from transport import APP_PASSWORD
import specialties
import mapping
from matrix_model import cases as matrix_cases
from audit_model import audit_batches,config_batches,lifecycle_batches

MODULES={"mybatis":("mybatis-lab","NativeMain"),"mp":("mybatis-plus-lab","MpMain"),"pool":("connection-pool-lab","PoolMain"),"config":("connection-pool-lab","PoolConfigMain"),"lifecycle":("connection-pool-lab","PoolLifecycleMain"),"matrix":("mybatis-lab","MatrixMain"),"negative":("mybatis-lab","NegativeMain")}
PKG="io.github.valuetodays.datetime.persistence."
INPUT="persistence-lab/mybatis-lab/target/exp09-input.tsv"
def parse(raw):
    out=[]
    for line in raw.splitlines():
        if not line.startswith("EXP09\t"):continue  # Boot/library diagnostics remain in original transcript
        p=line.split("\t")
        need(len(p)>=3,"invalid event")
        out.append((p[1],[b64decode(v,validate=True).decode("utf-8") for v in p[2:]]))
    return out
def cmd(engine,j,*args):
    module,main=MODULES[engine]
    cp=f"persistence-lab/{module}/target/classes:persistence-lab/{module}/target/dependency/*"
    return ["java","-Duser.timezone="+j,"-cp",cp,PKG+main,*args]
def handler_name(path):
    name=PATHS[path][3]
    return "io.github.valuetodays.datetime.persistence.Handlers$"+name if path in CUSTOM else "org.apache.ibatis.type."+name

class Engine(Scenario):
    def __init__(self,driver,spec,baseline,archive,live):
        super().__init__(driver,spec,baseline)
        self.archive=archive;self.live=live;self.issues=[];self.values=defaultdict(set);self.ids=set()
        self.seen=set();self.cli=0;self.pool_count=0;self.batch=0
        self.audit_count=0;self.audit_cli=0;self.audit_step_cli=0;self.config_count=0;self.config_cli=0;self.life_count=0;self.life_cli=0
        self.matrix_batches=0;self.matrix_count=0;self.matrix_cli=0;self.special_count=0;self.special_cli=0
        self.observations=[];self.negatives={};self.neg_values={}
    def neg(self,key,condition,detail):
        need(key not in self.negatives,"duplicate NEG evidence "+key)
        self.negatives[key]={"passed":bool(condition),"detail":detail}
        self.check(condition,"negative control did not detect intended difference "+key)
    def check(self,condition,message):
        if not condition:self.issues.append(message)
    def statecheck(self,s,c):
        need(len(s)==14 and s[0].isdigit() and int(s[0])>0,"state shape")
        z,session,raw,force=contract(c)
        need(s[1]==self.uuid and s[2]==c.global_ and zone_match(s[3],session) and s[4]==self.system_value and set(s[5].split(","))==SQL_MODE and s[6]=="lab_exp09@%","actual Session/server/account mismatch "+str(s))
        need(zone_match(s[7],z) and s[8:11]==[raw,force,"true"] and "26.10.0" in s[11] and s[12]=="8.4.11" and s[13]=="false","actual driver settings differ "+str(s))
    def sql_trace(self,a,t,fields):
        binds=[v for v in t if v[0]=="BIND"]
        reads=[v for v in t if v[0]=="READ"]
        execs=[v for v in t if v[0]=="EXEC"]
        sql=[v[1] for v in t if v[0]=="SQL"]
        need(len(sql)==1 and len(execs)==1 and "exp09_core" in sql[0].lower(),"missing SQL/execute "+a.key)
        need(execs[0][2]=="com.mysql.cj.jdbc.ClientPreparedStatement","wrong prepared protocol "+a.key)
        self.check(execs[0][3]=="-","unexpected SQL warning "+a.key)
        column,_,clazz,_,bind,typ,get=PATHS[a.path]
        need(column in sql[0].lower(),"wrong actual SQL column "+a.key)
        if a.op=="W":
            need(len(binds)==2,"bind count "+a.key)
            target=next((b for b in binds if b[3]=="2"),None)
            need(target is not None and len(target)==8,"missing value bind "+a.key)
            self.check(target[1]==bind and target[6]==typ,"actual JDBC API/binding type differs "+a.key+" "+str(target))
            self.check((target[7]=="UTC")==(a.path=="H02"),"Calendar differs "+a.key)
            x=dt(a.sample)
            v=semantic(a.path,a.sample)
            if a.path in ("W01","W02","W03","H01","H02"):v=iso(x)
            elif a.path=="H03":v=text9(x)
            elif a.path=="H04":v=str(seconds(x)*1000)
            elif a.path=="H05":v=str(seconds(x)*1000000)
            self.check(target[5]==v,"actual JDBC argument differs "+a.key)
        else:
            need(len(binds)==1 and binds[0][1]=="setString","read id binding "+a.key)
            target="v" if a.engine=="mybatis" else column
            actual=[v for v in reads if v[1]==get and v[3].lower()==target]
            need(len(actual)==1,"missing/duplicate getter "+a.key+" "+str(reads))
            if get=="getObject":
                expected_type="java.time.LocalDateTime" if a.path=="H03" else PATHS[a.path][2]
                self.check(len(actual[0])==8 and actual[0][7]==expected_type,"typed getter argument differs "+a.key)
            elif a.path=="H02":self.check(len(actual[0])==8 and actual[0][7]=="UTC","read Calendar differs "+a.key)
            need(any(v[1]=="next" and v[5]=="true" for v in reads),"no actual result row "+a.key)
    def batch_run(self,items):
        first=items[0];self.batch+=1
        wire="".join(a.wire()+"\n" for a in items).encode()
        dest=self.archive/"inputs"/("%04d.tsv"%self.batch)
        if self.live:
            path=ROOT/INPUT;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(wire)
            dest.parent.mkdir(exist_ok=True);dest.write_bytes(wire)
        need(dest.read_bytes()==wire,"batch input mismatch")
        h=self.output(["sha256sum",INPUT]).split()[0]
        need(h==hashlib.sha256(wire).hexdigest(),"actual input hash differs")
        ev=self.command(cmd(first.engine,first.jvm,first.contract,INPUT),timeout=240)
        events=parse(ev["stdout"])
        need(len(events)>3 and events[0][0]=="ENV" and events[1][0]=="STATE" and events[-2][0]=="END_STATE" and events[-1]==("END",[str(len(items))]),"batch event boundaries")
        env=events[0][1];need(len(env)==4 and env[0]==first.jvm and env[1].startswith("25.0.2+10") and "Adoptium" in env[2] and env[3]=="2025b","actual Java baseline differs "+str(env))
        st=events[1][1];self.statecheck(st,first);need(st==events[-2][1],"batch connection state changed")
        need(st[0] not in self.ids,"batch physical connection reused across processes");self.ids.add(st[0])
        index=0;traces=[]
        for kind,v in events[2:-2]:
            need(index<len(items),"extra case event")
            a=items[index]
            need(v and v[0]==a.key,"event order/key differs "+str(v[:1]))
            if kind=="TRACE":traces.append(v[1:]);continue
            need(kind=="CASE" and len(v)==11 and a.key not in self.seen,"case shape/duplicate")
            self.seen.add(a.key);index+=1
            need(v[:4]==[a.key,a.op,a.row,a.path],"case inputs differ")
            self.check(v[4]==PATHS[a.path][2] and v[5]==semantic(a.path,a.sample),"Java input differs "+a.key)
            self.check(v[6]==handler_name(a.path),"mapped Handler differs "+a.key+" "+v[6])
            self.check(v[7]=="OK","framework operation failed "+a.key+" "+v[9])
            if v[7]=="OK":
                self.sql_trace(a,traces,v)
                if a.op=="R":
                    self.check(v[8]==PATHS[a.path][2] and v[9]==semantic(a.path,a.sample),"read value/type differs "+a.key+" "+str(v[8:]))
                    if a.path in ("W04","W05"):
                        raw=v[10];clock,sep,region=raw.partition("[");region=region.rstrip("]") if sep else ""
                        try:
                            shown=datetime.fromisoformat(clock.replace("Z","+00:00"));expected_offset=dt(a.sample).astimezone(zone(st[7])).utcoffset()
                            self.check(shown.utcoffset()==expected_offset and shown.astimezone(timezone.utc)==dt(a.sample),"ODT/ZDT actual Reader offset differs "+a.key+" "+raw)
                            if a.path=="W05":self.check(zone_match(region or ("UTC" if clock.endswith("Z") else clock[-6:]),st[7]),"ZDT Reader zone identity differs "+a.key+" "+raw)
                        except (ValueError,TypeError):self.check(False,"invalid ODT/ZDT representation "+a.key+" "+raw)
                    self.values[("R",a.path,a.sample)].add(v[9])
                else:self.check(v[8:10]==["<NULL>","<NULL>"],"write returned unexpected value")
            traces=[]
        need(index==len(items) and not traces,"missing cases")
    def observe(self,g,writes,pool=False):
        paths={PATHS[a.path][0]:a.path for a in writes}
        columns=[v[0] for v in PATHS.values()]
        expected={a.row:a for a in writes}
        for z in ("+00:00","+08:00"):
            with self.connection("root") as r:
                self.set_zone(r,z);self.state(r,z,g)
                select=["id"]+["CAST("+c+" AS CHAR)" for c in columns]
                # Check timestamp epoch independently from displayed fields.
                tscols=[v[0] for v in PATHS.values() if v[1].startswith("TIMESTAMP")]
                select+=["CAST(UNIX_TIMESTAMP("+c+") AS CHAR)" for c in tscols]
                where=" WHERE id LIKE 'pool-%'" if pool else " WHERE id NOT LIKE 'pool-%'"
                lines,_,_=r.query("SELECT "+",".join(select)+" FROM exp09_core"+where+" ORDER BY id")
                seen=set()
                for line in lines:
                    v=line.split("\t");need(len(v)==1+len(columns)+len(tscols),"CLI row shape")
                    rid=v[0];need(rid in expected and rid not in seen,"CLI extra/duplicate row "+rid);seen.add(rid);a=expected[rid]
                    c=PATHS[a.path][0];i=columns.index(c)+1
                    exp=stored(a.path,a.sample,z)
                    if pool and rid.endswith("-polluted"):
                        exp=(dt(a.sample)+timedelta(hours=5)).astimezone(zone(z)).strftime("%Y-%m-%d %H:%M:%S")+".000000"
                    self.check(v[i]==exp,"CLI stored field differs "+rid+" "+z+" "+v[i]+" expected "+exp)
                    self.check(all(x=="NULL" for k,x in enumerate(v[1:1+len(columns)],1) if k!=i),"unexpected non-null column "+rid)
                    for k,t in enumerate(tscols):
                        actual=v[1+len(columns)+k]
                        if t==c:
                            from decimal import Decimal
                            ep=seconds(dt(a.sample))+(18000 if pool and rid.endswith("-polluted") else 0)
                            self.check(actual!="NULL" and Decimal(actual)==ep,"CLI epoch differs "+rid)
                        else:self.check(actual=="NULL","unexpected timestamp epoch "+rid)
                    if pool and g=="+00:00" and z=="+00:00" and rid=="pool-0-0-polluted":
                        self.neg("NEG12",v[i]=="2026-12-31 22:30:00.000000",{"actual":v[i],"target":"2026-12-31 17:30:00.000000"})
                    if not pool:self.values[("W",a.path,a.sample,z)].add(v[i])
                    self.cli+=1
                need(seen==set(expected),"CLI missing rows")
    def pool_run(self,j,g):
        key="pool-%d-%d"%(JVM.index(j),GLOBALS.index(g))
        events=parse(self.command(cmd("pool",j,key),timeout=90)["stdout"])
        kinds=[k for k,v in events]
        need(kinds==["POOL","POOL","POOL","POOL_READ","POOL","POOL_READ","POOL_END"],"pool event sequence "+str(kinds))
        initial,mutated,borrowed,read1,replaced,read2,end=[v for k,v in events]
        for state,tag,z,marker in ((initial,"initial","UTC","initial"),(mutated,"mutated","-05:00","changed"),(borrowed,"reborrow","-05:00","changed"),(replaced,"evicted","UTC","initial")):
            need(len(state)==16 and state[0]==tag and state[1].isdigit() and int(state[1])>0 and state[2]==self.uuid and state[3]==g and zone_match(state[4],z) and state[-1]==marker,"pool state mismatch "+str(state))
            need(zone_match(state[8],"UTC") and state[9:12]==["UTC","true","true"],"pool driver cache differs")
        need(initial[1]==mutated[1]==borrowed[1] and initial[1]!=replaced[1],"pool physical identity invariant")
        need(initial[1] not in self.ids and replaced[1] not in self.ids,"pool identity reused across processes")
        self.ids.update((initial[1],replaced[1]))
        self.check(read1==[key+"-polluted",SAMPLES["T1"]] and read2==[key+"-new",SAMPLES["T1"]],"pool readback differs")
        need(end==[key],"pool end key")
        with self.connection() as admin:
            row,_=admin.row("SELECT COUNT(*) FROM information_schema.processlist WHERE ID="+initial[1]);need(row==["0"],"old pool connection still alive")
        self.pool_count+=1
        return [Case(key+"-"+suffix,"POOL","pool",j,g,"K3","W01","T1","W",key+"-"+suffix) for suffix in ("polluted","new")]
    def execute(self):
        self.preflight();self.start("m01","UTC",True)
        if self.live:
            import os
            need("m01" in self.driver.owned,"owned m01 required for lifecycle")
            os.environ["EXP09_OWNED_M01"]="1"
        with self.connection() as admin:
            admin.exec("CREATE USER 'lab_exp09'@'%' IDENTIFIED BY '"+APP_PASSWORD+"'")
            admin.exec("GRANT SELECT, INSERT, UPDATE, DELETE ON datetime_lab.* TO 'lab_exp09'@'%'")
            admin.query("SHOW GRANTS FOR 'lab_exp09'@'%'")
            ddl="CREATE TABLE exp09_core (id VARCHAR(128) PRIMARY KEY,"+",".join(v[0]+" "+v[1]+" NULL" for v in PATHS.values())+") ENGINE=InnoDB"
            admin.exec(ddl);admin.query("SHOW CREATE TABLE exp09_core");specialties.create(self,admin);mapping.create(self,admin)
        cases=generate()
        for g in GLOBALS:
            with self.connection() as admin:
                self.set_global(admin,g);self.state(admin,global_=g);admin.exec("TRUNCATE TABLE exp09_core")
            if g=="+00:00":
                mapping.matrix(self,cmd,parse,handler_name)
                mapping.negative(self,cmd,parse)
            for op in ("W","R"):
                groups=defaultdict(list)
                for a in cases:
                    if a.global_==g and a.op==op:groups[a.engine,a.jvm,a.contract].append(a)
                for key in sorted(groups):self.batch_run(groups[key])
                if op=="W":self.observe(g,[a for a in cases if a.global_==g and a.op=="W"])
            pool=[]
            for j in JVM:pool+=self.pool_run(j,g)
            self.observe(g,pool,True)
            for b in audit_batches():
                if b["global"]==g:specialties.audit(self,b,cmd,parse)
            for b in config_batches():
                if b["global"]==g:specialties.config(self,b,cmd,parse)
            for b in mapping.special_batches():
                if b["global"]==g:mapping.special(self,b,cmd,parse)
            for b in lifecycle_batches():
                if b["global"]==g:specialties.lifecycle(self,b,cmd,parse)
        need(self.seen=={a.key for a in cases} and self.pool_count==15 and self.cli==1932,"execution totals mismatch")
        need(self.audit_count==15*24+17*17 and self.audit_cli==15*9+17*10 and self.audit_step_cli==15*15+17*14 and self.config_count==54 and self.config_cli==228 and self.life_count==75 and self.life_cli==450,"specialty totals mismatch")
        need(self.matrix_count==len(matrix_cases()) and self.special_count==60 and self.special_cli==18,"mapping specialty totals mismatch")
        expected_neg={"NEG%02d"%n for n in range(1,18) if n!=7}|{"NEG07-"+j for j in JVM}
        need(set(self.negatives)==expected_neg,"negative evidence missing or extra "+str(expected_neg-set(self.negatives)))
        with self.connection() as admin:
            admin.exec("SET GLOBAL time_zone='SYSTEM'");self.state(admin,global_="SYSTEM")
        return {"coverage":True,"correctness":not self.issues,"consistency":all(len(v)==1 for v in self.values.values()),
                "issues":self.issues,"counts":{"cases":len(self.seen),"batches":self.batch,"cli":self.cli,"pool":self.pool_count,"audit":self.audit_count,"auditCli":self.audit_cli,"auditStepCli":self.audit_step_cli,"config":self.config_count,"configCli":self.config_cli,"lifecycle":self.life_count,"lifecycleCli":self.life_cli,"matrix":self.matrix_count,"matrixBatches":self.matrix_batches,"matrixCli":self.matrix_cli,"mpSpecialty":self.special_count,"mpCli":self.special_cli},"negatives":self.negatives,"observations":self.observations}
