"""Representative positive slice, not the complete EXP-11 acceptance matrix."""
from collections import defaultdict
from pathlib import Path
from datetime import timedelta
from model import CONTRACTS, from_us, micros, instant, canonical, positive_slice
from evidence import verify_batch, sql
from core import ROOT, need
from scenario import Scenario, SQL_MODE, compose
from transport import APP_PASSWORD

INPUT="order-lab/target/exp11-slice.tsv"
MAIN="io.github.valuetodays.datetime.orderquery.OrderQueryMain"
CP="order-lab/target/classes:order-lab/target/dependency/*"
FIELDS=("created","expired","paid")
NIL="<NULL>"

def quote(x):
    if x is None:return "NULL"
    if isinstance(x,int):return str(x)
    return "'"+x.replace("'","''")+"'"

def field(storage,n,offset):
    if n is None:return None
    if storage=="us":return n
    t=from_us(n)
    if storage=="ts":t+=timedelta(hours=offset)
    return t.strftime("%Y-%m-%d %H:%M:%S.%f")

def prefix(run_id,storage,dataset,group="j0g0"):
    return run_id+"-"+group+"-"+storage+"-"+dataset+"-"

def physical_row(run_id,storage,dataset,r,offset,group="j0g0"):
    return [prefix(run_id,storage,dataset,group)+r["id"],*[field(storage,r[k],offset) for k in FIELDS],r["settlement"],r["zone"]]

def observed_row(run_id,storage,dataset,r,offset,group="j0g0"):
    row=physical_row(run_id,storage,dataset,r,offset,group)
    if storage=="ts":row.extend(r[k] for k in FIELDS)
    return "\t".join("NULL" if v is None else str(v) for v in row)

def full_select(storage):
    cols=["order_id"]
    for f in FIELDS:
        c=f+"_at"
        cols.append(c if storage=="us" else "DATE_FORMAT("+c+",'%Y-%m-%d %H:%i:%s.%f')")
    cols+=["settlement_date","business_time_zone"]
    if storage=="ts":
        cols += [f"CAST(UNIX_TIMESTAMP({f}_at)*1000000 AS DECIMAL(30,0))" for f in FIELDS]
    return "SELECT "+",".join(cols)+" FROM exp11_order_"+storage+" ORDER BY order_id"

def wire(run_id,data,group="j0g0"):
    requests={}
    lines=[]
    for s in CONTRACTS:
        for q in data["queries"]:
            key=s+"/"+q["key"];pattern=prefix(run_id,s,q["dataset"],group)+"%"
            need(key not in requests,"duplicate wire key")
            requests[key]=(q,s,pattern)
            lines.append("\t".join([key,s,q["field"],pattern,q["zoneFilter"] or NIL,q["kind"],q["label"],q["zone"] or q.get("offsetZone") or NIL,q["start"],q["end"],"1" if q.get("report") else "0"]))
    return ("\n".join(lines)+"\n").encode("utf-8"),requests

class Engine(Scenario):
    def __init__(self,d,spec,baseline,archive,live,run_id,data):
        super().__init__(d,spec,baseline)
        self.archive,self.live,self.run_id,self.data=archive,live,run_id,data
        self.issues=[];self.external_ids=set();self.actual={}
        self.group="j0g0";self.global_="+00:00"
    def check(self,ok,msg):
        if not ok:self.issues.append(msg)
    def identify(self,r):
        cid=str(r.id)
        need(cid not in self.external_ids,"CLI physical identity reused")
        self.external_ids.add(cid)
    def start_lab(self):
        self.preflight()
        need("Ubuntu 24.04.4 LTS" in self.output(["cat","/etc/os-release"]),"Ubuntu baseline")
        need("29.5.2" in self.output(["docker","--version"]) and "v5.1.4" in self.output(["docker","compose","version"]),"Docker baseline")
        self.instance="m01";self.system="UTC"
        self.driver.created.add("m01")
        self.command(compose("m01","up","-d","--pull","never"),timeout=180)
        self.ready();ident=self.container_identity();self.driver.owned["m01"]=ident[0]
        with self.connection() as r:
            self.identify(r)
            row,_=r.row("SELECT VERSION(),@@system_time_zone,@@global.time_zone,@@session.time_zone,@@server_uuid,@@global.sql_mode,@@global.explicit_defaults_for_timestamp,@@global.init_connect,@@global.character_set_server,@@global.collation_server")
            need(len(row)==10 and row[0:4]==["8.4.11","UTC","SYSTEM","SYSTEM"] and set(row[5].split(","))==SQL_MODE and row[6:]==["1","","utf8mb4","utf8mb4_0900_ai_ci"],"startup baseline")
            self.uuid=row[4];self.system_value=row[1]
            for stmt in (ROOT/"order-lab/sql/query-schema.sql").read_text().split(";"):
                if stmt.strip():r.exec(stmt.strip())
            r.exec("CREATE USER 'lab_exp11'@'%' IDENTIFIED BY '"+APP_PASSWORD+"'")
            r.exec("GRANT SELECT, INSERT, UPDATE, DELETE ON datetime_lab.* TO 'lab_exp11'@'%'")
            grants,_,_=r.query("SHOW GRANTS FOR 'lab_exp11'@'%'")
            need(len(grants)==2 and any("GRANT USAGE ON *.*" in x for x in grants) and any("SELECT, INSERT, UPDATE, DELETE ON" in x and "datetime_lab" in x for x in grants),"app grants")
            for s in CONTRACTS:
                table="exp11_order_"+s;r.query("SHOW CREATE TABLE "+table)
                cols,_,_=r.query("SELECT COLUMN_NAME,COLUMN_TYPE,IS_NULLABLE,COALESCE(COLUMN_DEFAULT,'NULL'),EXTRA FROM information_schema.columns WHERE TABLE_SCHEMA='datetime_lab' AND TABLE_NAME="+quote(table)+" ORDER BY ORDINAL_POSITION")
                typ={"ts":"timestamp(6)","dt":"datetime(6)","us":"bigint"}[s]
                want=[["order_id","varchar(128)","NO","NULL",""],["created_at",typ,"NO","NULL",""],["expired_at",typ,"NO","NULL",""],["paid_at",typ,"YES","NULL",""],["settlement_date","date","YES","NULL",""],["business_time_zone","varchar(64)","NO","NULL",""]]
                need([x.split("\t") for x in cols]==want,"DDL "+s)
                pk,_=r.row("SELECT COLUMN_NAME FROM information_schema.key_column_usage WHERE TABLE_SCHEMA='datetime_lab' AND TABLE_NAME="+quote(table)+" AND CONSTRAINT_NAME='PRIMARY'")
                need(pk==["order_id"],"primary key "+s)
            self.set_global(r,"+00:00")
            self.state(r,"SYSTEM","+00:00")
    def seed(self):
        with self.connection() as r:
            self.identify(r);self.set_zone(r,"+00:00");self.state(r,"+00:00",self.global_)
            r.exec("START TRANSACTION")
            for s in CONTRACTS:
                n,_=r.row("SELECT COUNT(*) FROM exp11_order_"+s);need(n==["0"],"nonempty table")
                rows=[physical_row(self.run_id,s,d,x,0,self.group) for d,rs in self.data["seeds"].items() if d!="APP" for x in rs]
                need(all(len(x[0])<=128 for x in rows),"physical ID overflow")
                for i in range(0,len(rows),100):
                    batch=rows[i:i+100]
                    stmt="INSERT INTO exp11_order_"+s+"(order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone) VALUES "+",".join("("+",".join(quote(v) for v in x)+")" for x in batch)
                    r.exec(stmt)
            r.exec("COMMIT")
    def observe(self,requests,query=True):
        out={}
        for offset,zone in ((0,"+00:00"),(8,"+08:00")):
            role="CLI0" if offset==0 else "CLI8"
            with self.connection() as r:
                self.identify(r);self.set_zone(r,zone);self.state(r,zone,self.global_)
                r.exec("START TRANSACTION READ ONLY")
                for s in CONTRACTS:
                    actual,_,_=r.query(full_select(s))
                    want=[observed_row(self.run_id,s,d,x,offset,self.group) for d,rs in self.data["seeds"].items() for x in rs]
                    self.check(sorted(actual)==sorted(want),role+" full seed "+s)
                if query:
                    for key,(q,s,pattern) in requests.items():
                        a,b=q["start"],q["end"]
                        if q["field"]!="settlement":
                            a,b=(field(s,micros(instant(t)),offset) for t in (a,b))
                        params=[quote(pattern),quote(a),quote(b),quote(q["zoneFilter"])]
                        ids,_,_=r.query(sql(q,s,"ids",params));count,_=r.row(sql(q,s,"count",params))
                        p=pattern[:-1]
                        self.check(all(x.startswith(p) for x in ids),role+" scope "+key)
                        members=sorted(x[len(p):] if x.startswith(p) else x for x in ids)
                        n=int(count[0])
                        self.check(members==q["members"] and n==q["count"] and n==len(members),role+" members/count "+key)
                        out[key,role]=(members,n)
                r.exec("ROLLBACK")
        return out
    def execute(self):
        self.start_lab();self.seed()
        payload,requests=wire(self.run_id,self.data)
        cli=self.observe(requests)
        if self.live:
            (ROOT/INPUT).write_bytes(payload)
            (self.archive/"input.tsv").write_bytes(payload)
        else:need((self.archive/"input.tsv").read_bytes()==payload,"wire mismatch")
        event=self.command(["java","-Duser.timezone=UTC","-cp",CP,MAIN,INPUT],timeout=900)
        values,issues=verify_batch(event["stdout"],requests,"UTC","+00:00",self.uuid,self.external_ids)
        self.issues.extend(issues)
        self.observe(requests,query=False)
        with self.connection() as r:
            self.identify(r)
            self.state(r,"+00:00","+00:00")
            self.set_global(r,"SYSTEM")
            self.state(r,"+00:00","SYSTEM")
        # Actual cross-storage consistency, not equality to expected.
        groups=defaultdict(set)
        for key,roles in values.items():
            q,s,_=requests[key]
            for role,(_,ids,n) in roles.items():
                groups[q["key"],role].add((tuple(ids),n))
            for role in ("CLI0","CLI8"):
                ids,n=cli[key,role];groups[q["key"],role].add((tuple(ids),n))
            self.check(all((roles["A"][1],roles["A"][2])==(ids,n) for _,ids,n in roles.values()),"reader equality "+key)
            for role in ("CLI0","CLI8"):
                self.check((roles["A"][1],roles["A"][2])==cli[key,role],"CLI equality "+key+"/"+role)
        need(len(groups)==len(self.data["queries"])*4,"equivalence coverage")
        consistent=all(len(v)==1 for v in groups.values())
        return {"coverage":True,"correctness":not self.issues,"consistency":consistent,
                "counts":dict(self.data["counts"]),"issues":self.issues}
