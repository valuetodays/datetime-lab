"""UTC wall timestamps + monotonic duration, durable phase journal."""
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import json
import time

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00","Z")

def atomic(path,value):
    path=Path(path)
    tmp=path.with_name(path.name+".tmp")
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    tmp.replace(path)

def append(path,value):
    with Path(path).open("a",encoding="utf-8") as f:
        f.write(json.dumps(value,ensure_ascii=False,separators=(",",":"))+"\n")
        f.flush()

class Timing:
    def __init__(self,out,mode,redact=lambda s:s):
        self.out=Path(out)
        self.mode=mode
        self.redact=redact
        self.start=time.monotonic_ns()
        self.started=utc()
        self.stages=[]
        self.active=[]
        self.status="RUNNING"
        self.save()

    def message(self,text):
        line=f"[{utc()}] {self.redact(text)}"
        print(line,flush=True)
        with (self.out/"console.log").open("a",encoding="utf-8") as f:
            f.write(line+"\n")

    def snapshot(self):
        elapsed=time.monotonic_ns()-self.start if self.status=="RUNNING" else self.duration
        return dict(mode=self.mode,startedAtUtc=self.started,
                    finishedAtUtc=None if self.status=="RUNNING" else self.finished,
                    durationNs=elapsed,durationSeconds=elapsed/1e9,status=self.status,stages=self.stages)

    def save(self):
        atomic(self.out/"timing.json",self.snapshot())

    @contextmanager
    def stage(self,name,**fields):
        start=time.monotonic_ns()
        record=dict(name=name,startedAtUtc=utc(),finishedAtUtc=None,durationNs=None,status="RUNNING",**fields)
        self.stages.append(record)
        self.active.append(name)
        self.save()
        append(self.out/"timing-events.jsonl",record)
        self.message("START "+name)
        try:
            yield record
        except BaseException as e:
            record["status"]="INTERRUPTED" if isinstance(e,KeyboardInterrupt) else "FAIL"
            record["error"]=self.redact(repr(e))
            raise
        else:
            record["status"]="SUCCESS"
        finally:
            record.update(finishedAtUtc=utc(),durationNs=time.monotonic_ns()-start)
            record["durationSeconds"]=record["durationNs"]/1e9
            self.active.pop()
            self.save()
            append(self.out/"timing-events.jsonl",record)
            self.message(f"{record['status']} {name} {record['durationSeconds']:.3f}s")

    def finish_core(self,status):
        self.status=status
        self.finished=utc()
        self.duration=time.monotonic_ns()-self.start
        self.save()
        return self.snapshot()
