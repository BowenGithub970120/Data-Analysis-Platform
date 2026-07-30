"""驱动：对 MLA 两个指标分「早期窗口 + 近期窗口」抓取，规避单次查询 ~3400 条上限。

MLA /report/5 单次查询（fromDate 早）最多返回约 3400 条（≈ 到 2024-07），
因此用两个窗口：
  - fromDate=2015-01-01  → 2015 起（到 ~2024-07）
  - fromDate=2024-07-01  → 近期（~2024-07 起到最新，约 2025-09）
两窗口按 calendar_date 去重合并到同一指标键下。

每个子进程只抓 5 页（约 2 分钟），降低被 API/沙箱静默掐断的概率；
进度文件 _mla_progress.json 按 "{ind}|{fromDate}" 记录“下一页”，重跑自动续抓。
所有窗口都标记 DONE（progress == -1）后本驱动退出。

用法（后台运行，被杀后重跑同一条命令即可）：
    python _mla_driver.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRESS = os.path.join(HERE, "_mla_progress.json")
PAGES_PER_BATCH = 5
WINDOWS = {
    4: ["2015-01-01", "2024-07-01"],  # Heavy Steer → Australia / Novillo (1)
    3: ["2015-01-01", "2024-07-01"],  # Feeder Steer → Australia / Novillo (2)
}


def all_done(prog: dict) -> bool:
    for ind, fds in WINDOWS.items():
        for fd in fds:
            if prog.get(f"{ind}|{fd}") != -1:
                return False
    return True


def main() -> int:
    for _ in range(400):  # 上限保护
        try:
            prog = json.load(open(PROGRESS, encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            prog = {}
        if all_done(prog):
            print("ALL DONE", flush=True)
            return 0
        for ind, fds in WINDOWS.items():
            for fd in fds:
                key = f"{ind}|{fd}"
                if prog.get(key) == -1:
                    continue
                print(f"=== batch ind={ind} fromDate={fd} ===", flush=True)
                try:
                    subprocess.run(
                        [sys.executable, os.path.join(HERE, "_mla_fetch.py"),
                         str(ind), str(PAGES_PER_BATCH), fd],
                        check=False,
                    )
                except Exception as e:  # noqa: BLE001
                    print("driver subprocess err:", e, flush=True)
    print("REACHED MAX ITER", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
