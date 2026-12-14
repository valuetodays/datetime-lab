"""Independent, integer-microsecond model for EXP-12.

This module must not import or call the Java application, MyBatis mappings or JDBC handlers.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
from typing import Any
from zoneinfo import ZoneInfo

UTC = timezone.utc
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

JVM_ZONES = (
    "UTC",
    "Asia/Shanghai",
    "America/New_York",
    "Europe/London",
    "Asia/Kolkata",
)
MYSQL_GLOBAL_ZONES = ("+00:00", "+08:00", "-05:00")
STORAGE_CONTRACTS = ("ts", "dt", "us")
BUSINESS_ZONE = "Asia/Shanghai"

T0_TEXT = "2026-12-31T17:30:00.123456Z"
P0_TEXT = "2026-12-31T17:45:00.654321Z"
E0_TEXT = "2026-12-31T18:00:00.123456Z"

PAYMENT_FORMS = (
    ("V01", "2027-01-01T01:45:00.654321+08:00"),
    ("V02", "2027-01-01T01:45:00.654321000+08:00"),
    ("V03", "2026-12-31T17:45:00.654321Z"),
    ("V04", "2026-12-31T17:45:00.654321+00:00"),
)
MISSING_OFFSET = "2027-01-01T01:45:00.654321"
SUB_MICROSECOND = "2027-01-01T01:45:00.654321001+08:00"

_OFFSET_PATTERN = re.compile(
    r"^(?P<whole>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})"
    r"(?:\.(?P<fraction>\d{1,9}))?"
    r"(?P<offset>Z|[+-]\d{2}:\d{2})$"
)


def parse_offset_datetime(value: str) -> datetime:
    """Parse strict ISO offset text while rejecting precision Python would truncate."""
    if not isinstance(value, str):
        raise ValueError("timestamp must be a string")
    match = _OFFSET_PATTERN.fullmatch(value)
    if match is None:
        raise ValueError("timestamp must be ISO-8601 with an explicit offset")
    fraction = match.group("fraction") or ""
    if len(fraction) > 6 and any(digit != "0" for digit in fraction[6:]):
        raise ValueError("timestamp is not exactly representable in microseconds")
    normalized_fraction = fraction[:6].ljust(6, "0") if fraction else ""
    offset = match.group("offset")
    normalized = match.group("whole")
    if normalized_fraction:
        normalized += "." + normalized_fraction
    normalized += "+00:00" if offset == "Z" else offset
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exception:
        raise ValueError("invalid ISO offset date-time") from exception
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must carry an explicit offset")
    return parsed


def parse_iso_instant(value: str) -> datetime:
    return parse_offset_datetime(value).astimezone(UTC)


def epoch_micros(value: datetime) -> int:
    """Exact signed epoch microseconds; no float timestamp arithmetic."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    delta = value.astimezone(UTC) - EPOCH
    return ((delta.days * 86_400 + delta.seconds) * 1_000_000) + delta.microseconds


def format_utc(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def zone_for_cli(zone_name: str):
    if zone_name in ("UTC", "Z", "+00:00", "GMT", "GMT+00:00"):
        return UTC
    match = re.fullmatch(r"([+-])(\d{2}):(\d{2})", zone_name)
    if match:
        sign = 1 if match.group(1) == "+" else -1
        offset = sign * (int(match.group(2)) * 60 + int(match.group(3)))
        return timezone(timedelta(minutes=offset))
    return ZoneInfo(zone_name)


def format_mysql_datetime(value: datetime, zone_name: str) -> str:
    local = value.astimezone(zone_for_cli(zone_name))
    return local.strftime("%Y-%m-%d %H:%M:%S.%f")


def _build_cases() -> list[dict[str, Any]]:
    t0 = parse_iso_instant(T0_TEXT)
    p0 = parse_iso_instant(P0_TEXT)
    e0 = parse_iso_instant(E0_TEXT)
    settlement = p0.astimezone(ZoneInfo(BUSINESS_ZONE)).date().isoformat()
    cases: list[dict[str, Any]] = []
    for j_index, jvm_zone in enumerate(JVM_ZONES):
        for g_index, global_zone in enumerate(MYSQL_GLOBAL_ZONES):
            for storage in STORAGE_CONTRACTS:
                for variant_id, original in PAYMENT_FORMS:
                    case_id = f"j{j_index:02d}-g{g_index:02d}-{storage}-{variant_id.lower()}"
                    cases.append({
                        "caseId": case_id,
                        "orderId": "EXP12-" + case_id,
                        "jvmZone": jvm_zone,
                        "mysqlGlobal": global_zone,
                        "storage": storage,
                        "variant": variant_id,
                        "paidAtOriginal": original,
                        "expected": {
                            "createdAt": format_utc(t0),
                            "expiredAt": format_utc(e0),
                            "paidAtInstant": format_utc(p0),
                            "createdAtEpochMicros": epoch_micros(t0),
                            "expiredAtEpochMicros": epoch_micros(e0),
                            "paidAtEpochMicros": epoch_micros(p0),
                            "settlementDate": settlement,
                            "businessTimeZone": BUSINESS_ZONE,
                        },
                    })
    return cases


def build_manifest() -> dict[str, Any]:
    return {
        "schemaVersion": 1,
        "experiment": "EXP-12",
        "scope": ["B39", "B40"],
        "axes": {
            "jvmZones": list(JVM_ZONES),
            "mysqlGlobalZones": list(MYSQL_GLOBAL_ZONES),
            "storageContracts": list(STORAGE_CONTRACTS),
            "originalTimestampForms": [
                {"id": variant_id, "value": value}
                for variant_id, value in PAYMENT_FORMS
            ],
        },
        "fixed": {
            "businessTimeZone": BUSINESS_ZONE,
            "createdAt": T0_TEXT,
            "paidAtInstant": P0_TEXT,
            "expiredAt": E0_TEXT,
            "validitySeconds": 1800,
            "missingOffsetNegative": MISSING_OFFSET,
            "subMicrosecondNegative": SUB_MICROSECOND,
        },
        "caseCount": 180,
        "httpRequestCount": 540,
        "cases": _build_cases(),
    }


def expected_http_response(case: dict[str, Any]) -> dict[str, Any]:
    expected = case["expected"]
    return {
        "orderId": case["orderId"],
        "createdAt": expected["createdAt"],
        "expiredAt": expected["expiredAt"],
        "paidAt": case["paidAtOriginal"],
        "paidAtInstant": expected["paidAtInstant"],
        "settlementDate": expected["settlementDate"],
        "businessTimeZone": expected["businessTimeZone"],
    }


def validate_http_response(case: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    expected = expected_http_response(case)
    if not isinstance(actual, dict):
        return ["response must be a JSON object"]
    for key, value in expected.items():
        if key not in actual:
            errors.append(f"missing response field: {key}")
        elif actual[key] != value:
            errors.append(f"{key}: expected {value!r}, got {actual[key]!r}")
    for key in ("createdAt", "expiredAt", "paidAtInstant", "paidAt"):
        if key in actual and not isinstance(actual[key], str):
            errors.append(f"{key} must be a JSON string")
    return errors


def expected_physical_row(case: dict[str, Any], session_zone: str) -> dict[str, Any]:
    expected = case["expected"]
    if case["storage"] == "ts":
        created = format_mysql_datetime(parse_iso_instant(expected["createdAt"]), session_zone)
        expired = format_mysql_datetime(parse_iso_instant(expected["expiredAt"]), session_zone)
        paid = format_mysql_datetime(parse_iso_instant(expected["paidAtInstant"]), session_zone)
    elif case["storage"] == "dt":
        created = parse_iso_instant(expected["createdAt"]).strftime("%Y-%m-%d %H:%M:%S.%f")
        expired = parse_iso_instant(expected["expiredAt"]).strftime("%Y-%m-%d %H:%M:%S.%f")
        paid = parse_iso_instant(expected["paidAtInstant"]).strftime("%Y-%m-%d %H:%M:%S.%f")
    elif case["storage"] == "us":
        created = str(expected["createdAtEpochMicros"])
        expired = str(expected["expiredAtEpochMicros"])
        paid = str(expected["paidAtEpochMicros"])
    else:
        raise ValueError(f"unknown storage contract: {case['storage']}")
    return {
        "order_id": case["orderId"],
        "created_at": created,
        "expired_at": expired,
        "paid_at": paid,
        "paid_at_original": case["paidAtOriginal"],
        "settlement_date": expected["settlementDate"],
        "business_time_zone": expected["businessTimeZone"],
    }


def validate_manifest(manifest: dict[str, Any]) -> None:
    if manifest != build_manifest():
        raise ValueError("committed manifest differs from the independent model")
    if len(manifest["cases"]) != 180:
        raise ValueError("manifest case count is not 180")
    keys = [case["caseId"] for case in manifest["cases"]]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate caseId")
