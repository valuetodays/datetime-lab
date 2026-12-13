"""EXP-06 experiment sequence; shared by live execution and offline replay."""
from contextlib import contextmanager, ExitStack
import json
import math
import re

from core import ROOT, need, LabError, check_record, utc_epoch, offset_at, validate_records
from transport import Session, client_args

SQL_MODE = set("ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION".split(","))
TIME_STATE = "SELECT @@session.time_zone, @@global.time_zone, @@system_time_zone"
FUNCTIONS = "NOW(), UTC_TIMESTAMP(), CURRENT_TIMESTAMP(), UNIX_TIMESTAMP(), TIMESTAMPDIFF(SECOND, UTC_TIMESTAMP(), NOW())"
REAL_FUNCTIONS = "NOW(6), UTC_TIMESTAMP(6), CURRENT_TIMESTAMP(6), UNIX_TIMESTAMP(), TIMESTAMPDIFF(SECOND, UTC_TIMESTAMP(6), NOW(6))"
NAMED = ["UTC", "Asia/Shanghai", "America/New_York", "Asia/Kolkata"]


def quote(value):
    need(re.fullmatch(r"[A-Za-z0-9_+:/-]+", value) is not None, f"invalid fixture literal {value}")
    return "'" + value + "'"


def compose(instance, *args):
    return ["docker", "compose", "--project-name", "datetime-lab-" + instance,
            "--env-file", "/dev/null", "-f",
            f"mysql-lab/environments/{instance}/docker-compose.yml", *args]


class Scenario:
    def __init__(self, driver, spec, baseline):
        self.driver, self.spec, self.baseline = driver, spec, baseline
        self.serial = 0
        self.records = []
        self.control_counts = {}
        self.instance = None
        self.system = None
        self.system_value = None
        self.uuid = None
        self.fixed_user = None

    def count(self, key):
        self.control_counts[key] = self.control_counts.get(key, 0) + 1

    def error(self, key):
        e = self.spec["controls"][key]
        return e["code"], e["state"]

    def command(self, args, *, optional=False, timeout=90):
        event = self.driver.command(args, timeout=timeout)
        need(type(event["rc"]) is int and isinstance(event["stdout"], str)
             and isinstance(event["stderr"], str) and event["before"] <= event["after"],
             "invalid command evidence")
        if not optional:
            need(event["rc"] == 0, f"command failed: {event['args']}: {event['stderr']}")
        return event

    def output(self, args):
        return self.command(args)["stdout"].strip()

    def docker_exec(self, *args):
        return ["docker", "exec", "datetime-lab-" + self.instance, *args]

    def preflight(self):
        self.command(["docker", "--version"])
        self.command(["docker", "compose", "version"])
        need(self.output(["uname", "-m"]) == "x86_64", "host platform mismatch")
        need(self.output(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"]).startswith("unix://"),
             "only local Docker endpoint allowed")
        self.command(["cat", "/etc/os-release"])
        self.command(["python3", "--version"])
        self.command(["git", "--version"])
        im = self.baseline["image"]
        raw = self.output(["docker", "image", "inspect", im["tag"], "--format",
                           "{{json .RepoDigests}}\t{{.Id}}\t{{.Os}}/{{.Architecture}}"])
        digests, image_id, platform = raw.split("\t")
        need(im["repoDigest"] in json.loads(digests), "local RepoDigest mismatch")
        need(image_id == im["imageId"] and platform == im["platform"], "local image ID/platform mismatch")
        for instance in ("m01", "m05", "m09", "n01", "n02"):
            name = "datetime-lab-" + instance
            checks = [
                (["docker", "ps", "-a", "--format", "{{.Names}}"], name),
                (["docker", "volume", "ls", "--format", "{{.Name}}"], name + "-data"),
                (["docker", "network", "ls", "--format", "{{.Name}}"], name + "_default"),
            ]
            for args, exact in checks:
                need(exact not in self.output(args).splitlines(), f"existing lab resource: {exact}; review manually")
            for args in (["docker", "ps", "-a"], ["docker", "volume", "ls"], ["docker", "network", "ls"]):
                need(not self.output(args + ["--filter", "label=com.docker.compose.project=" + name, "--format", "{{.ID}}" if args[1] == "ps" else "{{.Name}}"]),
                     f"existing compose project resource: {name}; review manually")
        self.count("preflight")

    def ready(self):
        for _ in range(120):
            process = self.command(self.docker_exec("cat", "/proc/1/comm"), optional=True)
            if process["rc"] == 0 and process["stdout"].strip() == "mysqld":
                args = client_args(self.instance, "root")
                args.insert(-1, "--execute=SELECT 1")
                probe = self.command(args, optional=True, timeout=15)
                if probe["rc"] == 0 and probe["stdout"].strip() == "1":
                    return
            self.driver.pause()
        raise LabError(f"{self.instance}: MySQL readiness timeout")

    def container_identity(self):
        raw = self.output(["docker", "inspect", "--format",
                           "{{.Id}}\t{{.Image}}\t{{.State.Running}}\t{{.State.StartedAt}}",
                           "datetime-lab-" + self.instance]).split("\t")
        need(len(raw) == 4 and raw[1] == self.baseline["image"]["imageId"] and raw[2] == "true",
             "actual container image/state mismatch")
        need(self.output(self.docker_exec("printenv", "TZ")) == self.system, "container TZ mismatch")
        need(self.output(self.docker_exec("cat", "/proc/1/comm")) == "mysqld", "unexpected PID 1")
        self.command(self.docker_exec("cat", "/etc/os-release"))
        self.command(self.docker_exec("date", "+%Y-%m-%d %H:%M:%S %z %Z"))
        self.command(self.docker_exec("sha256sum", *["/usr/share/zoneinfo/" + z for z in NAMED]))
        version = self.output(self.docker_exec("mysql", "--version"))
        need(re.search(r"\b8\.4\.11\b", version) is not None, f"mysql CLI version: {version}")
        return raw

    @contextmanager
    def connection(self, user="root"):
        self.serial += 1
        name = f"{self.instance}-{self.serial:04d}-{user}"
        s = Session(self.driver, name, self.instance, user)
        try:
            row, _ = s.row("SELECT CONNECTION_ID(), CURRENT_USER(), USER(), CURRENT_ROLE(), @@server_uuid")
            need(len(row) == 5 and int(row[0]) == s.id and row[1] == user + "@localhost",
                 f"wrong account or connection identity: {row}")
            if user != "root":
                need(row[2] == user + "@localhost" and row[3] == "NONE", f"unexpected account or role: {row}")
            if self.uuid is not None:
                need(row[4] == self.uuid, "server UUID changed")
            yield s
        finally:
            s.close()

    def state(self, s, session=None, global_=None):
        row, _ = s.row(TIME_STATE)
        need(len(row) == 3 and row[2] == self.system_value, f"system state mismatch {row}")
        if session is not None:
            need(row[0] == session, f"expected session {session}, actual {row[0]}")
        if global_ is not None:
            need(row[1] == global_, f"expected global {global_}, actual {row[1]}")
        return row

    def set_zone(self, s, value):
        s.exec("SET SESSION time_zone=" + quote(value))

    def set_global(self, s, value):
        s.exec("SET GLOBAL time_zone=" + quote(value))

    def start(self, instance, system, named_tables):
        self.instance, self.system = instance, system
        self.system_value = self.uuid = self.fixed_user = None
        self.driver.created.add(instance)
        self.command(compose(instance, "up", "-d", "--pull", "never"), timeout=180)
        self.ready()
        identity = self.container_identity()
        self.driver.owned[instance] = identity[0]
        with self.connection() as root:
            row, _ = root.row("SELECT VERSION(), @@system_time_zone, @@global.time_zone, @@session.time_zone, "
                              "@@server_uuid, @@global.sql_mode, @@global.explicit_defaults_for_timestamp, "
                              "@@global.init_connect, @@global.character_set_server, @@global.collation_server")
            need(len(row) == 10 and row[0] == "8.4.11" and row[1] not in ("", "NULL")
                 and row[2:4] == ["SYSTEM", "SYSTEM"] and set(row[5].split(",")) == SQL_MODE
                 and row[6:10] == ["1", "", "utf8mb4", "utf8mb4_0900_ai_ci"], f"startup config mismatch: {row}")
            self.system_value, self.uuid = row[1], row[4]
            tables, _ = root.row("SELECT COUNT(*) FROM mysql.time_zone_name")
            zones, _, _ = root.query("SELECT Name FROM mysql.time_zone_name WHERE Name IN ('UTC','Asia/Shanghai','America/New_York','Asia/Kolkata') ORDER BY Name")
            need((int(tables[0]) > 0 and set(zones) == set(NAMED)) if named_tables
                 else (tables == ["0"] and not zones), "time-zone table initialization mismatch")
            if not named_tables:
                for table in ("time_zone", "time_zone_transition", "time_zone_transition_type", "time_zone_leap_second"):
                    count, _ = root.row("SELECT COUNT(*) FROM mysql." + table)
                    need(count == ["0"], f"nonempty {table} in no-table fixture")
            sql = (ROOT / "mysql-lab/sql/init.sql").read_text(encoding="utf-8")
            sql = "\n".join(line for line in sql.splitlines() if not line.startswith("--"))
            for statement in sql.split(";"):
                if statement.strip():
                    root.exec(statement.strip())
            root.query("SHOW CREATE TABLE datetime_lab.default_times")
            cols, _, _ = root.query("SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COALESCE(COLUMN_DEFAULT,'NULL'), EXTRA "
                                   "FROM information_schema.columns WHERE TABLE_SCHEMA='datetime_lab' "
                                   "AND TABLE_NAME='default_times' ORDER BY ORDINAL_POSITION")
            expected = [
                ["id", "int", "NO", "NULL", ""],
                ["created_datetime", "datetime", "NO", "CURRENT_TIMESTAMP", "DEFAULT_GENERATED"],
                ["created_timestamp", "timestamp", "NO", "CURRENT_TIMESTAMP", "DEFAULT_GENERATED"],
            ]
            need([line.upper().split("\t") for line in cols] ==
                 [[value.upper() for value in row] for row in expected], f"DDL mismatch {cols}")
            pk, _ = root.row("SELECT COLUMN_NAME FROM information_schema.key_column_usage WHERE "
                             "TABLE_SCHEMA='datetime_lab' AND TABLE_NAME='default_times' AND CONSTRAINT_NAME='PRIMARY'")
            need(pk == ["id"], "primary key mismatch")
            if instance.startswith("m"):
                before = self.state(root, "SYSTEM", "SYSTEM")
                root.exec("SET GLOBAL system_time_zone='UTC'", error=self.error("readOnly"))
                need(self.state(root) == before, "read-only failure changed state")
                self.count("B01")
        self.count("startup")
        self.probe_clock()
        return identity

    def grants(self, s):
        rows, _, _ = s.query("SHOW GRANTS")
        need(len(rows) == 2, f"unexpected grants {rows}")
        suffix = f" TO `{s.user}`@`localhost`"
        usage = "GRANT USAGE ON *.*" + suffix
        need(usage in rows, f"unexpected usage grant {rows}")
        other = next(row for row in rows if row != usage)
        match = re.fullmatch(r"GRANT (.+) ON `?datetime_lab`?\.\*" + re.escape(suffix), other)
        need(match is not None and set(match.group(1).split(", ")) == {"SELECT", "INSERT", "UPDATE", "DELETE"},
             f"nonminimal app grants {rows}")

    def fixed_function(self, s):
        row, event = s.row("SELECT @@session.time_zone, @@global.time_zone, " + FUNCTIONS)
        need(len(row) == 7, f"invalid function row {row}")
        return dict(session=row[0], global_=row[1], now=row[2], utc=row[3],
                    current=row[4], epoch=int(row[5]), offset=int(row[6])), event

    def real_function(self, s, effective):
        row, event = s.row("SELECT @@session.time_zone, @@global.time_zone, " + REAL_FUNCTIONS)
        need(len(row) == 7, f"invalid real function row {row}")
        result = {"session": row[0], "global": row[1], "now": row[2], "utc": row[3], "current": row[4],
                  "epoch": int(row[5]), "offset": int(row[6]), "before": event["before"], "after": event["after"],
                  "effectiveZone": effective}
        utc = utc_epoch(result["utc"])
        offset = offset_at(effective, utc, self.spec)
        tol = self.spec["dynamic"]["clockToleranceSeconds"]
        need(event["before"] - tol <= utc <= event["after"] + tol and result["epoch"] == math.floor(utc)
             and result["offset"] == offset and abs(utc_epoch(result["now"]) - utc - offset) < 0.00001
             and result["current"] == result["now"], f"invalid real clock observation {result}")
        return result

    def probe_clock(self):
        v = self.spec["samples"]["T1"]
        with self.connection("lab_app_a") as app:
            self.set_zone(app, "+00:00")
            _, errors = app.exec("SET SESSION timestamp=" + str(v["epoch"]), allowed_error=self.error("permission"))
            self.fixed_user = "root" if errors else "lab_app_a"
        with self.connection(self.fixed_user) as s, self.connection("lab_app_b") as real:
            self.set_zone(s, "+00:00")
            self.set_zone(real, "+00:00")
            s.exec("SET SESSION timestamp=" + str(v["epoch"]))
            row, event = s.row("SELECT " + FUNCTIONS + ", SYSDATE(6)")
            need(row[:5] == [v["utc"], v["utc"], v["utc"], str(v["epoch"]), "0"], f"fixed clock unsupported: {row}")
            tol = self.spec["dynamic"]["clockToleranceSeconds"]
            need(event["before"] - tol <= utc_epoch(row[5]) <= event["after"] + tol, "SYSDATE unexpectedly frozen")
            self.real_function(real, "+00:00")
            s.exec("SET SESSION timestamp=DEFAULT")
            self.real_function(s, "+00:00")
        self.count("clockProbe")

    def b04_full(self):
        states = self.spec["controls"]["inheritance"]
        with self.connection() as admin:
            self.set_global(admin, "+08:00")
            with ExitStack() as remaining:
                sessions = {}
                def verify(step):
                    expected = next(s for s in states if s["step"] == step)
                    self.state(admin, global_=expected["global"])
                    for name, s in sessions.items():
                        self.state(s, expected[name], expected["global"])
                    need(len({s.id for s in sessions.values()} | {admin.id}) == len(sessions) + 1,
                         "inheritance connections not distinct")
                    self.count("B04-step")
                with self.connection("lab_app_a") as a:
                    sessions["A"] = a
                    verify("createA")
                    self.set_global(admin, "-05:00")
                    verify("changeGlobal")
                    sessions["B"] = remaining.enter_context(self.connection("lab_app_a"))
                    verify("createB")
                    self.set_zone(a, "+00:00")
                    verify("explicitA")
                    a.exec("SET SESSION time_zone=DEFAULT")
                    verify("defaultA")
                    self.set_zone(a, "+00:00")
                    self.state(a, "+00:00", "-05:00")
                    a_id = a.id
                del sessions["A"]
                sessions["C"] = remaining.enter_context(self.connection("lab_app_a"))
                need(sessions["C"].id != a_id, "reconnect did not obtain a new connection ID")
                verify("reconnectC")
            self.set_global(admin, "SYSTEM")
        self.count("B04")

    def b02_restart(self, identity):
        with self.connection() as admin:
            self.set_global(admin, "+08:00")
            self.state(admin, global_="+08:00")
        self.command(compose(self.instance, "restart", "mysql"), timeout=180)
        self.ready()
        after = self.container_identity()
        need(identity[0] == after[0] and identity[3] != after[3], "restart identity mismatch")
        with self.connection() as admin, self.connection("lab_app_a") as app:
            self.state(admin, "SYSTEM", "SYSTEM")
            self.state(app, "SYSTEM", "SYSTEM")
        self.command(["docker", "logs", "datetime-lab-" + self.instance])
        self.count("B02-restart")

    def b05(self, global_):
        with self.connection() as admin:
            for user in ("lab_app_a", "lab_app_b"):
                with self.connection(user) as app:
                    self.grants(app)
                    self.state(app, global_, global_)
                    self.set_zone(app, "+05:30")
                    before = self.state(app, "+05:30", global_)
                    denied = "+08:00" if global_ != "+08:00" else "-05:00"
                    app.exec("SET GLOBAL time_zone=" + quote(denied), error=self.error("permission"))
                    need(self.state(app) == before, "permission failure changed session/global")
                    self.state(admin, global_=global_)
                    self.count("B05")

    def b06(self, global_):
        with self.connection() as admin, self.connection("lab_app_a") as a1, \
                self.connection("lab_app_a") as a2, self.connection("lab_app_b") as b1:
            apps = {"A1": a1, "A2": a2, "B1": b1}
            need(len({s.id for s in apps.values()} | {admin.id}) == 4, "isolation connections not distinct")
            steps = self.spec["controls"]["isolation"]
            for step in steps:
                action = {"setA1": ("A1", "+00:00"), "setB1": ("B1", "-05:00"),
                          "setA2": ("A2", "+05:30"), "changeA1": ("A1", "+08:00")}.get(step["step"])
                if action:
                    self.set_zone(apps[action[0]], action[1])
                self.state(admin, global_=global_)
                for name, app in apps.items():
                    expect = global_ if step[name] == "$GLOBAL" else step[name]
                    actual = self.state(app, expect, global_)[0]
                    self.real_function(app, self.system if actual == "SYSTEM" else actual)
                self.count("B06-step")
        self.count("B06")

    def invalid_zones(self, global_):
        with self.connection("lab_app_a") as app:
            self.state(app, global_, global_)
            self.set_zone(app, "+05:30")
            before = self.state(app, "+05:30", global_)
            for value in ("Lab/Invalid_Zone", "+99:00"):
                app.exec("SET SESSION time_zone=" + quote(value), error=self.error("invalidZone"))
                need(self.state(app) == before, "invalid zone altered state")
                self.count("B03-invalid")
            app.exec("SET SESSION time_zone=DEFAULT")
            self.state(app, global_, global_)
            self.count("B03-default")

    def setup_session(self, s, setting, global_):
        self.state(s, global_, global_)
        if setting is not None:
            self.set_zone(s, setting)
        return self.state(s, setting if setting is not None else global_, global_)[0]

    def emit(self, key, row):
        self.records.append((key, row))

    def read_default(self, s, rowid, session):
        row, _ = s.row("SELECT @@session.time_zone, id, created_datetime, created_timestamp, "
                       f"UNIX_TIMESTAMP(created_timestamp) FROM datetime_lab.default_times WHERE id={rowid}")
        need(len(row) == 5 and row[0] == session and int(row[1]) == rowid, f"default row identity mismatch {row}")
        return {"Datetime": row[2], "Timestamp": row[3], "Epoch": int(row[4])}

    def default_record(self, writer, rowid, session, global_, *, real=False):
        event, _ = writer.exec(f"INSERT INTO datetime_lab.default_times(id) VALUES ({rowid})")
        actual = {"id": rowid, "session": self.state(writer, session, global_)[0]}
        actual.update({"writer" + k: v for k, v in self.read_default(writer, rowid, session).items()})
        with self.connection("lab_app_a") as utc, self.connection("lab_app_b") as east:
            need(len({writer.id, utc.id, east.id}) == 3, "cross-read connections not distinct")
            for prefix, reader, zone in (("utc", utc, "+00:00"), ("east", east, "+08:00")):
                self.setup_session(reader, zone, global_)
                actual.update({prefix + k: v for k, v in self.read_default(reader, rowid, zone).items()})
        if real:
            actual.update(before=event["before"], after=event["after"],
                          effectiveZone=self.system if session == "SYSTEM" else session)
        return actual

    def group(self, group):
        mid, global_ = group["id"], group["global"]
        with self.connection() as admin:
            before = self.state(admin)
            self.set_global(admin, global_)
            self.state(admin, before[0], global_)
            admin.exec("DELETE FROM datetime_lab.default_times")
            row, _ = admin.row("SELECT COUNT(*) FROM datetime_lab.default_times")
            need(row == ["0"], "initial data not empty")
        self.count("B02-group")
        self.b05(global_)
        self.b06(global_)
        self.invalid_zones(global_)
        for session_spec in self.spec["sessions"]:
            sid, setting = session_spec["id"], session_spec["value"]
            with self.connection(self.fixed_user) as writer:
                actual_session = self.setup_session(writer, setting, global_)
                for sample, v in self.spec["samples"].items():
                    writer.exec("SET SESSION timestamp=" + str(v["epoch"]))
                    row, _ = self.fixed_function(writer)
                    row["global"] = row.pop("global_")
                    self.emit(f"B07/{mid}/{sid}/{sample}", row)
                    rowid = int(sid[1:]) * 2 + (1 if sample == "T1" else 2)
                    self.emit(f"B08/{mid}/{sid}/{sample}", self.default_record(writer, rowid, actual_session, global_))
                    if sample == "T1" and setting in self.spec["controls"]["negativeUtcInterpretationOffsets"]:
                        wrong = int(utc_epoch(row["now"])) - row["epoch"]
                        need(wrong == self.spec["controls"]["negativeUtcInterpretationOffsets"][setting]
                             and wrong != 0, "negative UTC interpretation not detected")
                        self.count("NEG-06")
                    if sample == "T1" and setting in ("+08:00", "-05:00", "+05:30"):
                        saved = self.records[-1][1]
                        need(saved["writerDatetime"] == saved["writerTimestamp"] and
                             saved["utcDatetime"] != saved["utcTimestamp"], "negative cross-read not detected")
                        self.count("NEG-07")
                    writer.exec("SET SESSION timestamp=DEFAULT")
            with self.connection("lab_app_a") as real:
                actual = self.setup_session(real, setting, global_)
                self.emit(f"B07/{mid}/{sid}/REAL", self.real_function(real, self.system if actual == "SYSTEM" else actual))
                if sid in ("S2", "S3"):
                    self.emit(f"B08/{mid}/{sid}/REAL",
                              self.default_record(real, 100 + int(sid[1:]), actual, global_, real=True))
            self.count("B03-session")
        with self.connection() as admin:
            row, _ = admin.row("SELECT COUNT(*) FROM datetime_lab.default_times")
            need(row == ["14"], f"unexpected B08 row count {row}")
        self.count("group")

    def named(self, present):
        with self.connection() as admin, self.connection("lab_app_a") as app:
            self.grants(app)
            for zone in self.spec["controls"]["named"]["fixed"]:
                self.set_zone(app, zone)
                self.state(app, zone, "SYSTEM")
                self.count("named-fixed")
            self.set_zone(app, "+00:00")
            before = self.state(app, "+00:00", "SYSTEM")
            app.exec("SET GLOBAL time_zone='+08:00'", error=self.error("permission"))
            need(self.state(app) == before, "named permission state changed")
            self.count("named-permission")
            app.exec("SET SESSION time_zone='Lab/Invalid_Zone'", error=self.error("invalidZone"))
            need(self.state(app) == before, "named invalid state changed")
            self.count("named-invalid")
            for zone in self.spec["controls"]["named"]["names"]:
                self.set_zone(app, "+00:00")
                if not present:
                    app.exec("SET SESSION time_zone=" + quote(zone), error=self.error("invalidZone"))
                    self.state(app, "+00:00", "SYSTEM")
                    admin.exec("SET GLOBAL time_zone=" + quote(zone), error=self.error("invalidZone"))
                    self.state(admin, "SYSTEM", "SYSTEM")
                    self.count("named-no-table")
                    continue
                self.set_zone(app, zone)
                self.state(app, zone, "SYSTEM")
                self.set_global(admin, zone)
                self.state(admin, "SYSTEM", zone)
                with self.connection("lab_app_b") as inherited:
                    self.state(inherited, zone, zone)
                # The privilege of timestamp injection is separately established.
                with self.connection(self.fixed_user) as fixed:
                    self.setup_session(fixed, zone, zone)
                    z = self.spec["zones"][self.spec["aliases"].get(zone, zone)]
                    for sample, v in self.spec["samples"].items():
                        fixed.exec("SET SESSION timestamp=" + str(v["epoch"]))
                        row, _ = self.fixed_function(fixed)
                        local, offset = z[sample]
                        need(row == dict(session=zone, global_=zone, now=local, utc=v["utc"],
                                         current=local, epoch=v["epoch"], offset=offset), f"named sample mismatch {row}")
                        self.count("named-sample")
                self.set_global(admin, "SYSTEM")
                self.state(admin, "SYSTEM", "SYSTEM")
                self.state(app, zone, "SYSTEM")
                self.count("named-loaded")
            if present:
                with self.connection(self.fixed_user) as fixed:
                    values = {}
                    for zone in ("America/New_York", "-05:00"):
                        self.set_zone(fixed, zone)
                        for sample, v in self.spec["samples"].items():
                            fixed.exec("SET SESSION timestamp=" + str(v["epoch"]))
                            row, _ = self.fixed_function(fixed)
                            z = self.spec["zones"][zone][sample]
                            need(row["now"] == z[0] and row["offset"] == z[1] and
                                 row["epoch"] == v["epoch"] and row["utc"] == v["utc"], "named comparison mismatch")
                            values[zone, sample] = row["now"]
                    need(values["America/New_York", "T1"] == values["-05:00", "T1"] and
                         utc_epoch(values["America/New_York", "T2"]) - utc_epoch(values["-05:00", "T2"]) == 3600,
                         "DST comparison failed")
                    self.count("named-DST")

    def execute(self):
        self.preflight()
        for instance, system in (("m01", "UTC"), ("m05", "Asia/Shanghai"), ("m09", "America/New_York")):
            identity = self.start(instance, system, True)
            self.b04_full()
            self.b02_restart(identity)
            for group in self.spec["matrix"]:
                if group["instance"] == instance:
                    self.group(group)
            self.command(["docker", "logs", "datetime-lab-" + instance])
            self.command(compose(instance, "stop", "mysql"))
        for instance, present in (("n01", False), ("n02", True)):
            self.start(instance, "UTC", present)
            self.named(present)
            self.command(["docker", "logs", "datetime-lab-" + instance])
            self.command(compose(instance, "stop", "mysql"))
        expected_controls = {
            "preflight": 1, "startup": 5, "clockProbe": 5, "B01": 3, "B04-step": 18, "B04": 3,
            "B02-restart": 3, "B02-group": 12, "B05": 24, "B06-step": 60, "B06": 12,
            "B03-invalid": 24, "B03-default": 12, "B03-session": 72, "NEG-06": 36, "NEG-07": 36,
            "group": 12, "named-fixed": 10, "named-permission": 2, "named-invalid": 2,
            "named-no-table": 4, "named-loaded": 4, "named-sample": 8, "named-DST": 1,
        }
        need(self.control_counts == expected_controls, f"control coverage mismatch: {self.control_counts}")
        report = validate_records(self.records, self.spec)
        return {**report, "controls": self.control_counts, "fixedClock": "per-instance probe; admin fallback recorded by client identity"}
