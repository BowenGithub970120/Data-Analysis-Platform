import logging

logger = logging.getLogger(__name__)

"""
批量爬取验证脚本 v5 — 强制全量采集（清除增量状态），逐个执行所有资讯爬虫。
每个爬虫不限文章数量。结果实时写入 JSON 文件 + 详细日志文件。

用法:
  python beef_crawler/batch_crawl_verify.py           # 强制全量（默认清除增量状态）
  python beef_crawler/batch_crawl_verify.py --dry-run  # 只统计不清除
"""
import argparse
import io
import json
import os
import sys
import time
from datetime import datetime

# 修复 Windows GBK 编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.src.apps.beef_crawler.scrapy_spiders.runner import run_spider
from backend.src.apps.beef_crawler.spider_registry import ARTICLE_SPIDER_NAMES

# 排除公众号爬虫
EXCLUDE = {"wechat_mp"}
SPIDERS = [s for s in ARTICLE_SPIDER_NAMES if s not in EXCLUDE]

# 每个爬虫超时（秒）
PER_SPIDER_TIMEOUT = 300

# 输出文件
OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))
RESULT_FILE = os.path.join(OUTPUT_DIR, "batch_crawl_result.json")
LOG_FILE = os.path.join(OUTPUT_DIR, "batch_crawl_detail.log")


def clear_crawl_state(spider_name: str):
    """清除指定爬虫的增量状态，强制全量采集"""
    try:
        from backend.src.apps.beef_crawler.db_modules.system_db import get_spider_crawl_state

        state = get_spider_crawl_state(spider_name)
        if state and state.get("last_article_date"):
            # 将 last_article_date 设为空字符串来重置增量状态
            from backend.src.apps.beef_crawler.db_modules.system_db import get_conn

            with get_conn() as conn:
                conn.execute(
                    "UPDATE spider_crawl_state SET last_article_date='', new_articles=0, updated_at=datetime('now','localtime') WHERE spider_name=?",
                    (spider_name,),
                )
            return True
        return False
    except Exception as e:
        logger.warning(f"  [WARN] 清除增量状态失败: {e}")
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="只统计不清除增量状态")
    args = parser.parse_args()

    force_full = not args.dry_run

    logger.info("=== 批量爬取验证 v5 ===")
    logger.info(f"总计 {len(SPIDERS)} 个资讯爬虫（已排除 wechat_mp）")
    logger.info(f"每个爬虫超时: {PER_SPIDER_TIMEOUT}s")
    logger.info(f"强制全量: {'是' if force_full else '否（保留增量状态）'}")
    logger.info(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"日志文件: {LOG_FILE}")

    results = {}
    ok_count = 0
    fail_count = 0
    total_articles = 0

    log_lines = [f"=== 批量爬取验证 v5 === 开始时间: {datetime.now().isoformat()} ==="]

    for i, spider_name in enumerate(SPIDERS, 1):
        t0 = time.time()

        # 清除增量状态
        if force_full:
            cleared = clear_crawl_state(spider_name)
            if cleared:
                logger.info(f"[{i:2d}/{len(SPIDERS)}] {spider_name} [增量状态已清除] ...", end=" ", flush=True)
            else:
                logger.info(f"[{i:2d}/{len(SPIDERS)}] {spider_name} ...", end=" ", flush=True)
        else:
            logger.info(f"[{i:2d}/{len(SPIDERS)}] {spider_name} ...", end=" ", flush=True)

        try:
            result = run_spider(spider_name)
        except Exception as e:
            result = {"status": "exception", "error": str(e)}

        elapsed = round(time.time() - t0, 1)

        status = result.get("status", "unknown")
        error = result.get("error", "")
        stderr_out = result.get("stderr", "")
        article_count = result.get("items", result.get("article_count", 0))

        # 尝试从 stderr 提取更多信息
        if not error and stderr_out:
            # 截取最后 500 字符作为错误摘要
            error = stderr_out[-500:] if len(stderr_out) > 500 else stderr_out

        if status == "ok":
            ok_count += 1
            total_articles += article_count or 0
            status_icon = "OK"
        else:
            fail_count += 1
            status_icon = "FAIL"

        logger.info(f"[{status_icon}] {article_count}篇 ({elapsed}s)")

        results[spider_name] = {
            "status": status,
            "elapsed": elapsed,
            "error": error[:200],
            "stderr": stderr_out[:1000],
            "article_count": article_count,
        }

        # 实时写入日志
        log_line = f"[{i:2d}/{len(SPIDERS)}] {spider_name} | {status_icon} | {article_count}篇 | {elapsed}s"
        if error:
            log_line += f" | ERROR: {error[:200]}"
        log_lines.append(log_line)
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(log_lines))

        # 实时写入 JSON
        summary = {
            "timestamp": datetime.now().isoformat(),
            "progress": f"{i}/{len(SPIDERS)}",
            "total": len(SPIDERS),
            "ok": ok_count,
            "fail": fail_count,
            "total_articles": total_articles,
            "results": results,
        }
        with open(RESULT_FILE, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

    # 汇总
    logger.info("\n=== 完成 ===")
    logger.info(f"成功: {ok_count}/{len(SPIDERS)}")
    logger.warning(f"失败: {fail_count}/{len(SPIDERS)}")
    logger.info(f"总文章数: {total_articles}")
    logger.info(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    if fail_count > 0:
        logger.warning("\n=== 失败列表 ===")
        for name, r in results.items():
            if r["status"] != "ok":
                logger.warning(f"  {name}: {r['error'][:200]}")

    log_lines.append(f"=== 完成 === 成功:{ok_count} 失败:{fail_count} 总文章:{total_articles}")
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines))


if __name__ == "__main__":
    main()
