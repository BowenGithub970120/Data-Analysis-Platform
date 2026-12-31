#!/usr/bin/env python3
"""最小本地告警（ADR-050 决策 4 / ROADMAP Phase 1 第 4 项）。

把三处已有的只读信号收敛成一份本地告警，不等「出大事才发现」：
  1. canary 异常：j05_canary_check.py --json --no-log 的 rc!=0 或 findings 含 🟡/🟠/🔴；
  2. 进程掉线：--target 指定的 /health 端点（复用 health_probe.probe_once）；
  3. 备份失败：db_backup.py --verify 非零 / manifest.failures 非空 / 最新快照超过新鲜度阈值。

本地通知（零外部依赖，旁路只读，不写生产库）：
  - JSONL 告警日志（默认 ~/Desktop/ART-alerts/alerts.jsonl；--log / ART_ALERT_LOG 覆盖）；
  - stdout 汇总（可被计划任务/日志采集器捕获）；
  - --toast：Windows 本机弹窗（best-effort，失败只记日志不阻断）；
  - 去重冷却：同一 key 在冷却期内只通知一次；告警恢复时记一条 resolved。

用法：
    python backend/scripts/minimal_alert.py
    python backend/scripts/minimal_alert.py --target http://127.0.0.1:8002/health --toast
    python backend/scripts/minimal_alert.py --report <json-path>
    python backend/scripts/minimal_alert.py --self-test

退出码：0 = 无活跃告警；1 = 存在活跃告警；2 = 自测失败。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "backend" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from health_probe import probe_once  # noqa: E402

DEFAULT_LOG = Path(os.environ.get("ART_ALERT_LOG") or (Path.home() / "Desktop" / "ART-alerts" / "alerts.jsonl"))
DEFAULT_BACKUP_ROOT = Path(os.environ.get("ART_DB_BACKUP_DIR") or (Path.home() / "Desktop" / "ART-db-backups"))
DEFAULT_BACKUP_MAX_AGE_HOURS = 24.0
DEFAULT_COOLDOWN_MINUTES = 60
ALERT_LEVELS = frozenset({"🟡", "🟠", "🔴"})


@dataclass(frozen=True)
class Alert:
    key: str
    category: str
    severity: str
    summary: str
    detail: str = ""

    def as_record(self, event: str, ts: str) -> dict[str, Any]:
        return {"ts": ts, "event": event, **asdict(self)}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(ts: datetime) -> str:
    return ts.isoformat(timespec="seconds")


def _force_utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        rec = getattr(stream, "reconfigure", None)
        if callable(rec):
            try:
                rec(encoding="utf-8")
            except (ValueError, OSError):
                pass


def _run_py(script: str, args: list[str], timeout: int) -> tuple[int, str]:
    """调用同目录只读脚本，返回 (退出码, 合并输出)。"""
    try:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / script), *args],
            cwd=REPO,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return proc.returncode, (proc.stdout + proc.stderr).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, f"{type(exc).__name__}: {exc}"


# ── 三个纯判定函数（可独立自测，不碰生产数据） ──────────────────────────────


def evaluate_canary(payload: dict[str, Any] | None, rc: int, raw: str) -> list[Alert]:
    """canary 异常：只看 🟡/🟠/🔴 findings，以及脚本自身失败。"""
    if not isinstance(payload, dict):
        return [
            Alert(
                key="canary:probe_error",
                category="canary",
                severity="critical",
                summary="canary 巡检脚本未能产出 JSON",
                detail=f"rc={rc}; {(raw or '')[-300:]}",
            )
        ]
    alerts = [
        Alert(
            key=f"canary:{f.get('id', 'unknown')}",
            category="canary",
            severity="critical" if f.get("level") == "🔴" else "warning",
            summary=f"{f.get('id', '?')} {f.get('name', '')} = {f.get('value', '')}",
            detail=str(f.get("action", "")),
        )
        for f in payload.get("findings", [])
        if isinstance(f, dict) and f.get("level") in ALERT_LEVELS
    ]
    if rc not in (0, 1, 2):
        alerts.append(
            Alert(
                key="canary:probe_error",
                category="canary",
                severity="critical",
                summary=f"canary 巡检异常退出（rc={rc}）",
                detail=raw[-300:],
            )
        )
    return alerts


def evaluate_process(target: str, record: dict[str, Any]) -> list[Alert]:
    """进程掉线：health_probe 的 ok=False 即告警。"""
    if record.get("ok"):
        return []
    return [
        Alert(
            key=f"process_down:{target}",
            category="process",
            severity="critical",
            summary=f"健康端点不可达：{target}",
            detail=f"status={record.get('status_code')}; error={record.get('error')}",
        )
    ]


def evaluate_backup(
    manifest: dict[str, Any] | None,
    age_hours: float | None,
    verify_rc: int,
    verify_output: str,
    max_age_hours: float,
) -> list[Alert]:
    """备份失败：校验失败 / 部分库失败 / 快照缺失 / 过期。"""
    alerts: list[Alert] = []
    if verify_rc != 0:
        alerts.append(
            Alert(
                key="backup:verify_failed",
                category="backup",
                severity="critical",
                summary="最近一次备份快照未通过完整性校验（db_backup.py --verify）",
                detail=verify_output[-400:],
            )
        )
    if manifest is None:
        alerts.append(
            Alert(
                key="backup:missing",
                category="backup",
                severity="critical",
                summary="备份根下没有可解析的 manifest.json",
                detail="每日 03:00 备份计划任务可能未执行",
            )
        )
    else:
        failures = manifest.get("failures") or []
        if failures:
            alerts.append(
                Alert(
                    key="backup:partial_failure",
                    category="backup",
                    severity="critical",
                    summary=f"备份存在 {len(failures)} 个失败库",
                    detail="; ".join(str(x) for x in failures)[:400],
                )
            )
    if age_hours is None or age_hours > max_age_hours:
        alerts.append(
            Alert(
                key="backup:stale",
                category="backup",
                severity="warning",
                summary="备份新鲜度超阈值",
                detail=f"age_hours={'N/A' if age_hours is None else round(age_hours, 2)} > {max_age_hours}h",
            )
        )
    return alerts


# ── 采集 ────────────────────────────────────────────────────────────────────


def collect_canary(baseline_file: Path | None = None) -> list[Alert]:
    args = ["--json", "--no-log"]
    if baseline_file is not None:
        args.extend(["--baseline-file", str(baseline_file)])
    rc, raw = _run_py("j05_canary_check.py", args, timeout=180)
    payload: dict[str, Any] | None = None
    # canary --json 输出中出现首行 '{' 起即 JSON 对象；避免非 JSON 前缀干扰
    idx = raw.find("{")
    if idx >= 0:
        try:
            parsed = json.loads(raw[idx:])
            if isinstance(parsed, dict):
                payload = parsed
        except json.JSONDecodeError:
            payload = None
    return evaluate_canary(payload, rc, raw)


def collect_processes(targets: list[str], timeout: float) -> list[Alert]:
    alerts: list[Alert] = []
    for target in targets:
        try:
            record = probe_once(target, timeout)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            record = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        alerts.extend(evaluate_process(target, record))
    return alerts


def _newest_manifest(backup_root: Path) -> tuple[dict[str, Any] | None, float | None]:
    if not backup_root.is_dir():
        return None, None
    dirs = sorted((p for p in backup_root.iterdir() if p.is_dir()), key=lambda p: p.name)
    if not dirs:
        return None, None
    latest = dirs[-1]
    manifest_path = latest / "manifest.json"
    if not manifest_path.is_file():
        return None, (time.time() - latest.stat().st_mtime) / 3600
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, (time.time() - latest.stat().st_mtime) / 3600
    created = manifest.get("created_at")
    age: float | None = None
    if isinstance(created, str):
        try:
            age = (datetime.now() - datetime.fromisoformat(created)).total_seconds() / 3600
        except ValueError:
            pass
    if age is None:
        age = (time.time() - latest.stat().st_mtime) / 3600
    return manifest if isinstance(manifest, dict) else None, age


def collect_backup(backup_root: Path, max_age_hours: float) -> list[Alert]:
    rc, output = _run_py("db_backup.py", ["--verify"], timeout=300)
    manifest, age = _newest_manifest(backup_root)
    return evaluate_backup(manifest, age, rc, output, max_age_hours)


# ── 本地通知 + 去重 ─────────────────────────────────────────────────────────


def _load_state(path: Path) -> dict[str, dict[str, str]]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_state(path: Path, state: dict[str, dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _toast(title: str, body: str) -> tuple[bool, str]:
    """Windows 本机弹窗（best-effort，环境变量传参避免命令注入）。"""
    if sys.platform != "win32":
        return False, "non-windows"
    ps = (
        "[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime] | Out-Null; "
        "$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
        "[Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
        "$n = $t.GetElementsByTagName('text'); "
        "$n.Item(0).AppendChild($t.CreateTextNode($env:ART_ALERT_TITLE)) | Out-Null; "
        "$n.Item(1).AppendChild($t.CreateTextNode($env:ART_ALERT_BODY)) | Out-Null; "
        "$toast = [Windows.UI.Notifications.ToastNotification]::new($t); "
        "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('ART Minimal Alert').Show($toast)"
    )
    env = dict(os.environ, ART_ALERT_TITLE=title, ART_ALERT_BODY=body[:240])
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        return proc.returncode == 0, (proc.stderr or "").strip()[:200]
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"{type(exc).__name__}: {exc}"


def notify(
    alerts: list[Alert],
    log_path: Path,
    cooldown_minutes: float = DEFAULT_COOLDOWN_MINUTES,
    toast: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    """写 JSONL + 状态去重；返回本次实际发出的事件列表。"""
    now = now or _utc_now()
    state_path = log_path.with_name("alert-state.json")
    state = _load_state(state_path)
    active = {a.key: a for a in alerts}
    emitted: list[dict[str, Any]] = []

    for key, alert in active.items():
        prev = state.get(key)
        cooldown_ok = (
            prev is None
            or prev.get("status") != "firing"
            or (now - datetime.fromisoformat(prev["last_notified"])).total_seconds() >= cooldown_minutes * 60
        )
        if cooldown_ok:
            emitted.append(alert.as_record("firing", _iso(now)))
            state[key] = {"status": "firing", "last_notified": _iso(now), "summary": alert.summary}

    for key, prev in list(state.items()):
        if prev.get("status") == "firing" and key not in active:
            emitted.append(
                {
                    "ts": _iso(now),
                    "event": "resolved",
                    "key": key,
                    "category": "",
                    "severity": "info",
                    "summary": f"已恢复：{prev.get('summary', key)}",
                    "detail": "",
                }
            )
            state[key] = {"status": "resolved", "last_notified": _iso(now), "summary": prev.get("summary", "")}

    if emitted:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as handle:
            for record in emitted:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        _save_state(state_path, state)
        if toast:
            firing = [r for r in emitted if r["event"] == "firing"]
            if firing:
                ok, err = _toast(
                    f"ART 最小告警：{len(firing)} 项异常",
                    "\n".join(f"· {r['summary']}" for r in firing[:4]),
                )
                if not ok:
                    with log_path.open("a", encoding="utf-8") as handle:
                        handle.write(
                            json.dumps(
                                {"ts": _iso(now), "event": "toast_failed", "detail": err},
                                ensure_ascii=False,
                            )
                            + "\n"
                        )
    return {"active": len(active), "emitted": emitted, "log": str(log_path)}


# ── 自测 ────────────────────────────────────────────────────────────────────


def self_test() -> int:
    checks: list[tuple[str, bool]] = []
    canary_ok = evaluate_canary({"findings": [{"level": "✅", "id": "P1"}]}, 0, "")
    canary_bad = evaluate_canary(
        {
            "findings": [
                {"id": "P1", "name": "进程拓扑", "value": "api=0", "level": "🟠", "action": "补起进程"},
                {"id": "D0", "name": "库读取", "value": "err", "level": "🔴", "action": "回滚"},
            ]
        },
        1,
        "",
    )
    checks.append(("canary 判级（绿不告 / 橙红告 2 条）", not canary_ok and len(canary_bad) == 2))
    checks.append(("canary 脚本崩溃兜底", len(evaluate_canary(None, 127, "boom")) == 1))

    checks.append(
        (
            "进程掉线判定",
            not evaluate_process("http://x/health", {"ok": True})
            and len(evaluate_process("http://x/health", {"ok": False, "error": "refused"})) == 1,
        )
    )
    b_ok = evaluate_backup({"failures": []}, 2.0, 0, "ok", 24.0)
    b_bad = evaluate_backup({"failures": ["a.db: locked"]}, 30.0, 1, "verify failed", 24.0)
    checks.append(("备份判定（新鲜无告 / 校验+失败+过期 3 条）", not b_ok and len(b_bad) == 3))

    # 去重 + 恢复（临时目录，绝不写生产告警日志）
    with tempfile.TemporaryDirectory(prefix="art-minimal-alert-selftest-") as tmp:
        log = Path(tmp) / "alerts.jsonl"
        t0 = datetime(2026, 12, 31, 0, 0, tzinfo=timezone.utc)
        sample = [Alert("process_down:http://x/health", "process", "critical", "掉线")]
        r1 = notify(sample, log, cooldown_minutes=60, now=t0)
        r2 = notify(sample, log, cooldown_minutes=60, now=t0 + timedelta(minutes=10))
        r3 = notify([], log, cooldown_minutes=60, now=t0 + timedelta(minutes=20))
        checks.append(
            (
                "去重冷却与恢复记录",
                len(r1["emitted"]) == 1
                and len(r2["emitted"]) == 0
                and len(r3["emitted"]) == 1
                and r3["emitted"][0]["event"] == "resolved",
            )
        )
        checks.append(("JSONL 落盘 2 行", len(log.read_text(encoding="utf-8").strip().splitlines()) == 2))

    for name, ok in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    passed = sum(1 for _, ok in checks if ok)
    print(f"SELF_TEST_PASS {passed}/{len(checks)}")
    return 0 if passed == len(checks) else 2


def main() -> int:
    _force_utf8_console()
    ap = argparse.ArgumentParser(description="最小本地告警（canary / 进程掉线 / 备份失败）")
    ap.add_argument("--target", action="append", default=[], help="/health URL，可重复；不传则跳过进程检查")
    ap.add_argument("--timeout", type=float, default=5.0, help="健康端点超时（秒）")
    ap.add_argument("--log", type=Path, default=DEFAULT_LOG, help="JSONL 告警日志路径")
    ap.add_argument("--backup-root", type=Path, default=DEFAULT_BACKUP_ROOT, help="备份根")
    ap.add_argument("--backup-max-age-hours", type=float, default=DEFAULT_BACKUP_MAX_AGE_HOURS)
    ap.add_argument("--cooldown-minutes", type=float, default=DEFAULT_COOLDOWN_MINUTES)
    ap.add_argument("--baseline-file", type=Path, default=None, help="传给 canary 的基线文件")
    ap.add_argument("--toast", action="store_true", help="Windows 本机弹窗（best-effort）")
    ap.add_argument("--skip-canary", action="store_true", help="跳过 canary 检查（便于单项排障）")
    ap.add_argument("--skip-backup", action="store_true", help="跳过备份检查（便于单项排障）")
    ap.add_argument("--report", type=Path, default=None, help="把本次结果写成 JSON（证据用）")
    ap.add_argument("--self-test", action="store_true", help="纯内存/临时目录自测，不碰生产数据")
    args = ap.parse_args()

    if args.self_test:
        return self_test()

    alerts: list[Alert] = []
    sources: dict[str, Any] = {"targets": args.target}
    if not args.skip_canary:
        alerts.extend(collect_canary(args.baseline_file))
        sources["canary"] = "checked"
    if args.target:
        alerts.extend(collect_processes(args.target, args.timeout))
        sources["process"] = "checked"
    else:
        sources["process"] = "skipped:no-target"
    if not args.skip_backup:
        alerts.extend(collect_backup(args.backup_root, args.backup_max_age_hours))
        sources["backup"] = "checked"

    result = notify(alerts, args.log, cooldown_minutes=args.cooldown_minutes, toast=args.toast)
    payload = {
        "ts": _iso(_utc_now()),
        "sources": sources,
        "active_alerts": [asdict(a) for a in alerts],
        "emitted_events": result["emitted"],
        "log": result["log"],
        "verdict": "ALERT" if alerts else "OK",
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"[minimal-alert] {payload['verdict']}｜活跃 {len(alerts)}｜本次通知 {len(result['emitted'])}｜日志 {result['log']}"
    )
    for a in alerts:
        print(f"  · [{a.severity}] {a.key}: {a.summary}")
    return 1 if alerts else 0


if __name__ == "__main__":
    sys.exit(main())
