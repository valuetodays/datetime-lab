"""Strict targeted live/replay verifier for AC02/04/09/15."""
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from core import need
from scenario import Scenario, SQL_MODE
from transport import APP_PASSWORD
from engine import parse
from specialties import check_env, check_state
from supplement_engine import grouped
from model import PATHS, zone
from closure_model import T, POLLUTED, E, ROWS, POOL_KEYS, batches, manifest

PKG="io.github.valuetodays.datetime.persistence."
def command(b):
    m=b["module"]
    return ["java","-Duser.timezone="+b["jvm"],"-cp",f"persistence-lab/{m}/target/classes:persistence-lab/{m}/target/dependency/*",PKG+b["main"],b["arg"]]
def local(epoch,z):
    return datetime.fromtimestamp(epoch,timezone.utc).astimezone(zone(z)).strftime("%Y-%m-%d %H:%M:%S")+".000000"
class Closure(Scenario):
    def __init__(self,d,s,b):
        super().__init__(d,s,b);self.ids=set();self.issues=[];self.counts=defaultdict(int);self.groups=defaultdict(set);self.observations=[]
    def check(self,condition,message):
        if not condition:self.issues.append(message)
    def state_id(self,raw,g,s="UTC",protocol="client"):
        a=raw.split("|")
        need(len(a)==14 and a[13]==str(protocol=="server").lower(),"actual driver protocol property")
        # Shared baseline checker expects client prepare; protocol separately checked above.
        check_state(self,a[:13]+["false"],g,s)
        return a[0]
    def fresh(self,id_):
        need(id_ not in self.ids,"reused independent physical id");self.ids.add(id_)
    def trace(self,t,key,method,read=False,protocol="client",column=None):
        need(key in t,"missing trace "+key)
        rows=t[key];sql=[v[1].lower() for v in rows if v[0]=="SQL"];execs=[v for v in rows if v[0]=="EXEC"]
        expected="com.mysql.cj.jdbc."+("ServerPreparedStatement" if protocol=="server" else "ClientPreparedStatement")
        need(len(sql)==1 and len(execs)==1 and execs[0][2]==expected,"actual statement class/SQL "+key)
        if column:self.check(column in sql[0],"SQL column "+key)
        wanted="READ" if read else "BIND"
        matching=[v for v in rows if v[0]==wanted and v[1]==method and (v[3].lower()=="v" if read else v[3]=="2")]
        need(len(matching)==1,"missing/extra actual method "+key+" "+method)
        return matching[0]
    def native(self,b,events):
        p,g=b["arg"],b["global_"];d,t=grouped(events)
        keys=[p+"-"+k for k in ROWS]
        need(set(d)=={"FINAL_STATE","FINAL_END_STATE","FINAL_COUNTER","FINAL_MAPPING","FINAL_VALUE"},"native event types")
        need(len(d["FINAL_STATE"])==1 and d["FINAL_STATE"]==d["FINAL_END_STATE"] and d["FINAL_STATE"][0][0]==p,"native physical state")
        self.fresh(self.state_id(d["FINAL_STATE"][0][1],g,protocol=p))
        need([v[:2] for v in d["FINAL_COUNTER"]]==[[p,"before"],[p,"after"]],"server counter order")
        before,after=[list(map(int,v[2:])) for v in d["FINAL_COUNTER"]]
        need(len(before)==len(after)==3 and all(x>=0 for x in before+after),"counter shape")
        delta=[y-x for x,y in zip(before,after)]
        self.check(delta==manifest()["serverCounterDelta"][p],"actual Com_stmt prepare/execute/close delta "+p+" "+str(delta))
        self.observations.append({"protocol":p,"counterBefore":before,"counterAfter":after,"delta":delta})
        need([v[0] for v in d["FINAL_MAPPING"]]==keys and [v[0] for v in d["FINAL_VALUE"]]==keys and set(t)=={k+"-"+x for k in keys for x in ("W","R")},"native exact keys")
        for i,(name,rule) in enumerate(ROWS.items()):
            col,jdbc,cls,handler,wm,rm,bind,value,_=rule;key=keys[i]
            m=d["FINAL_MAPPING"][i];simple=lambda s:s.rsplit(".",1)[-1]
            self.check(len(m)==5 and m[1]==m[3]==jdbc and simple(m[2])==simple(m[4])==handler,"actual handler selection "+key)
            self.check(d["FINAL_VALUE"][i]==[key,cls,value],"native read value "+key)
            w=self.trace(t,key+"-W",wm,protocol=p,column=col);r=self.trace(t,key+"-R",rm,True,p,column=col)
            self.check(w[6]==bind,"actual bind type "+key)
            if name=="exact":self.check(w[7]==r[7]=="UTC","exact override did not invoke Calendar overload")
            else:self.check(w[7]==r[7]=="-","unexpected Calendar "+key)
            self.groups[("native",name)].add(d["FINAL_VALUE"][i][-1])
        for z in ("+00:00","+08:00"):
            with self.connection() as c:
                self.set_zone(c,z);self.state(c,z,g)
                data,_,_=c.query("SELECT id,CAST(day AS CHAR),CAST(tm AS CHAR),CAST(ts AS CHAR),CAST(UNIX_TIMESTAMP(ts) AS CHAR) FROM exp09_final_native WHERE id LIKE '"+p+"-%' ORDER BY id")
                seen=set()
                for line in data:
                    key,day,tm,ts,epoch=line.split("\t");need(key in keys and key not in seen,"native CLI keys");seen.add(key)
                    name=key[len(p)+1:];rule=ROWS[name]
                    expected=(rule[-1],"NULL","NULL","NULL") if name=="date" else ("NULL",rule[-1],"NULL","NULL") if name=="time" else ("NULL","NULL",local(E,z),None)
                    self.check((day,tm,ts)==expected[:3] and (epoch=="NULL" if expected[3]=="NULL" else Decimal(epoch)==E),"native CLI value "+key+" "+z)
                    self.groups[("native-storage",name,z)].add((day,tm,ts,epoch));self.counts["cli"]+=1
                need(seen==set(keys),"native missing CLI")
        self.counts["native"]+=4
    def xml(self,b,events):
        p,g=b["arg"],b["global_"];d,t=grouped(events)
        need(set(d)=={"FINAL_STATE","FINAL_END_STATE","FINAL_XML_VALUE","FINAL_XML_REJECT"},"XML events")
        need(len(d["FINAL_STATE"])==1 and d["FINAL_STATE"]==d["FINAL_END_STATE"] and d["FINAL_STATE"][0][0]==p,"XML connection state")
        self.fresh(self.state_id(d["FINAL_STATE"][0][1],g))
        self.check(d["FINAL_XML_VALUE"]==[[p+"-normal",p,"a",T,"<NULL>","<NULL>"],[p+"-explicit",p,"a",T,T,T]],"XML normal/explicit results")
        need(len(d["FINAL_XML_REJECT"])==1 and d["FINAL_XML_REJECT"][0][0]==p+"-auto","XML rejection coverage")
        self.check("22018" in d["FINAL_XML_REJECT"][0][1] and "timestamp" in d["FINAL_XML_REJECT"][0][1].lower(),"specific automatic BIGINT conversion rejection")
        need(set(t)=={p+"-normal",p+"-auto",p+"-explicit"},"XML trace keys")
        for suffix in ("normal","auto","explicit"):
            key=p+"-"+suffix;rows=t[key]
            sql=[x[1].lower() for x in rows if x[0]=="SQL"];execs=[x for x in rows if x[0]=="EXEC"]
            need(len(sql)==len(execs)==1 and "exp09_special" in sql[0] and execs[0][2]=="com.mysql.cj.jdbc.ClientPreparedStatement","XML actual SQL/protocol")
            self.check(("epoch_ms" in sql[0])==(suffix!="normal"),"XML selected columns")
            if suffix=="auto":
                need(any(x[0]=="ERROR" and x[1]=="getTimestamp" and x[2].lower()=="epoch_ms" and "22018" in x[3] for x in rows),"XML automatic error method evidence")
            else:
                need(any(x[0]=="READ" and x[1]=="getTimestamp" and x[3].lower()=="ts" for x in rows),"XML normal timestamp getter")
                if suffix=="explicit":
                    need(any(x[0]=="READ" and x[1]=="getLong" and x[3].lower()=="epoch_ms" for x in rows) and any(x[0]=="READ" and x[1]=="getObject" and x[3].lower()=="utc_dt" and x[7]=="java.time.LocalDateTime" for x in rows),"XML explicit getter evidence")
        for z in ("+00:00","+08:00"):
            with self.connection() as c:
                self.set_zone(c,z);self.state(c,z,g)
                row,_=c.row("SELECT id,payload,CAST(ts AS CHAR),CAST(UNIX_TIMESTAMP(ts) AS CHAR),CAST(epoch_ms AS CHAR),CAST(utc_dt AS CHAR) FROM exp09_special WHERE id='"+p+"'")
                self.check(row==[p,"a",local(E,z),str(E)+".000000",str(E*1000),"2026-12-31 17:30:00.000000"] or (len(row)==6 and row[:3]==[p,"a",local(E,z)] and Decimal(row[3])==E and row[4:]==[str(E*1000),"2026-12-31 17:30:00.000000"]),"XML independent seed "+z)
                self.counts["cli"]+=1
        self.counts["xml"]+=3
    def pool(self,b,events):
        g=b["global_"];d,t=grouped(events)
        need(set(d)=={"FINAL_READER_STATE","FINAL_POOL_STATE","FINAL_POOL_VALUE","FINAL_INDEPENDENT","FINAL_PRESENT","FINAL_VISIBILITY","FINAL_KILL","FINAL_KILLED_ERROR","FINAL_EVICT","FINAL_POOL_DONE"},"pool event types")
        need(d["FINAL_POOL_DONE"]==[[k] for k in POOL_KEYS] and [v[0] for v in d["FINAL_READER_STATE"]]==list(POOL_KEYS),"pool batch key/order")
        expected_rows=[k+"-"+tag for k in POOL_KEYS for tag in ("polluted","replacement")]
        need([v[0] for v in d["FINAL_POOL_VALUE"]]==expected_rows and [v[0] for v in d["FINAL_INDEPENDENT"]]==expected_rows,"pool result keys")
        need(set(t)=={k+"-"+x for k in expected_rows if "-trace-" in k for x in ("W","R")},"trace/plain pool evidence")
        need(len(d["FINAL_POOL_STATE"])==4*len(POOL_KEYS) and [v[0] for v in d["FINAL_PRESENT"]]==list(POOL_KEYS),"pool state/present keys")
        kills=[];evicts=[]
        for i,k in enumerate(POOL_KEYS):
            self.fresh(self.state_id(d["FINAL_READER_STATE"][i][1],g))
            states=d["FINAL_POOL_STATE"][4*i:4*i+4];steps=("initial","polluted","reborrow","replacement")
            need([v[:2] for v in states]==[[k,s] for s in steps],"pool state order "+k)
            ids=[self.state_id(v[2],g,s) for v,s in zip(states,("UTC","-05:00","-05:00","UTC"))]
            need(ids[0]==ids[1]==ids[2]!=ids[3],"pool same/replacement physical identity "+k)
            self.fresh(ids[0]);self.fresh(ids[3])
            self.check([v[3] for v in states]==["initial","changed","changed","initial"],"pool init marker "+k)
            need(d["FINAL_PRESENT"][i]==[k,ids[0],"1"],"old connection present evidence")
            vis=[v for v in d["FINAL_VISIBILITY"] if v[0]==k]
            need(1<=len(vis)<=30 and [v[1] for v in vis]==[str(i) for i in range(len(vis))] and all(v[2]==ids[0] for v in vis) and [v[3] for v in vis]==["1"]*(len(vis)-1)+["0"],"old connection visibility sequence")
            if "-kill-" in k:kills.append([k,ids[0]])
            else:evicts.append([k,ids[0]])
            semantic=[]
            for row,expected in ((k+"-polluted",POLLUTED),(k+"-replacement",T)):
                idx=expected_rows.index(row)
                self.check(d["FINAL_POOL_VALUE"][idx]==[row,T] and d["FINAL_INDEPENDENT"][idx]==[row,expected],"same row independent UTC reader "+row)
                semantic.append((d["FINAL_POOL_VALUE"][idx][1],d["FINAL_INDEPENDENT"][idx][1]))
                if "-trace-" in row:
                    self.trace(t,row+"-W","setTimestamp",column="v_instant")
                    self.trace(t,row+"-R","getTimestamp",True,column="v_instant")
            self.groups[("paired-lifecycle",k.split("-")[1])].add(tuple(semantic))
            # Preserve lifecycle order, not merely same sets of events.
            seq=[]
            for typ,v in events:
                if typ=="TRACE":continue
                if v and (v[0]==k or v[0] in (k+"-polluted",k+"-replacement")):
                    seq.append((typ,v[1] if typ=="FINAL_POOL_STATE" else ""))
            expected=[("FINAL_READER_STATE",""),("FINAL_POOL_STATE","initial"),("FINAL_POOL_STATE","polluted"),("FINAL_POOL_STATE","reborrow"),("FINAL_POOL_VALUE",""),("FINAL_INDEPENDENT",""),("FINAL_PRESENT",""),("FINAL_KILL" if "-kill-" in k else "FINAL_EVICT","")]+[("FINAL_VISIBILITY","")]*len(vis)
            if "-kill-" in k:expected.append(("FINAL_KILLED_ERROR",""))
            expected +=[("FINAL_POOL_STATE","replacement"),("FINAL_POOL_VALUE",""),("FINAL_INDEPENDENT",""),("FINAL_POOL_DONE","")]
            need(seq==expected,"pool lifecycle order "+k)
        need(d["FINAL_KILL"]==kills and d["FINAL_EVICT"]==evicts,"actual eviction/kill IDs")
        need([v[0] for v in d["FINAL_KILLED_ERROR"]]==[v[0] for v in kills],"actual killed-operation failure")
        for v in d["FINAL_KILLED_ERROR"]:
            self.check(any(x in v[1] for x in ("08S01","08003","08006")),"specific lost connection SQLState "+v[0])
        for z in ("+00:00","+08:00"):
            with self.connection() as c:
                self.set_zone(c,z);self.state(c,z,g)
                data,_,_=c.query("SELECT id,CAST(v_instant AS CHAR),CAST(UNIX_TIMESTAMP(v_instant) AS CHAR) FROM exp09_core ORDER BY id")
                seen=set()
                for line in data:
                    key,ts,epoch=line.split("\t");need(key in expected_rows and key not in seen,"pool CLI row keys");seen.add(key)
                    wanted=E+18000 if key.endswith("-polluted") else E
                    self.check(ts==local(wanted,z) and Decimal(epoch)==wanted,"pool independent CLI "+key)
                    self.groups[("pool-storage",key.split("-")[1],key.rsplit("-",1)[1],z)].add((ts,epoch))
                    self.counts["cli"]+=1
                need(seen==set(expected_rows),"pool CLI missing rows")
        self.counts["pool"]+=4;self.counts["independent"]+=8
    def execute(self):
        self.preflight();self.start("m01","UTC",True)
        with self.connection() as c:
            c.exec("CREATE USER 'lab_exp09'@'%' IDENTIFIED BY '"+APP_PASSWORD+"'")
            c.exec("GRANT SELECT, INSERT, UPDATE, DELETE ON datetime_lab.* TO 'lab_exp09'@'%'")
            c.query("SHOW GRANTS FOR 'lab_exp09'@'%'")
            c.exec("CREATE TABLE exp09_final_native(id VARCHAR(128) PRIMARY KEY,day DATE NULL,tm TIME(6) NULL,ts TIMESTAMP(6) NULL)")
            c.exec("CREATE TABLE exp09_special(id VARCHAR(128) PRIMARY KEY,payload VARCHAR(8),ts TIMESTAMP(6),epoch_ms BIGINT,utc_dt DATETIME(6))")
            c.exec("CREATE TABLE exp09_core(id VARCHAR(128) PRIMARY KEY,"+",".join(v[0]+" "+v[1]+" NULL" for v in PATHS.values())+") ENGINE=InnoDB")
            for table in ("exp09_final_native","exp09_special","exp09_core"):c.query("SHOW CREATE TABLE "+table)
        for b in batches():
            with self.connection() as c:
                self.set_global(c,b["global_"]);self.set_zone(c,"+00:00");self.state(c,"+00:00",b["global_"])
                if b["mode"]=="xml":c.exec("INSERT INTO exp09_special VALUES('"+b["arg"]+"','a','2026-12-31 17:30:00',1798738200000,'2026-12-31 17:30:00')")
            events=parse(self.command(command(b),timeout=120)["stdout"])
            need(events[0][0]=="SUP_ENV" and events[-1]==("FINAL_END",[b["arg"]]),"closure event boundaries")
            check_env(events[0][1],b["jvm"]);getattr(self,b["mode"])(b,events[1:-1]);self.counts["batches"]+=1
        need(dict(self.counts)=={"native":8,"cli":36,"batches":5,"xml":6,"pool":4,"independent":8},"closure counts "+str(dict(self.counts)))
        with self.connection() as c:self.set_global(c,"SYSTEM");self.state(c,global_="SYSTEM")
        return {"coverage":True,"correctness":not self.issues,"consistency":all(len(v)==1 for v in self.groups.values()),"issues":self.issues,"counts":dict(self.counts),"observations":self.observations}
