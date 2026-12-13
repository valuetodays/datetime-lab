"""Full positive matrix (not formal EXP-11 acceptance). Independent database grouping path B."""
from collections import defaultdict
from hashlib import sha256
from model import JVM,GLOBALS,CONTRACTS,DST_EVENTS,from_us,instant,micros,ZoneInfo
from engine import Engine,ROOT,MAIN,CP,INPUT,wire,observed_row,full_select,quote,field
from evidence import sql,verify_batch
from grouping import compare_conversion,report
from specials import app_wire,verify_special,MAIN as SPECIAL_MAIN
from negatives import run_negatives
from engine import physical_row
from core import need

BATCH=24

def cli_batch(r,items,offset):
    """Two actual UNION ALL statements per batch. Every COUNT is executed in MySQL."""
    id_parts=[];count_parts=[]
    for key,(q,s,pattern) in items:
        a,b=q["start"],q["end"]
        if q["field"]!="settlement":
            a,b=(field(s,micros(instant(t)),offset) for t in (a,b))
        params=[quote(pattern),quote(a),quote(b),quote(q["zoneFilter"])]
        id_parts.append(sql(q,s,"ids",params).removesuffix(" ORDER BY order_id").replace("SELECT order_id","SELECT "+quote(key)+" AS query_key, order_id",1))
        count_parts.append(sql(q,s,"count",params).replace("SELECT COUNT(*)","SELECT "+quote(key)+" AS query_key, COUNT(*)",1))
    rows,_,_=r.query(" UNION ALL ".join(id_parts))
    counts,_,_=r.query(" UNION ALL ".join(count_parts))
    keys={k for k,_ in items}
    members=defaultdict(list);ns={}
    for line in rows:
        k,oid=line.split("\t")
        need(k in keys,"CLI extra member query key")
        members[k].append(oid)
    for line in counts:
        k,n=line.split("\t")
        need(k in keys and k not in ns,"CLI missing/duplicate/extra count")
        ns[k]=int(n)
    need(set(ns)==keys,"CLI count coverage")
    return {k:(members[k],ns[k]) for k in keys}

def check_partitions(data,actual,check,role):
    for q in data["queries"]:
        if not q.get("buckets"):continue
        parent,childs=actual[q["key"]],[actual[k] for k in q["buckets"]]
        ids=sorted(i for values,n in childs for i in values)
        check(ids==list(parent[0]) and len(ids)==len(set(ids)) and sum(n for _,n in childs)==parent[1],
              "actual partition "+role+"/"+q["key"])

class Matrix(Engine):
    jvm_axes=JVM
    global_axes=GLOBALS
    def __init__(self,*args):
        super().__init__(*args)
        self.groups_seen=set()
        self.equal={}
        self.consistency=True
        self.identity_groups=set()
        self.same_wrong=[]
    def set_environment(self,g):
        with self.connection() as r:
            self.identify(r)
            self.set_global(r,g)
            self.state(r,global_=g)
        self.global_=g
    def probe_named(self):
        # m01 already loads named-zone tables; never modify them silently.
        with self.connection() as r:
            self.identify(r);self.set_zone(r,"+00:00");self.state(r,"+00:00",self.global_)
            names,_,_=r.query("SELECT Name FROM mysql.time_zone_name WHERE Name IN ("+",".join(map(quote,JVM))+") ORDER BY Name")
            need(sorted(names)==sorted(JVM),"B prerequisite: named zone table unavailable")
            # Fingerprint the actual transition rules and source zoneinfo for these five zones.
            rules,_,_=r.query("SELECT n.Name,t.Transition_time,t.Transition_type_id,ty.Offset,ty.Is_DST,ty.Abbreviation FROM mysql.time_zone_name n JOIN mysql.time_zone_transition t ON n.Time_zone_id=t.Time_zone_id JOIN mysql.time_zone_transition_type ty ON ty.Time_zone_id=t.Time_zone_id AND ty.Transition_type_id=t.Transition_type_id WHERE n.Name IN ("+",".join(map(quote,JVM))+") ORDER BY n.Name,t.Transition_time")
            need(bool(rules),"B prerequisite: missing transition rules")
            self.command(self.docker_exec("sha256sum",*["/usr/share/zoneinfo/"+z for z in JVM]))
            probes=["2026-01-01T12:00:00Z","2026-07-01T12:00:00Z","2026-12-31T17:30:00Z"]
            for z in JVM:
                for t in probes+[x[1] for x in DST_EVENTS.get(z,())]:
                    v=instant(t);u=v.strftime("%Y-%m-%d %H:%M:%S.%f")
                    local=v.astimezone(ZoneInfo(z))
                    actual,_=r.row("SELECT DATE_FORMAT(CONVERT_TZ("+quote(u)+",'+00:00',"+quote(z)+"),'%Y-%m-%dT%H:%i:%s.%f'),TIMESTAMPDIFF(SECOND,"+quote(u)+",CONVERT_TZ("+quote(u)+",'+00:00',"+quote(z)+"))")
                    expected=[local.replace(tzinfo=None).isoformat(timespec="microseconds"),str(int(local.utcoffset().total_seconds()))]
                    need(actual==expected,"B prerequisite: zone rule differs "+z+"/"+t)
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
                    self.check(sorted(actual)==sorted(want),self.group+" "+role+" full seed "+s)
                if query:
                    items=list(requests.items())
                    for i in range(0,len(items),BATCH):
                        batch=items[i:i+BATCH]
                        observed=cli_batch(r,batch,offset)
                        for key,(q,s,pattern) in batch:
                            ids,n=observed[key];p=pattern[:-1]
                            self.check(all(x.startswith(p) for x in ids),role+" scope "+key)
                            ids=sorted(x[len(p):] if x.startswith(p) else x for x in ids)
                            self.check(ids==q["members"] and n==q["count"] and n==len(ids),self.group+" "+role+" members/count "+key)
                            out[key,role]=(ids,n)
                r.exec("ROLLBACK")
        return out
    def grouping(self,requests):
        out={};conversions=set()
        by={q["key"]:q for q in self.data["queries"]}
        with self.connection() as r:
            self.identify(r);self.set_zone(r,"+00:00");self.state(r,"+00:00",self.global_)
            r.exec("START TRANSACTION READ ONLY")
            for key,(q,s,pattern) in requests.items():
                if not q.get("report"):continue
                tag=(s,q["dataset"],q["field"],q["zone"],q["zoneFilter"])
                if tag not in conversions:
                    compare_conversion(r,s,q,pattern,self.data["seeds"][q["dataset"]],self.check)
                    conversions.add(tag)
                out[key]=report(r,s,q,pattern,by,self.check)
            r.exec("ROLLBACK")
        need(len(out)==3*self.data["counts"]["logicalReportsB"],"B report coverage")
        return out
    def negative_controls(self,jvm):
        with self.connection() as r:
            self.identify(r);self.set_zone(r,"+00:00");self.state(r,"+00:00",self.global_)
            r.exec("START TRANSACTION READ ONLY")
            observed=run_negatives(r,self.data,self.run_id,self.group,jvm,self.check)
            r.exec("ROLLBACK")
            self.same_wrong.extend(observed)
            # Invalid business date exists only in a separately named rolled-back transaction.
            r.exec("START TRANSACTION")
            for s in CONTRACTS:
                x=self.data["seeds"]["SAMECOUNT"][0]
                row=physical_row(self.run_id,s,"NEGDATE",x,0,self.group)
                row[4]="2026-12-31"
                r.exec("INSERT INTO exp11_order_"+s+"(order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone) VALUES ("+",".join(quote(v) for v in row)+")")
                actual,_=r.row("SELECT settlement_date,business_time_zone FROM exp11_order_"+s+" WHERE order_id="+quote(row[0]))
                self.check(actual==["2026-12-31","Asia/Shanghai"] and actual[0]!=x["settlement"],"NEG16 actual invalid settlement "+s)
            r.exec("ROLLBACK")
            for s in CONTRACTS:
                row=physical_row(self.run_id,s,"NEGDATE",self.data["seeds"]["SAMECOUNT"][0],0,self.group)
                actual,_=r.row("SELECT COUNT(*) FROM exp11_order_"+s+" WHERE order_id="+quote(row[0]))
                self.check(actual==["0"],"NEG16 rollback "+s)
    def clear_group(self):
        # These are only the run-owned, newly created experiment tables.
        with self.connection() as r:
            self.identify(r);self.set_zone(r,"+00:00");self.state(r,"+00:00",self.global_)
            r.exec("START TRANSACTION")
            for s in CONTRACTS:
                r.exec("DELETE FROM exp11_order_"+s+" WHERE order_id LIKE "+quote(self.run_id+"-"+self.group+"-%"))
                n,_=r.row("SELECT COUNT(*) FROM exp11_order_"+s)
                need(n==["0"],"unexpected leftover row; do not delete it")
            r.exec("COMMIT")
    def remember(self,key,role,value):
        # Compare actual canonical values; use digest to bound retained memory, not as an expected-value oracle.
        import json
        sig=sha256(json.dumps(value,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
        tag=key,role
        if tag not in self.equal:self.equal[tag]=[sig,0]
        x=self.equal[tag];x[1]+=1
        if x[0]!=sig:self.consistency=False
    def execute(self):
        self.start_lab();self.probe_named()
        for ji,jvm in enumerate(self.jvm_axes):
            for gi,g in enumerate(self.global_axes):
                self.group=f"j{ji}g{gi}"
                need(self.group not in self.groups_seen,"duplicate group")
                self.groups_seen.add(self.group)
                if self.live:print("EXP-11 environment",self.group,jvm,g,"seed",flush=True)
                self.set_environment(g);self.seed()
                special_payload=app_wire(self.data,self.run_id,self.group)
                special_path=INPUT.replace("slice",self.group+"-app")
                special_archive=self.archive/(self.group+"-app.tsv")
                if self.live:
                    (ROOT/special_path).write_bytes(special_payload);special_archive.write_bytes(special_payload)
                else:need(special_archive.read_bytes()==special_payload,"APP wire drift "+self.group)
                if self.live:print("EXP-11",self.group,"application writes, full reads and precision",flush=True)
                special_event=self.command(["java","-Duser.timezone="+jvm,"-cp",CP,SPECIAL_MAIN,special_path,self.run_id+"-"+self.group+"-"],timeout=1800)
                special_ids,signatures,special_issues=verify_special(special_event["stdout"],self.data,self.run_id,self.group,jvm,g,self.uuid,self.external_ids|self.identity_groups)
                self.identity_groups.update(special_ids)
                self.issues.extend(self.group+" "+x for x in special_issues)
                for key,signature in signatures.items():self.remember(key.split("/",1)[1],"PREC",signature)
                payload,requests=wire(self.run_id,self.data,self.group)
                path=INPUT.replace("slice",self.group);archived=self.archive/(self.group+".tsv")
                if self.live:
                    (ROOT/path).write_bytes(payload);archived.write_bytes(payload)
                else:need(archived.read_bytes()==payload,"wire drift "+self.group)
                if self.live:print("EXP-11",self.group,"independent CLI queries",flush=True)
                cli=self.observe(requests)
                if self.live:print("EXP-11",self.group,"Java mapper and JDBC queries",flush=True)
                event=self.command(["java","-Duser.timezone="+jvm,"-cp",CP,MAIN,path],timeout=1800)
                values,issues=verify_batch(event["stdout"],requests,jvm,g,self.uuid,self.external_ids | self.identity_groups)
                # IDs are extracted from real STATE events, and must not be reused by later groups.
                from evidence import parse
                ids={v[1] for k,v in parse(event["stdout"]) if k=="STATE"}
                need(len(ids)==2 and not (ids & self.identity_groups),"JVM reader identity reuse")
                self.identity_groups.update(ids)
                self.issues.extend(self.group+" "+x for x in issues)
                if self.live:print("EXP-11",self.group,"MySQL grouping",flush=True)
                grouped=self.grouping(requests)
                for key,roles in values.items():
                    q,s,_=requests[key]
                    for role,(_,m,n) in roles.items():self.remember(q["key"],role,(m,n))
                    for role in ("CLI0","CLI8"):
                        self.remember(q["key"],role,cli[key,role])
                    a=(roles["A"][1],roles["A"][2])
                    self.check(all(a==(m,n) for _,m,n in roles.values()) and all(a==cli[key,r] for r in ("CLI0","CLI8")),
                               self.group+" reader equality "+key)
                    if key in grouped:
                        value=grouped[key]
                        self.check(a==(list(value[2]),value[3]),self.group+" A/B equality "+key)
                        self.remember(q["key"],"B",value)
                for s in CONTRACTS:
                    for role in ("A","J","CLI0","CLI8"):
                        observed={}
                        for q in self.data["queries"]:
                            key=s+"/"+q["key"]
                            if role in ("A","J"):
                                _,m,n=values[key][role]
                            else:m,n=cli[key,role]
                            observed[q["key"]]=(m,n)
                        check_partitions(self.data,observed,self.check,self.group+"/"+s+"/"+role)
                if self.live:print("EXP-11",self.group,"negative controls and final observation",flush=True)
                self.negative_controls(jvm)
                self.observe(requests,query=False)
                # Never clear a group with known evidence/semantic failure. Retain its actual rows for diagnosis.
                if self.live and (self.issues or not self.consistency):
                    return {"coverage":False,"correctness":False if self.issues else None,"consistency":False if not self.consistency else None,
                            "counts":dict(self.data["counts"],completedEnvironments=len(self.groups_seen)),"issues":self.issues+["failed group retained "+self.group]}
                self.clear_group()
        self.set_environment("SYSTEM")
        groups=len(self.jvm_axes)*len(self.global_axes)
        combos=groups*len(CONTRACTS)
        need(len(self.groups_seen)==groups,"environment coverage")
        n=self.data["counts"]
        need(len(self.same_wrong)==combos,"NEG14 physical coverage")
        wrong_values={(ids,count) for _,ids,count in self.same_wrong}
        need(wrong_values=={(("B","C","D"),3)},"NEG14 consistency and wrong members")
        need(len(self.equal)==4*n["logicalQueries"]+n["logicalReportsB"]+9 and all(x[1]==combos for x in self.equal.values()),"actual equivalence coverage")
        return {"coverage":True,"correctness":not self.issues,"consistency":self.consistency,
                "counts":dict(n,executedEnvironments=groups,executedStorageCombinations=combos,negativeSameWrong=combos),"negativeSameWrong":{"correctness":False,"consistency":True},"issues":self.issues}

class Pilot(Matrix):
    """One full logical corpus, UTC JVM/+00 global; never a 45-combination candidate."""
    jvm_axes=JVM[:1]
    global_axes=GLOBALS[:1]
