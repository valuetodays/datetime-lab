"""G05/G06/G07 live/replay validation. Original raw Java/CLI events remain authoritative."""
from datetime import datetime,timezone,timedelta
from decimal import Decimal
from collections import defaultdict
from model import JVM,GLOBALS,zone,zone_match,dt,seconds,iso,text9
from audit_model import *
from core import need
from scenario import SQL_MODE

def check_env(v,j):
    need(len(v)==4 and v[0]==j and v[1].startswith("25.0.2+10") and "Adoptium" in v[2] and v[3]=="2025b","specialty JVM mismatch")
def check_state(e,v,g,s,c="UTC",raw="UTC",force="true",preserve="true"):
    need(len(v)==14 and v[0].isdigit() and int(v[0])>0 and v[1]==e.uuid and v[2]==g and zone_match(v[3],s) and v[4]==e.system_value and set(v[5].split(","))==SQL_MODE and v[6]=="lab_exp09@%","specialty Session mismatch "+str(v))
    need(zone_match(v[7],c) and v[8:11]==[raw,force,preserve] and "26.10.0" in v[11] and v[12]=="8.4.11" and v[13]=="false","specialty driver mismatch "+str(v))
def instant(v):
    return datetime.fromisoformat(v.replace("Z","+00:00"))
def bracket(v,event,shift=0):
    try:
        x=instant(v).timestamp()-shift
        return event["before"]-1.1<=x<=event["after"]+1.1
    except (ValueError,TypeError):return False
def local_bracket(v,event,z):
    try:return bracket(datetime.fromisoformat(v).replace(tzinfo=zone(z)).astimezone(timezone.utc).isoformat(),event)
    except ValueError:return False
def cli_instant(x):
    if x=="NULL":return N
    d=datetime.fromisoformat(x).replace(tzinfo=timezone.utc)
    return d.isoformat(timespec="seconds").replace("+00:00","Z") if not d.microsecond else d.isoformat(timespec="microseconds").replace("+00:00","Z")
def cli_local(x):
    return N if x=="NULL" else text9(datetime.fromisoformat(x))
def cli_values(v,app):
    return [v[1],cli_instant(v[2]),cli_instant(v[3]),cli_local(v[4]),cli_local(v[5])]+([cli_instant(v[6]),cli_instant(v[7])] if app else [])
def same_inst(a,b):
    if a==N or b==N:return a==b
    return instant(a)==instant(b)
def cli_dynamic(actual,expected,app):
    # Match independent CLI values against recorded Java generation, quantized at microseconds.
    # MySQL may round nanos; tolerate at most one microsecond, not an arbitrary clock drift.
    if actual[0]!=expected[0]:return False
    for a,b in zip(actual[1:3],expected[1:3]):
        if a==N or b==N:
            if a!=b:return False
        elif abs((instant(a)-instant(b)).total_seconds())>0.000001:return False
    for a,b in zip(actual[3:5],expected[3:5]):
        if a==N or b==N:
            if a!=b:return False
        elif abs((datetime.fromisoformat(a)-datetime.fromisoformat(b)).total_seconds())>0.000001:return False
    return not app or actual[5:]==expected[5:]
def create(e,admin):
    admin.exec("CREATE TABLE exp09_app_audit(id VARCHAR(128) PRIMARY KEY,payload VARCHAR(8) NOT NULL,created_at TIMESTAMP(6) NULL,updated_at TIMESTAMP(6) NULL,created_local DATETIME(6) NULL,updated_local DATETIME(6) NULL,wrong_type TIMESTAMP(6) NULL,no_fill TIMESTAMP(6) NULL) ENGINE=InnoDB")
    for table,nullable in (("exp09_db_audit","NULL"),("exp09_db_required","NOT NULL")):
        cols=[]
        for col,typ in (("created_at","TIMESTAMP"),("updated_at","TIMESTAMP"),("created_local","DATETIME"),("updated_local","DATETIME")):
            cols.append(f"{col} {typ}(6) {nullable} DEFAULT CURRENT_TIMESTAMP(6)"+(" ON UPDATE CURRENT_TIMESTAMP(6)" if col.startswith("updated") else ""))
        admin.exec(f"CREATE TABLE {table}(id VARCHAR(128) PRIMARY KEY,payload VARCHAR(8) NOT NULL,"+",".join(cols)+") ENGINE=InnoDB")
    admin.exec("CREATE TABLE exp09_config(id VARCHAR(128) PRIMARY KEY,v TIMESTAMP(6) NOT NULL) ENGINE=InnoDB")
    for table in ("exp09_app_audit","exp09_db_audit","exp09_db_required","exp09_config"):admin.query("SHOW CREATE TABLE "+table)
def clock_probe(e,g):
    with e.connection() as c:
        e.set_zone(c,"+00:00");e.state(c,"+00:00",g)
        v,ev=c.row("SELECT CAST(UNIX_TIMESTAMP(UTC_TIMESTAMP(6)) AS CHAR)")
        t=Decimal(v[0]);need(Decimal(str(ev["before"]))-Decimal("1.0")<=t<=Decimal(str(ev["after"]))+Decimal("1.0"),"database/host clock skew exceeds bound")
def audit(e,b,cmd,parse):
    mode,j,g,s,p=(b[k] for k in ("mode","jvm","global","session","prefix"))
    clock_probe(e,g)
    event=e.command(cmd("mp",j,"K3",mode,p,s),timeout=360);events=parse(event["stdout"])
    clock_probe(e,g)
    need(events[0][0]=="AUDIT_ENV" and events[1][0]=="AUDIT_START" and events[-2][0]=="AUDIT_END_STATE" and events[-1]==("AUDIT_END",[p,mode]),"audit event boundaries")
    check_env(events[0][1],j);start,end=events[1][1],events[-2][1]
    check_state(e,start,g,"UTC");check_state(e,end,g,"UTC")
    need(start==end and start[0] not in e.ids,"audit connection changed/reused");e.ids.add(start[0])
    rows={};fill=defaultdict(list);traces=defaultdict(list);clocks=[];session=[];reject=[];now=[];step_cli={};marks=defaultdict(list)
    for k,v in events[2:-2]:
        if k in ("APP_ROW","DB_ROW"):
            need(k==("APP_ROW" if mode=="app" else "DB_ROW") and len(v)==(9 if mode=="app" else 7) and v[0] not in rows,"duplicate or wrong audit row")
            rows[v[0]]=v[1:]
        elif k=="FILL":fill[v[0]].append(v[1:])
        elif k=="TRACE":traces[v[0]].append(v[1:])
        elif k=="DB_CLOCK":clocks.append(v)
        elif k=="DB_SESSION":session.append(v)
        elif k=="DB_REJECT":reject.append(v)
        elif k=="APP_NOW":now.append(v)
        elif k=="AUDIT_CLI":
            need(len(v)==4 and v[0] not in step_cli and v[2]=="0","invalid audit step CLI")
            step_cli[v[0]]=v[1:]
        elif k=="DYNAMIC_MARK":marks[v[0]].append(v[1:])
        else:need(False,"unknown audit event "+k)
    expected={};storage={};expected_trace=set();expected_fill=set()
    scenarios=APP_SCENARIOS if mode=="app" else DB_SCENARIOS+("dynamic",)
    updates=APP_UPDATES if mode=="app" else DB_UPDATES
    for scenario in scenarios:
        rid=p+"-"+scenario;k=rid+"-insert";expected_trace.add(k)
        if scenario=="required":continue
        val=app_values(scenario,"insert",j) if mode=="app" else db_values(scenario,"insert",s)
        expected[k]=(rid,val)
        if mode=="app" or scenario in ("omit","explicit"):
            mem=val
            if mode=="db" and scenario=="omit":mem=["a",N,N,N,N]
            expected[k+"-memory"]=(rid,mem)
        stage="insert"
        if scenario in updates:
            stage="update";u=rid+"-update";expected_trace.add(u)
            expected[u]=(rid,app_values(scenario,stage,j) if mode=="app" else db_values(scenario,stage,s))
        if scenario=="custom":
            stage="without";u=rid+"-without";expected_trace.add(u);expected[u]=(rid,app_values(scenario,stage,j))
        storage[rid]=app_values(scenario,stage,j) if mode=="app" else db_values(scenario,stage,s,storage=True)
        if mode=="app" and scenario!="disabled":
            expected_fill.add(k)
            if scenario in updates and scenario!="wrapper":expected_fill.add(rid+"-update")
    need(set(rows)==set(expected) and set(traces)==expected_trace,"audit row/SQL keys missing or extra")
    need(set(fill)==expected_fill,"fill event keys differ")
    dynamic=p+"-dynamic-insert"
    need(set(marks)=={dynamic} and len(marks[dynamic])==2 and [v[0] for v in marks[dynamic]]==["before","after"],"dynamic timing markers missing")
    before,after=[int(v[1])/1000 for v in marks[dynamic]]
    need(event["before"]-0.1<=before<=after<=event["after"]+0.1,"Java dynamic timing markers outside host command")
    dynamic_event={"before":before,"after":after}
    need(set(step_cli)=={k for k in expected if not k.endswith("-memory")},"audit step CLI keys missing/extra")
    for key,(query,rc,raw) in step_cli.items():
        rid=expected[key][0];table="exp09_app_audit" if mode=="app" else "exp09_db_audit"
        wanted="SET SESSION time_zone='+00:00'; SELECT id,payload,CAST(created_at AS CHAR),CAST(updated_at AS CHAR),CAST(created_local AS CHAR),CAST(updated_local AS CHAR)"+(",CAST(wrong_type AS CHAR),CAST(no_fill AS CHAR)" if mode=="app" else "")+" FROM datetime_lab."+table+" WHERE id='"+rid+"'"
        need(query==wanted and len(raw.splitlines())==1,"audit independent step query differs")
        v=raw.splitlines()[0].split("\t");need(len(v)==(8 if mode=="app" else 6) and v[0]==rid,"audit step CLI row shape")
        actual=cli_values(v,mode=="app")
        scenario=next(x for x in scenarios if key.startswith(p+"-"+x+"-"));stage=key.rsplit("-",1)[1]
        val=app_values(scenario,stage,j) if mode=="app" else db_values(scenario,stage,s,storage=True)
        if val is None:
            if mode=="app":
                e.check(cli_dynamic(actual,rows[key+"-memory"][1:],True),"dynamic step CLI differs "+key)
            else:
                e.check(bracket(actual[1],dynamic_event) and bracket(actual[2],dynamic_event),"dynamic DB step outside clock bracket "+key)
        else:e.check(actual==val,"audit independent intermediate storage "+key+" actual="+str(actual)+" expected="+str(val))
        e.audit_step_cli+=1
    for k,(rid,val) in expected.items():
        actual=rows[k];need(actual[0]==rid,"audit row identity differs")
        if val is not None:e.check(actual[1:]==val,"audit row "+k+" actual="+str(actual[1:])+" expected="+str(val))
        else:
            shift=0 if mode=="app" else offsets(s)[0]
            e.check(bracket(actual[2],dynamic_event,shift) and bracket(actual[3],dynamic_event,shift) and local_bracket(actual[4],dynamic_event,B if mode=="app" else s) and local_bracket(actual[5],dynamic_event,B if mode=="app" else s),"dynamic audit outside time bracket "+k)
            if mode=="app":e.check(actual[6:]==[N,N],"unexpected dynamic auxiliary fill")
    for k,v in fill.items():
        stage="UPDATE" if k.endswith("-update") else "INSERT"
        need(len(v)==2 and [x[0] for x in v]==[stage+"_BEFORE",stage+"_AFTER"] and all(len(x)==8 for x in v),"fill event sequence "+k)
        scenario=next(x for x in APP_SCENARIOS if k==p+"-"+x+("-update" if stage=="UPDATE" else "-insert"))
        z=j if scenario=="wrong-zone" else B
        e.check(v[0][1]==v[1][1]==z,"fill clock zone "+k)
        if stage=="INSERT":
            before=[N]*6
            if scenario=="explicit":before[0]=iso(T-timedelta(seconds=30));before[2]=local(T-timedelta(seconds=30),B)
            e.check(v[0][2:]==before,"insert fill input differs "+k)
            after=rows[k+"-memory"][2:]
            e.check(v[1][2:]==after and after[4:]==[N,N],"insert fill output differs "+k)
        else:
            before=app_values(scenario,"insert",j)[1:] if scenario in ("loaded","overwrite") else [N]*6
            e.check(v[0][2:]==before,"update fill input differs "+k)
            expected_after=app_values(scenario,"update",j)[1:]
            if scenario not in ("loaded","overwrite"):expected_after[0]=N;expected_after[2]=N
            e.check(v[1][2:]==expected_after,"update fill output differs "+k)
    for k,t in traces.items():
        sql=[v[1].lower() for v in t if v[0]=="SQL"]
        need(len(sql)==1,"missing/extra actual audit SQL "+k)
        if k.endswith("-required-insert"):continue
        need(len([v for v in t if v[0]=="EXEC"])==1,"missing audit execute "+k)
        q=sql[0]
        if mode=="app":
            if k.endswith("-wrapper-update") or k.endswith("-custom-without"):
                e.check("updated_at" not in q and "updated_local" not in q,"unexpected fill SQL column "+k)
            elif k.endswith("-update"):
                e.check("updated_at" in q and "updated_local" in q and "created_at" not in q and "created_local" not in q,"wrong update SQL columns "+k)
            else:e.check(all(c in q for c in ("created_at","updated_at","created_local","updated_local")),"fill SQL missing columns "+k)
        elif k.endswith("-insert") and not any(k.endswith("-"+x+"-insert") for x in ("explicit","null","now","utc")):
            e.check(not any(c in q for c in ("created_at","updated_at","created_local","updated_local")),"default SQL did not omit time columns "+k)
    if mode=="app":
        need(not reject and not clocks and not session and len(now)==1 and len(now[0])==2,"app event coverage")
        e.check(bracket(now[0][0],event) and local_bracket(now[0][1],event,j),"actual now outside bracket")
    else:
        need(not fill and not now and len(session)==1 and len(reject)==1 and reject[0][0]==p+"-required-insert","DB specialty event coverage")
        check_state(e,session[0],g,s)
        need(session[0][0]==start[0],"DB fixed clock not same connection")
        e.check("1048" in reject[0][1] and "23000" in reject[0][1],"wrong NOT NULL diagnostic")
        expected_clocks=[]
        for x in DB_SCENARIOS:
            expected_clocks.append([str(seconds(T)),T.strftime("%Y-%m-%d %H:%M:%S")+".000000"])
            if x in DB_UPDATES:expected_clocks.append([str(seconds(U)),U.strftime("%Y-%m-%d %H:%M:%S")+".000000"])
        need(clocks==expected_clocks,"fixed DB clock evidence mismatch")
    table="exp09_app_audit" if mode=="app" else "exp09_db_audit"
    cols="id,payload,CAST(created_at AS CHAR),CAST(updated_at AS CHAR),CAST(created_local AS CHAR),CAST(updated_local AS CHAR)"
    if mode=="app":cols+=",CAST(wrong_type AS CHAR),CAST(no_fill AS CHAR)"
    with e.connection() as cli:
        e.set_zone(cli,"+00:00");e.state(cli,"+00:00",g)
        data,_,_=cli.query("SELECT "+cols+" FROM "+table+" WHERE id LIKE '"+p+"-%' ORDER BY id")
        seen=set()
        for line in data:
            v=line.split("\t");rid=v[0];need(rid in storage and rid not in seen,"extra/duplicate audit CLI row");seen.add(rid)
            actual=cli_values(v,mode=="app");val=storage[rid]
            if val is None:
                if mode=="app":
                    recorded=rows[rid+"-insert-memory"][1:]
                    e.check(cli_dynamic(actual,recorded,True),"dynamic application CLI differs")
                else:
                    e.check(bracket(actual[1],dynamic_event) and bracket(actual[2],dynamic_event) and local_bracket(actual[3],dynamic_event,s) and local_bracket(actual[4],dynamic_event,s),"dynamic DB CLI outside bracket")
                    shift=offsets(s)[0]
                    recorded=rows[rid+"-insert"][1:]
                    converted=[actual[0],iso(instant(actual[1])+timedelta(seconds=shift)),iso(instant(actual[2])+timedelta(seconds=shift)),*actual[3:]]
                    e.check(abs((instant(recorded[1])-instant(actual[1])).total_seconds()-shift)<=0.000001 and abs((instant(recorded[2])-instant(actual[2])).total_seconds()-shift)<=0.000001 and recorded[3:]==actual[3:],"dynamic DB framework/CLI disagree")
            else:e.check(actual==val,"audit CLI "+rid+" actual="+str(actual)+" expected="+str(val))
            if mode=="app" and g=="+00:00" and rid.endswith("-wrong-zone"):
                e.neg("NEG07-"+j,actual[3]==local(T,j),{"local":actual[3],"jvm":j,"utc_interpretation":actual[3]})
            if mode=="app" and j=="UTC" and g=="+00:00" and rid.endswith("-loaded"):
                e.neg("NEG08",actual[2]==iso(T) and rows[rid+"-update"][3]==iso(T),{"updated":actual[2],"target":iso(U)})
            if mode=="db" and s=="+08:00" and rid.endswith("-utc"):
                e.neg("NEG09",actual[1]=="2026-12-31T09:30:00Z",{"actual":actual[1],"target":iso(T)})
            e.audit_cli+=1
        need(seen==set(storage),"audit CLI missing rows")
        if mode=="db":
            x,_=cli.row("SELECT COUNT(*) FROM exp09_db_required WHERE id LIKE '"+p+"-%'");need(x==["0"],"NOT NULL rejected row persisted")
    e.audit_count+=len(expected)+(1 if mode=="db" else 0)

def config(e,b,cmd,parse):
    j,g,p=b["jvm"],b["global"],b["prefix"]
    events=parse(e.command(cmd("config",j,p),timeout=120)["stdout"])
    need(events[0][0]=="CONFIG_ENV" and events[-1]==("CONFIG_END",[p]),"config boundaries");check_env(events[0][1],j)
    expected_rows={};i=1
    for name in CONFIGS:
        for marker in (True,False):
            rid=p+"-"+name+("" if marker else "-plain")
            c,s,raw,force,preserve,w=config_state(name,j,g)
            kind,first=events[i];need(kind=="CONFIG_STATE" and first[:2]==[rid,"first"] and len(first)==17,"config first state")
            check_state(e,first[2:-1],g,s,c,raw,force,preserve)
            need(first[-1]==("initial" if marker else N),"config init marker")
            cid=first[2];need(cid not in e.ids,"config physical id reused");e.ids.add(cid);i+=1
            for sample in ("T1","T2"):
                key=rid+"-"+sample
                need(events[i]==("CONFIG_BIND",[key,"com.mysql.cj.jdbc.ClientPreparedStatement","TIMESTAMP",iso(dt(sample))]),"config binding "+key)
                need(events[i+1][0]=="CONFIG_READ" and events[i+1][1][0]==key,"config read event")
                e.check(events[i+1][1][1]==iso(dt(sample)),"config readback "+key)
                expected_rows[key]=config_epoch(name,j,g,sample);i+=2
            kind,last=events[i];need(kind=="CONFIG_STATE" and last[:2]==[rid,"borrow"] and last[2:-1]==first[2:-1] and last[-1]==("changed" if marker else N),"config same physical reuse");i+=1
            e.config_count+=1
    rid=p+"-isolation";ids={}
    for label,s,which in (("a-initial","UTC","a"),("b-initial","-05:00","b"),("a-polluted","+08:00","a"),("b-unchanged","-05:00","b")):
        kind,v=events[i];need(kind=="CONFIG_STATE" and v[:2]==[rid,label],"isolation state");check_state(e,v[2:-1],g,s)
        if which not in ids:
            need(v[2] not in e.ids,"isolation reused id");ids[which]=v[2];e.ids.add(v[2])
        else:need(ids[which]==v[2],"isolation physical id changed")
        i+=1
    need(ids["a"]!=ids["b"] and events[i]==("CHECK_REJECT",[rid,"a-polluted"]),"check-only control");i+=1
    kind,v=events[i];need(kind=="CONFIG_STATE" and v[:2]==[rid,"a-restored"] and v[2]==ids["a"],"repair identity")
    check_state(e,v[2:-1],g,"UTC");i+=1
    for suffix,epoch in (("restored",seconds(T)),("b",seconds(T)+18000)):
        key=rid+"-"+suffix
        need(events[i]==("CONFIG_BIND",[key,"com.mysql.cj.jdbc.ClientPreparedStatement","TIMESTAMP",iso(T)]) and events[i+1]==("CONFIG_READ",[key,iso(T)]),"isolation roundtrip")
        expected_rows[key]=epoch;i+=2
    need(i==len(events)-2 and events[i][0]=="INIT_REJECT" and events[i][1][0]==rid,"init failure evidence")
    e.check("1298" in events[i][1][1] and "Lab/Invalid_Zone" in events[i][1][1],"wrong init failure cause")
    with e.connection() as cli:
        for z in ("+00:00","+08:00"):
            e.set_zone(cli,z);e.state(cli,z,g)
            data,_,_=cli.query("SELECT id,CAST(v AS CHAR),CAST(UNIX_TIMESTAMP(v) AS CHAR) FROM exp09_config WHERE id LIKE '"+p+"-%' ORDER BY id")
            seen=set()
            for line in data:
                key,field,ep=line.split("\t");need(key in expected_rows and key not in seen,"config CLI extra/duplicate");seen.add(key)
                wanted=expected_rows[key];display=datetime.fromtimestamp(wanted,zone(z)).strftime("%Y-%m-%d %H:%M:%S")+".000000"
                e.check(Decimal(ep)==wanted and field==display,"config CLI "+key+" "+z+" "+ep+" != "+str(wanted));e.config_cli+=1
                if j=="Asia/Shanghai" and g=="-05:00" and z=="+00:00":
                    if key==p+"-P01-T1":
                        e.neg("NEG01",Decimal(ep)==1798785000,{"actual":ep,"target":"1798738200"})
                        # The corresponding CONFIG_READ is independently asserted earlier.
                        readback=next(v[1] for k,v in events if k=="CONFIG_READ" and v[0]==key)
                        e.neg("NEG02",Decimal(ep)!=seconds(T) and readback==iso(T),{"cli":ep,"read":readback})
                    if key==p+"-P07-T1":e.neg("NEG13",Decimal(ep)==1798756200,{"actual":ep,"target":"1798738200"})
            need(seen==set(expected_rows),"config CLI missing keys")

def lifecycle(e,b,cmd,parse):
    j,g,p,n=(b[k] for k in ("jvm","global","prefix","next"))
    events=parse(e.command(cmd("lifecycle",j,p,g),timeout=180)["stdout"])
    need(events[0][0]=="LIFE_ENV" and events[-1]==("LIFE_BATCH_END",[p]),"lifecycle boundaries")
    check_env(events[0][1],j)
    i=1;expected={}
    def state(key,label,global_,created_global):
        nonlocal i
        k,v=events[i];need(k=="CONFIG_STATE" and v[:2]==[key,label] and len(v)==17 and v[-1]=="initial","lifecycle state "+label)
        c,s,raw,force,preserve,w=config_state(strategy,j,created_global)
        check_state(e,v[2:-1],global_,s,c,raw,force,preserve)
        i+=1;return v[2]
    def admin(key,sql,wanted):
        nonlocal i
        k,v=events[i];need(k=="ADMIN" and v[:3]==[key,sql,"0"] and v[3].strip()==wanted,"lifecycle admin evidence "+sql)
        i+=1
    def roundtrip(key,stage,created_global):
        nonlocal i
        row=key+"-"+stage
        need(events[i]==("CONFIG_BIND",[row,"com.mysql.cj.jdbc.ClientPreparedStatement","TIMESTAMP",iso(T)]) and events[i+1]==("CONFIG_READ",[row,iso(T)]),"lifecycle roundtrip "+row)
        i+=2;expected[row]=config_epoch(strategy,j,created_global,"T1")
    for strategy in LIFE_CONFIGS:
        key=p+"-"+strategy
        old=state(key,"old-before",g,g)
        need(old not in e.ids,"old connection id reused");e.ids.add(old)
        query="SELECT COUNT(*) FROM information_schema.processlist WHERE ID="+old
        admin(key,query,"1");admin(key,"SET GLOBAL time_zone='"+n+"'","")
        need(state(key,"old-after",n,g)==old,"old session not retained")
        roundtrip(key,"old",g)
        second=state(key,"new",n,n)
        need(second not in e.ids,"not a new physical connection");e.ids.add(second);roundtrip(key,"new",n)
        admin(key,"KILL CONNECTION "+old,"")
        for _ in range(30):
            k,v=events[i];need(k=="ADMIN" and v[:3]==[key,query,"0"] and v[3].strip() in ("0","1"),"kill poll evidence")
            i+=1
            if v[3].strip()=="0":break
        else:need(False,"old connection not absent")
        k,v=events[i];need(k=="KILLED_ERROR" and v[0]==key and len(v)==2,"killed connection did not fail")
        e.check(any(x.startswith("08") and len(x)==5 for x in v[1].split("|")),"expected SQLState connection exception "+v[1]);i+=1
        if strategy=="P05" and j=="Asia/Shanghai" and g=="+08:00":
            e.neg("NEG14",old!=second and g!=n,{"old":old,"new":second,"oldSession":g,"newSession":n})
        replacement=state(key,"replacement",n,n)
        need(replacement not in e.ids,"replacement is not a new physical id");e.ids.add(replacement)
        roundtrip(key,"replacement",n)
        admin(key,"SET GLOBAL time_zone='"+g+"'","")
        need(events[i]==("LIFE_END",[key]),"lifecycle case incomplete");i+=1
        e.life_count+=1
    need(i==len(events)-1,"extra lifecycle events")
    with e.connection() as cli:
        for z in ("+00:00","+08:00"):
            e.set_zone(cli,z);e.state(cli,z,g)
            data,_,_=cli.query("SELECT id,CAST(v AS CHAR),CAST(UNIX_TIMESTAMP(v) AS CHAR) FROM exp09_config WHERE id LIKE '"+p+"-%' ORDER BY id")
            seen=set()
            for line in data:
                key,field,ep=line.split("\t");need(key in expected and key not in seen,"lifecycle CLI extra/duplicate");seen.add(key)
                wanted=expected[key];display=datetime.fromtimestamp(wanted,zone(z)).strftime("%Y-%m-%d %H:%M:%S")+".000000"
                e.check(Decimal(ep)==wanted and field==display,"lifecycle CLI "+key);e.life_cli+=1
                if j=="Asia/Shanghai" and g=="+08:00" and z=="+00:00" and key==p+"-P04-replacement":
                    e.neg("NEG15",Decimal(ep)==1798756200,{"actual":ep,"target":"1798738200","replacement":"new physical id independently checked"})
            need(seen==set(expected),"lifecycle CLI missing keys")
