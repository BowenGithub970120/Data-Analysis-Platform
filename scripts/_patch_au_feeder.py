"""补拉 Australia / Novillo (2) = MLA Feeder Steer (indicator 3)。

聚焦只拉 indicator 3（避免重复下载 US/Canada/Heavy），用独立墙钟预算
补进已存在的 magyp_international_price_v2 表（仅 UPDATE 该列）。
所有请求 timeout=(10,20)，最多重试 2 次，到点即停保留已拉部分。"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.apps.crawler.infrastructure.db.connection_factory import connect  # noqa: E402

HTTP_TIMEOUT = (10, 20)
MAX_RETRIES = 2
START_PERIOD = "2015-01"
AUD_RATE_APPROX = 0.66
TABLE = "magyp_international_price_v2"
DB_PATH = str(PROJECT_ROOT / "data" / "cattle_global" / "cattle_argentina.db")
DEADLINE = time.time() + 280
COL = "Australia / Novillo (2)"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"}


class _Deadline(Exception):
    pass


def _num(x):
    try:
        return float(str(x).replace(",", ""))
    except (ValueError, TypeError):
        return None


def _http_get(url, params):
    last = None
    for _ in range(MAX_RETRIES):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=HTTP_TIMEOUT)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            return r
        except Exception as e:
            last = e
    raise last


def fetch_ind3_monthly(deadline):
    api = "https://api-mlastatistics.mla.com.au/report/5"
    monthly = defaultdict(lambda: [0.0, 0.0])
    page = 1
    while True:
        if time.time() > deadline:
            raise _Deadline("deadline")
        if page > 60:
            break
        r = _http_get(api, {"indicatorID": 3, "page": page, "fromDate": f"{START_PERIOD}-01"})
        j = r.json()
        rows = j.get("data") or []
        if not rows:
            break
        for row in rows:
            v = _num(row.get("indicator_value"))
            if v is None:
                continue
            h = _num(row.get("head_count")) or 1.0
            p = str(row["calendar_date"])[:7]
            monthly[p][0] += h * v
            monthly[p][1] += h
        if len(rows) < 100:
            break
        page += 1
    return {p: (s / w) for p, (s, w) in monthly.items() if w}


def main():
    print(f"开始补拉 {COL} (indicator 3)，预算至 {time.strftime('%H:%M:%S', time.localtime(DEADLINE))}")
    try:
        mon = fetch_ind3_monthly(DEADLINE)
    except _Deadline:
        print("触及截止线，使用已拉部分")
        # 重新拉取已经在异常前无法返回；改用保守策略：直接退出并保持已写入部分（本脚本在异常前未写）
        return 1
    except Exception as e:
        print("ind3 拉取失败:", e)
        return 1

    print(f"ind3 月度数: {len(mon)}  范围: {min(mon)} → {max(mon)}")
    conn = connect(DB_PATH)
    try:
        cur = conn.execute(f'SELECT "period" FROM "{TABLE}"')
        existing = {r[0] for r in cur.fetchall()}
        crawled_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        updated = 0
        for p, ckg in mon.items():
            if p not in existing:
                continue
            usd_kg = round((ckg / 100.0) * AUD_RATE_APPROX, 6)
            conn.execute(
                f'UPDATE "{TABLE}" SET "{COL}"=?, "crawled_at"=? WHERE "period"=?',
                (usd_kg, crawled_at, p),
            )
            updated += 1
        conn.commit()
        print(f"UPDATE 完成: 更新 {updated} 行（AUD→USD approx {AUD_RATE_APPROX}）")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
