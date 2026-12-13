"""Execute/replay the exact supplemental batches with independent CLI observations."""
from collections import defaultdict
from datetime import datetime,timezone
from decimal import Decimal
from core import ROOT,need
from scenario import Scenario
from transport import APP_PASSWORD
from engine import parse
from specialties import check_env,check_state
from audit_model import CONFIGS,config_state
from model import PATHS,dt,seconds,iso,zone_match,zone
from supplement_model import batches,expected_rows,manifest,ZONES,cal_key

PKG="io.github.valuetodays.datetime.persistence."
T="2026-12-31T17:30:00Z";U="2026-12-31T17:31:00Z"
def command(b):
    mod=b["module"];cp=f"persistence-lab/{mod}/target/classes:persistence-lab/{mod}/target/dependency/*"
    return ["java","-Duser.timezone="+b["jvm"],"-cp",cp,PKG+b["main"],b["mode"]]+([] if b["main"]=="SupplementNative" and b["mode"]!="representative" else [b["prefix"]])
def state(v):return v.split("|")
def grouped(events):
    data=defaultdict(list);traces=defaultdict(list)
    for k,v in events:
        if k=="TRACE":traces[v[0]].append(v[1:])
        else:data[k].append(v)
    return data,traces
class Supplement(Scenario):
    def __init__(self,d,s,b):
        super().__init__(d,s,b);self.ids=set();self.issues=[];self.counts=defaultdict(int);self.observations=[];self.groups=defaultdict(set)
    def check(self,c,msg):
        if not c:self.issues.append(msg)
    def st(self,raw,g,s,c="UTC",prop="UTC",force="true",preserve="true"):
        a=state(raw);check_state(self,a,g,s,c,prop,force,preserve);return a[0]
    def fresh(self,c):
        need(c not in self.ids,"physical ID reused across independent batches/pools");self.ids.add(c)
    def trace(self,t,key,method,read=False,col=None):
        need(key in t,"missing trace "+key)
        rows=t[key];sql=[v[1].lower() for v in rows if v[0]=="SQL"];execs=[v for v in rows if v[0]=="EXEC"]
        need(len(sql)==1 and len(execs)==1 and execs[0][2]=="com.mysql.cj.jdbc.ClientPreparedStatement","trace SQL/protocol "+key)
        if col:self.check(col in sql[0],"wrong SQL column "+key)
        wanted="READ" if read else "BIND"
        self.check(any(v[0]==wanted and v[1]==method for v in rows),"actual JDBC method "+key+" "+method)
        return rows
    def registry(self,d,t,b):
        need(set(d)=={"SUP_REG","SUP_STATE","SUP_DATE"},"registry event types")
        simple=lambda name:name.split("$")[-1].split(".")[-1]
        actual=[[v[0],*[simple(x) for x in v[1:]]] for v in d["SUP_REG"]]
        need([v[0] for v in actual]==[v[0] for v in manifest()["registry"]],"registry combinations missing/extra/order")
        self.check(actual==manifest()["registry"],"registry includeNull/order differs")
        need(len(d["SUP_STATE"])==1 and d["SUP_STATE"][0][0]=="registry","registry state")
        self.fresh(self.st(d["SUP_STATE"][0][1],b["global_"],"UTC"))
        need(set(t)=={"auto","explicitRead"} and [v[0] for v in d["SUP_DATE"]]==["auto","explicitRead"],"registry mapping trace/date keys")
        self.trace(t,"auto","getDate",True);self.trace(t,"explicitRead","getTimestamp",True)
        self.check(d["SUP_DATE"]==[["auto","java.util.Date","2027-01-01T00:00:00Z"],["explicitRead","java.util.Date","2027-01-01T00:00:00Z"]],"Date automatic/explicit values")
        self.counts["registry"]+=6
    def calendar(self,d,t,b):
        need(set(d)=={"SUP_STATE","SUP_CAL"} and len(d["SUP_STATE"])==6,"calendar state coverage")
        for v,z in zip(d["SUP_STATE"],ZONES):
            need(v[0]==cal_key(z),"calendar zone order")
            self.fresh(self.st(v[1],b["global_"],z))
        rows=expected_rows(b);need(len(d["SUP_CAL"])==len(rows) and {v[0] for v in d["SUP_CAL"]}==set(rows),"calendar keys")
        need(set(t)=={k+"-"+op for k in rows for op in ("W","R")},"calendar trace keys")
        for key,input_,result in d["SUP_CAL"]:
            expected=iso(dt(key[-2:]));self.check(input_==result==expected,"Calendar roundtrip "+key)
            self.groups[("calendar-read",key[-2:])].add(result)
            w=self.trace(t,key+"-W","setTimestamp");r=self.trace(t,key+"-R","getTimestamp",True)
            self.check(any(v[0]=="BIND" and v[1]=="setTimestamp" and v[7]=="UTC" for v in w),"explicit write Calendar")
            self.check(any(v[0]=="READ" and v[1]=="getTimestamp" and v[7]=="UTC" for v in r),"explicit read Calendar")
        self.counts["calendar"]+=len(rows)
    def representative(self,d,t,b):
        p,j,g=b["prefix"],b["jvm"],b["global_"]
        need(set(d)=={"SUP_REP_STATE","SUP_REP_VALUE"} and [v[0] for v in d["SUP_REP_STATE"]]==["K1","K2","K3"],"representative state keys")
        for k,raw in d["SUP_REP_STATE"]:
            c,s,prop,force={"K1":(g,g,"SERVER","false"),"K2":(j,j,"LOCAL","true"),"K3":("UTC","UTC","UTC","true")}[k]
            self.fresh(self.st(raw,g,s,c,prop,force))
        keys=list(expected_rows(b));need([v[0] for v in d["SUP_REP_VALUE"]]==keys and set(t)=={k+"-"+op for k in keys for op in ("W","R")},"representative trace coverage")
        for key,actual in d["SUP_REP_VALUE"]:
            self.check(actual==iso(dt(key[-2:])),"representative readback "+key)
            self.groups[("representative-read",key[-2:])].add(actual)
            self.trace(t,key+"-W","setTimestamp");self.trace(t,key+"-R","getTimestamp",True)
        self.counts["representative"]+=len(keys)
    def mp(self,d,t,b):
        mode,p,g=b["mode"],b["prefix"],b["global_"]
        need(len(d["SUP_STATE"])==len(d["SUP_END_STATE"])==1 and d["SUP_STATE"]==d["SUP_END_STATE"] and d["SUP_STATE"][0][0]==mode,"MP state changed")
        self.fresh(self.st(d["SUP_STATE"][0][1],g,"UTC"))
        if mode=="epoch":
            need(set(d)=={"SUP_STATE","SUP_END_STATE","SUP_GLOBAL_HANDLER","SUP_GLOBAL_VALUE"},"global registration events")
            self.check(d["SUP_GLOBAL_HANDLER"]==[[PKG+"Handlers$EpochMillis"]*2],"MP global handler")
            self.check(d["SUP_GLOBAL_VALUE"]==[[p+"-global",T],[p+"-seed",U]],"MP global reads")
            for key,value in d["SUP_GLOBAL_VALUE"]:self.groups[("global",key.rsplit("-",1)[1])].add(value)
            need(set(t)=={"global-W","global-R","global-seed"},"MP global trace keys")
            w=self.trace(t,"global-W","setLong",col="v")
            self.check(any(v[0]=="BIND" and v[1]=="setLong" and v[5]=="1798738200000" and v[6]=="BIGINT" for v in w),"global millis bind")
            for k in ("global-R","global-seed"):self.trace(t,k,"getLong",True)
            self.counts["global"]+=3
        else:
            need(set(d)=={"SUP_STATE","SUP_END_STATE","SUP_DB_CLOCK","SUP_FILL","SUP_DEFAULT_VALUE"},"same-table event types")
            self.check(d["SUP_DB_CLOCK"]==[["1798738260"]] and d["SUP_FILL"]==[["before","<NULL>","<NULL>"],["after",T,"2027-01-01T01:30:00.000000000"]],"fixed DB/app clock")
            self.check(d["SUP_DEFAULT_VALUE"]==[[p+"-omit",U,"2026-12-31T17:31:00.000000000"],[p+"-fill",T,"2027-01-01T01:30:00.000000000"],[p+"-null","<NULL>","<NULL>"]],"same-table values")
            for key,value,local in d["SUP_DEFAULT_VALUE"]:self.groups[("same-table",key.rsplit("-",1)[1])].add((value,local))
            need(set(t)=={k+"-"+op for k in ("omit","fill","null") for op in ("W","R")},"same-table trace keys")
            for k in ("omit","fill","null"):
                rows=t[k+"-W"];q=[v[1].lower() for v in rows if v[0]=="SQL"]
                need(len(q)==1 and len([v for v in rows if v[0]=="EXEC"])==1,"same-table SQL")
                self.check(("created_at" in q[0])==(k!="omit") and ("created_local" in q[0])==(k!="omit"),"default column inclusion "+k)
                if k=="fill":self.trace(t,k+"-W","setTimestamp",col="created_at")
                if k=="null":self.check("null" in q[0],"explicit null SQL")
                self.trace(t,k+"-R","getTimestamp",True)
                self.trace(t,k+"-R","getObject",True)
            self.counts["sameTable"]+=3
    def configs(self,d,t,b):
        p,j,g=b["prefix"],b["jvm"],b["global_"]
        need(set(d)=={"SUP_POOL_STATE","SUP_POOL_VALUE","SUP_POOL_DONE","SUP_INDEPENDENT_STATE","SUP_INDEPENDENT_VALUE"},"pool event types")
        states=d["SUP_POOL_STATE"];values=d["SUP_POOL_VALUE"];keys=list(expected_rows(b))
        need(len(states)==2*len(keys) and len(values)==len(keys) and [v[0] for v in values]==keys,"pool mapped row coverage")
        need([v[0] for v in d["SUP_INDEPENDENT_STATE"]]==keys and [v[0] for v in d["SUP_INDEPENDENT_VALUE"]]==keys,"independent pooled reader keys")
        for i,key in enumerate(keys):
            self.fresh(self.st(d["SUP_INDEPENDENT_STATE"][i][1],g,"UTC"))
            wanted=datetime.fromtimestamp(expected_rows(b)[key],timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
            self.check(d["SUP_INDEPENDENT_VALUE"][i]==[key,wanted],"independent UTC reader "+key)
        expected_trace={k+"-"+op for k in keys if "-trace-" in k for op in ("W","R")}
        need(set(t)==expected_trace,"paired traced/plain coverage")
        done=[]
        for i,key in enumerate(keys):
            parts=key[len(p)+1:].split("-");cfg,kind,sample=parts
            c,s,raw,force,preserve,w=config_state(cfg,j,g)
            pair=states[2*i:2*i+2];need([v[:2] for v in pair]==[[key,"write"],[key,"read"]],"pool state order")
            ids=[self.st(v[2],g,s,c,raw,force,preserve) for v in pair]
            need(ids[0]==ids[1] and all(v[3]=="initial" for v in pair),"logical return/reborrow or marker mismatch")
            if sample=="T1":self.fresh(ids[0])
            else:need(ids[0]==values[i-1][1],"second sample physical ID changed")
            self.check(values[i]==[key,*ids,iso(dt(sample))],"mapped roundtrip "+key)
            self.groups[(p,cfg,sample)].add(values[i][-1])
            if kind=="trace":
                self.trace(t,key+"-W","setTimestamp",col="v_instant");self.trace(t,key+"-R","getTimestamp",True)
            if sample=="T2":done.append([p+"-"+cfg+"-"+kind])
        need(d["SUP_POOL_DONE"]==done,"pool completion order")
        self.counts["poolMapped"]+=len(keys)
    def dual(self,d,t,b):
        p,g=b["prefix"],b["global_"]
        need(not t and set(d)=={"SUP_POOL_STATE","CONFIG_BIND","CONFIG_READ","SUP_DUAL_END"} and d["SUP_DUAL_END"]==[[p]],"dual events")
        rows=d["SUP_POOL_STATE"];labels=["a-first","b-first","a-polluted","b-unchanged","a-restored"]
        need([v[:2] for v in rows]==[[p,x] for x in labels],"dual lifecycle order")
        ids=[]
        for v,label in zip(rows,labels):
            second=label.startswith("b");s="-05:00" if second else "+08:00" if label=="a-polluted" else "UTC"
            ids.append(self.st(v[2],g,s,"-05:00" if second else "UTC","-05:00" if second else "UTC"))
        need(ids[0]==ids[2]==ids[4] and ids[1]==ids[3] and ids[0]!=ids[1],"dual physical isolation")
        self.fresh(ids[0]);self.fresh(ids[1]);self.check(d["CONFIG_READ"]==[[p+"-a",T],[p+"-b",T]],"dual readback")
        self.check(d["CONFIG_BIND"]==[[p+"-"+x,"com.mysql.cj.jdbc.ClientPreparedStatement","TIMESTAMP",T] for x in ("a","b")],"dual binding")
        self.counts["dual"]+=2
    def natural(self,d,t,b):
        p,g=b["prefix"],b["global_"]
        need(not t and set(d)=={"SUP_POOL_STATE","SUP_NATURAL_CONFIG","SUP_NATURAL_POLL","SUP_NATURAL_END","SUP_NATURAL_VISIBLE","CONFIG_BIND","CONFIG_READ"},"natural event types")
        need(len(d["SUP_POOL_STATE"])==4 and len(d["SUP_NATURAL_END"])==2,"natural coverage")
        self.check(d["SUP_NATURAL_CONFIG"]==[[p+"-life","30000","0","1"],[p+"-idle","0","10000","0"]],"natural effective config")
        for i,kind in enumerate(("life","idle")):
            key=p+"-"+kind;a,z=d["SUP_POOL_STATE"][2*i:2*i+2];need(a[:2]==[key,"initial"] and z[:2]==[key,"final"],"natural state keys")
            old=self.st(a[2],g,"UTC");new=self.st(z[2],g,"UTC");self.fresh(old)
            if new!=old:self.fresh(new)
            poll=[v for v in d["SUP_NATURAL_POLL"] if v[0]==key];need(1<=len(poll)<=45 and [v[1] for v in poll]==[str(k) for k in range(len(poll))],"natural poll coverage")
            elapsed=[int(v[4]) for v in poll];need(elapsed==sorted(elapsed) and elapsed[0]>=900,"natural monotonic clock")
            if kind=="idle":observed=any(v[2]=="0" for v in poll)
            else:observed=any(v[3]!=old for v in poll)
            need(d["SUP_NATURAL_END"][i]==[key,str(observed).lower(),old,new],"natural reported observation differs")
            if observed:need(new!=old,"observed retirement without new ID")
            need(d["SUP_NATURAL_VISIBLE"][i]==[key,"1" if old==new else "0"],"natural old physical connection visibility")
            self.observations.append({"key":key,"observed":observed,"old":old,"new":new,"elapsedMs":elapsed[-1],"oldVisible":d["SUP_NATURAL_VISIBLE"][i][1]})
        self.check(d["CONFIG_READ"]==[[p+"-life-final",T],[p+"-idle-final",T]],"natural replacement semantics")
        self.check(d["CONFIG_BIND"]==[[p+"-"+x+"-final","com.mysql.cj.jdbc.ClientPreparedStatement","TIMESTAMP",T] for x in ("life","idle")],"natural binding")
        self.counts["natural"]+=2
    def observe(self,b):
        rows=expected_rows(b);mode=b["mode"]
        if not rows:return
        if mode=="representative":
            for z in ("+00:00","+08:00"):
                with self.connection() as cli:
                    self.set_zone(cli,z);self.state(cli,z,b["global_"])
                    raw,_,_=cli.query("SELECT id,CAST(ts6 AS CHAR),CAST(dt6 AS CHAR),CAST(UNIX_TIMESTAMP(ts6) AS CHAR) FROM exp09_matrix WHERE id LIKE '"+b["prefix"]+"-%' ORDER BY id")
                    seen=set()
                    for line in raw:
                        key,ts,local,epoch=line.split("\t");need(key in rows and key not in seen,"representative CLI key");seen.add(key)
                        k,method,col,sample=key[len(b["prefix"])+1:].split("-");x=dt(sample)
                        c={"K1":b["global_"],"K2":b["jvm"],"K3":"UTC"}[k]
                        if col=="ts6":self.check(ts==x.astimezone(zone(z)).strftime("%Y-%m-%d %H:%M:%S")+".000000" and local=="NULL" and Decimal(epoch)==rows[key],"representative TS "+key)
                        else:self.check(ts=="NULL" and epoch=="NULL" and local==x.astimezone(zone(c)).strftime("%Y-%m-%d %H:%M:%S")+".000000","representative DT "+key)
                        self.groups[("representative-storage",b["prefix"],k,col,sample,z)].add(ts if col=="ts6" else local)
                        self.counts["cli"]+=1
                    need(seen==set(rows),"representative CLI missing rows")
            return
        col,table=("h_calendar","exp09_core") if mode=="calendar" else ("v","exp09_s_epoch") if mode=="epoch" else ("created_at","exp09_s_audit") if mode=="audit" else ("v","exp09_config") if mode in ("dual","natural") else ("v_instant","exp09_core")
        for z in ("+00:00","+08:00"):
            with self.connection() as cli:
                self.set_zone(cli,z);self.state(cli,z,b["global_"])
                keys=",".join("'"+k+"'" for k in rows)
                fields="id,CAST("+col+" AS CHAR)"+(",CAST(UNIX_TIMESTAMP("+col+") AS CHAR)" if mode!="epoch" else "")+(",CAST(created_local AS CHAR)" if mode=="audit" else "")
                raw,_,_=cli.query("SELECT "+fields+" FROM "+table+" WHERE id IN ("+keys+") ORDER BY id")
                seen=set()
                for line in raw:
                    key,field,*epoch=line.split("\t");need(key in rows and key not in seen,"supplement CLI identity");seen.add(key);value=rows[key]
                    if mode=="audit":
                        local=epoch.pop();wanted_local="NULL" if key.endswith("-null") else "2026-12-31 17:31:00.000000" if key.endswith("-omit") else "2027-01-01 01:30:00.000000"
                        self.check(local==wanted_local,"independent local field "+key+" "+z)
                    if mode=="epoch":self.check(field==str(value) and not epoch,"global raw storage "+key)
                    elif value is None:self.check(field=="NULL" and epoch==["NULL"],"explicit null stored")
                    else:
                        wanted=datetime.fromtimestamp(value,timezone.utc).astimezone(__import__("model").zone(z)).strftime("%Y-%m-%d %H:%M:%S")+".000000"
                        self.check(field==wanted and len(epoch)==1 and Decimal(epoch[0])==value,"supplement independent CLI "+key+" "+z+" "+str(epoch))
                    if mode=="configs":self.groups[(b["prefix"],key[len(b["prefix"])+1:].split("-")[0],key[-2:],z)].add(field)
                    self.counts["cli"]+=1
                need(seen==set(rows),"missing CLI rows")
    def execute(self):
        self.preflight();self.start("m01","UTC",True)
        with self.connection() as a:
            a.exec("CREATE USER 'lab_exp09'@'%' IDENTIFIED BY '"+APP_PASSWORD+"'")
            a.exec("GRANT SELECT, INSERT, UPDATE, DELETE ON datetime_lab.* TO 'lab_exp09'@'%'")
            a.query("SHOW GRANTS FOR 'lab_exp09'@'%'")
            a.exec("CREATE TABLE exp09_core(id VARCHAR(128) PRIMARY KEY,"+",".join(v[0]+" "+v[1]+" NULL" for v in PATHS.values())+") ENGINE=InnoDB")
            a.exec("CREATE TABLE exp09_matrix(id VARCHAR(128) PRIMARY KEY,ts6 TIMESTAMP(6) NULL,dt6 DATETIME(6) NULL)")
            a.exec("CREATE TABLE exp09_config(id VARCHAR(128) PRIMARY KEY,v TIMESTAMP(6) NOT NULL)")
            a.exec("CREATE TABLE exp09_s_date(id VARCHAR(128) PRIMARY KEY,day DATE NOT NULL)")
            a.exec("CREATE TABLE exp09_s_epoch(id VARCHAR(128) PRIMARY KEY,v BIGINT)")
            a.exec("CREATE TABLE exp09_s_audit(id VARCHAR(128) PRIMARY KEY,created_at TIMESTAMP(6) NULL DEFAULT CURRENT_TIMESTAMP(6),created_local DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6))")
            for table in ("exp09_core","exp09_matrix","exp09_config","exp09_s_date","exp09_s_epoch","exp09_s_audit"):a.query("SHOW CREATE TABLE "+table)
            a.exec("INSERT INTO exp09_s_date VALUES('seed','2027-01-01')")
            v,_=a.row("SELECT CAST(day AS CHAR) FROM exp09_s_date WHERE id='seed'");need(v==["2027-01-01"],"date seed")
        for b in batches():
            with self.connection() as a:
                self.set_global(a,b["global_"]);self.state(a,global_=b["global_"])
                if b["mode"]=="epoch":a.exec("INSERT INTO exp09_s_epoch VALUES('"+b["prefix"]+"-seed',1798738260000)")
            events=parse(self.command(command(b),timeout=150)["stdout"])
            need(len(events)>2 and events[0][0]=="SUP_ENV" and events[-1]==("SUP_END",[b["mode"]]),"supplement boundaries")
            check_env(events[0][1],b["jvm"]);d,t=grouped(events[1:-1])
            mode=b["mode"]
            if mode in ("epoch","audit"):self.mp(d,t,b)
            else:getattr(self,mode)(d,t,b)
            self.observe(b);self.counts["batches"]+=1
        need(dict(self.counts)=={"registry":6,"batches":18,"calendar":12,"cli":430,"global":9,"sameTable":9,"poolMapped":108,"dual":6,"representative":72,"natural":2},"supplement counts "+str(dict(self.counts)))
        with self.connection() as a:a.exec("SET GLOBAL time_zone='SYSTEM'");self.state(a,global_="SYSTEM")
        return {"coverage":True,"correctness":not self.issues,"consistency":all(len(v)==1 for v in self.groups.values()),"issues":self.issues,"counts":dict(self.counts),"observations":self.observations}
