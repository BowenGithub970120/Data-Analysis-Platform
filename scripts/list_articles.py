"""遍历所有公众号，获取文章列表并按关键词筛选，输出到Excel
（不爬取文章内容，仅保存标题和链接）
"""

import sys
import time
from pathlib import Path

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

from datetime import datetime

import pandas as pd
import requests

from backend.src.apps.beef_crawler.db_modules.wechat_db import get_wechat_accounts, get_wechat_config

# 关键词筛选
KEYWORDS = ["期货", "现货", "报盘", "报价"]

# 每个公众号获取多少篇文章（默认不设上限，翻页到底；可调大以防有历史文章更多的账号）
MAX_ARTICLES_PER_ACCOUNT = 5000

# 排除的公众号 gh_id（这些公众号由独立脚本 list_articles_standalone.py 管理）
EXCLUDED_GH_IDS = {
    "gh_37ec4a8c28f8",  # 国际冷链
    "gh_c17aee80b06d",  # 临鋆国际
    "xinxuetrading",  # 鑫雪进出口
    "gh_93f70f91ebe0",  # 中仓国际
    "tianjinbaorunde",  # 天津宝润德
    "gh_99ad6eacf9c4",  # 上海一骥
    "Cokuai666",  # 牛小号
    "gh_0671413128d5",  # 食心食意刘舸ge
    "WenRcj",  # 福瑞牛供应链
    "gh_cfa58a7f017b",  # 冻师傅牧和-徐帅
    "DSF-CL",  # 冻师傅-查理
    "gh_f2ba7d14a644",  # 蔡金素牧和牛羊肉
    "gh_f567fa93cf8c",  # 乔先生-某食品公司
}


def get_token_and_headers() -> tuple[str, dict]:
    """从数据库解密获取微信 Cookie/Token"""
    import base64

    from services.exchange_service import ExchangeService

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


def search_fakeid(gh_id: str, token: str, headers: dict) -> str | None:
    """通过 gh_id 或 alias 搜索公众号 fakeid"""
    url = "https://mp.weixin.qq.com/cgi-bin/searchbiz"
    params = {
        "action": "search_biz",
        "begin": "0",
        "count": "1",
        "query": gh_id,
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
    }
    try:
        resp = requests.get(url, params=params, headers=headers, timeout=20)
        data = resp.json()
        base_resp = data.get("base_resp", {})
        if base_resp.get("ret") != 0:
            print(f"  [WARN] searchbiz 失败 ret={base_resp.get('ret')}: {base_resp.get('err_msg', '')}")
            return None
        biz_list = data.get("list", [])
        if not biz_list:
            return None
        # 优先精确匹配 gh_id 或 alias
        for item in biz_list:
            if item.get("alias") == gh_id or item.get("gh_id") == gh_id:
                return item.get("fakeid")
        # 否则取第一个结果
        return biz_list[0].get("fakeid")
    except Exception as e:
        print(f"  searchbiz 异常: {e}")
        return None


def fetch_articles(fakeid: str, token: str, headers: dict, max_articles: int = MAX_ARTICLES_PER_ACCOUNT) -> list[dict]:
    """翻页获取公众号文章列表"""
    articles = []
    begin = 0
    count = 20
    url = "https://mp.weixin.qq.com/cgi-bin/appmsg"

    while len(articles) < max_articles:
        params = {
            "action": "list_ex",
            "begin": str(begin),
            "count": str(count),
            "fakeid": fakeid,
            "type": "9",
            "query": "",
            "token": token,
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        }
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=20)
            data = resp.json()
        except Exception as e:
            print(f"  获取文章列表异常: {e}")
            break

        base_resp = data.get("base_resp", {})
        if base_resp.get("ret") != 0:
            print(f"  [WARN] appmsg 返回 ret={base_resp.get('ret')}: {base_resp.get('err_msg', '')}")
            break

        app_msg_list = data.get("app_msg_list", [])
        if not app_msg_list:
            break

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

            if len(articles) >= max_articles:
                return articles

        begin += count
        time.sleep(0.8)  # 翻页间隔，防止被限流

    return articles


def keywords_match(title: str, digest: str) -> bool:
    """标题或摘要是否包含任意关键词"""
    text = f"{title} {digest}"
    return any(kw in text for kw in KEYWORDS)


if __name__ == "__main__":
    print("=" * 70)
    print("📋 公众号文章关键词筛选（仅输出标题+链接，不爬取正文）")
    print(f"🔍 关键词: {KEYWORDS}")
    print(f"📅 运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # 1. 获取 Token
    token, headers = get_token_and_headers()
    print("\n[1/3] Token 加载完成 [OK]")

    # 2. 获取所有启用的公众号（排除独立脚本管理的账号）
    accounts = [a for a in get_wechat_accounts() if a["enabled"] and a["gh_id"] not in EXCLUDED_GH_IDS]
    print(f"[2/3] 共 {len(accounts)} 个公众号待检索:")
    for a in accounts:
        print(f"  - [{a['id']}] {a['name']} ({a['gh_id']})")

    # 3. 逐个检索
    all_matched = []  # 全部命中的文章
    account_stats = []

    print(f"\n[3/3] 开始检索文章（翻页到底，每账号上限 {MAX_ARTICLES_PER_ACCOUNT} 篇）...")
    print("-" * 70)

    for i, account in enumerate(accounts):
        name = account["name"]
        gh_id = account["gh_id"]
        print(f"\n[{i + 1}/{len(accounts)}] {name} ({gh_id})")

        # a) 搜 fakeid
        fakeid = search_fakeid(gh_id, token, headers)
        if not fakeid:
            print("  [FAIL] 未找到 fakeid，跳过")
            account_stats.append({"公众号": name, "gh_id": gh_id, "检索文章数": 0, "命中数": 0, "状态": "fakeid未找到"})
            continue
        time.sleep(0.8)

        # b) 拉取文章列表
        articles = fetch_articles(fakeid, token, headers, MAX_ARTICLES_PER_ACCOUNT)
        # 去重：按文章 URL 去重，保留先出现的
        seen_urls = set()
        dedup_articles = []
        for art in articles:
            if art["url"] and art["url"] not in seen_urls:
                seen_urls.add(art["url"])
                dedup_articles.append(art)
        articles = dedup_articles
        print(f"  📄 共获取 {len(articles)} 篇文章（已去重）")

        # c) 关键词筛选
        matched = [a for a in articles if keywords_match(a["title"], a["digest"])]
        print(f"  [OK] 关键词命中: {len(matched)} 篇")

        for art in matched:
            all_matched.append(
                {
                    "公众号": name,
                    "gh_id": gh_id,
                    "发布日期": art["pub_date"],
                    "文章标题": art["title"],
                    "摘要": art["digest"],
                    "文章链接": art["url"],
                }
            )

        account_stats.append(
            {
                "公众号": name,
                "gh_id": gh_id,
                "检索文章数": len(articles),
                "命中数": len(matched),
                "状态": "OK",
            }
        )

        time.sleep(1.0)

    # 4. 保存 Excel
    output_dir = _project_root / "scripts" / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"公众号报盘文章列表_{timestamp}.xlsx"

    # Sheet1: 命中文章
    df_matched = pd.DataFrame(all_matched)
    df_matched = df_matched[["公众号", "gh_id", "发布日期", "文章标题", "摘要", "文章链接"]]

    # Sheet2: 统计摘要
    df_stats = pd.DataFrame(account_stats)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df_matched.to_excel(writer, sheet_name="命中文章", index=False)
        df_stats.to_excel(writer, sheet_name="账号统计", index=False)

    # 调整列宽
    try:
        from openpyxl import load_workbook

        wb = load_workbook(output_path)
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            for col in ws.columns:
                max_len = 0
                col_letter = col[0].column_letter
                for cell in col:
                    if cell.value:
                        val = str(cell.value)
                        # 中文按2字符算
                        length = sum(2 if ord(c) > 127 else 1 for c in val)
                        if length > max_len:
                            max_len = length
                ws.column_dimensions[col_letter].width = min(max_len + 2, 80)
        wb.save(output_path)
    except Exception:
        pass

    print("\n" + "=" * 70)
    print(f"[OK] 完成！共检索 {len(accounts)} 个公众号，命中 {len(all_matched)} 篇文章")
    print(f"📄 已保存至: {output_path}")

    # 终端显示命中文章速览
    if all_matched:
        print("\n=== 命中文章速览（前20条）===")
        for i, m in enumerate(all_matched[:20]):
            print(f"  [{i + 1}] {m['公众号']} | {m['发布日期']} | {m['文章标题'][:50]}")
        if len(all_matched) > 20:
            print(f"  ... 剩余 {len(all_matched) - 20} 条详见 Excel")

    # 打印账号统计
    print("\n=== 账号统计 ===")
    for s in account_stats:
        bar = "█" * min(int(s["命中数"] / max(1, max(x["命中数"] for x in account_stats)) * 20), 20)
        print(f"  {s['公众号']:<20} 检索{s['检索文章数']:>4}篇  命中{s['命中数']:>4}篇  {bar}")
