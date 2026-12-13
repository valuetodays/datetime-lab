"""Live mysql CLI transport and strict, read-only transcript replay."""
from contextlib import contextmanager
from pathlib import Path
from queue import Queue, Empty
import json
import os
import re
import subprocess
import threading
import time

from core import LabError, ROOT, need

ROOT_PASSWORD = "lab-root-test-only"
APP_PASSWORD = "lab-app-test-only"
ERROR = re.compile(r"^ERROR (\d+) \(([A-Z0-9]+)\)(?: at line \d+)?:")
MARKER = "__EXP06_END__:"


def redact(value):
    return value.replace(ROOT_PASSWORD, "<test-password>").replace(APP_PASSWORD, "<test-password>")


def safe_args(args):
    return [redact(arg) for arg in args]


def client_args(instance, user):
    password = ROOT_PASSWORD if user == "root" else APP_PASSWORD
    return ["docker", "exec", "-i", "-e", "MYSQL_PWD=" + password, "datetime-lab-" + instance,
            "sh", "-c", 'exec "$@" 2>&1', "sh", "mysql", "--no-defaults", "--no-login-paths", "--protocol=socket", "--connect-timeout=5",
            "--batch", "--raw", "--skip-column-names", "--unbuffered", "--force",
            "--skip-reconnect", "-u", user, "datetime_lab"]


class Live:
    def __init__(self, path):
        self.log = path.open("x", encoding="utf-8")
        self.clients = {}
        self.created = set()
        self.owned = {}

    def record(self, event):
        self.log.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")
        self.log.flush()
        return event

    def command(self, args, timeout=90):
        start = time.time()
        p = subprocess.run(args, cwd=ROOT, text=True, encoding="utf-8", errors="strict",
                           capture_output=True, timeout=timeout)
        return self.record({"op": "command", "args": safe_args(args), "before": start,
                            "after": time.time(), "rc": p.returncode,
                            "stdout": redact(p.stdout), "stderr": redact(p.stderr)})

    def pause(self):
        time.sleep(1)

    def open(self, name, args):
        need(name not in self.clients, f"duplicate client {name}")
        p = subprocess.Popen(args, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="strict",
                             bufsize=1)
        q = Queue()

        def read():
            try:
                for line in p.stdout:
                    q.put(line)
            except Exception as exc:
                q.put(exc)
            finally:
                q.put(None)

        threading.Thread(target=read, daemon=True).start()
        self.clients[name] = p, q
        self.record({"op": "open", "name": name, "args": safe_args(args)})

    def sql(self, name, sql, seq):
        p, q = self.clients[name]
        prefix = f"{MARKER}{seq}:"
        start = time.time()
        raw = []
        p.stdin.write(sql.rstrip("; \n") + ";\n")
        p.stdin.write(f"SELECT CONCAT('{prefix}', CONNECTION_ID());\n")
        p.stdin.flush()
        try:
            deadline = time.monotonic() + 30
            while True:
                line = q.get(timeout=max(0.001, deadline - time.monotonic()))
                if isinstance(line, Exception):
                    raise LabError(f"client read failure: {line}")
                need(line is not None, f"{name}: mysql exited before marker")
                raw.append(redact(line))
                if line.startswith(prefix):
                    break
        except Exception:
            self.record({"op": "incomplete-sql", "name": name, "sql": redact(sql),
                         "seq": seq, "raw": "".join(raw)})
            raise
        return self.record({"op": "sql", "name": name, "sql": redact(sql), "seq": seq,
                            "raw": "".join(raw), "before": start, "after": time.time()})

    def close(self, name):
        p, q = self.clients.pop(name)
        p.stdin.close()
        rc = p.wait(timeout=10)
        tail = []
        while True:
            line = q.get(timeout=10)
            if line is None:
                break
            if isinstance(line, Exception):
                raise LabError(f"client tail read failure: {line}")
            tail.append(redact(line))
        self.record({"op": "close", "name": name, "rc": rc, "raw": "".join(tail)})
        need(rc == 0 and not "".join(tail).strip(), f"{name}: unexpected client exit/tail")

    def finish(self):
        for p, _ in self.clients.values():
            if p.poll() is None:
                p.kill()
                p.wait()
        self.clients.clear()
        self.log.close()


class Replay:
    def __init__(self, path):
        self.events = iter(json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
        self.clients = set()
        self.created = set()
        self.owned = {}

    def take(self, op, **expected):
        event = next(self.events, None)
        need(isinstance(event, dict) and event.get("op") == op, f"transcript: expected {op}")
        for key, value in expected.items():
            need(event.get(key) == value, f"transcript {op}/{key} mismatch")
        return event

    def command(self, args, timeout=90):
        return self.take("command", args=safe_args(args))

    def pause(self):
        pass

    def open(self, name, args):
        need(name not in self.clients, "duplicate replay client")
        self.take("open", name=name, args=safe_args(args))
        self.clients.add(name)

    def sql(self, name, sql, seq):
        need(name in self.clients, "SQL without open client")
        return self.take("sql", name=name, sql=redact(sql), seq=seq)

    def close(self, name):
        self.clients.remove(name)
        event = self.take("close", name=name, rc=0)
        need(isinstance(event["raw"], str) and not event["raw"].strip(), "unexpected close output")

    def finish(self):
        need(not self.clients, "unclosed replay connections")
        need(next(self.events, None) is None, "unexpected trailing transcript event")


def decode_sql(event, seq):
    lines = event["raw"].splitlines()
    need(lines, "missing SQL marker")
    marker = re.fullmatch(re.escape(MARKER) + str(seq) + r":([0-9]+)", lines.pop())
    need(marker is not None, "invalid or missing SQL completion marker")
    errors, data = [], []
    for line in lines:
        match = ERROR.match(line)
        if match:
            errors.append((int(match.group(1)), match.group(2)))
        else:
            need(not line.startswith(MARKER), "unexpected nested marker")
            data.append(line)
    return int(marker.group(1)), errors, data


class Session:
    def __init__(self, driver, name, instance, user):
        self.driver, self.name, self.user = driver, name, user
        self.seq, self.id = 0, None
        driver.open(name, client_args(instance, user))

    def query(self, sql, error=None, allowed_error=None):
        self.seq += 1
        event = self.driver.sql(self.name, sql, self.seq)
        need(type(event["before"]) in (int, float) and type(event["after"]) in (int, float)
             and event["before"] <= event["after"], "invalid SQL clock bracket")
        cid, errors, data = decode_sql(event, self.seq)
        need(self.id is None or cid == self.id, f"{self.name}: physical connection changed")
        self.id = cid
        if error is not None:
            need(errors == [error] and not data, f"{self.name}: expected {error}, actual {errors}/{data}")
        elif allowed_error is not None:
            need(errors in ([], [allowed_error]) and not data,
                 f"{self.name}: unexpected probe output {errors}/{data}")
        else:
            need(not errors, f"{self.name}: unexpected SQL errors {errors}: {sql}")
        return data, event, errors

    def exec(self, sql, **kwargs):
        data, event, errors = self.query(sql, **kwargs)
        need(not data, f"{self.name}: unexpected result rows from statement")
        return event, errors

    def row(self, sql):
        data, event, _ = self.query(sql)
        need(len(data) == 1, f"{self.name}: expected one SQL row, got {len(data)}")
        return data[0].split("\t"), event

    def close(self):
        self.driver.close(self.name)
