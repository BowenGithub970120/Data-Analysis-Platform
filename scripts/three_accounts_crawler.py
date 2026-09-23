"""
三个公众号多轮搜索爬虫
========================

目标：
1. 国际冷链 - 标题含"牛肉"或"猪肉"
2. 天津宝润德 - 标题含"最新期货报盘"
3. 中仓国际 - 标题含"牛肉报盘"

搜索策略（避免漏抓）：
- 第1轮: list_ex(query="") 空查询，拉取全量（直到翻页到底）
- 第2轮: list_ex(query=关键词) 目标关键词查询
- 第3轮: 按年份/月份组合查询，补抓被过滤的老文章
- 多轮结果通过URL去重合并

仅保留标题命中目标关键词的文章
"""

import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

# ============================================================
# 公众号配置
# ============================================================
ACCOUNTS = [
    {
        "name": "国际冷链",
        "keywords": ["牛肉", "猪肉"],
        "keywords_desc": "牛肉/猪肉",
    },
    {
        "name": "天津宝润德",
        "keywords": ["最新期货报盘"],
        "keywords_desc": "最新期货报盘",
    },
    {
        "name": "中仓国际",
        "keywords": ["牛肉报盘"],
        "keywords_desc": "牛肉报盘",
    },
]


# ============================================================
# Token 加载
# ============================================================
def load_token_and_headers():
    import os

    os.environ.setdefault("FERNET_KEY", "nWwZX9nhWhx2nU0f3xpL0IpKVPVsFn2l8RBdkIooX5Q=")
    _project_root = Path(__file__).resolve().parent.parent
    _backend_dir = _project_root / "backend"
    if str(_backend_dir) not in sys.path:
        sys.path.insert(0, str(_backend_dir))
    if str(_project_root) not in sys.path:
        sys.path.insert(0, str(_project_root))
    try:
        from dotenv import load_dotenv

        for _p in [
            _backend_dir / ".env.local",
            _backend_dir / ".env",
            _project_root / ".env.local",
            _project_root / ".env",
        ]:
            if _p.exists():
                load_dotenv(_p)
    except ImportError:
        pass
    import base64

    from services.exchange_service import ExchangeService

    from backend.src.apps.beef_crawler.db_modules.wechat_db import get_wechat_config

    config = get_wechat_config()
    svc = ExchangeService()
    cookie = svc.decrypt_value(base64.b64decode(config["cookie"]))
    token = svc.decrypt_value(base64.b64decode(config["token"]))
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Cookie": cookie,
        "Referer": "https://mp.weixin.qq.com/",
        "Accept": "application/json, */*",
        "X-Requested-With": "XMLHttpRequest",
    }
    return token, headers


# ============================================================
# 搜索公众号 fakeid
# ============================================================
def search_fakeid(name, token, headers):
    url = "https://mp.weixin.qq.com/cgi-bin/searchbiz"
    for q in [name, name.replace("进出口", ""), name.replace("天津", "")]:
        q = q.strip()
        if not q:
            continue
        params = {
            "action": "search_biz",
            "begin": "0",
            "count": "5",
            "query": q,
            "token": token,
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        }
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=20)
            data = resp.json()
        except Exception as e:
            print(f"    searchbiz '{q}' exception: {e}")
            continue
        if data.get("base_resp", {}).get("ret") != 0:
            continue
        biz_list = data.get("list", [])
        if not biz_list:
            continue
        # 精确匹配优先
        for item in biz_list:
            if item.get("nickname") == name or item.get("nickname") == q:
                print(f"    精确匹配: {item.get('nickname')} (alias={item.get('alias', '')})")
                return item.get("fakeid")
        # 部分匹配
        for item in biz_list:
            if name in item.get("nickname") or q in item.get("nickname"):
                print(f"    近似匹配: {item.get('nickname')} (alias={item.get('alias', '')})")
                return item.get("fakeid")
        first = biz_list[0]
        print(f"    默认: {first.get('nickname')}")
        return first.get("fakeid")
        # 继续尝试其他 query
    return None


# ============================================================
# 核心：list_ex 抓取一轮搜索
# ============================================================
def list_ex_search(fakeid, query, token, headers, max_pages=50, label=""):
    """执行一轮 list_ex 搜索。返回抓到的文章列表。"""
    url = "https://mp.weixin.qq.com/cgi-bin/appmsg"
    articles = []
    begin = 0
    count = 20
    empty_pages = 0
    max_empty_pages = 2  # 连续空页就停止
    for page in range(max_pages):
        params = {
            "action": "list_ex",
            "begin": str(begin),
            "count": str(count),
            "fakeid": fakeid,
            "type": "9",
            "query": query,
            "token": token,
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        }
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=30)
            data = resp.json()
        except Exception as e:
            print(f"    [{label}] 第{page + 1}页异常: {e}")
            time.sleep(random.uniform(1.5, 2.5))
            continue
        if data.get("base_resp", {}).get("ret") != 0:
            break
        app_msg_list = data.get("app_msg_list", [])
        if not app_msg_list:
            empty_pages += 1
            if empty_pages >= max_empty_pages:
                break
            begin += count
            continue
        empty_pages = 0
        for msg in app_msg_list:
            title = (msg.get("title") or "").strip()
            link = (msg.get("link") or "").strip()
            digest = (msg.get("digest") or "").strip()
            create_time = int(msg.get("create_time") or 0)
            try:
                pub_date = datetime.fromtimestamp(create_time).strftime("%Y-%m-%d")
            except Exception:
                pub_date = ""
            articles.append({"title": title, "url": link, "digest": digest, "pub_date": pub_date})
        begin += count
        # 如果是关键词搜索，到这里翻页较少，通常不超过10页
        if query and page >= 8:
            break
        time.sleep(random.uniform(0.6, 1.2))
    return articles


# ============================================================
# 提取日期关键词
# ============================================================
def extract_date_keywords(articles_so_far):
    """从已有文章中提取日期关键词，用于日期补抓"""
    dates = set()
    for art in articles_so_far:
        title = art.get("title", "")
        # 提取 202X年X月、202X年X月X日、X月X日
        for m in re.findall(r"(\d{4})年(\d{1,2})月", title):
            dates.add(f"{m[0]}年{m[1]}月")
        for m in re.findall(r"(\d{1,2})月(\d{1,2})日", title):
            # 月份单独提取
            dates.add(f"{int(m[0])}月")
    # 加上常见的月份关键词
    for m in range(1, 13):
        dates.add(f"{m}月")
        dates.add(f"2024年{m}月")
        dates.add(f"2023年{m}月")
        dates.add(f"2025年{m}月")
        dates.add(f"2026年{m}月")
    return sorted([d for d in dates if 2 <= len(d) <= 20])


# ============================================================
# 主流程
# ============================================================
def main():
    print("=" * 70)
    print("三公众号多轮搜索爬虫")
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"时间: {ts}")
    print("=" * 70)

    token, headers = load_token_and_headers()
    print("\n[1/3] Token OK")

    # ============================================================
    # 准备输出
    # ============================================================
    all_articles = []  # 所有抓到的文章（每公众号一个dict）
    # 每公众号一轮抓取
    for acc_idx, acc in enumerate(ACCOUNTS):
        name = acc["name"]
        kws = acc["keywords"]
        print(f"\n{'=' * 60}")
        print(f"[{acc_idx + 1}/{len(ACCOUNTS)}] 公众号: {name}")
        print(f"  关键词: {kws}")
        # ===============
        # 1. 搜索 fakeid
        # ===============
        fakeid = search_fakeid(name, token, headers)
        if not fakeid:
            print(f"  错误: 找不到 {name} 的fakeid，跳过")
            continue
        print(f"  fakeid={fakeid}")
        time.sleep(0.8)

        # ===============
        # 开始多轮搜索
        # ===============
        round_results = []  # 所有轮次抓到的文章

        # ------ 第1轮: 空query全量翻页 ------
        print("\n  [轮1] 空query全量翻页 (最多200页上限)...")
        round1 = list_ex_search(fakeid, "", token, headers, max_pages=200, label="轮1")
        print(f"    抓到 {len(round1)} 篇")
        round_results.extend(round1)
        time.sleep(random.uniform(1.5, 2.5))

        # ------ 第2轮: 每个关键词分别搜索 ------
        for kw in kws:
            print(f"  [轮2-kw] 关键词 '{kw}'...")
            r = list_ex_search(fakeid, kw, token, headers, max_pages=30, label=f"kw-{kw}")
            print(f"    抓到 {len(r)} 篇")
            round_results.extend(r)
            time.sleep(random.uniform(1.5, 2.5))

        # ------ 第3轮: 年/月关键词搜索 ------
        # 从已抓到的文章标题中提取可能的日期关键词
        date_kw_candidates = extract_date_keywords(round_results)
        print(f"  [轮3] 日期关键词补抓 ({len(date_kw_candidates)}个候选...")
        round3 = []
        for d_kw in date_kw_candidates:
            r = list_ex_search(fakeid, d_kw, token, headers, max_pages=10, label=f"d-{d_kw}")
            if r:
                round3.extend(r)
        # 去重合并
        round_results.extend(round3)
        print(f"    抓到 {len(round3)} 篇")

        # ------ 第4轮: 相关泛关键词 ------
        # 尝试一些常见的额外关键词
        extra_kw = ["报盘", "报价", "现货", "价格"]
        print(f"  [轮4] 泛关键词补抓 ({len(extra_kw)}个)...")
        round4 = []
        for kw in extra_kw:
            r = list_ex_search(fakeid, kw, token, headers, max_pages=10, label=f"ex-{kw}")
            if r:
                round4.extend(r)
        round_results.extend(round4)
        print(f"    抓到 {len(round4)} 篇")

        # ===============
        # 汇总、去重、按标题关键词过滤
        # ===============
        seen = set()
        all_for_acc = []
        for art in round_results:
            if art["url"] and art["url"] not in seen:
                seen.add(art["url"])
                all_for_acc.append(art)

        print(f"\n  {name} 总计: {len(all_for_acc)} 篇 (已去重)")

        # 按标题关键词过滤
        def title_match(t, kw_list):
            return any(k in t for k in kw_list)

        matched = [a for a in all_for_acc if title_match(a["title"], kws)]
        print(f"  标题关键词命中: {len(matched)} 篇")

        for art in matched:
            all_articles.append(
                {
                    "公众号": name,
                    "发布日期": art["pub_date"],
                    "文章标题": art["title"],
                    "摘要": art["digest"],
                    "文章链接": art["url"],
                }
            )

    # ===============
    # 输出
    # ===============
    output_dir = Path(__file__).resolve().parent / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "三公众号_价格文章_完整版.xlsx"
    df = pd.DataFrame(all_articles)
    if not df.empty:
        df = df[["公众号", "发布日期", "文章标题", "摘要", "文章链接"]]
    df.to_excel(output_path, sheet_name="文章链接", index=False)

    print(f"\n{'=' * 70}")
    print(f"完成! 共抓到 {len(all_articles)} 篇命中文章")
    print(f"文件: {output_path}")
    print(f"{'=' * 70}")

    # 统计
    for acc in ACCOUNTS:
        n = sum(1 for a in all_articles if a["公众号"] == acc["name"])
        print(f"  {acc['name']:<15}: {n} 篇")


if __name__ == "__main__":
    main()
