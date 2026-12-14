#!/usr/bin/env python3
"""EXP-12 preparation and independent-model entry point. No database is started here."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime, timezone

from model import validate_manifest

ROOT = Path(__file__).resolve().parents[2]
TOOL_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = TOOL_DIR / "manifest.json"
OUTPUT_ROOT = ROOT / "local-reports" / "EXP-12"
EXPECTED_DRIVER_SHA256 = "cef70caf532833c9ab8f41f74773ce22c08bf503fad215c9c2ee1e9db87e759e"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest() -> dict:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    validate_manifest(manifest)
    return manifest


def selftest(log_path: Path | None = None) -> int:
    manifest = load_manifest()
    manifest_bytes = MANIFEST_PATH.read_bytes()
    summary = (
        f"EXP12_MANIFEST cases={len(manifest['cases'])} requests={manifest['httpRequestCount']}\n"
        f"EXP12_MANIFEST_SHA256 {hashlib.sha256(manifest_bytes).hexdigest()}\n"
    )
    print(summary, end="")
    command = [
        sys.executable, "-m", "unittest", "discover",
        "-s", "tests", "-t", ".", "-v",
    ]
    result = subprocess.run(
        command, cwd=TOOL_DIR, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
    )
    output = result.stdout or ""
    print(output, end="" if output.endswith("\n") else "\n")
    if log_path is not None:
        with log_path.open("a", encoding="utf-8") as log:
            log.write(summary)
            log.write("$ " + " ".join(command) + "\n")
            log.write(output)
            if not output.endswith("\n"):
                log.write("\n")
            log.write(f"[exit={result.returncode}]\n\n")
    if result.returncode != 0:
        print("EXP12_SELFTEST FAIL")
        return result.returncode
    print("EXP12_SELFTEST PASS")
    return 0


def run_capture(command: list[str], cwd: Path, log_path: Path) -> tuple[int, str]:
    completed = subprocess.run(
        command, cwd=cwd, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, check=False,
    )
    output = completed.stdout or ""
    with log_path.open("a", encoding="utf-8") as log:
        log.write("$ " + " ".join(command) + "\n")
        log.write(output)
        if not output.endswith("\n"):
            log.write("\n")
        log.write(f"[exit={completed.returncode}]\n\n")
    print(output, end="" if output.endswith("\n") else "\n")
    return completed.returncode, output


def prepare() -> int:
    manifest = load_manifest()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_dir = OUTPUT_ROOT / "prepare"
    output_dir.mkdir(parents=True, exist_ok=True)
    log_path = output_dir / f"{stamp}.log"
    report_path = output_dir / f"{stamp}.json"

    report = {
        "experiment": "EXP-12",
        "mode": "PREPARE_NO_DATABASE",
        "startedAt": stamp,
        "manifestSha256": hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest(),
        "caseCount": len(manifest["cases"]),
        "httpRequestCount": manifest["httpRequestCount"],
        "commands": [],
        "artifacts": [],
        "failures": [],
    }

    if selftest(log_path) != 0:
        report["failures"].append("independent model/self-tests failed")
        report["status"] = "PREPARE_FAIL"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return 1

    status_commands = [
        ("git-head", ["git", "rev-parse", "HEAD"]),
        ("git-status", ["git", "status", "--porcelain"]),
        ("java-version", ["java", "-version"]),
        ("maven-version", ["mvn", "-version"]),
        ("python-version", [sys.executable, "--version"]),
    ]
    captured: dict[str, str] = {}
    for name, command in status_commands:
        code, output = run_capture(command, ROOT, log_path)
        report["commands"].append({"name": name, "argv": command, "exitCode": code})
        captured[name] = output
        if code != 0:
            report["failures"].append(f"{name} command failed")

    if captured.get("git-status", "").strip():
        report["failures"].append("working tree is not clean")
    if "25.0.2" not in captured.get("java-version", ""):
        report["failures"].append("Java baseline mismatch: expected Temurin 25.0.2")
    if "Eclipse Adoptium" not in captured.get("java-version", "") and "Temurin" not in captured.get("java-version", ""):
        report["failures"].append("Java vendor is not identified as Temurin/Eclipse Adoptium")
    if "Apache Maven 3.9.11" not in captured.get("maven-version", ""):
        report["failures"].append("Maven baseline mismatch: expected 3.9.11")
    if sys.version_info[:3] != (3, 12, 3):
        report["failures"].append(
            f"Python baseline mismatch: expected 3.12.3, got {platform.python_version()}"
        )

    if report["failures"]:
        report["status"] = "PREPARE_FAIL"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("EXP12_PREPARE_FAIL: " + "; ".join(report["failures"]))
        return 1

    maven = ["mvn", "-B", "-f", "order-lab/pom.xml"]
    dependency_tree = ROOT / "order-lab" / "target" / "exp12-dependency-tree.txt"
    classpath_file = ROOT / "order-lab" / "target" / "exp12-classpath.txt"
    build_commands = [
        ("maven-clean-test", maven + ["clean", "test"]),
        ("dependency-tree", maven + [
            "dependency:tree", "-DoutputFile=" + str(dependency_tree)
        ]),
        ("dependency-classpath", maven + [
            "dependency:build-classpath", "-Dmdep.outputFile=" + str(classpath_file)
        ]),
    ]
    for name, command in build_commands:
        code, output = run_capture(command, ROOT, log_path)
        report["commands"].append({"name": name, "argv": command, "exitCode": code})
        if code != 0:
            report["failures"].append(f"{name} failed")
            report["status"] = "PREPARE_FAIL"
            report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            return code or 1

    if not classpath_file.is_file():
        report["failures"].append("Maven dependency classpath file was not created")
    else:
        entries = [Path(item) for item in classpath_file.read_text(encoding="utf-8").strip().split(os.pathsep) if item]
        jars = [item for item in entries if item.suffix == ".jar" and item.is_file()]
        selected = [
            jar for jar in jars
            if any(name in jar.name for name in (
                "mysql-connector-j-", "jackson-databind-", "jackson-core-",
                "jackson-annotations-", "jackson-datatype-jsr310-",
            ))
        ]
        for jar in selected:
            digest = sha256_file(jar)
            report["artifacts"].append({
                "path": str(jar.relative_to(ROOT)) if jar.is_relative_to(ROOT) else str(jar),
                "sha256": digest,
            })
        driver = next((jar for jar in selected if jar.name == "mysql-connector-j-26.10.0.jar"), None)
        if driver is None:
            report["failures"].append("Connector/J 26.10.0 JAR not found on resolved classpath")
        elif sha256_file(driver) != EXPECTED_DRIVER_SHA256:
            report["failures"].append("Connector/J 26.10.0 SHA-256 differs from RPT-10 baseline")
        classpath_text = classpath_file.read_text(encoding="utf-8")
        for required in ("spring-boot-starter-web", "spring-boot-starter-jdbc",
                         "jackson-datatype-jsr310", "mysql-connector-j-26.10.0"):
            if required not in classpath_text:
                report["failures"].append(f"resolved classpath missing {required}")

    report["status"] = "PREPARE_PASS" if not report["failures"] else "PREPARE_FAIL"
    report["finishedAt"] = datetime.now(timezone.utc).isoformat()
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"EXP12_{report['status']}")
    print(f"report={report_path.relative_to(ROOT)}")
    print(f"log={log_path.relative_to(ROOT)}")
    return 0 if report["status"] == "PREPARE_PASS" else 1


def print_manifest() -> int:
    manifest = load_manifest()
    raw = MANIFEST_PATH.read_bytes()
    print(f"cases={len(manifest['cases'])}")
    print(f"httpRequests={manifest['httpRequestCount']}")
    print(f"sha256={hashlib.sha256(raw).hexdigest()}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="EXP-12 no-database preparation tool")
    parser.add_argument("command", choices=("selftest", "prepare", "manifest"))
    args = parser.parse_args()
    if args.command == "selftest":
        return selftest()
    if args.command == "prepare":
        return prepare()
    return print_manifest()


if __name__ == "__main__":
    raise SystemExit(main())
