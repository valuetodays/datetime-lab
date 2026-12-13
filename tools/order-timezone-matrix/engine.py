"""Live/replay orchestration for the frozen EXP-10 manifest."""
from collections import defaultdict,Counter
from pathlib import Path
import hashlib
import json
import re
from base64 import b64decode
from core import ROOT,need
from scenario import Scenario,SQL_MODE,compose
from transport import APP_PASSWORD
from model import (manifest,batches,wire,expected,expected_app,normalize,cli_expected,
                   iso,us,instant,N,CREATE_ACTIONS,PAY_ACTIONS,CONTRACTS,zone)
CP="order-lab/target/classes:order-lab/target/dependency/*"
INPUT="order-lab/target/exp10-input.tsv"
MAIN="io.github.valuetodays.datetime.order.OrderMain"
BASE_FIELDS="order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone"
UTC={"UTC","GMT","Z","Etc/UTC","+00:00","GMT+00:00"}
def parse(raw):
    out=[]
    for line in raw.splitlines():
        if not line.startswith("EXP10\t"):continue
        p=line.split("\t")
        need(len(p)>=3,"event shape")
        out.append((p[1],[b64decode(x,validate=True).decode("utf-8") for x in p[2:]]))
    return out
def sql_quote(v):
    if v=="NULL":return v
    return "'"+v.replace("'","''")+"'"
def query_sql(s,ids,quant=False):
    cols=["v"] if quant else ["created_at","expired_at","paid_at"]
    result=["id" if quant else "order_id"]
    for c in cols:
        result.append(c if s=="us" else "DATE_FORMAT("+c+",'%Y-%m-%d %H:%i:%s.%f')")
    if not quant:result+=["settlement_date","business_time_zone"]
    if s=="ts":result.extend("CAST(UNIX_TIMESTAMP("+c+")*1000000 AS DECIMAL(30,0))" for c in cols)
    table="exp10_"+("quant_" if quant else "order_")+s
    pk="id" if quant else "order_id"
    return "SELECT "+",".join(result)+" FROM "+table+" WHERE "+pk+" IN ("+",".join(map(sql_quote,ids))+") ORDER BY "+pk
def scoped_rows(rows,run_id):
    need(isinstance(run_id,str) and re.fullmatch(r"\d{8}T\d{6}Z-[a-f0-9]{8}",run_id),"invalid run namespace")
    out=[dict(r,id=run_id+"-"+r["id"]) for r in rows]
    need(all(len(r["id"])<=128 for r in out),"physical order id length")
    return out
def dst_expected(r):
    gap=r["scenario"]=="DST_GAP"
    need(gap or r["scenario"]=="DST_FOLD","not a DST fixture")
    early,late=("-18000","-14400") if gap else ("-14400","-18000")
    return ["America/New_York",early,late,N if r["paid"]==N else late]

class Engine(Scenario):
    def __init__(self,driver,spec,baseline,archive,live):
        super().__init__(driver,spec,baseline)
        self.archive=archive;self.live=live;self.data=manifest()
        run_id=archive.name if live else json.loads((archive/"run.json").read_text(encoding="utf-8"))["runId"]
        self.data["rows"]=scoped_rows(self.data["rows"],run_id)
        self.issues=[];self.equal=defaultdict(set);self.seen=set();self.serial_batch=0
        self.counts=Counter();self.actual_ids=defaultdict(set);self.neg10=set()
    def check(self,ok,msg):
        if not ok:self.issues.append(msg)
    def start_lab(self):
        self.preflight()
        os_release=self.output(["cat","/etc/os-release"])
        need('VERSION_ID="24.04"' in os_release and "Ubuntu 24.04.4 LTS" in os_release,"Ubuntu baseline")
        need("29.5.2" in self.output(["docker","--version"]) and "v5.1.4" in self.output(["docker","compose","version"]),"Docker baseline")
        self.instance="m01";self.system="UTC";self.uuid=self.system_value=None
        self.driver.created.add("m01")
        self.command(compose("m01","up","-d","--pull","never"),timeout=180)
        self.ready();ident=self.container_identity();self.driver.owned["m01"]=ident[0]
        with self.connection() as r:
            row,_=r.row("SELECT VERSION(),@@system_time_zone,@@global.time_zone,@@session.time_zone,@@server_uuid,@@global.sql_mode,@@global.explicit_defaults_for_timestamp,@@global.init_connect,@@global.character_set_server,@@global.collation_server")
            need(len(row)==10 and row[0]=="8.4.11" and row[1]=="UTC" and row[2:4]==["SYSTEM","SYSTEM"] and set(row[5].split(","))==SQL_MODE and row[6:]==["1","","utf8mb4","utf8mb4_0900_ai_ci"],"startup baseline "+str(row))
            self.uuid=row[4];self.system_value=row[1]
            for stmt in (ROOT/"order-lab/sql/schema.sql").read_text(encoding="utf-8").split(";"):
                if stmt.strip():r.exec(stmt.strip())
            r.exec("CREATE USER 'lab_exp10'@'%' IDENTIFIED BY '"+APP_PASSWORD+"'")
            r.exec("GRANT SELECT, INSERT, UPDATE, DELETE ON datetime_lab.* TO 'lab_exp10'@'%'")
            grants,_,_=r.query("SHOW GRANTS FOR 'lab_exp10'@'%'")
            need(len(grants)==2 and any("GRANT USAGE ON *.*" in x for x in grants) and any("SELECT, INSERT, UPDATE, DELETE ON" in x and "datetime_lab" in x for x in grants),"app grants differ")
            for s in CONTRACTS:
                for q in (False,True):
                    table="exp10_"+("quant_" if q else "order_")+s
                    r.query("SHOW CREATE TABLE "+table)
                    cols,_,_=r.query("SELECT COLUMN_NAME,COLUMN_TYPE,IS_NULLABLE,COALESCE(COLUMN_DEFAULT,'NULL'),EXTRA FROM information_schema.columns WHERE TABLE_SCHEMA='datetime_lab' AND TABLE_NAME="+sql_quote(table)+" ORDER BY ORDINAL_POSITION")
                    typ={"ts":"timestamp(6)","dt":"datetime(6)","us":"bigint"}[s]
                    want=[["id","varchar(128)","NO","NULL",""],["v",typ,"NO","NULL",""]] if q else [["order_id","varchar(128)","NO","NULL",""],["created_at",typ,"NO","NULL",""],["expired_at",typ,"NO","NULL",""],["paid_at",typ,"YES","NULL",""],["settlement_date","date","YES","NULL",""],["business_time_zone","varchar(64)","NO","NULL",""]]
                    need([x.split("\t") for x in cols]==want,"DDL metadata "+table+" "+str(cols))
                    row,_=r.row("SELECT ENGINE FROM information_schema.tables WHERE table_schema='datetime_lab' AND table_name="+sql_quote(table))
                    need(row==["InnoDB"],"engine")
                    pk,_=r.row("SELECT COLUMN_NAME FROM information_schema.key_column_usage WHERE TABLE_SCHEMA='datetime_lab' AND TABLE_NAME="+sql_quote(table)+" AND CONSTRAINT_NAME='PRIMARY'")
                    need(pk==["id" if q else "order_id"],"primary key")
    def statecheck(self,r,role,state,config):
        need(len(state)==16 and state[0].isdigit() and int(state[0])>0,"STATE identity")
        need(state[1]==self.uuid and state[2]==r["g"] and state[4]==self.system_value and state[6]=="lab_exp10@%","actual state "+r["key"]+" "+str(state))
        want=SQL_MODE|({"TIME_TRUNCATE_FRACTIONAL"} if r["action"]=="QUANT_TRUNC" and role=="W" else set())
        need(set(state[5].split(","))==want,"SQL Mode mismatch")
        need("26.10.0" in state[11] and state[12]=="8.4.11" and state[13]=="false" and state[14]=="true","driver/server/protocol/fraction mismatch")
        need(state[15]==("true" if role=="J" else "false"),"actual autocommit mismatch "+r["key"])
        if config=="BAD" and role in ("W","A","BAD0","BAD_CHECK"):
            need(state[3]==r["g"] and state[7]==r["j"] and state[8:11]==["LOCAL","false","true"],"bad-config control state mismatch")
        elif role in ("P1","P_CHECK"):
            need(state[3]=="-05:00" and state[7] in UTC and state[8:11]==["UTC","true","true"],"polluted state mismatch")
        else:
            need(state[3] in UTC and state[7] in UTC and state[8:11]==["UTC","true","true"],"actual C/S mismatch "+r["key"])
    def traces(self,r,role,events):
        # Group actual prepared statements and their delegate invocations.
        groups=[];tx=[];pending=None
        for v in events:
            need(len(v)>=2,"trace shape")
            if v[0]=="MAP":
                need(pending is None and len(v)==5,"duplicate or malformed mapping evidence "+r["key"])
                pending=v
            elif v[0]=="SQL":
                need(pending is not None,"missing actual MappedStatement/BoundSql "+r["key"])
                groups.append([v[1],[],pending]);pending=None
            elif v[0]=="TX":tx.append(v[1])
            else:
                need(bool(groups),"trace before SQL")
                groups[-1][1].append(v)
        need(pending is None,"mapping without delegate SQL "+r["key"])
        action=r["action"];ok=r["outcome"]=="OK"
        expected_ops=["SELECT"] if role=="A" else []
        if role=="W":
            if action in PAY_ACTIONS:expected_ops.append("SELECT")
            if ok and action in CREATE_ACTIONS:expected_ops.append("INSERT")
            if ok and action in PAY_ACTIONS:expected_ops.append("UPDATE")
        actual_ops=[sql.strip().split()[0].upper() for sql,_,_ in groups]
        need(len(actual_ops)>=len(expected_ops),"missing actual SQL evidence "+r["key"]+"/"+role)
        self.check(actual_ops==expected_ops,"actual SQL operation sequence "+r["key"]+"/"+role+" "+str(actual_ops))
        need(("commit" if role=="A" or ok else "rollback") in tx,"missing actual delegate commit/rollback "+r["key"]+"/"+role)
        for sql,items,mapping in groups:
            compact=" ".join(sql.lower().split());op=compact.split()[0]
            self.mapping_check(r,op,sql,mapping)
            self.counts["mappedStatements"]+=1
            self.check("exp10_order_"+r["s"] in compact,"SQL table "+r["key"])
            if op=="insert":self.check("(order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone)" in compact,"INSERT columns "+r["key"])
            if op=="update":
                want="created_at=?,paid_at=?,settlement_date=?" if action=="BAD_UPDATE" else "paid_at=?,settlement_date=?"
                self.check("set "+want+" where order_id=?" in compact,"UPDATE columns "+r["key"])
            if op=="select":self.check("order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone" in compact and "where order_id=?" in compact,"SELECT columns "+r["key"])
            ex=[x for x in items if x[0]=="EXEC"]
            need(len(ex)==1,"missing/duplicate delegate execution "+r["key"])
            self.check(len(ex)==1 and ex[0][2]=="com.mysql.cj.jdbc.ClientPreparedStatement" and ex[0][3]=="-","actual protocol/warning "+r["key"])
            binds=[x for x in items if x[0]=="BIND"]
            if op=="select":
                self.check(len(binds)==1 and binds[0][1]=="setString" and binds[0][5]==r["id"],"SELECT id binding "+r["key"])
                reads=[x for x in items if x[0]=="READ"]
                getter={"ts":"getTimestamp","dt":"getObject","us":"getLong"}[r["s"]]
                # For no-row reads, next() must still have been called.
                self.check(any(x[1]=="next" for x in reads),"no actual ResultSet iteration "+r["key"])
                if any(x[1]=="next" and x[5]=="true" for x in reads):
                    for col in ("created_at","expired_at","paid_at"):
                        found=[x for x in reads if x[1]==getter and x[3].lower()==col]
                        need(bool(found),"missing getter "+col+" "+r["key"])
                        if r["s"]=="dt":self.check(any(x[7]=="java.time.LocalDateTime" for x in found),"typed DT getter "+r["key"])
                        if r["s"]=="us":self.check(any(x[1]=="wasNull" for x in reads),"wasNull evidence "+r["key"])
                    self.check(any(x[1]=="getObject" and x[3].lower()=="settlement_date" and x[7]=="java.time.LocalDate" for x in reads),"typed DATE getter "+r["key"])
            elif op in ("insert","update"):
                cols=[2,3] if op=="insert" else [1,2] if action=="BAD_UPDATE" else [1]
                want={"ts":("setTimestamp","TIMESTAMP"),"dt":("setObject","DATETIME"),"us":("setLong","BIGINT")}[r["s"]]
                for index in cols:
                    b=[x for x in binds if x[3]==str(index)]
                    self.check(len(b)==1 and (b[0][1],b[0][6])==want,"actual time binding "+r["key"]+" "+str(index))
                expected_row=expected(r,app=(bool(r.get("badConfig"))))
                # SHIFT intentionally encodes the wrong instant, UNIT encodes the wrong unit.
                val_by_index={2:expected_row[1],3:expected_row[2],4:expected_row[3]} if op=="insert" else {1:expected_row[1],2:expected_row[3]} if action=="BAD_UPDATE" else {1:expected_row[3]}
                for index,v in val_by_index.items():
                    b=[x for x in binds if x[3]==str(index)]
                    need(len(b)==1,"missing time parameter "+r["key"])
                    x=b[0]
                    if v==N:self.check(x[1]=="setNull" and x[6]=="NULL","NULL binding "+r["key"])
                    else:
                        actual=int(x[5]) if r["s"]=="us" else us(x[5]+"Z" if r["s"]=="dt" else x[5])
                        self.check(actual==v,"time parameter value "+r["key"])
                date_index=5 if op=="insert" else 3 if action=="BAD_UPDATE" else 2
                b=[x for x in binds if x[3]==str(date_index)]
                need(len(b)==1,"missing date parameter "+r["key"])
                self.check((b[0][1]=="setNull" and b[0][6]=="NULL") if expected_row[4]==N else (b[0][1]=="setObject" and b[0][5]==expected_row[4] and b[0][6]=="DATE"),"DATE parameter value "+r["key"])
                id_index=1 if op=="insert" else 4 if action=="BAD_UPDATE" else 3
                self.check(any(x[3]==str(id_index) and x[1]=="setString" and x[5]==r["id"] for x in binds),"DML id binding "+r["key"])
                self.check(len(binds)==(6 if op=="insert" else 4 if action=="BAD_UPDATE" else 3),"DML parameter count "+r["key"])
    def mapping_check(self,r,op,sql,mapping):
        _,statement,bound,params,results=mapping
        ns="io.github.valuetodays.datetime.order.OrderMapper."
        suffix={"ts":"Ts","dt":"Dt","us":"Us"}[r["s"]]
        handler="io.github.valuetodays.datetime.persistence.Handlers$"+{"ts":"TimestampInstant","dt":"UtcDatetime","us":"EpochMicros"}[r["s"]]
        jdbc="BIGINT" if r["s"]=="us" else "TIMESTAMP"
        names={"select":"select","insert":"insert","update":"badPay" if r["action"]=="BAD_UPDATE" else "pay"}
        self.check(statement==ns+names[op]+suffix and " ".join(bound.split())==" ".join(sql.split()),"actual statement identity/BoundSql "+r["key"])
        pm=[x.split("|") for x in params.split(";")] if params else []
        rm=[x.split("|") for x in results.split(";")] if results else []
        props={"select":["id"],"insert":["id","created","expired","paid","settlement","zone"],"update":(["created","paid","settlement","id"] if r["action"]=="BAD_UPDATE" else ["paid","settlement","id"])}[op]
        self.check(all(len(x)==3 for x in pm) and [x[0] for x in pm]==props,"actual parameter mapping order "+r["key"])
        for x in pm:
            if len(x)!=3:continue
            if x[0] in ("created","expired","paid"):self.check(x[1:]==[jdbc,handler],"actual time parameter Handler "+r["key"])
            elif x[0]=="settlement":self.check(x[1:]==["DATE","org.apache.ibatis.type.LocalDateTypeHandler"],"actual DATE parameter Handler "+r["key"])
        if op=="select":
            wanted=[("id","order_id"),("created","created_at"),("expired","expired_at"),("paid","paid_at"),("settlement","settlement_date"),("zone","business_time_zone")]
            self.check(all(len(x)==5 and x[0]==ns+"map"+suffix for x in rm) and [(x[1],x[2]) for x in rm if len(x)==5]==wanted,"actual resultMap "+r["key"])
            for x in rm:
                if len(x)!=5:continue
                if x[1] in ("created","expired","paid"):self.check(x[3:]==[jdbc,handler],"actual time result Handler "+r["key"])
                elif x[1]=="settlement":self.check(x[3:]==["DATE","org.apache.ibatis.type.LocalDateTypeHandler"],"actual DATE result Handler "+r["key"])
        else:self.check(not rm,"unexpected DML result mappings "+r["key"])
    def verify_batch(self,j,g,config,rows,events):
        need(events and events[0][0]=="ENV" and events[-1]==("END",[str(len(rows))]),"batch boundaries")
        env=events[0][1]
        need(len(env)==5 and env[0]==j and env[1].startswith("25.0.2+10") and "Adoptium" in env[2] and env[3]=="2025b" and env[4]==config,"actual JVM version/zone")
        classes=[v for k,v in events if k=="CLASS"]
        artifacts=("spring-boot-3.5.16.jar","mybatis-plus-core-3.5.19.jar","mybatis-3.5.19.jar","mybatis-spring-3.0.6.jar","HikariCP-6.3.3.jar","mysql-connector-j-26.10.0.jar","protobuf-java-4.36.1.jar")
        need(len(classes)==len(artifacts) and all(any(v[1].endswith("/"+a) for v in classes) for a in artifacts),"actual class origins")
        need([v[0] for k,v in events if k in ("OP","QUANT")]==[r["key"] for r in rows],"checkpoint operation order")
        by=defaultdict(list)
        keys={r["key"] for r in rows}
        for k,v in events[1:-1]:
            if k=="CLASS":continue
            need(bool(v),"empty event")
            key=v[0].split("/")[0]
            need(key in keys,"extra/unknown key "+key)
            by[key].append((k,v))
        need(set(by)==keys,"missing checkpoint")
        for r in rows:
            key=r["key"];need(key not in self.seen,"duplicate key");self.seen.add(key)
            ev=by[key]
            def one(kind):
                a=[v[1:] for k,v in ev if k==kind]
                need(len(a)==1,"missing/duplicate "+kind+" "+key)
                return a[0]
            states={}
            for k,v in ev:
                if k=="STATE":
                    role=v[1];need(role not in states,"duplicate state "+key);states[role]=v[2:];self.statecheck(r,role,v[2:],config)
            expected_roles={"W","J"} if r.get("quant") else {"W","A","J"}
            if r["action"]=="RECOVER":expected_roles|={"P0","P1","P_CHECK","P2"}
            if r.get("badConfig"):expected_roles|={"BAD0","BAD_CHECK"}
            need(set(states)==expected_roles,"role coverage "+key)
            identities=[states[role][0] for role in expected_roles if role in {"W","A","J"}]
            need(len(identities)==len(set(identities)),"reader not physically independent "+key)
            tx=one("TX");want_tx="COMMIT" if r["outcome"]=="OK" else "ROLLBACK"
            need(tx==[want_tx,states["W"][0]],"commit/rollback evidence "+key)
            idx=lambda event:next(i for i,(k,_) in enumerate(ev) if k==event)
            need(idx("TX")<idx("QUANT" if r.get("quant") else "APP"),"read before commit "+key)
            if r.get("quant"):
                actual_us=us(one("QUANT")[0])
                self.check(actual_us==us(r["quant"]),"quantized value "+key)
                boundary=us("2026-12-31T18:00:00Z" if "Q02" in r["scenario"] else "2026-12-31T16:00:00Z")
                self.check((actual_us==boundary)==(r["action"]=="QUANT_ROUND"),"quantized business boundary "+key)
                if "Q03" in r["scenario"]:
                    self.check(instant(iso(actual_us)).astimezone(zone("Asia/Shanghai")).date().isoformat()==("2027-01-01" if r["action"]=="QUANT_ROUND" else "2026-12-31"),"quantized settlement date "+key)
                if r["action"]=="QUANT_ROUND":self.counts["quantChanged"]+=1
                mode=one("QUANT_MODE");want=SQL_MODE|({"TIME_TRUNCATE_FRACTIONAL"} if r["action"]=="QUANT_TRUNC" else set())
                self.check(mode[0]==r["action"] and set(mode[1].split(","))==want and mode[2]==r["c"],"actual cached mode/input "+key)
                bind=one("QUANT_BIND");self.check(bind==[{"ts":"setTimestamp","dt":"setObject","us":"setLong"}[r["s"]],{"ts":"TIMESTAMP","dt":"DATETIME","us":"BIGINT"}[r["s"]],"com.mysql.cj.jdbc.ClientPreparedStatement","1"],"quant binding "+key)
                self.counts["quant"]+=1;continue
            allowed={"STATE","TX","OP","APP","JDBC","TRACE"}
            if r["scenario"].startswith("DST_"):allowed.add("DST")
            if r["outcome"]!="OK":allowed.add("REJECT")
            if r["action"]=="BAD_NULL":allowed.add("BAD_NULL")
            if r["action"]=="RECOVER":allowed|={"PROTECT","RECOVERY","PROTECT_CLI"}
            if r.get("badConfig"):allowed|={"BAD_PROTECT","PROTECT_CLI"}
            need(all(k in allowed for k,_ in ev),"unexpected event "+key)
            op=one("OP")
            count=int(r["outcome"]=="OK" and r["action"] in CREATE_ACTIONS|PAY_ACTIONS)
            clock=int(r["action"] in CREATE_ACTIONS)
            self.check(op==[r["action"],r["outcome"],str(count),str(clock)],"operation outcome/count/clock "+key)
            if r["outcome"]!="OK":
                reject=one("REJECT")
                message={"PRECISION":"PRECISION_UNSUPPORTED","WINDOW":"Payment must be within the order validity window","DUPLICATE":"Order already paid"}[r["outcome"]]
                typ="java.lang.IllegalStateException" if r["outcome"]=="DUPLICATE" else "java.lang.IllegalArgumentException"
                self.check(reject==[typ,message],"reject reason "+key)
            for role in ("W","A"):
                self.traces(r,role,[v[1:] for k,v in ev if k=="TRACE" and v[0]==key+"/"+role])
            app=one("APP");raw=one("JDBC")
            need(len(app)==10 and len(raw)==6,"snapshot shape "+key)
            actual_a=normalize(app[1:7]);actual_j=normalize(raw)
            status,ea,booleans=expected_app(r)
            self.check(app[0]==status and actual_a==ea and app[7:]==booleans,"application value "+key)
            self.check(actual_j==expected(r),"independent JDBC value "+key)
            if r["scenario"].startswith("DST_"):
                self.check(one("DST")==dst_expected(r),"actual persisted business zone offsets "+key)
                self.counts["dstOffsets"]+=1
            if r["scenario"].startswith("O"):
                for role,value in (("APP",actual_a),("JDBC",actual_j)):
                    self.equal[r["scenario"],r["stage"],role].add(tuple(value[1:]))
                self.counts["core"]+=1;self.counts["expiryAssertions"]+=3
            if r.get("negative") and r["action"]!="BAD_NULL":
                clean={k:v for k,v in r.items() if k not in ("shift","unit","badDate","badCreate")}
                self.check(actual_j!=expected(clean),"negative did not violate correct business contract "+key)
                if r.get("shift"):self.check(actual_a==expected(clean),"same-error roundtrip control "+key)
                self.counts["negativeDetected"]+=1
            if r["scenario"]=="NEG10" and r["stage"]=="F":
                self.neg10.add(tuple(actual_j[1:]))
                self.check(actual_j[4]=="2026-12-31" and ea[4]=="2026-12-31" and app[0]=="INVALID_SETTLEMENT","all-wrong negative not detected")
                self.counts["neg10"]+=1
            if r["action"]=="BAD_NULL":
                self.check(one("BAD_NULL")==["0","true","1970-01-01T00:00:00Z","true"],"NULL/zero control")
                self.counts["nullControl"]+=1
            if r["action"]=="RECOVER" or r.get("badConfig"):
                cli=one("PROTECT_CLI")
                need(len(cli)==3 and cli[1]=="0" and "docker exec -i -e MYSQL_PWD datetime-lab-m01 mysql" in cli[0],"independent protection CLI evidence")
                clirow=cli[2].split("\t")
                old=states["P0"][0] if r["action"]=="RECOVER" else states["BAD0"][0]
                need(len(clirow)==5 and clirow[0].isdigit() and clirow[0]!=old and clirow[1:]==["+00:00",r["g"],self.uuid,"0"],"independent pre-recovery absence proof")
                if r.get("badConfig"):
                    need(states["BAD_CHECK"][0]==old and one("BAD_PROTECT")==["REFUSED",old],"bad-config guard")
            if r["action"]=="RECOVER":
                old=states["P0"][0];new=states["P2"][0]
                need(states["P1"][0]==states["P_CHECK"][0]==old and old!=new and states["W"][0]==new,"pool physical identity")
                self.check(one("PROTECT")==["REFUSED",old,"0"] and one("RECOVERY")==[old,new],"pollution protection")
            self.counts["snapshots"]+=1
    def prepare_rows(self,rows):
        with self.connection() as r:
            self.set_zone(r,"+00:00");self.state(r,"+00:00",rows[0]["g"])
            for s in CONTRACTS:
                for q in (False,True):
                    rs=[x for x in rows if x["s"]==s and bool(x.get("quant"))==q and (x["stage"] in ("C","S","X"))]
                    if not rs:continue
                    data,_,_=r.query(query_sql(s,[x["id"] for x in rs],q))
                    need(not data,"initial rows present")
                    for x in rs:
                        if x.get("seed"):
                            v=cli_expected(x,"+00:00")[:6]
                            r.exec("INSERT INTO exp10_order_"+s+"("+BASE_FIELDS+") VALUES ("+",".join(map(sql_quote,v))+")")
    def observe(self,rows):
        for z in ("+00:00","+08:00"):
            with self.connection() as r:
                self.set_zone(r,z);self.state(r,z,rows[0]["g"])
                for s in CONTRACTS:
                    for q in (False,True):
                        rs=[x for x in rows if x["s"]==s and bool(x.get("quant"))==q]
                        if not rs:continue
                        data,_,_=r.query(query_sql(s,[x["id"] for x in rs],q))
                        actual={}
                        for line in data:
                            a=line.split("\t");need(a[0] not in actual,"duplicate CLI row");actual[a[0]]=a
                        wanted={x["id"]:cli_expected(x,z) for x in rs if not x.get("missing")}
                        self.check(actual==wanted,"independent CLI mismatch "+str((rs[0]["key"],z,s,q)))
                        self.counts["cliRows"]+=len(data)
                        for x in rs:
                            if x["stage"] in ("C","S","X") and not x.get("missing"):self.actual_ids[s,q].add(x["id"])
    def run_batch(self,j,g,config,rows):
        self.serial_batch+=1;wirebytes=wire(rows).encode()
        p=self.archive/"inputs"/f"{self.serial_batch:04d}.tsv"
        if self.live:
            p.parent.mkdir(exist_ok=True);p.write_bytes(wirebytes)
            target=ROOT/INPUT;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(wirebytes)
        need(p.read_bytes()==wirebytes,"frozen batch wire differs")
        h=self.output(["sha256sum",INPUT]).split()[0];need(h==hashlib.sha256(wirebytes).hexdigest(),"input hash differs")
        self.prepare_rows(rows)
        event=self.command(["java","-Duser.timezone="+j,"-cp",CP,MAIN,config,INPUT],timeout=300)
        self.verify_batch(j,g,config,rows,parse(event["stdout"]))
        self.observe(rows)
    def execute(self):
        self.start_lab()
        last=None
        for j,g,config,rows in batches(self.data):
            if (j,g)!=last:
                with self.connection() as r:
                    self.set_global(r,g);self.state(r,global_=g)
                last=j,g
            self.run_batch(j,g,config,rows)
            with self.connection() as r:self.state(r,global_=g)
        with self.connection() as r:
            for s in CONTRACTS:
                for q in (False,True):
                    table="exp10_"+("quant_" if q else "order_")+s
                    pk="id" if q else "order_id"
                    data,_,_=r.query("SELECT "+pk+" FROM "+table+" ORDER BY "+pk)
                    self.check(set(data)==self.actual_ids[s,q] and len(data)==len(set(data)),"unexpected final table rows "+table)
            self.set_global(r,"SYSTEM");self.state(r,global_="SYSTEM")
        need(len(self.seen)==len(self.data["rows"])==1551,"incomplete frozen manifest")
        need(self.counts["dstOffsets"]==36 and self.counts["mappedStatements"]==3230,"missing mapping/offset coverage")
        need(self.counts["core"]==1035 and self.counts["expiryAssertions"]==3105 and self.counts["quant"]==36 and self.counts["quantChanged"]==18 and self.counts["neg10"]==45 and self.counts["negativeDetected"]==60 and self.counts["nullControl"]==1,"formal coverage counts")
        self.check(len(self.neg10)==1,"all-wrong actual rows not consistent")
        consistent=len(self.equal)==46 and all(len(v)==1 for v in self.equal.values())
        return {"coverage":True,"correctness":not self.issues,"consistency":consistent,"counts":dict(self.counts),"issues":self.issues}
