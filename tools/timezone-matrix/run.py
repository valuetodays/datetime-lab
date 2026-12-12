"""Run or re-verify the EXP-05 matrix. No third-party Python packages."""
import sys
sys.dont_write_bytecode = True

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from core import (read_json, write_json, sha, seal, validate_matrix, group_name, ANSI)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MANIFEST = HERE / "expectations" / "manifest.json"


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def capture(command, cwd):
    proc = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    if proc.returncode:
        raise RuntimeError(f"{command[0]} exited {proc.returncode}: {proc.stdout.decode('utf-8', 'replace')}")
    return proc.stdout


def git_state(root):
    head = capture(["git", "rev-parse", "HEAD"], root).decode("ascii").strip()
    status = capture(["git", "status", "--porcelain=v1", "--untracked-files=all", "-z"], root).decode("utf-8").split("\0")
    status = [s for s in status if s]
    clean = all(s.startswith("?? local-reports/") for s in status)
    paths = ["java-lab", "spring-boot-lab", "tools/timezone-matrix"]
    ignored = capture(["git", "ls-files", "--others", "--ignored", "--exclude-standard", "-z", "--",
                       "java-lab/src", "spring-boot-lab/src", "tools/timezone-matrix"], root).decode("utf-8").split("\0")
    if any(p and "__pycache__/" not in p for p in ignored):
        clean = False
    tracked = capture(["git", "ls-files", "-z", "--", *paths], root).decode("utf-8").split("\0")
    inputs = {p: sha(root / p) for p in tracked if p}
    # local-reports changes are deliberately excluded from equality; raw status is archived separately.
    return {"head": head, "clean": clean, "status": [s for s in status if not s.startswith("?? local-reports/")],
            "inputs": inputs}, status


def execute_group(archive, root, module, zone, spec, maven, *, invoke=subprocess.run):
    folder = archive / module / group_name(zone)
    folder.mkdir(parents=True, exist_ok=False)
    args = ["clean", "test", "-D" + spec["parameter"] + "=" + zone]
    command = [maven, *args]
    info = dict(module=module, zone=zone, args=args, command=command, cwd=str(root / module),
                started=now(), ended=None, returncode=None, archived=False, status="FAILED")
    target = root / module / "target" / "surefire-reports"
    try:
        # Preserve any pre-existing reports separately before Maven clean; never count them.
        if target.exists():
            shutil.move(str(target), str(folder / "preexisting-surefire"))
        with (folder / "console.log").open("wb") as log:
            process = invoke(command, cwd=root / module, stdout=log, stderr=subprocess.STDOUT, check=False)
            info["returncode"] = process.returncode
        info["status"] = "COMPLETED" if info["returncode"] == 0 else "FAILED"
    except (OSError, RuntimeError, KeyboardInterrupt) as e:
        info["error"] = type(e).__name__ + ": " + str(e)
        if isinstance(e, KeyboardInterrupt):
            info["status"] = "INTERRUPTED"
    finally:
        try:
            if target.is_dir():
                shutil.copytree(target, folder / "surefire-reports")
                info["archived"] = True
        except OSError as e:
            info["archiveError"] = str(e)
            info["status"] = "FAILED"
        info["ended"] = now()
        write_json(folder / "execution.json", info)
    return info


def write_report(root, result, *, writer=write_json):
    # Only publish the machine PASS after Markdown was written successfully.
    result["checks"]["reportGenerated"] = True
    result["status"] = "PASS" if all(v is True for v in result["checks"].values()) else "FAIL"
    meta = result.get("run", {})
    lines = ["# EXP-05 自动化验收报告", "", f"结论：**{result['status']}**", "",
             f"提交：{meta.get('head', '未知')}；开始：{meta.get('started', '未知')}；结束：{meta.get('ended', '未知')}", "",
             "环境、命令和基线见 environment/、run.json 与 expectations.json。", "",
             "此为工具生成的结果，正式研究验收仍由 AI 复核。", "",
             "| 工程 | JVM 时区 | 执行 | 测试 | 失败 | 错误 | 跳过 | XML | RESULT | CONTROL | OBSERVE |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for g in result["groups"]:
        c, f = g["counts"], g.get("fieldCounts", {})
        lines.append(f"| {g['module']} | {g['zone']} | {g['status']} | {c['tests']} | {c['failures']} | {c['errors']} | {c['skipped']} | {c['xml']} | {f.get('RESULT',0)} | {f.get('CONTROL',0)} | {f.get('OBSERVE',0)} |")
    lines += ["", "## 数量", "", *[f"- {k}: {v}" for k,v in result["counts"].items()],
              "", "## 检查", "", *[f"- {k}: {v if v is not None else 'NOT_EVALUATED'}" for k,v in result["checks"].items()],
              "", "## 差异与错误", ""]
    lines += [f"- {e['code']} {e.get('module') or ''}/{e.get('zone') or ''}: {e['message']}" for e in result["issues"]] or ["无"]
    lines += ["", "## 证据及限制", "", "完整实际输出、差异、警告见 validation.json；运行命令、提交、环境见 run.json、environment/；原始证据哈希见 evidence-hashes.json。",
              "仅验证指定 Windows/JDK/tzdb/框架版本及五种 JVM 时区。未验证 MySQL、Docker、JDK 21 运行时、Spring Cron DST 或全部日期时区。Git 状态与哈希不是防恶意伪造的证明。"]
    try:
        path = root / "report.md"
        tmp = path.with_suffix(".md.tmp")
        tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        tmp.replace(path)
        writer(root / "validation.json", result)
    except (OSError, ValueError) as e:
        result["checks"]["reportGenerated"] = False
        result["status"] = "FAIL"
        (root / "report.md").unlink(missing_ok=True)
        (root / "validation.json").unlink(missing_ok=True)
        print("report error:", e, file=sys.stderr)
        return 2
    return 0 if result["status"] == "PASS" else 1


def change_record(folder, old, new, *, both=True):
    paths = [folder / "console.log"]
    if both:
        paths += list((folder / "surefire-reports").glob("TEST-*.xml"))
    n = 0
    for p in paths:
        data = p.read_bytes()
        if old in data:
            n += data.count(old)
            p.write_bytes(data.replace(old, new))
    if n != (2 if both else 1):
        raise ValueError(f"fault injection expected exact record count, got {n}")


def real_faults(root, manifest):
    """Use private, discarded copies. Only the original archive is deliverable."""
    outcomes = {}
    for case in ("N07", "N08", "N09", "N11", "N13"):
        with tempfile.TemporaryDirectory(prefix="exp05-fault-") as tmp:
            copy = Path(tmp) / "copy"
            shutil.copytree(root, copy)
            try:
                zones = manifest["zones"] if case == "N08" else [manifest["zones"][0]]
                for zone in zones:
                    folder = copy / "java-lab" / group_name(zone)
                    if case == "N09":
                        change_record(folder, b"[A25] CONTROL utcYear=2026", b"[A25] CONTROL utcYear=2027")
                    elif case == "N13":
                        with (folder / "console.log").open("ab") as f:
                            f.write(b"\nfault injection\n")
                    else:
                        change_record(folder, b"[A25] RESULT atYear=2027", b"[A25] RESULT atYear=2026", both=case != "N11")
                if case != "N13":
                    seal(copy)
                observed = validate_matrix(copy, manifest, auxiliary=False)
                checks = observed["checks"]
                codes = [i["code"] for i in observed["issues"]]
                ok = observed["status"] == "FAIL" and {
                    "N07": checks["expectedValuesValid"] is False and checks["crossZoneConsistent"] is False,
                    "N08": checks["expectedValuesValid"] is False and checks["crossZoneConsistent"] is True,
                    "N09": checks["controlsValid"] is False,
                    "N11": "DUAL_SOURCE" in codes,
                    "N13": "HASH" in codes,
                }[case]
                outcomes[case] = {"passed": ok, "actualStatus": observed["status"], "checks": checks, "codes": codes}
            except (OSError, ValueError) as e:
                outcomes[case] = {"passed": False, "error": str(e)}
    return outcomes


def run_matrix(manifest):
    archive = ROOT / "local-reports" / "EXP-05" / (dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8])
    archive.mkdir(parents=True, exist_ok=False)
    env = archive / "environment"
    env.mkdir()
    meta = dict(schema=1, started=now(), ended=None, head=None, matrix=[
        {"module": m, "zone": z} for m in manifest["modules"] for z in manifest["zones"]])
    write_json(archive / "expectations.json", manifest)
    write_json(archive / "run.json", meta)
    exit_error = False
    try:
        before, raw = git_state(ROOT)
        meta["head"] = before["head"]
        write_json(env / "before.json", before)
        (env / "git-before.txt").write_text("\n".join(raw), encoding="utf-8")
        if not before["clean"]:
            raise RuntimeError("worktree not clean; see git-before.txt")
        maven = shutil.which("mvn.cmd" if os.name == "nt" else "mvn") or shutil.which("mvn")
        if not maven or not shutil.which("java"):
            raise RuntimeError("Maven or Java unavailable")
        for name, command in [("maven-version.txt", [maven, "-version"]), ("java-version.txt", ["java", "-version"]),
                              ("python-version.txt", [sys.executable, "--version"])]:
            (env / name).write_bytes(capture(command, ROOT))
        write_json(env / "jvm-env-presence.json", {k: k in os.environ for k in
                   ("JAVA_HOME", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS", "MAVEN_OPTS", "MAVEN_ARGS", "TZ")})
        for k in ("JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS", "MAVEN_ARGS", "TZ"):
            if os.environ.get(k):
                raise RuntimeError("unexpected JVM/Maven environment override: " + k)
        if "Apache Maven " + manifest["baseline"]["maven"] not in (env / "maven-version.txt").read_text(encoding="utf-8") or manifest["baseline"]["java"] not in (env / "java-version.txt").read_text(encoding="utf-8"):
            raise RuntimeError("version baseline mismatch")
        test_cmd = [sys.executable, "-B", "-m", "unittest", "discover", "-s", str(HERE / "tests"), "-v"]
        with (archive / "selftest.log").open("wb") as log:
            p = subprocess.run(test_cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=False)
        test_log = (archive / "selftest.log").read_text(encoding="utf-8")
        match = re.search(r"Ran (\d+) tests?", test_log)
        write_json(archive / "selftest.json", {"command": test_cmd, "returncode": p.returncode,
                                              "tests": int(match[1]) if match else 0})
        if p.returncode or not match or int(match[1]) != 38:
            raise RuntimeError("tool self-test failed")
        for item in meta["matrix"]:
            module, zone = item["module"], item["zone"]
            print(f"=== {module} / {zone} ===", flush=True)
            info = execute_group(archive, ROOT, module, zone, manifest["modules"][module], maven)
            if info["status"] != "COMPLETED" or not info["archived"]:
                raise RuntimeError("matrix stopped after " + module + "/" + zone)
            # Reject malformed or incomplete current groups before continuing.
            from core import validate_group
            group = validate_group(archive, module, zone, manifest["modules"][module], manifest["baseline"])
            if group["issues"]:
                for item in group["issues"]:
                    print(f"  {item['code']}: {item['message']}; expected={item.get('expected')!r}; actual={item.get('actual')!r}",
                          file=sys.stderr)
                raise RuntimeError("group validation failed: " + module + "/" + zone)
    except (OSError, ValueError, RuntimeError, KeyboardInterrupt) as e:
        meta["error"] = type(e).__name__ + ": " + str(e)
        print(meta["error"], file=sys.stderr)
        exit_error = True
    finally:
        try:
            after, raw = git_state(ROOT)
            write_json(env / "after.json", after)
            (env / "git-after.txt").write_text("\n".join(raw), encoding="utf-8")
        except (OSError, RuntimeError, ValueError) as e:
            meta["afterError"] = str(e)
            exit_error = True
        meta["ended"] = now()
        write_json(archive / "run.json", meta)
    seal(archive)
    preliminary = validate_matrix(archive, manifest, auxiliary=False)
    if not exit_error and preliminary["status"] == "PASS":
        write_json(archive / "fault-tests.json", real_faults(archive, manifest))
    seal(archive)
    result = validate_matrix(archive, manifest)
    if exit_error:
        result["checks"]["executionComplete"] = False
        result["issues"].append({"code": "RUN_ERROR", "message": meta.get("error", meta.get("afterError","unknown")), "check": "executionComplete"})
    result["run"] = meta
    result["baseline"] = manifest["baseline"]
    result["toolTests"] = {name: read_json(archive / name) for name in ("selftest.json", "fault-tests.json") if (archive / name).is_file()}
    rc = write_report(archive, result)
    print(f"archive: {archive}\nstatus: {result['status']}")
    return 2 if exit_error or rc == 2 else rc


def verify(archive, manifest):
    result = validate_matrix(archive.resolve(), manifest)
    # Offline verification checks that the original generated report exists and agrees,
    # without rewriting it or relying on it as the source of truth.
    try:
        prior = read_json(archive / "validation.json")
        result["checks"]["reportGenerated"] = ((archive / "report.md").is_file()
             and prior.get("status") == "PASS" and prior.get("checks", {}).get("reportGenerated") is True
             and prior.get("counts") == result["counts"]
             and all(prior.get("checks", {}).get(k) == v for k, v in result["checks"].items() if k != "reportGenerated"))
    except (OSError, ValueError):
        result["checks"]["reportGenerated"] = False
    result["status"] = "PASS" if all(v is True for v in result["checks"].values()) else "FAIL"
    print(json.dumps({"status":result["status"], "checks":result["checks"], "counts":result["counts"], "issues":result["issues"]},
                     ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS" else 1


def main():
    if sys.version_info < (3,11):
        print("Python 3.11+ required", file=sys.stderr)
        return 2
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action")
    v = commands.add_parser("verify")
    v.add_argument("archive", type=Path)
    ns = parser.parse_args()
    manifest = read_json(MANIFEST)
    try:
        return verify(ns.archive, manifest) if ns.action == "verify" else run_matrix(manifest)
    except (OSError, ValueError, RuntimeError, KeyboardInterrupt) as e:
        print(type(e).__name__ + ": " + str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
