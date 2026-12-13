"""Independent EXP-06 record checks; no database or Docker dependency."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "mysql-lab/expectations/manifest.json"


class LabError(RuntimeError):
    pass


def need(condition, message):
    if not condition:
        raise LabError(message)


def utc_epoch(text):
    try:
        value = datetime.fromisoformat(text)
        need(value.tzinfo is None and " " in text, f"not a local SQL datetime: {text}")
        return value.replace(tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError, OverflowError) as exc:
        raise LabError(f"invalid datetime: {text!r}") from exc


def offset_at(zone, epoch, spec):
    zone = spec["aliases"].get(zone, zone)
    if zone == "America/New_York":
        dt = datetime.fromtimestamp(epoch, timezone.utc)
        need(dt.year in spec["dynamic"]["realSupportedYears"], "real clock outside independent DST reference range")
        march = datetime(dt.year, 3, 1, 7, tzinfo=timezone.utc)
        start = march + timedelta(days=(6 - march.weekday()) % 7 + 7)
        nov = datetime(dt.year, 11, 1, 6, tzinfo=timezone.utc)
        end = nov + timedelta(days=(6 - nov.weekday()) % 7)
        return -14400 if start <= dt < end else -18000
    need(zone in spec["zones"], f"unknown effective zone {zone}")
    return spec["zones"][zone]["T1"][1]


def load_spec(path=MANIFEST):
    spec = json.loads(path.read_text(encoding="utf-8"))
    need(spec["schema"] == 1 and spec["experiment"] == "EXP-06", "manifest schema")
    need(Counter(r["kind"] for r in spec["records"].values()) == spec["counts"], "manifest counts")
    need(len(spec["matrix"]) == 12 and len(spec["sessions"]) == 6, "manifest matrix")
    return spec


def check_record(key, actual, spec):
    need(key in spec["records"], f"unexpected record: {key}")
    expected = spec["records"][key]
    fields = expected["fields"]
    need(set(actual) == set(fields), f"{key}: field set mismatch")
    for field, rule in fields.items():
        value = actual[field]
        if "eq" in rule:
            need(type(value) is type(rule["eq"]) and value == rule["eq"],
                 f"{key}/{field}: expected {rule['eq']!r}, actual {value!r}")
        elif rule["type"] == "integer":
            need(type(value) is int, f"{key}/{field}: integer required")
        elif rule["type"] == "number":
            need(type(value) in (int, float) and math.isfinite(value), f"{key}/{field}: finite number required")
        elif rule["type"] == "datetime":
            need(type(value) is str, f"{key}/{field}: text required")
            utc_epoch(value)
        else:
            raise LabError(f"{key}/{field}: unknown rule")
    kind = expected["kind"]
    if kind not in ("realFunction", "realDefault"):
        return
    before, after = actual["before"], actual["after"]
    tolerance = spec["dynamic"]["clockToleranceSeconds"]
    truncation = spec["dynamic"]["epochTruncationSeconds"]
    need(before <= after, f"{key}: reversed clock bracket")
    if kind == "realFunction":
        utc = utc_epoch(actual["utc"])
        need(before - tolerance <= utc <= after + tolerance, f"{key}: UTC outside real bracket")
        need(actual["epoch"] == math.floor(utc), f"{key}: epoch and UTC disagree")
        offset = offset_at(actual["effectiveZone"], utc, spec)
        need(actual["offset"] == offset, f"{key}: wrong offset")
        need(abs(utc_epoch(actual["now"]) - utc - offset) < 0.00001, f"{key}: wrong local time")
        need(actual["current"] == actual["now"], f"{key}: CURRENT_TIMESTAMP differs")
    else:
        epoch = actual["writerEpoch"]
        need(before - tolerance - truncation <= epoch <= after + tolerance,
             f"{key}: insert epoch outside real bracket")
        need(actual["utcEpoch"] == epoch == actual["eastEpoch"], f"{key}: cross-read epoch changed")
        need(utc_epoch(actual["utcTimestamp"]) == epoch, f"{key}: wrong UTC read")
        need(utc_epoch(actual["eastTimestamp"]) == epoch + 28800, f"{key}: wrong east read")
        need(actual["writerDatetime"] == actual["writerTimestamp"] ==
             actual["utcDatetime"] == actual["eastDatetime"], f"{key}: wrong DATETIME semantics")
        need(utc_epoch(actual["writerDatetime"]) == epoch + offset_at(actual["effectiveZone"], epoch, spec),
             f"{key}: wrong writer local time")


def validate_records(records, spec):
    """Separate correctness, record coverage and UTC/epoch consistency."""
    expected = spec["records"]
    issues = []
    seen = Counter(key for key, _ in records)
    coverage = seen == Counter(expected.keys())
    if not coverage:
        issues.append("record coverage: missing, duplicate or unknown keys")
    correctness = True
    grouped = {}
    for key, value in records:
        try:
            check_record(key, value, spec)
        except (LabError, KeyError, TypeError, ValueError) as exc:
            correctness = False
            issues.append(str(exc))
        if key in expected:
            kind = expected[key]["kind"]
            if kind == "fixedFunction":
                grouped.setdefault((kind, key.split("/")[-1]), set()).add(
                    (str(value.get("utc")), str(value.get("epoch"))))
            if kind == "fixedDefault":
                grouped.setdefault((kind, key.split("/")[-1]), set()).add(
                    (str(value.get("utcTimestamp")), str(value.get("utcEpoch"))))
    consistent = coverage and len(grouped) == 4 and all(len(values) == 1 for values in grouped.values())
    if not consistent:
        issues.append("fixed UTC/epoch consistency failed")
    return {"coverage": coverage, "correctness": correctness, "consistency": consistent,
            "count": len(records), "issues": issues}
