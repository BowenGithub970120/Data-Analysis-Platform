"""J05 Pre-flight：三个入口的**实际启动**探测（不是 import 探测）。

## 为什么单独造这个

``python -m backend.<entry>`` 这类阻塞型入口，用 MSYS 的 ``timeout -s INT`` 是**杀不掉**
Windows 原生 python.exe 的（实测：超时后进程仍在跑，父 shell 永远等不到返回）。
本脚本用 ``CREATE_NEW_PROCESS_GROUP`` + ``CTRL_C_EVENT`` 做**优雅停止**验证，
并保留 ``terminate()`` 兜底 —— 顺带把「worker 能否被优雅停止」这条可运维性指标也测了。

## 它产出什么

每个入口三条结论：
1. **能否起来**：启动后 N 秒内是否出现该入口的标志性日志；
2. **优雅停止**：CTRL_C_EVENT 后是否在 10s 内自行退出（退出码 0）—— 计划任务/运维脚本
   场景下没有 Ctrl+C，这条决定是否还需要补停止机制；
3. **HTTP 存活（仅 api）**：``GET /health`` 是否 200。

用法（项目根目录）::

    python backend/scripts/j05_entrypoint_probe.py --all
    python backend/scripts/j05_entrypoint_probe.py --entry worker --seconds 8
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = ROOT / "deliverables" / "gstack" / "_evidence"
# 自己把项目根塞进 sys.path：Git Bash 下写 PYTHONPATH="$PWD" 拿到的是 /c/... 形式，
# Windows python 不认（三进程同跑那一步就栽在这上面，报 No module named 'backend'）。
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

#: 每个入口的「起来了」标志（**首选 ASCII**，因为不同解释器的日志形态不同：
#: 托管版 python 走 structured_logging → 中文被转义成 \uXXXX；项目 venv 走纯文本 → 中文原样）。
#: 下面会自动把中文标志同时生成「原样」和「\uXXXX 转义」两种形态去匹配。
EXPECT_MARKERS = {
    "api": ["Uvicorn running on", "Application startup complete"],
    "scheduler": ["调度进程已启动", "APScheduler 调度器已启动"],
    "worker": ["消费循环启动（worker=", "[JobConsumer]"],
}

#: 各入口的启动观察窗口（秒）。venv 解释器开 DEBUG 日志时 API 启动实测约 25-30s，
#: 窗口给短了会把「还在启动」误判成「起不来」。
BOOT_GRACE = {"api": 75, "scheduler": 60, "worker": 25}


def _marker_variants(m: str) -> list[str]:
    """同时给出标志的原样与 \\uXXXX 转义形态。"""
    escaped = json.dumps(m)[1:-1]
    return [m, escaped] if escaped != m else [m]


CREATE_NEW_PROCESS_GROUP = 0x00000200


def _spawn(entry: str, port: int, extra_env: dict[str, str], log_file: Path) -> subprocess.Popen:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONUNBUFFERED"] = "1"
    env.update(extra_env)

    cmd = [sys.executable, "-m", f"backend.{entry}_main"]
    if entry == "api":
        cmd += ["--host", "127.0.0.1", "--port", str(port)]

    fh = log_file.open("w", encoding="utf-8")
    return subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        env=env,
        stdout=fh,
        stderr=subprocess.STDOUT,
        creationflags=CREATE_NEW_PROCESS_GROUP,
    )


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _marker_hit(text: str, entry: str) -> str | None:
    for m in EXPECT_MARKERS[entry]:
        for v in _marker_variants(m):
            if v in text:
                return m
    return None


def _probe_http_health(port: int, timeout: float = 20.0) -> tuple[bool, str]:
    import urllib.error
    import urllib.request

    deadline = time.time() + timeout
    last = ""
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                return True, f"HTTP {resp.status} / {body[:200]}"
        except Exception as exc:  # noqa: BLE001 - 探测期异常即"还没起来"
            last = f"{type(exc).__name__}: {exc}"
            time.sleep(1.0)
    return False, last


def probe_one(entry: str, seconds: int, port: int) -> dict:
    role = {"api": "api", "scheduler": "scheduler", "worker": "worker"}[entry]
    extra_env = {"PROCESS_ROLE": role, "JOB_BACKEND": "db"}
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOG_DIR / f"entrypoint_{entry}.log"

    print(f"\n{'=' * 70}\n▶ 探测 {entry}_main  (PROCESS_ROLE={role}, JOB_BACKEND=db)\n{'=' * 70}")
    t0 = time.time()
    proc = _spawn(entry, port, extra_env, log_file)
    print(f"  spawn pid={proc.pid}  日志={log_file.relative_to(ROOT).as_posix()}")

    # ---- 1) 启动：轮询标志日志 ----
    marker = None
    deadline = time.time() + BOOT_GRACE[entry]
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        marker = _marker_hit(_read_text(log_file), entry)
        if marker:
            break
        time.sleep(0.5)
    text = _read_text(log_file)
    crashed = "Traceback (most recent call last)" in text
    booted = marker is not None and proc.poll() is None and not crashed
    if crashed:
        print(f"  ❌ 启动期抛异常（日志含 Traceback）：{text.strip().splitlines()[-1][:200]}")
    print(f"  启动标志：{marker!r}  ->  {'✅ 已启动' if booted else '❌ 未观察到启动标志'}")

    # ---- 2) HTTP 存活（仅 api）----
    http_ok, http_msg = (None, "—")
    if entry == "api" and booted:
        http_ok, http_msg = _probe_http_health(port)
        print(f"  /health：{'✅' if http_ok else '❌'} {http_msg}")

    # ---- 3) 优雅停止（Windows：CREATE_NEW_PROCESS_GROUP 会禁用 CTRL+C，只能发 CTRL_BREAK）----
    graceful = False
    if proc.poll() is None:
        sig = getattr(signal, "CTRL_BREAK_EVENT", None)
        try:
            os.kill(proc.pid, sig) if sig is not None else proc.terminate()
        except Exception as exc:  # noqa: BLE001
            print(f"  发送停止信号失败：{type(exc).__name__}: {exc}")
        try:
            rc = proc.wait(timeout=10)
            graceful = rc == 0
            print(
                f"  CTRL_BREAK_EVENT 后 {time.time() - t0:.1f}s 自行退出，rc={rc} -> {'✅ 优雅停止' if graceful else '⚠ 退出码非 0'}"
            )
        except subprocess.TimeoutExpired:
            print("  CTRL_BREAK_EVENT 后 10s 仍未退出 -> ❌ 无法优雅停止，改为硬终止")
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
    else:
        rc = proc.returncode
        graceful = rc == 0
        print(f"  进程自行结束 rc={rc}（未到停止阶段）")

    text = _read_text(log_file)
    tail = [ln for ln in text.splitlines() if ln.strip()][-6:]
    return {
        "entry": f"{entry}_main",
        "pid": proc.pid,
        "booted": booted,
        "marker": marker,
        "http_health_ok": http_ok,
        "http_health_msg": http_msg,
        "graceful_stop": graceful,
        "exit_code": proc.returncode,
        "log_file": log_file.relative_to(ROOT).as_posix(),
        "log_tail": tail,
    }


def probe_trio(hold: int, port: int) -> dict:
    """**三进程同跑**验收：api(PROCESS_ROLE=api) + scheduler + worker 同时在场。

    单独能起来 ≠ 三进程形态能跑 （端口冲突、同库写锁、调度器与 worker 抢锁都可能
    只在同时起时才暴露）。这里真正把三个一起拉起来，压一批作业让他们协同消费，
    然后一起停掉。
    """
    from backend.src.shared.core.jobs import store

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    print(f"\n{'=' * 70}\n▶ 三进程同跑验收（hold={hold}s，api 端口 {port}）\n{'=' * 70}")

    # 先投作业，再看三个进程起来后能不能协同把它吃掉
    store.enqueue("ping", {"msg": "j05-trio-smoke", "seq": 1}, idempotency_key="j05-trio-1")

    procs: dict[str, subprocess.Popen] = {}
    for entry in ("api", "scheduler", "worker"):
        env = {"PROCESS_ROLE": entry, "JOB_BACKEND": "db"}
        lf = LOG_DIR / f"trio_{entry}.log"
        p = _spawn(entry, port, env, lf)
        procs[entry] = p
        print(f"  spawn {entry:9s} pid={p.pid}")

    # 等三个都起来（用各自的启动标志）
    ready, t0 = {}, time.time()
    for entry, p in procs.items():
        lf = LOG_DIR / f"trio_{entry}.log"
        ok = False
        while time.time() - t0 < BOOT_GRACE[entry] + 30:
            if p.poll() is not None:
                break
            if _marker_hit(_read_text(lf), entry):
                ok = True
                break
            time.sleep(0.5)
        ready[entry] = ok
        print(f"  {'✅' if ok else '❌'} {entry:9s} 启动标志命中={ok}")

    http_ok, http_msg = _probe_http_health(port, timeout=30)
    print(f"  /health：{'✅' if http_ok else '❌'} {http_msg}")

    time.sleep(max(hold, 5))
    stats = store.stats()
    rows = None
    conn = store._connect()
    try:
        rows = conn.execute(
            "SELECT id, status, attempts, claimed_by, substr(result,1,50) FROM worker_jobs ORDER BY id"
        ).fetchall()
    finally:
        conn.close()
    print(f"  worker_jobs 状态：{stats}")
    for r in rows or []:
        print(f"    {r}")

    # 一起停
    stopped = {}
    for entry, p in procs.items():
        if p.poll() is None:
            sig = getattr(signal, "CTRL_BREAK_EVENT", None)
            try:
                os.kill(p.pid, sig) if sig is not None else p.terminate()
            except Exception:  # noqa: BLE001
                pass
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.terminate()
        stopped[entry] = {"pid": p.pid, "exit_code": p.returncode, "alive_after_stop": p.poll() is None}
        print(f"  stop {entry:9s} rc={p.returncode}")

    return {
        "ready": ready,
        "http_health_ok": http_ok,
        "http_health_msg": http_msg,
        "queue_stats": stats,
        "rows": [list(r) for r in (rows or [])],
        "stopped": stopped,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="J05 三入口启动探测")
    ap.add_argument("--entry", choices=("api", "scheduler", "worker"), default=None)
    ap.add_argument("--all", action="store_true", help="按顺序探测三个入口")
    ap.add_argument("--seconds", type=int, default=12, help="每个入口观察秒数")
    ap.add_argument("--port", type=int, default=8099, help="api 探测端口（避开生产 8002）")
    ap.add_argument("--trio", action="store_true", help="追加：三个进程**同时**跑一次的形态验收")
    ap.add_argument("--hold", type=int, default=20, help="--trio 时三进程共同存活的秒数")
    args = ap.parse_args()

    results = [
        probe_one(e, args.seconds, args.port)
        for e in (["api", "scheduler", "worker"] if (args.all or not args.entry) else [args.entry])
    ]

    trio = None
    if args.trio:
        trio = probe_trio(args.hold, args.port)

    print("\n" + "=" * 70)
    print(json.dumps({"entrypoints": results, "trio": trio}, ensure_ascii=False, indent=2))
    print("=" * 70)
    ok = all(r["booted"] for r in results)
    if trio is not None:
        ok = ok and all(trio["ready"].values()) and trio["http_health_ok"]
    print(f"\n总判定：{'✅ 全部可独立启动' if ok else '❌ 存在无法启动的入口'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
