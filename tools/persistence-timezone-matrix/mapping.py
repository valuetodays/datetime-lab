"""Run and independently verify G02/G04 and MP03 specialty evidence."""
import hashlib
from collections import defaultdict
from decimal import Decimal
from datetime import timedelta,datetime,timezone
from matrix_model import *
from core import ROOT,need
from scenario import SQL_MODE
from model import zone_match
from specialties import check_env,check_state
from audit_model import prefix,REP
INPUT="persistence-lab/mybatis-lab/target/exp09-matrix-input.tsv"
def create(e,admin):
    admin.exec("CREATE TABLE exp09_matrix(id VARCHAR(128) PRIMARY KEY,"+",".join(k+" "+v+" NULL" for k,v in COLS.items())+") ENGINE=InnoDB")
    admin.query("SHOW CREATE TABLE exp09_matrix")
    admin.exec("CREATE TABLE exp09_special(id VARCHAR(128) PRIMARY KEY,payload VARCHAR(8),ts TIMESTAMP(6),epoch_ms BIGINT,utc_dt DATETIME(6)) ENGINE=InnoDB")
    admin.query("SHOW CREATE TABLE exp09_special")
def seed(e):
    with e.connection() as cli:
        e.set_zone(cli,"+00:00");e.state(cli,"+00:00","+00:00")
        values=dict(SEED)
        for col,v in values.items():
            cli.exec("INSERT INTO exp09_matrix(id,"+col+") VALUES ('seed-"+col+"','"+v+"')")
        cli.exec("INSERT INTO exp09_matrix(id,tm6) VALUES('seed-negative-time','-01:00:00'),('seed-long-time','24:00:00')")
        cli.exec("INSERT INTO exp09_matrix(id,num) VALUES('seed-zero',0)")
        for col,v in values.items():
            row,_=cli.row("SELECT CAST("+col+" AS CHAR) FROM exp09_matrix WHERE id='seed-"+col+"'");need(row==[v],"independent seed mismatch "+col)
        for key,col,v in (("seed-negative-time","tm6","-01:00:00.000000"),("seed-long-time","tm6","24:00:00.000000"),("seed-zero","num","0")):
            row,_=cli.row("SELECT CAST("+col+" AS CHAR) FROM exp09_matrix WHERE id='"+key+"'");need(row==[v],"boundary seed mismatch")
def check_case(e,a,v,t,handler_name,trace):
    need(len(v)==15 and v[:5]==[a.key,a.op,a.row,a.path,a.column],"matrix case shape/identity")
    need(v[8] in ("OK","ERROR"),"matrix status")
    val=semantic(a.path,a.sample) if a.category!="REJECT_OVERFLOW" else None
    if a.sample=="NULL":e.check(v[5:7]==[N,N],"NULL Java input "+a.key)
    else:
        e.check(v[5]==PATHS[a.path][2],"input class "+a.key)
        if val is not None:e.check(v[6]==val,"input value "+a.key)
        if a.path in (*DEFAULTS[:5],*CUSTOM[:5]) and a.category!="REJECT_OVERFLOW":
            e.check(v[13]==pair(source_nanos(a.path,a.sample)),"input epoch "+a.key)
    if a.mode in ("mapper","plain") and a.op!="I":e.check(v[7]==handler_name(a.path),"matrix Handler mismatch "+a.key)
    elif a.mode=="raw":e.check(v[7]=="-","raw path falsely mapped")
    if trace:
        sql=[x[1].lower() for x in t if x[0]=="SQL"]
        need(len(sql)==1 and "exp09_matrix" in sql[0] and a.column in sql[0],"missing actual matrix SQL "+a.key)
        binds=[x for x in t if x[0]=="BIND"];reads=[x for x in t if x[0]=="READ"];execs=[x for x in t if x[0]=="EXEC"]
        errors=[x for x in t if x[0]=="ERROR"]
        if v[8]=="OK":
            need(len(execs)==1,"matrix execute missing "+a.key)
            actual_class=execs[0][2]
            need(("ServerPreparedStatement" in actual_class if a.protocol=="server" else "ClientPreparedStatement" in actual_class and "ServerPreparedStatement" not in actual_class),"matrix actual protocol mismatch "+a.key)
            if a.category=="RESULT":e.check(execs[0][3]=="-","unexpected matrix warning "+a.key)
            if a.op=="W":
                need(len(binds)==2 and binds[1][3]=="2","matrix bind count "+a.key)
                x=binds[1]
                e.check(x[1]==("setNull" if a.sample=="NULL" else PATHS[a.path][4]),"matrix binding method "+a.key)
                if a.sample!="NULL":e.check(x[6]==PATHS[a.path][5],"matrix binding type "+a.key)
                else:e.check(x[5]=="1111","default jdbcTypeForNull "+a.key)
            else:
                need(len(binds)==1 and any(x[1]=="next" and x[5]=="true" for x in reads),"missing actual seed result "+a.key)
                method=PATHS[a.path][6]
                need(any(x[1]==method and x[3].lower()=="v" for x in reads),"missing mapped getter "+a.key)
                if a.path in ("H04","H05") or (a.path=="W09" and (a.expected in (N,"0") or a.mode=="raw")):need(any(x[1]=="wasNull" for x in reads),"missing wasNull "+a.key)
        elif a.category!="REJECT_OVERFLOW":need(bool(errors),"failed matrix operation lacks JDBC error evidence "+a.key)
    else:need(not t,"no-proxy control unexpectedly traced")
    if a.category=="RESULT":
        e.check(v[8]=="OK","matrix operation failed "+a.key+" "+v[12])
        if a.op=="R" and v[8]=="OK":
            e.check(v[9]==(N if a.expected==N else PATHS[a.path][2]),"matrix output class "+a.key)
            if a.expected is not None:e.check(v[10]==a.expected,"matrix value "+a.key+" "+v[10]+" != "+a.expected)
            if a.epoch is not None:e.check(v[14]==a.epoch,"matrix output epoch "+a.key)
            if a.consistency:e.values[("MX",a.consistency)].add(v[14] if a.epoch is not None else v[10])
    elif a.category.startswith("REJECT_"):
        need(v[8]=="ERROR","expected matrix rejection "+a.key)
        diag=v[12].lower()
        terms={"REJECT_INSTANT":("instant","conversion"),"REJECT_TIME":("time",),"REJECT_RANGE":("timestamp",),"REJECT_OVERFLOW":("epoch unit overflow","22003")}[a.category]
        e.check((any(x in diag for x in ("1292","1264","22007","22003","incorrect datetime","invalid timestamp")) if a.category=="REJECT_RANGE" else all(x in diag for x in terms)),"wrong rejection diagnostic "+a.key+" "+v[12])
    else:
        need(v[8]=="OK" or v[12]!="-","missing exploration diagnostic")
        e.observations.append({"key":a.key,"status":v[8],"value":v[10],"diagnostic":v[12]})
    if a.mode=="mapper" and a.protocol=="client" and a.op=="R" and a.path=="W09" and a.row in ("null-mapper-client-W09","seed-zero"):
        e.neg_values["null" if a.row.startswith("null") else "zero"]=v[10]
    if a.mode=="mapper" and a.protocol=="client" and a.precision=="round" and a.op=="R" and a.column=="ts6" and a.sample==T4 and a.path in ("W02","W03"):
        e.neg_values["precision-"+a.path]=v[14]
    return v[8]
def matrix(e,cmd,parse,handler_name):
    seed(e);writes={};seen=set()
    for (mode,protocol,precision,j),items in batches():
        e.matrix_batches+=1
        wire="".join(x.wire()+"\n" for x in items).encode()
        dest=e.archive/"matrix-inputs"/("%03d.tsv"%e.matrix_batches)
        if e.live:
            path=ROOT/INPUT;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(wire);dest.parent.mkdir(exist_ok=True);dest.write_bytes(wire)
        need(dest.read_bytes()==wire and e.output(["sha256sum",INPUT]).split()[0]==hashlib.sha256(wire).hexdigest(),"matrix input hash mismatch")
        ev=e.command(cmd("matrix",j,mode,protocol,precision,INPUT),timeout=240)
        events=parse(ev["stdout"]);need(events[0][0]=="MATRIX_ENV" and events[1][0]=="MATRIX_STATE" and events[-2][0]=="MATRIX_END_STATE" and events[-1]==("MATRIX_END",[str(len(items))]),"matrix boundaries")
        check_env(events[0][1],j);st=events[1][1];end=events[-2][1]
        need(len(st)==14 and st==end and st[0] not in e.ids,"matrix connection state changed")
        mode_set=set(st[5].split(","));expected_mode=SQL_MODE|({"TIME_TRUNCATE_FRACTIONAL"} if precision=="truncate" else set())
        need(st[0].isdigit() and int(st[0])>0 and st[1]==e.uuid and st[2]=="+00:00" and zone_match(st[3],"UTC") and st[4]==e.system_value and mode_set==expected_mode and st[6]=="lab_exp09@%" and zone_match(st[7],"UTC") and st[8:11]==["UTC","true","true"] and "26.10.0" in st[11] and st[12]=="8.4.11" and st[13]==str(protocol=="server").lower(),"matrix actual environment")
        e.ids.add(st[0]);i=0;traces=[]
        for kind,v in events[2:-2]:
            need(i<len(items) and v and v[0]==items[i].key,"matrix order or key differs")
            if kind=="TRACE":traces.append(v[1:]);continue
            need(kind=="MATRIX_CASE" and v[0] not in seen,"matrix extra/duplicate event")
            a=items[i];status=check_case(e,a,v,traces,handler_name,mode!="plain");traces=[];seen.add(a.key);i+=1
            if a.op=="W":writes[a.row]=(a,status)
        need(i==len(items) and not traces,"matrix missing events")
    need(seen=={x.key for x in cases()},"matrix coverage mismatch")
    for z in ("+00:00","+08:00"):
        with e.connection() as cli:
            e.set_zone(cli,z);e.state(cli,z,"+00:00")
            data,_,_=cli.query("SELECT id,"+",".join("CAST("+c+" AS CHAR)" for c in COLS)+" FROM exp09_matrix WHERE id NOT LIKE 'seed-%' ORDER BY id")
            seen_rows=set()
            for line in data:
                rid,*vals=line.split("\t");need(rid in writes and rid not in seen_rows,"extra/duplicate matrix storage row")
                a,status=writes[rid];need(status=="OK" and len(vals)==len(COLS),"failed write persisted or wrong shape")
                seen_rows.add(rid);actual=vals[list(COLS).index(a.column)]
                e.check(all(v=="NULL" for i,v in enumerate(vals) if list(COLS)[i]!=a.column),"wrong matrix column populated "+rid)
                if a.stored is not None:
                    wanted=a.stored
                    if wanted!="NULL" and a.column.startswith("ts") and z!="+00:00":
                        x=datetime.fromisoformat(wanted)+timedelta(hours=8);f=int(a.column[-1])
                        wanted=x.strftime("%Y-%m-%d %H:%M:%S")+(("."+("%06d"%x.microsecond)[:f]) if f else "")
                    e.check(actual==wanted,"independent matrix storage "+rid+" actual="+actual+" expected="+wanted)
                e.matrix_cli+=1
            need(seen_rows=={r for r,(a,status) in writes.items() if status=="OK"},"missing matrix storage rows")
    e.matrix_count=len(seen)
    e.neg("NEG16",e.neg_values.get("null")==N and e.neg_values.get("zero")=="0",{"null":e.neg_values.get("null"),"zero":e.neg_values.get("zero")})
    e.neg("NEG17",e.neg_values.get("precision-W02")==pair(ep(T4)) and e.neg_values.get("precision-W03")==pair(ep(T4)//10**6*10**6),{"timestamp":e.neg_values.get("precision-W02"),"date":e.neg_values.get("precision-W03")})

def special_batches():
    return [{"jvm":j,"global":g,"prefix":prefix("sp",j,g)} for j,g in REP]
def special(e,b,cmd,parse):
    j,g,p=b["jvm"],b["global"],b["prefix"]
    with e.connection() as cli:
        e.set_zone(cli,"+00:00");e.state(cli,"+00:00",g)
        cli.exec("INSERT INTO exp09_special(id,payload,ts,epoch_ms,utc_dt) VALUES('"+p+"-seed','a','2026-12-31 17:30:00',1798738200000,'2026-12-31 17:30:00')")
    ev=e.command(cmd("mp",j,"K3","special",p,"+00:00"),timeout=180)
    events=parse(ev["stdout"]);need(events[0][0]=="SPECIAL_ENV" and events[1][0]=="SPECIAL_STATE" and events[-2][0]=="SPECIAL_END_STATE" and events[-1]==("SPECIAL_END",[p]),"MP specialty boundaries")
    check_env(events[0][1],j);st=events[1][1];check_state(e,st,g,"UTC")
    need(events[-2][1]==st and st[0] not in e.ids,"MP specialty connection changed");e.ids.add(st[0])
    traces=defaultdict(list);rows={};query={};nomap={}
    for k,v in events[2:-2]:
        if k=="TRACE":traces[v[0]].append(v[1:]);continue
        dest={"SPECIAL_ROW":rows,"SPECIAL_QUERY":query,"SPECIAL_NOMAP":nomap}.get(k)
        need(dest is not None and v[0] not in dest,"unknown/duplicate specialty event");dest[v[0]]=v[1:]
    T="2026-12-31T17:30:00Z";U="2026-12-31T17:31:00Z"
    expected={}
    for x in ("base","xml"):
        expected[p+"-"+x+"-read"]=[p+"-"+x,"a",T,T,T]
    for x in ("base","entity","wrapper","xml"):
        expected[p+"-"+x+"-updated"]=[p+"-"+x,"b",U,U,U]
    expected[p+"-nomap-correct"]=[p+"-nomap","a",T,T,T]
    need(set(rows)==set(expected) and set(query)=={p+"-"+x for x in ("eq-ts","eq-explicit","eq-default")} and set(nomap)=={p+"-nomap-read"},"specialty key coverage")
    for k,v in expected.items():e.check(rows[k]==v,"MP specialty row "+k)
    for k in ("eq-ts","eq-explicit"):e.check(query[p+"-"+k]==["OK","1"],"MP correct Wrapper query "+k)
    for k,v in query.items():
        need(v[0] in ("OK","ERROR") and len(v)==2,"MP query status")
        if k.endswith("-eq-default"):
            e.observations.append({"key":k,"status":v[0],"value":v[1]})
    for k,v in nomap.items():
        need(v[0] in ("OK","ERROR") and len(v)==2,"MP no-map status")
        e.observations.append({"key":k,"status":v[0],"value":v[1]})
        need(any(t[0] in ("READ","ERROR") and t[1]=="getTimestamp" and (t[3] if t[0]=="READ" else t[2]).lower()=="epoch_ms" for t in traces[k]),"no-map default getter evidence")
    expected_trace=set(expected)|set(query)|set(nomap)|{p+"-"+x+"-"+op for x in ("base","entity","wrapper","xml") for op in ("insert","update")}|{p+"-nomap-insert"}
    need(set(traces)==expected_trace,"MP specialty SQL coverage")
    for k,t in traces.items():
        sql=[x[1].lower() for x in t if x[0]=="SQL"];need(len(sql)==1 and "exp09_special" in sql[0],"MP specialty actual SQL")
        binds=[x for x in t if x[0]=="BIND"];reads=[x for x in t if x[0]=="READ"]
        if k.endswith(("-insert","-update")) or k.endswith("-eq-explicit"):
            e.check(any(x[1]=="setLong" and x[6]=="BIGINT" and x[5] in ("1798738200000","1798738260000") for x in binds),"special Handler bind missing "+k)
        if k.endswith("-eq-default"):
            need(any(x[1]=="setTimestamp" or x[1]=="setObject" for x in binds),"default Wrapper did not use expected different binding")
        if k in expected:
            need(any(x[1]=="getLong" and x[3].lower()=="epoch_ms" for x in reads),"special Handler getter absent")
            need(any(x[1]=="getObject" and x[3].lower()=="utc_dt" and x[7]=="java.time.LocalDateTime" for x in reads),"UTC datetime Handler getter absent")
    with e.connection() as cli:
        e.set_zone(cli,"+00:00");e.state(cli,"+00:00",g)
        data,_,_=cli.query("SELECT id,payload,CAST(ts AS CHAR),CAST(epoch_ms AS CHAR),CAST(utc_dt AS CHAR),CAST(UNIX_TIMESTAMP(ts) AS CHAR) FROM exp09_special WHERE id LIKE '"+p+"-%' ORDER BY id")
        wanted={p+"-"+x:(("a",1798738200) if x in ("seed","nomap") else ("b",1798738260)) for x in ("base","entity","wrapper","xml","seed","nomap")}
        seen=set()
        for row in data:
            rid,payload,ts,ms,utc_dt,epoch=row.split("\t");need(rid in wanted and rid not in seen,"MP storage extra/duplicate");seen.add(rid)
            v,n=wanted[rid];ts_expected=datetime.fromtimestamp(n,timezone.utc).strftime("%Y-%m-%d %H:%M:%S")+".000000"
            e.check(payload==v and ts==ts_expected and ms==str(n*1000) and utc_dt==ts_expected and Decimal(epoch)==n,"MP independent CLI "+rid);e.special_cli+=1
        need(seen==set(wanted),"MP storage missing")
    e.special_count+=len(expected_trace)
    if j=="Asia/Shanghai" and g=="-05:00":
        nm=nomap[p+"-nomap-read"];qd=query[p+"-eq-default"]
        e.neg("NEG10",any(t[0] in ("READ","ERROR") and t[1]=="getTimestamp" and (t[3] if t[0]=="READ" else t[2]).lower()=="epoch_ms" for t in traces[p+"-nomap-read"]) and rows[p+"-nomap-correct"][-2:]==[T,T],{"default":nm,"correct":rows[p+"-nomap-correct"]})
        e.neg("NEG11",any(t[0]=="BIND" and t[1] in ("setTimestamp","setObject") for t in traces[p+"-eq-default"]) and query[p+"-eq-explicit"]==["OK","1"],{"default":qd,"explicit":query[p+"-eq-explicit"]})

def negative(e,cmd,parse):
    with e.connection() as cli:
        cli.exec("CREATE TABLE exp09_neg(id VARCHAR(16) PRIMARY KEY,ts TIMESTAMP(6) NULL,dt DATETIME(6) NULL,num BIGINT NULL) ENGINE=InnoDB")
        cli.query("SHOW CREATE TABLE exp09_neg")
    events=parse(e.command(cmd("negative","UTC"),timeout=60)["stdout"])
    need(events[0][0]=="NEG_STATE" and events[-2][0]=="NEG_END_STATE" and events[-1]==("NEG_END",["4"]),"negative boundaries")
    st=events[0][1];check_state(e,st,"+00:00","UTC");need(st==events[-2][1] and st[0] not in e.ids,"negative physical state")
    e.ids.add(st[0]);cases_={};traces=defaultdict(list)
    for kind,v in events[1:-2]:
        if kind=="TRACE":traces[v[0]].append(v[1:]);continue
        need(kind=="NEG_CASE" and len(v)==4 and v[0] not in cases_,"negative event shape")
        cases_[v[0]]=v[1:]
    ids=("NEG03","NEG04","NEG05","NEG06");need(set(cases_)==set(ids) and set(traces)=={k+"-"+op for k in ids for op in ("W","R")},"negative keys")
    for key,t in traces.items():
        need(len([x for x in t if x[0]=="SQL"])==1 and len([x for x in t if x[0]=="EXEC"])==1,"negative SQL evidence "+key)
    with e.connection() as cli:
        e.set_zone(cli,"+00:00");e.state(cli,"+00:00","+00:00")
        lines,_,_=cli.query("SELECT id,CAST(ts AS CHAR),CAST(dt AS CHAR),CAST(num AS CHAR),CAST(UNIX_TIMESTAMP(ts) AS CHAR) FROM exp09_neg ORDER BY id")
        actual={r.split("\t")[0]:r.split("\t")[1:] for r in lines}
        need(len(lines)==4 and set(actual)==set(ids),"negative CLI keys")
        want={
          "NEG03":(["2026-12-31T17:30:00Z","2026-12-31T17:30:00Z","2026-12-31T17:30:00Z"],["2027-01-01 01:30:00.000000","NULL","NULL",Decimal(1798767000)]),
          "NEG04":(["2027-01-01T01:30:00.000000000","2027-01-01T01:30:00.000000000","2027-01-01T01:30:00Z"],["NULL","2027-01-01 01:30:00.000000","NULL","NULL"]),
          "NEG05":(["2026-12-31T17:30:00.000000000","2026-12-31T17:30:00.000000000","2026-12-31T09:30:00Z"],["NULL","2026-12-31 17:30:00.000000","NULL","NULL"]),
          "NEG06":(["1798738200","1798738200",java_time(1798738200*10**6)],["NULL","NULL","1798738200","NULL"])}
        for k in ids:
            v,stored=want[k];a=actual[k].copy()
            if k=="NEG03":a[3]=Decimal(a[3])
            e.neg(k,cases_[k]==v and a==stored,{"java":cases_[k],"cli":actual[k]})
