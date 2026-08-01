"""Japan e-Stat API 实测脚本 — 验证搜索和下载功能。

用法:
    cd backend
    python src/apps/crawler/cattle_global/infrastructure/adapters/test_estat_live.py

输出: 每个统计表的 API 返回状态、最新日期、错误信息。
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from typing import Any

import aiohttp

# ── 常量（从 japan_estat.py 复制，避免导入时触发 DB/sqlite3 依赖） ──

APP_ID: str = "9f29f4258cb7d9e596b2b2bc8921bab82f71a2b5"
ESTAT_BASE: str = "https://api.e-stat.go.jp/rest/3.0/app/json"
STATS_FIELD: str = "04"

# 预定义统计表 ID（2026-08-01 更新：新增 R3-R6 年度价格表和屠宰统计）
ESTAT_STATS_IDS: list[dict[str, str]] = [
    # ── 屠宰统计 ──
    {
        "id": "0003368795",
        "name": "Cattle Slaughter (Long-term 1985-2017)",
        "category": "slaughter",
    },
    {
        "id": "0001995490",
        "name": "Cattle Slaughter R3 (by market)",
        "category": "slaughter",
    },
    {
        "id": "0002066132",
        "name": "Cattle Slaughter R4 (by market)",
        "category": "slaughter",
    },
    {
        "id": "0002111136",
        "name": "Cattle Slaughter R5 (by scale)",
        "category": "slaughter",
    },
    {
        "id": "0004037204",
        "name": "Cattle Slaughter R6 (by scale)",
        "category": "slaughter",
    },
    # ── 生产统计 ──
    {
        "id": "0003368795",
        "name": "Beef Production (Long-term 1985-2017)",
        "category": "production",
    },
    # ── 价格统计 ──
    {
        "id": "0003368797",
        "name": "Beef Wholesale Price (Long-term 1996-2017)",
        "category": "price",
    },
    {
        "id": "0001995492",
        "name": "Beef Wholesale Price R3",
        "category": "price",
    },
    {
        "id": "0002066133",
        "name": "Beef Wholesale Price R4",
        "category": "price",
    },
    {
        "id": "0002111149",
        "name": "Beef Wholesale Price R5",
        "category": "price",
    },
    {
        "id": "0004037209",
        "name": "Beef Wholesale Price R6",
        "category": "price",
    },
    # ── 存栏统计 ──
    {
        "id": "0002115803",
        "name": "Cattle Inventory (Reiwa 5, 1960-2023)",
        "category": "inventory",
    },
]

# 价格搜索关键词
PRICE_SEARCH_KEYWORDS: list[str] = [
    "畜産物流通調査 確報 牛肉",
    "牛肉 卸売価格 確報",
    "牛肉 卸売 価格 確報",
]

# ── 辅助函数 ──


def _is_price_stats_title(title: str) -> bool:
    if not title:
        return False
    return any(kw in title for kw in ["食肉卸売市場", "畜産物流通", "牛肉 卸売"])


def _format_estat_time(time_code: str) -> str:
    """e-Stat 时间编码 → ISO 日期字符串。"""
    if not time_code:
        return ""
    tc = str(time_code).strip()
    if len(tc) >= 4:
        year = tc[:4]
        month = tc[4:6] if len(tc) >= 6 else "01"
        day = tc[6:8] if len(tc) >= 8 else "01"
        try:
            m = int(month)
            if m < 1 or m > 12:
                month = "01"
        except ValueError:
            month = "01"
        try:
            d = int(day)
            if d < 1 or d > 31:
                day = "01"
        except ValueError:
            day = "01"
        return f"{year}-{month}-{day}"
    return tc


def _extract_time_range_from_meta(class_inf: dict) -> str:
    """从 CLASS_INF 中提取时间维度范围。"""
    class_objs = class_inf.get("CLASS_OBJ", [])
    if isinstance(class_objs, dict):
        class_objs = [class_objs]

    for obj in class_objs:
        obj_id = obj.get("@id", "")
        if obj_id == "time":
            classes = obj.get("CLASS", [])
            if isinstance(classes, dict):
                classes = [classes]
            if classes:
                first = classes[0].get("@name", "")
                last = classes[-1].get("@name", "")
                if first and last:
                    return f"{first} ～ {last} ({len(classes)} time periods)"
        elif obj_id == "cat01":
            # 对于 cat01_cat02 类型，cat01 可能是年份维度
            classes = obj.get("CLASS", [])
            if isinstance(classes, dict):
                classes = [classes]
            if classes:
                first = classes[0].get("@name", "")
                last = classes[-1].get("@name", "")
                if first and last:
                    return f"cat01: {first} ～ {last} ({len(classes)} periods)"
    return "N/A"


def _extract_latest_date_from_values(
    values: list[dict],
    class_inf: dict,
    dim_type: str,
) -> tuple[str | None, str | None]:
    """从 VALUE 数组 + CLASS_INF 中提取最早和最新日期。

    对于 time_area_cat01: 直接用 time code 转换
    对于 cat01_cat02: 用 cat01 code 查找 CLASS_INF 中的名称
    """
    if not values:
        return None, None

    class_objs = class_inf.get("CLASS_OBJ", [])
    if isinstance(class_objs, dict):
        class_objs = [class_objs]

    # 构建 cat01 code → name 映射
    cat01_map: dict[str, str] = {}
    for obj in class_objs:
        if obj.get("@id") == "cat01":
            classes = obj.get("CLASS", [])
            if isinstance(classes, dict):
                classes = [classes]
            for cls in classes:
                cat01_map[cls.get("@code", "")] = cls.get("@name", "")

    if dim_type == "time_area_cat01":
        all_times: set[str] = set()
        for row in values:
            tc = row.get("time", "")
            d = _format_estat_time(tc)
            if d:
                all_times.add(d)
        sorted_times = sorted(all_times)
        if sorted_times:
            return sorted_times[0], sorted_times[-1]
    elif dim_type == "cat01_cat02":
        # 对于 inventory: cat01=年次(昭和35~令和5)
        # 对于 price: cat01=市场名, cat02=月次
        # 用 cat01 名称推断日期
        all_names: set[str] = set()
        for row in values:
            cat01_code = row.get("cat01", "")
            cat01_name = cat01_map.get(cat01_code, cat01_code)
            if cat01_name:
                all_names.add(cat01_name)
        sorted_names = sorted(all_names)
        if sorted_names:
            return sorted_names[0], sorted_names[-1]

    return None, None


# ── 测试函数 ──


async def test_search_keywords(session: aiohttp.ClientSession) -> dict[str, Any]:
    """步骤 1: 搜索 PRICE_SEARCH_KEYWORDS + 其他关键词。"""
    print("\n" + "=" * 70)
    print("Step 1: Search e-Stat for keywords")
    print("=" * 70)

    results: dict[str, Any] = {"found_tables": [], "errors": [], "all_found": []}

    # 扩展搜索：加入一些更宽泛的关键词来验证搜索 API 是否正常工作
    all_keywords = PRICE_SEARCH_KEYWORDS + [
        "畜産物流通調査",
        "食肉卸売市場",
        "牛肉 価格",
    ]

    for keyword in all_keywords:
        print(f"\n  Searching: '{keyword}' ...")
        try:
            params = {
                "appId": APP_ID,
                "searchWord": keyword,
                "statsField": STATS_FIELD,
                "limit": 20,
                "lang": "J",
            }
            async with session.get(
                f"{ESTAT_BASE}/getStatsList", params=params
            ) as resp:
                status = resp.status
                body = await resp.text()

                if status != 200:
                    print(f"    ✗ HTTP {status}: {body[:200]}")
                    results["errors"].append({"keyword": keyword, "status": status, "body": body[:300]})
                    continue

                data = json.loads(body)
                stats_list = data.get("GET_STATS_LIST", {}).get("DATALIST_INF", {})
                table_infos = stats_list.get("TABLE_INF", [])

                if isinstance(table_infos, dict):
                    table_infos = [table_infos]

                # 如果 DATALIST_INF 为空，检查是否有 RESULT 级别的错误
                if not table_infos:
                    result_info = data.get("GET_STATS_LIST", {}).get("RESULT", {})
                    status_code = result_info.get("STATUS", "?")
                    error_msg = result_info.get("ERROR_MSG", "")
                    print(f"    No results (STATUS={status_code}, ERROR_MSG={error_msg})")
                    continue

                print(f"    Found {len(table_infos)} results")

                for tbl in table_infos[:5]:  # 只展示前 5 个
                    sid = tbl.get("@id", "")
                    title = tbl.get("STATISTICS_NAME", "")
                    survey_year = tbl.get("SURVEY_DATE", {}).get("@YEAR", "?")
                    is_price = _is_price_stats_title(title)
                    flag = " ★ PRICE" if is_price else ""
                    print(f"      id={sid}  year={survey_year}  title={title[:60]}{flag}")
                    if is_price and sid not in [t["id"] for t in results["found_tables"]]:
                        results["found_tables"].append({
                            "id": sid,
                            "title": title,
                            "survey_year": survey_year,
                        })
                    results["all_found"].append({
                        "id": sid,
                        "title": title,
                        "survey_year": survey_year,
                        "keyword": keyword,
                        "is_price": is_price,
                    })

                if len(table_infos) > 5:
                    print(f"      ... and {len(table_infos) - 5} more")

        except Exception as exc:
            print(f"    ✗ Error: {exc}")
            results["errors"].append({"keyword": keyword, "error": str(exc)})

        await asyncio.sleep(1.2)  # 避免限流

    print(f"\n  Summary: {len(results['found_tables'])} unique price tables found, "
          f"{len(results['all_found'])} total results, {len(results['errors'])} errors")
    return results


async def test_get_stats_data(
    session: aiohttp.ClientSession,
    stats_info: dict[str, str],
    fetch_full: bool = False,
) -> dict[str, Any]:
    """步骤 2+3: 下载统计表数据。

    Args:
        fetch_full: 如果 True，用更大的 limit 获取更多数据来确定最新日期
    """
    stats_id = stats_info["id"]
    name = stats_info["name"]
    category = stats_info.get("category", "unknown")

    result: dict[str, Any] = {
        "id": stats_id,
        "name": name,
        "category": category,
        "status": "unknown",
        "http_status": None,
        "error": None,
        "row_count": 0,
        "earliest_date": None,
        "latest_date": None,
        "date_range": "N/A",
        "dim_type": "unknown",
        "table_title": "",
    }

    print(f"\n  [{category}] {name} (id={stats_id})")

    try:
        limit = 100000 if fetch_full else 500
        params = {
            "appId": APP_ID,
            "statsDataId": stats_id,
            "lang": "J",
            "metaGetFlg": "Y",
            "startPosition": 1,
            "limit": limit,
        }
        async with session.get(
            f"{ESTAT_BASE}/getStatsData", params=params
        ) as resp:
            result["http_status"] = resp.status
            body = await resp.text()

            if resp.status != 200:
                result["status"] = "error"
                result["error"] = f"HTTP {resp.status}: {body[:300]}"
                print(f"    ✗ HTTP {resp.status}: {body[:200]}")
                return result

            data = json.loads(body)

            # 检查 API 层面的错误
            estat_result = data.get("GET_STATS_DATA", {})
            if "STATISTICAL_DATA" not in estat_result:
                error_info = estat_result.get("RESULT", {})
                error_msg = error_info.get("ERROR_MSG", "Unknown error")
                error_code = error_info.get("STATUS", "?")
                result["status"] = "error"
                result["error"] = f"STATUS={error_code} ERROR_MSG={error_msg}"
                print(f"    ✗ API error: STATUS={error_code}, ERROR_MSG={error_msg}")
                return result

            stat_data = estat_result["STATISTICAL_DATA"]

            # 解析元数据
            table_inf = stat_data.get("TABLE_INF", {})
            class_inf = stat_data.get("CLASS_INF", {})
            data_inf = stat_data.get("DATA_INF", {})

            table_title = table_inf.get("STATISTICS_NAME", "")
            result["table_title"] = table_title
            print(f"    Table title: {table_title[:80]}")

            # 判断维度类型
            class_objs = class_inf.get("CLASS_OBJ", [])
            if isinstance(class_objs, dict):
                class_objs = [class_objs]
            dim_ids = [obj.get("@id", "") for obj in class_objs]
            dim_type = "time_area_cat01" if "time" in dim_ids else "cat01_cat02"
            result["dim_type"] = dim_type
            print(f"    Dimensions: {dim_ids} → type={dim_type}")

            # 提取时间范围
            date_range = _extract_time_range_from_meta(class_inf)
            result["date_range"] = date_range
            print(f"    Time range: {date_range}")

            # 解析 VALUES
            values = data_inf.get("VALUE", [])
            if isinstance(values, dict):
                values = [values]

            result["row_count"] = len(values)
            print(f"    Value rows (this page): {len(values)}")

            # 提取日期范围
            earliest, latest = _extract_latest_date_from_values(values, class_inf, dim_type)
            result["earliest_date"] = earliest
            result["latest_date"] = latest
            if earliest and latest:
                print(f"    Date range in data: {earliest} ～ {latest}")

            result["status"] = "ok"
            print(f"    ✓ OK")

    except json.JSONDecodeError as exc:
        result["status"] = "error"
        result["error"] = f"JSON decode error: {exc}"
        print(f"    ✗ JSON decode error: {exc}")
    except Exception as exc:
        result["status"] = "error"
        result["error"] = str(exc)
        print(f"    ✗ Error: {exc}")

    return result


async def main() -> None:
    print("=" * 70)
    print("Japan e-Stat API Live Test")
    print(f"App ID: {APP_ID[:8]}...{APP_ID[-4:]}")
    print(f"API Base: {ESTAT_BASE}")
    print("=" * 70)

    timeout = aiohttp.ClientTimeout(total=60)
    headers = {"User-Agent": "cattle-global-test/1.0", "Accept": "application/json"}

    async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:

        # ── Step 1: 搜索关键词 ──
        search_results = await test_search_keywords(session)

        # ── Step 2: 对搜索到的价格表尝试下载（更多数据来确定日期） ──
        print("\n" + "=" * 70)
        print("Step 2: Download FULL data for discovered price tables")
        print("=" * 70)

        price_data_results: list[dict] = []
        for tbl in search_results["found_tables"]:
            r = await test_get_stats_data(session, {
                "id": tbl["id"],
                "name": f"Price Search: {tbl['title'][:40]}",
                "category": "price",
            }, fetch_full=True)
            price_data_results.append(r)
            await asyncio.sleep(1.5)

        if not search_results["found_tables"]:
            print("\n  (No price tables discovered via search — this is notable)")

        # ── Step 3: 下载预定义统计表（全量数据来确定日期） ──
        print("\n" + "=" * 70)
        print("Step 3: Download FULL data for predefined stats IDs")
        print("=" * 70)

        predefined_results: list[dict] = []
        for stats_info in ESTAT_STATS_IDS:
            r = await test_get_stats_data(session, stats_info, fetch_full=True)
            predefined_results.append(r)
            await asyncio.sleep(1.5)

        # ── 汇总报告 ──
        print("\n" + "=" * 70)
        print("SUMMARY REPORT")
        print("=" * 70)

        # 预定义表
        print("\n--- Predefined Stats IDs ---")
        for r in predefined_results:
            status_icon = "✓" if r["status"] == "ok" else "✗"
            print(f"  [{r['category']:12s}] {status_icon} id={r['id']} | "
                  f"rows={r['row_count']} | earliest={r['earliest_date'] or 'N/A'} | "
                  f"latest={r['latest_date'] or 'N/A'} | range={r['date_range']}")
            if r["error"]:
                print(f"         ERROR: {r['error']}")

        # 搜索到的价格表
        if price_data_results:
            print("\n--- Discovered Price Tables ---")
            for r in price_data_results:
                status_icon = "✓" if r["status"] == "ok" else "✗"
                print(f"  [price       ] {status_icon} id={r['id']} | "
                      f"rows={r['row_count']} | earliest={r['earliest_date'] or 'N/A'} | "
                      f"latest={r['latest_date'] or 'N/A'} | range={r['date_range']}")
                if r["error"]:
                    print(f"         ERROR: {r['error']}")

        # 搜索错误
        if search_results["errors"]:
            print("\n--- Search Errors ---")
            for e in search_results["errors"]:
                print(f"  keyword='{e.get('keyword','')}': {e.get('error','') or e.get('body','')[:100]}")

        # ── 逐表结论 ──
        print("\n--- Per-Table Verdict ---")
        all_results = predefined_results + price_data_results
        categories_seen: dict[str, list[dict]] = {}
        for r in all_results:
            cat = r["category"]
            categories_seen.setdefault(cat, []).append(r)

        for cat in ["slaughter", "production", "price", "inventory", "trade"]:
            results_for_cat = categories_seen.get(cat, [])
            if not results_for_cat:
                print(f"  {cat:12s}: ⚠ NOT TESTED (no stats ID defined)")
                continue

            ok_results = [r for r in results_for_cat if r["status"] == "ok"]
            err_results = [r for r in results_for_cat if r["status"] != "ok"]

            if ok_results:
                for r in ok_results:
                    print(f"  {cat:12s}: ✓ OK | id={r['id']} | rows={r['row_count']} | "
                          f"earliest={r['earliest_date'] or 'N/A'} | "
                          f"latest={r['latest_date'] or 'N/A'} | range={r['date_range']}")
            if err_results:
                for r in err_results:
                    print(f"  {cat:12s}: ✗ FAIL | id={r['id']} | {r['error']}")

        # ── 搜索诊断 ──
        print("\n--- Search Diagnostics ---")
        print(f"  Keywords tested: {len(PRICE_SEARCH_KEYWORDS) + 3}")
        print(f"  Total results found: {len(search_results['all_found'])}")
        print(f"  Price tables found: {len(search_results['found_tables'])}")
        print(f"  Search errors: {len(search_results['errors'])}")
        if not search_results["all_found"] and not search_results["errors"]:
            print("  ⚠ All searches returned 0 results — "
                  "possible keyword mismatch or API restriction")

        print("\n" + "=" * 70)
        print("Test complete.")
        print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
