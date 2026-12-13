#!/usr/bin/env python3
"""EXP-11 targeted closure. Original frozen candidate and its sources are not modified."""
import sys
sys.dont_write_bytecode=True
import argparse,json,os,shutil,subprocess,traceback,uuid
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter,defaultdict
from run import (ROOT,BASELINE,Live,StreamingReplay,APP_PASSWORD,redact,build,selftest,
                 snapshot,old,read,write,digest,seal,hashes,cleanup,load_spec,need)
from model import CONTRACTS,instant,micros,at,members,tz_evidence
from engine import Engine,CP,prefix,quote
from matrix import Matrix
from evidence import parse,SQL_MODE
from grouping import local_expression
from negatives import actual

HERE=Path(__file__).resolve().parent
MANIFEST=HERE/"closure-manifest.json"
MANIFEST_BLOB="5a515d8da02bf04989950f39e37f2fbf7124b06b"
MAIN="io.github.valuetodays.datetime.orderquery.QueryClosureMain"

def load():
    blob=subprocess.check_output(["git","hash-object",str(MANIFEST)],cwd=ROOT,text=True).strip()
    need(blob==MANIFEST_BLOB,"frozen closure manifest mismatch")
    m=read(MANIFEST)
    seeds={}
    for c in m["rangeCases"]+m["foldCases"]+[m["adjacent"]]:
        seeds[c["dataset"]]=[at(x["id"],c["zone"],instant(x["instant"]),"paid") for x in c["paid"]]
    for c in m["rangeCases"]:
        rows=seeds[c["dataset"]]
        for bounds,ids in (("correctBounds","correctMembers"),("wrongBounds","wrongMembers")):
            need(members(rows,"paid",*(micros(instant(t)) for t in c[bounds]))==c[ids],"literal expectation "+c["dataset"])
        need(c["correctMembers"]!=c["wrongMembers"],"indistinguishable negative")
    a=m["adjacent"];rows=seeds[a["dataset"]];lo,hi,nxt=(micros(instant(a[k])) for k in ("start","end","nextEnd"))
    need(members(rows,"paid",lo,hi)==a["correct"] and members(rows,"paid",lo,hi+1)==a["inclusive"] and
         members(rows,"paid",hi,nxt)==a["next"] and sorted(set(a["inclusive"])&set(a["next"]))==a["overlap"],"adjacent expectation")
    from zoneinfo import ZoneInfo
    for c in m["foldCases"]:
        dates=[instant(x["instant"]).astimezone(ZoneInfo(c["zone"])) for x in c["paid"]]
        need(all(x.replace(tzinfo=None).isoformat(timespec="microseconds")==c["local"] for x in dates) and
             len({x.utcoffset() for x in dates})==2 and (instant(c["paid"][1]["instant"])-instant(c["paid"][0]["instant"])).total_seconds()==3600,
             "fold expectation")
        need(sorted(x["id"] for x in c["paid"])==c["correctMembers"] and c["wrongMembers"]==[min(c["correctMembers"])],"fold retained ID")
    need(sum(map(len,seeds.values()))==m["counts"]["logicalSeeds"],"seed count")
    return m,{"seeds":seeds}

class Closure(Matrix):
    def __init__(self,d,archive,live,run_id,m,data):
        super().__init__(d,load_spec(),read(BASELINE),archive,live,run_id,data)
        self.m=m
        self.rows=[]
        self.counts=Counter()
    def verify_guard(self,stdout,pattern,g):
        events=list(parse(stdout,include_reads=True)); states={}
        for k,v in events:
            if k=="STATE":
                need(v[0] not in states,"duplicate guard state")
                states[v[0]]=v
        need(set(states)=={"CLOSURE0","CLOSURE_BAD","CLOSURE1"},"guard state coverage")
        ids={v[1] for v in states.values()};need(len(ids)==1 and not ids&(self.external_ids|self.identity_groups),"guard connection identity")
        self.identity_groups.update(ids);cid=next(iter(ids))
        for role,v in states.items():
            need(len(v)==17 and v[2]==self.uuid and v[3]==g and v[4]==("-05:00" if role=="CLOSURE_BAD" else "+00:00") and
                 v[5]=="UTC" and set(v[6].split(","))==SQL_MODE and v[7:12]==["lab_exp11@%","UTC","UTC","true","true"] and
                 "26.10.0" in v[12] and v[13:]==["8.4.11","false","true","false"],"guard actual state "+role)
        need([v for k,v in events if k=="PROTECT"]==[[cid,"REFUSED"]] and [v for k,v in events if k=="CLOSURE_END"]==[[cid,"OK"]],"guard result")
        need(not any(k=="TRACE" and v[0]=="CLOSURE_REJECT" for k,v in events),"guard rejection issued business SQL")
        spec=next(x for x in self.m["rangeCases"] if x["dataset"]=="NEG09")
        expected_keys=["NEG09-normal","NEG09-wrong","NEG09-restored"]
        for key in expected_keys:
            wanted=spec["wrongMembers"] if key.endswith("wrong") else spec["correctMembers"]
            rng=[v[1:] for k,v in events if k=="PREC_RANGE" and v[0]==key]
            need(len(rng)==1 and [micros(instant(x)) for x in rng[0]]==[micros(instant(x)) for x in spec["correctBounds"]],"guard requested range")
            members_=[v[1] for k,v in events if k=="PREC_MEMBER" and v[0]==key]
            physical=[pattern[:-1]+x for x in wanted]
            counts=[v[1:] for k,v in events if k=="PREC_COUNT" and v[0]==key]
            need(members_==physical and counts==[[str(len(wanted)),str(len(wanted))]],"guard actual members "+key)
            trace=[v[1:] for k,v in events if k=="TRACE" and v[0]==key]
            maps=[v for v in trace if v[0]=="MAP"];sqls=[v for v in trace if v[0]=="SQL"];binds=[v for v in trace if v[0]=="BIND"];execs=[v for v in trace if v[0]=="EXEC"]
            need(len(maps)==len(sqls)==len(execs)==2 and len(binds)==6,"guard trace coverage")
            for i,op in enumerate(("ids","count")):
                sql="SELECT "+("order_id" if op=="ids" else "COUNT(*)")+" FROM exp11_order_ts WHERE order_id LIKE ? AND paid_at >= ? AND paid_at < ?"+(" ORDER BY order_id" if op=="ids" else "")
                compact=lambda x:"".join(x.split())
                need(maps[i][1].endswith("."+op+"TsPaid") and compact(maps[i][2])==compact(sql)==compact(sqls[i][1]) and
                     "Handlers$TimestampInstant" in maps[i][3] and execs[i][-1]=="-","guard mapping and execution")
                b=binds[3*i:3*i+3]
                need(b[0][1]=="setString" and b[0][5]==pattern,"guard scope bind")
                for j in (1,2):
                    need(b[j][1]=="setTimestamp" and b[j][4]=="java.sql.Timestamp" and b[j][6]=="TIMESTAMP" and
                         micros(instant(b[j][5]))==micros(instant(spec["correctBounds"][j-1])),"guard endpoint bind")
            reads=[v for v in trace if v[0]=="READ"]
            need(sorted(v[5] for v in reads if v[1]=="getString")==physical and
                 [v[5] for v in reads if v[1]=="getLong"]==[str(len(wanted))],"guard actual ResultSet")
            self.rows.append({"group":self.group,"case":key,"ids":wanted,"count":len(wanted)})
        self.counts["tsGuardComparisons"]+=1

    def execute(self):
        self.start_lab();self.probe_named()
        for env in self.m["environments"]:
            self.group=env["key"];g=env["global"];jvm=env["jvm"]
            if self.live:print("EXP-11 closure",self.group,jvm,g,flush=True)
            self.set_environment(g);self.seed()
            Engine.observe(self,{},query=False)
            need(not self.issues,"closure physical pre-state")
            self.counts["physicalSeeds"]+=3*sum(map(len,self.data["seeds"].values()))
            with self.connection() as r:
                self.identify(r);self.set_zone(r,"+00:00");self.state(r,"+00:00",g)
                r.exec("START TRANSACTION READ ONLY")
                for c in self.m["rangeCases"]:
                    for s in CONTRACTS:
                        if c["storage"] not in ("all",s):continue
                        pat=prefix(self.run_id,s,c["dataset"],self.group)+"%"
                        observed={}
                        for name,key in (("correct","correctBounds"),("wrong","wrongBounds")):
                            ids,n=actual(r,s,pat,"paid",*(micros(instant(t)) for t in c[key]))
                            want=c[name+"Members"]
                            need(ids==want and n==len(want),"closure actual "+c["dataset"]+"/"+s+"/"+name)
                            observed[name]=[ids,n]
                        self.rows.append({"group":self.group,"case":c["dataset"],"storage":s,**observed})
                        self.counts["rangeComparisons"]+=1
                for c in self.m["foldCases"]:
                    for s in CONTRACTS:
                        p=prefix(self.run_id,s,c["dataset"],self.group)
                        expr=local_expression(s,"paid",c["zone"])
                        cond=" FROM exp11_order_"+s+" WHERE order_id LIKE "+quote(p+"%")
                        normal,_,_=r.query("SELECT order_id,DATE_FORMAT("+expr+",'%Y-%m-%dT%H:%i:%s.%f')"+cond+" ORDER BY order_id")
                        wrong,_,_=r.query("SELECT MIN(order_id),COUNT(*)"+cond+" GROUP BY "+expr+" ORDER BY MIN(order_id)")
                        n,_=r.row("SELECT COUNT(*),COUNT(DISTINCT "+expr+")"+cond)
                        need(normal==[p+i+"\t"+c["local"] for i in c["correctMembers"]] and wrong==[p+c["wrongMembers"][0]+"\t2"] and n==["2","1"],"closure fold retained ID")
                        self.rows.append({"group":self.group,"case":c["dataset"],"storage":s,"correct":normal,"wrong":wrong,"counts":n})
                        self.counts["foldComparisons"]+=1
                c=self.m["adjacent"];a,b,e=(micros(instant(c[k])) for k in ("start","end","nextEnd"))
                for s in CONTRACTS:
                    pat=prefix(self.run_id,s,c["dataset"],self.group)+"%"
                    first,n=actual(r,s,pat,"paid",a,b);wrong,w=actual(r,s,pat,"paid",a,b,"<=");nxt,z=actual(r,s,pat,"paid",b,e)
                    overlap=sorted(set(wrong)&set(nxt))
                    need((first,wrong,nxt,overlap)==(c["correct"],c["inclusive"],c["next"],c["overlap"]) and
                         (n,w,z)==(len(first),len(wrong),len(nxt)),"closure adjacent double count")
                    self.rows.append({"group":self.group,"case":"NEG03","storage":s,"correct":first,"inclusive":wrong,"next":nxt,"overlap":overlap})
                    self.counts["adjacentComparisons"]+=1
                r.exec("ROLLBACK")
            pattern=prefix(self.run_id,"ts","NEG09",self.group)+"%"
            ev=self.command(["java","-Duser.timezone="+jvm,"-cp",CP,MAIN,pattern],timeout=180)
            self.verify_guard(ev["stdout"],pattern,g)
            Engine.observe(self,{},query=False)
            need(not self.issues,"closure physical post-state")
            self.clear_group()
            self.counts["environments"]+=1;self.counts["storageCombinations"]+=3
        self.set_environment("SYSTEM")
        expected={k:v for k,v in self.m["counts"].items() if k not in ("logicalSeeds","additionalMutations")}
        need(dict(self.counts)==expected,"closure actual counts")
        return {"coverage":True,"correctness":True,"evidenceValid":True,"counts":dict(self.counts),"results":self.rows,"formalAcceptance":False}

def verify(archive):
    need(hashes(archive)==read(archive/"evidence-hashes.json"),"closure evidence hash")
    meta=read(archive/"run.json")
    need(meta["scope"]=="exp11-closure" and meta["execution"]=="COMPLETE","closure execution incomplete")
    need(old.comparable(meta["before"])==old.comparable(meta["after"])==old.comparable(snapshot()),"closure input mismatch")
    need((archive/"manifest.json").read_bytes()==MANIFEST.read_bytes() and digest(MANIFEST)==meta["manifestSha256"],"closure manifest")
    need(read(archive/"python-tz.json")==tz_evidence() and digest(archive/"environment-baseline.json")==digest(BASELINE),"closure baseline")
    need((archive/"selftest.log").read_text().rstrip().endswith("OK") and meta["selftests"]==32,"closure selftests")
    m,data=load();d=StreamingReplay(archive/"transcript.jsonl")
    try:
        build(d,archive,False)
        r=Closure(d,archive,False,meta["runId"],m,data).execute()
        d.finish()
        return r
    finally:
        if not d.stream.closed:d.stream.close()

def run():
    need(sys.platform.startswith("linux") and sys.version_info[:3]==(3,12,3) and
         not os.environ.get("DOCKER_HOST") and not os.environ.get("DOCKER_CONTEXT"),"fixed VM/local Docker")
    m,data=load()
    ident=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    archive=ROOT/"local-reports/EXP-11"/ident;archive.mkdir(parents=True,exist_ok=False)
    meta={"experiment":"EXP-11","scope":"exp11-closure","runId":ident,"execution":"INCOMPLETE",
          "manifestSha256":digest(MANIFEST),"startedUtc":datetime.now(timezone.utc).isoformat(),"formalAcceptance":False}
    d=None;actual_result=None
    try:
        meta["before"]=snapshot()
        shutil.copyfile(MANIFEST,archive/"manifest.json");shutil.copyfile(BASELINE,archive/"environment-baseline.json")
        write(archive/"python-tz.json",tz_evidence());meta["selftests"]=selftest(archive/"selftest.log")
        d=Live(archive/"transcript.jsonl");os.environ["EXP10_PASSWORD"]=APP_PASSWORD
        build(d,archive,True);actual_result=Closure(d,archive,True,ident,m,data).execute()
        d.finish();meta["after"]=snapshot()
        need(old.comparable(meta["before"])==old.comparable(meta["after"]),"closure input drift")
        meta["execution"]="COMPLETE"
    except Exception as e:
        meta["error"]=redact(str(e));(archive/"execution-error.txt").write_text(redact(traceback.format_exc()))
        if d and not d.log.closed:d.finish()
    finally:os.environ.pop("EXP10_PASSWORD",None)
    meta["endedUtc"]=datetime.now(timezone.utc).isoformat();write(archive/"run.json",meta);seal(archive)
    try:
        r=verify(archive);need(r==actual_result,"closure live/replay difference");r["status"]="CLOSURE_PASS"
    except Exception as e:
        r={"status":"FAIL","error":redact(str(e)),"formalAcceptance":False}
    cleanup_path=archive.with_name(ident+"-cleanup.json")
    if r["status"]=="CLOSURE_PASS":
        ok=cleanup(d.owned,cleanup_path);r["cleanup"]="OK" if ok else "FAILED"
        if not ok:r["status"]="FAIL"
    else:
        write(cleanup_path,{"rc":None,"status":"NOT_ATTEMPTED","owned":d.owned if d else {},"reason":"failed closure, resources retained"})
        r["cleanup"]="NOT_ATTEMPTED"
    shutil.copyfile(cleanup_path,archive/"cleanup.json");seal(archive);write(archive/"validation.json",r)
    z=Path(shutil.make_archive(str(archive),"zip",root_dir=archive))
    print(f"{r['status']} archive: {z}\nSHA-256: {digest(z)}\nCleanup: {r['cleanup']}\nCleanup JSON: {cleanup_path}",flush=True)
    return 0 if r["status"]=="CLOSURE_PASS" else 1

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify",type=Path)
    a=p.parse_args()
    if a.verify:
        result=verify(a.verify.resolve())
        need(read(a.verify/"cleanup.json")["rc"]==0,"closure cleanup")
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    return run()
if __name__=="__main__":raise SystemExit(main())
