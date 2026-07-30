"""临时辅助：分块抓取 MLA NLRS 指标原始行到本地缓存（规避 API 速率限制）。

MLA /report/5 每次最多返回 100 行，且对短时高频/累计请求会限速并直接掐断进程
（无 Python 异常，stdout 缓冲丢失）。因此本脚本：

1. 按 calendar_date 去重，使重复运行幂等（不会产生重复行）；
2. 每次运行只抓取有限页数（MAX_PAGES），抓取完即干净退出，避免被掐断；
3. 通过进度文件 _mla_progress.json 记录“下一个待抓页码”，被掐断后可续抓；
4. 每抓一页即写入缓存与进度，断点不丢数据。

输出缓存文件 scripts/_mla_cache.json，格式 {indicator_id: [row, ...]}（row 含 calendar_date）。
正式重建脚本 rebuild_arg_international_v2.py 可通过 MLA_CACHE 环境变量复用该缓存。

用法：
    python _mla_fetch.py <indicator_id> [max_pages]
"""
import json
import os
import sys
import time

import requests

H = {"User-Agent": "Mozilla/5.0"}
API = "https://api-mlastatistics.mla.com.au/report/5"
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_mla_cache.json")
PROGRESS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_mla_progress.json")
SLEEP = 2.5  # 页间礼貌性等待（秒）
MAX_PAGES = 12  # 单次运行最多抓取的页数（避免被 API 掐断）


def load_cache():
    try:
        return json.load(open(CACHE, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def load_progress():
    try:
        return json.load(open(PROGRESS, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def main():
    ind = int(sys.argv[1])
    if len(sys.argv) > 2:
        max_pages = int(sys.argv[2])
    else:
        max_pages = MAX_PAGES
    # 可选第三个参数：fromDate 窗口（MLA 单次查询有记录上限 ~3400 条，
    # 用更晚的 fromDate 可抓取更近的窗口，与早期窗口按 calendar_date 去重合并）。
    from_date = sys.argv[3] if len(sys.argv) > 3 else "2015-01-01"
    key = f"{ind}|{from_date}"

    cache = load_cache()
    store_key = str(ind)  # 同一指标的不同 fromDate 窗口合并到同一键下
    cache.setdefault(store_key, [])
    # 用 calendar_date 去重建索引，保证幂等（跨窗口合并）
    seen = {row.get("calendar_date"): row for row in cache[store_key]}

    progress = load_progress()
    start_page = int(progress.get(key, 1))

    pages_done = 0
    page = start_page
    while pages_done < max_pages:
        try:
            r = requests.get(
                API,
                params={"indicatorID": ind, "fromDate": from_date, "page": page},
                headers=H,
                timeout=30,
            )
            payload = r.json()
        except Exception as e:  # 网络被掐断等
            print(f"ERR ind={ind} page={page}: {e}", flush=True)
            break
        rows = payload.get("data") or []
        for row in rows:
            seen[row.get("calendar_date")] = row
        # 每页即时落盘（缓存 + 进度），断点不丢
        cache[store_key] = list(seen.values())
        progress[key] = page + 1
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
        json.dump(progress, open(PROGRESS, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"ind={ind} fd={from_date} page={page} got={len(rows)} unique_total={len(seen)}", flush=True)
        pages_done += 1
        if len(rows) < 100:
            # 末页，抓取完成
            progress[key] = -1  # 标记完成
            json.dump(progress, open(PROGRESS, "w", encoding="utf-8"), ensure_ascii=False)
            print(f"DONE ind={ind} total_unique={len(seen)}", flush=True)
            return
        page += 1
        time.sleep(SLEEP)

    print(f"CHECKPOINT ind={ind} next_page={progress.get(key)} unique_total={len(seen)}", flush=True)


if __name__ == "__main__":
    main()
