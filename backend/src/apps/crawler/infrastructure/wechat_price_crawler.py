"""
公众号报价爬虫
============
DDD架构位置：backend/src/apps/crawler/infrastructure/wechat_price_crawler.py

从前端配置读取公众号名单，按报价/价格/报盘关键词筛选文章
仅输出标题+链接（不爬取正文），不依赖数据库，不纳入现有爬虫/监控系统。
仅共享微信公众号 API 凭据（Cookie/Token）。

支持 CLI 参数覆盖：
  --accounts 国际冷链,临鋆国际  覆盖公众号名单
  --keywords  期货,现货,报价      覆盖关键词
  --max 3000                     覆盖最大文章数
  --after 2026-06-20             仅爬取该日期之后的文章（格式 YYYY-MM-DD）
  --output C:/Users/Scarcity/Desktop  输出目录（默认桌面）
  --incremental                  增量模式：跳过已爬取的文章

运行方式：
  cd backend && python -m src.apps.crawler.infrastructure.wechat_price_crawler
"""

import logging

logger = logging.getLogger(__name__)


import argparse
import json
import logging
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

from backend.src.shared.core.ssrf import guard_url

logger = logging.getLogger(__name__)

# ============================================================
# 默认关键词（前端不配时使用）
# 公众号名单完全由前端配置传入，不再硬编码
# ============================================================
DEFAULT_KEYWORDS = [
    "价格",
    "报盘",
    "报价",
    "市场价",
    "期货",
    "现货",
]

DEFAULT_MAX_ARTICLES = 5000

# 增量爬取状态文件（记录在输出目录下）
STATE_FILENAME = "wechat_price_crawler_state.json"


# ============================================================
# 增量爬取：加载/保存已爬取的文章链接
# ============================================================
def load_crawled_urls(state_file: Path) -> set:
    """从状态文件加载已爬取的文章链接"""
    if state_file.exists():
        try:
            with open(state_file, encoding="utf-8") as f:
                data = json.load(f)
                return set(data.get("crawled_urls", []))
        except Exception:
            logger.exception("Unexpected error in wechat_price_crawler")

            pass
    return set()


def save_crawled_urls(state_file: Path, urls: set):
    """保存已爬取的文章链接到状态文件"""
    state_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        # 读取现有状态
        existing = load_crawled_urls(state_file)
        existing.update(urls)
        with open(state_file, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "crawled_urls": sorted(existing),
                    "last_update": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                },
                f,
                ensure_ascii=False,
                indent=2,
            )
    except Exception as e:
        logger.warning(f"  警告: 保存状态文件失败 ({e})")


# ============================================================
# Token 解密（仅共享凭据，不共享数据库账号列表）
# ============================================================
def load_token_and_headers():
    # 当前文件位置: backend/src/apps/crawler/infrastructure/wechat_price_crawler.py
    # 往上4级是 backend 目录，往上5级是项目根目录
    _current_file = Path(__file__).resolve()
    _infrastructure_dir = _current_file.parent  # .../infrastructure/
    _crawler_dir = _infrastructure_dir.parent  # .../crawler/
    _apps_dir = _crawler_dir.parent  # .../apps/
    _src_dir = _apps_dir.parent  # .../src/
    _backend_dir = _src_dir.parent  # .../backend/
    _project_root = _backend_dir.parent  # 项目根目录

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

    import base64  # noqa: I001
    from backend.src.apps.beef_crawler.db_modules.wechat_db import get_wechat_config  # noqa: I001
    from services.exchange_service import ExchangeService  # noqa: I001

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


def search_fakeid(gh_id, token, headers, name=""):
    """搜索公众号 fakeid。gh_id 优先，为空时用 name 搜索。若 gh_id 搜不到，回退到名称搜索。"""
    url = "https://mp.weixin.qq.com/cgi-bin/searchbiz"

    queries = []
    if gh_id:
        queries.append(gh_id)
    if name:
        queries.append(name)

    for q in queries:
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
            resp = requests.get(guard_url(url), params=params, headers=headers, timeout=20)
            data = resp.json()
        except Exception as e:
            logger.info(f"    searchbiz '{q}' exception: {e}")
            continue
        if data.get("base_resp", {}).get("ret") != 0:
            continue
        biz_list = data.get("list", [])
        if not biz_list:
            continue
        # 优先精确匹配
        for item in biz_list:
            if (
                (gh_id and item.get("alias") == gh_id)
                or (gh_id and item.get("gh_id") == gh_id)
                or (name and (item.get("nickname") == name or item.get("alias") == name))
            ):
                logger.info(
                    f"    精确匹配: {item.get('nickname')} (alias={item.get('alias')}, gh_id={item.get('gh_id')})"
                )
                return item.get("fakeid")
        # 回退第一个结果
        first = biz_list[0]
        logger.info(f"    近似匹配: {first.get('nickname')} (alias={first.get('alias')}, gh_id={first.get('gh_id')})")
        return first.get("fakeid")
    return None


def fetch_articles(fakeid, token, headers, max_articles=DEFAULT_MAX_ARTICLES, after_date=None):
    """
    获取公众号文章列表
    :param after_date: 仅返回该日期之后的文章（datetime.date 对象）
    """
    articles = []
    begin = 0
    count = 20
    url = "https://mp.weixin.qq.com/cgi-bin/appmsg"
    retries = 0
    max_retries = 5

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
            resp = requests.get(guard_url(url), params=params, headers=headers, timeout=30)
            data = resp.json()
            retries = 0
        except Exception as e:
            retries += 1
            if retries <= max_retries:
                logger.warning(f"    网络异常 ({retries}/{max_retries})，{e}；{random.uniform(1.0, 3.0):.1f}s 后重试…")
                time.sleep(random.uniform(1.0, 3.0))
                continue
            logger.info(f"    超过最大重试次数，停止本公众号 ({e})")
            break

        if data.get("base_resp", {}).get("ret") != 0:
            break

        app_msg_list = data.get("app_msg_list", [])
        if not app_msg_list:
            break

        # 检查是否有文章早于 after_date，如果有则停止翻页
        early_article_found = False

        for msg in app_msg_list:
            title = (msg.get("title") or "").strip()
            link = (msg.get("link") or "").strip()
            digest = (msg.get("digest") or "").strip()
            create_time = int(msg.get("create_time") or 0)
            try:
                pub_date = datetime.fromtimestamp(create_time).strftime("%Y-%m-%d")
                pub_datetime = datetime.fromtimestamp(create_time).date()
            except Exception:
                logger.exception("Unexpected error in wechat_price_crawler")

                pub_date = ""
                pub_datetime = None

            # 日期过滤：如果文章早于 after_date，标记并跳过
            if after_date and pub_datetime and pub_datetime < after_date:
                early_article_found = True
                continue

            articles.append({"title": title, "url": link, "digest": digest, "pub_date": pub_date})
            if len(articles) >= max_articles:
                return articles

        # 如果本页有文章早于 after_date，停止翻页
        if early_article_found:
            break

        begin += count
        time.sleep(random.uniform(0.5, 1.2))

    return articles


def keywords_match(title, digest, keywords=DEFAULT_KEYWORDS):
    text = f"{title} {digest}"
    return any(kw in text for kw in keywords)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="公众号报价爬虫")
    parser.add_argument("--accounts", type=str, default="", help="逗号分隔公众号名称，覆盖内置名单")
    parser.add_argument("--keywords", type=str, default="", help="逗号分隔关键词，覆盖默认关键词")
    parser.add_argument("--max", type=int, default=DEFAULT_MAX_ARTICLES, help="每账号最大检索文章数")
    parser.add_argument(
        "--after", type=str, default="2026-06-20", help="仅爬取该日期之后的文章 (YYYY-MM-DD)，默认2026-06-20"
    )
    parser.add_argument("--output", type=str, default="", help="输出目录（默认桌面）")
    parser.add_argument("--incremental", action="store_true", help="增量模式：跳过已爬取的文章")
    args = parser.parse_args()

    # 解析 after_date
    after_date = None
    if args.after:
        try:
            after_date = datetime.strptime(args.after, "%Y-%m-%d").date()
            logger.info(f"日期过滤: 仅爬取 {args.after} 之后的文章")
        except ValueError:
            logger.warning(f"警告: 日期格式错误 ({args.after})，将爬取所有文章")

    # 解析输出目录
    if args.output:
        output_dir = Path(args.output)
    else:
        # 默认输出到桌面
        output_dir = Path.home() / "Desktop" / "公众号报价爬虫"

    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"输出目录: {output_dir}")

    # 增量模式：加载已爬取的文章链接
    state_file = output_dir / STATE_FILENAME
    crawled_urls = set()
    if args.incremental:
        crawled_urls = load_crawled_urls(state_file)
        logger.info(f"增量模式: 已爬取 {len(crawled_urls)} 篇文章，将跳过")

    # CLI 参数处理
    _max_articles = args.max

    _names = []
    if args.accounts:
        _names = [n.strip() for n in args.accounts.split(",") if n.strip()]

    if not _names:
        logger.warning("错误: 未配置公众号名单，请在前端「公众号价格爬虫配置」中设置")
        sys.exit(1)

    # 支持两种格式：纯名称，或 "名称:gh_id"（gh_id 以 gh_ 开头）
    _accounts = []
    for item in _names:
        if ":" in item and "gh_" in item.split(":", 1)[1]:
            _n, _g = item.split(":", 1)
            _accounts.append((_n.strip(), _g.strip()))
        else:
            _accounts.append((item, ""))

    _keywords = DEFAULT_KEYWORDS
    if args.keywords:
        _keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]

    logger.info("=" * 70)
    logger.info("公众号报价爬虫 (WeChat Price Crawler)")
    logger.info(f"关键词: {_keywords}")
    logger.info(f"公众号: {len(_accounts)} 个")
    logger.info(f"日期过滤: {args.after if after_date else '无'}")
    logger.info(f"增量模式: {'是' if args.incremental else '否'}")
    logger.info(f"运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 70)

    token, headers = load_token_and_headers()
    logger.info("\n[1/3] Token 加载完成")

    all_matched = []
    account_stats = []

    logger.info(f"\n[2/3] 共 {len(_accounts)} 个公众号:")
    for name, gh_id in _accounts:
        logger.info(f"  - {name} ({gh_id or '(名称搜索)'})")

    logger.info(f"\n[3/3] 开始检索（翻页到底，上限 {_max_articles} 篇/账号）...")
    logger.info("-" * 70)

    for i, (name, gh_id) in enumerate(_accounts):
        logger.info(f"\n[{i + 1}/{len(_accounts)}] {name} ({gh_id or '名称搜索'})")

        fakeid = search_fakeid(gh_id, token, headers, name)
        if not fakeid:
            logger.info("  fakeid not found, skip")
            account_stats.append({"公众号": name, "gh_id": gh_id, "检索文章数": 0, "命中数": 0, "状态": "fakeid未找到"})
            continue
        time.sleep(0.8)

        articles = fetch_articles(fakeid, token, headers, _max_articles, after_date)

        # 日期过滤：移除早于 after_date 的文章
        if after_date:
            articles = [a for a in articles if a.get("pub_date") and a["pub_date"] >= args.after]

        # 增量模式：跳过已爬取的文章
        if args.incremental and crawled_urls:
            before_filter = len(articles)
            articles = [a for a in articles if a["url"] not in crawled_urls]
            skipped = before_filter - len(articles)
            if skipped > 0:
                logger.info(f"  增量过滤: 跳过 {skipped} 篇已爬取文章")

        seen_urls = set()
        dedup = []
        for art in articles:
            if art["url"] and art["url"] not in seen_urls:
                seen_urls.add(art["url"])
                dedup.append(art)
        articles = dedup
        logger.info(f"  共获取 {len(articles)} 篇文章 (已去重)")

        matched = [a for a in articles if keywords_match(a["title"], a["digest"], _keywords)]
        logger.info(f"  关键词命中: {len(matched)} 篇")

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

    # 保存 Excel
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # 如果增量模式且已存在文件，追加到最新文件
    if args.incremental:
        existing_files = sorted(output_dir.glob("公众号报价爬虫_*.xlsx"), reverse=True)
        if existing_files:
            output_path = existing_files[0]  # 追加到最新的文件
            logger.info(f"\n增量模式: 追加到已有文件 {output_path.name}")
        else:
            output_path = output_dir / f"公众号报价爬虫_{timestamp}.xlsx"
    else:
        output_path = output_dir / f"公众号报价爬虫_{timestamp}.xlsx"

    df_matched = pd.DataFrame(all_matched)
    if not df_matched.empty:
        df_matched = df_matched[["公众号", "gh_id", "发布日期", "文章标题", "摘要", "文章链接"]]
    else:
        df_matched = pd.DataFrame(columns=["公众号", "gh_id", "发布日期", "文章标题", "摘要", "文章链接"])

    df_stats = pd.DataFrame(account_stats)

    # 增量模式：读取已有数据并合并
    if args.incremental and output_path.exists():
        try:
            existing_df = pd.read_excel(output_path, sheet_name="命中文章")
            df_matched = pd.concat([existing_df, df_matched], ignore_index=True)
            df_matched = df_matched.drop_duplicates(subset=["文章链接"], keep="last")

            existing_stats = pd.read_excel(output_path, sheet_name="账号统计")
            df_stats = pd.concat([existing_stats, df_stats], ignore_index=True)
        except Exception as e:
            logger.warning(f"  警告: 读取已有文件失败 ({e})，将创建新文件")

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df_matched.to_excel(writer, sheet_name="命中文章", index=False)
        df_stats.to_excel(writer, sheet_name="账号统计", index=False)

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
                        length = sum(2 if ord(c) > 127 else 1 for c in val)
                        if length > max_len:
                            max_len = length
                ws.column_dimensions[col_letter].width = min(max_len + 2, 80)
        wb.save(output_path)
    except Exception:
        logger.exception("Unexpected error in wechat_price_crawler")

        pass

    # 增量模式：保存状态
    if args.incremental:
        new_urls = set(all_matched["文章链接"] for _ in [all_matched] if all_matched)
        new_urls = {m["文章链接"] for m in all_matched}
        save_crawled_urls(state_file, new_urls)
        logger.info(f"  状态已保存: {state_file}")

    logger.info("\n" + "=" * 70)
    logger.info(f"完成! 共检索 {len(_accounts)} 个公众号, 命中 {len(all_matched)} 篇文章")
    logger.info(f"已保存至: {output_path}")

    if all_matched:
        logger.info("\n=== 命中文章速览 (前20条) ===")
        for i, m in enumerate(all_matched[:20]):
            logger.info(f"  [{i + 1}] {m['公众号']} | {m['发布日期']} | {m['文章标题'][:50]}")
        if len(all_matched) > 20:
            logger.info(f"  ... 剩余 {len(all_matched) - 20} 条详见 Excel")

    logger.info("\n=== 账号统计 ===")
    for s in account_stats:
        max_hit = max(x["命中数"] for x in account_stats) or 1
        bar = "█" * min(int(s["命中数"] / max_hit * 20), 20)
        logger.info(f"  {s['公众号']:<22} 检索{s['检索文章数']:>4}篇  命中{s['命中数']:>4}篇  {bar}")
