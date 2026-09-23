#!/usr/bin/env python3
"""
LLM 智能文章过滤脚本 — 批量调用 SiliconFlow API 判断文章相关性

功能：
  - 自动检查并添加 is_junk 列到 articles 表
  - 查询未审核文章，逐条调用 LLM 分类器
  - 不相关的文章标记 is_junk=1
  - 支持 dry-run / 天数 / 全部 / 数量限制
  - 每处理一条 sleep 1s（API 限速）
  - 输出进度条和处理统计

使用示例：
  # 处理今天新入库的文章（默认）
  python scripts/llm_filter_articles.py

  # 处理最近 3 天的文章
  python scripts/llm_filter_articles.py --days 3

  # 处理所有未审核文章
  python scripts/llm_filter_articles.py --all

  # 预览模式（不写数据库）
  python scripts/llm_filter_articles.py --dry-run --limit 10

  # 处理最近 7 天，最多 50 条
  python scripts/llm_filter_articles.py --days 7 --limit 50
"""

from __future__ import annotations

import argparse
import logging
import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta
from typing import Any

# ── 路径配置 ────────────────────────────────────
# 将项目根目录和 backend 加入 sys.path，确保能导入 beef_crawler
_SCRIPT_DIR: str = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT: str = os.path.dirname(_SCRIPT_DIR)  # 项目根目录
_BACKEND_DIR: str = os.path.join(_PROJECT_ROOT, "backend")

if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

# ── 数据库路径 ──────────────────────────────────
_DEFAULT_DB_PATH: str = os.path.join(_PROJECT_ROOT, "data", "crawler", "beef_cattle_articles.db")

# ── 日志配置 ────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("llm_filter")


# ── 数据库操作 ──────────────────────────────────


def ensure_is_junk_column(db_path: str) -> None:
    """确保 articles 表存在 is_junk 列，不存在则自动添加。"""
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.execute("PRAGMA table_info(articles)")
        columns = {row[1] for row in cursor.fetchall()}
        if "is_junk" not in columns:
            logger.info("articles 表缺少 is_junk 列，正在添加...")
            conn.execute("ALTER TABLE articles ADD COLUMN is_junk INTEGER DEFAULT 0")
            conn.commit()
            logger.info("is_junk 列添加成功")
        else:
            logger.info("is_junk 列已存在，跳过迁移")
    finally:
        conn.close()


def get_connection(db_path: str) -> sqlite3.Connection:
    """获取数据库连接（row_factory=sqlite3.Row）。"""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def query_pending_articles(
    conn: sqlite3.Connection,
    days: int | None = None,
    limit: int | None = None,
    process_all: bool = False,
) -> list[sqlite3.Row]:
    """
    查询待审核文章。

    Args:
        conn: 数据库连接
        days: 只查询最近 N 天（created_at）的文章
        limit: 最多返回 N 条
        process_all: 是否查询所有未审核文章（忽略时间限制）

    Returns:
        文章列表（sqlite3.Row）
    """
    conditions: list[str] = [
        "is_junk = 0",
        "title IS NOT NULL",
        "TRIM(title) != ''",
    ]
    params: list[Any] = []

    if not process_all:
        # 默认只处理最近 N 天（通过 created_at 字段）
        n_days = days if days is not None else 1
        since = (datetime.now() - timedelta(days=n_days)).strftime("%Y-%m-%d %H:%M:%S")
        conditions.append("created_at >= ?")
        params.append(since)

    where_clause = " AND ".join(conditions)
    sql = (
        f"SELECT id, title, summary, source, url, publish_time, created_at "
        f"FROM articles "
        f"WHERE {where_clause} "
        f"ORDER BY created_at DESC"
    )

    if limit is not None and limit > 0:
        sql += " LIMIT ?"
        params.append(limit)

    cursor = conn.execute(sql, params)
    return list(cursor.fetchall())


def mark_as_junk(conn: sqlite3.Connection, article_id: int) -> None:
    """标记文章为垃圾（is_junk=1）。"""
    conn.execute("UPDATE articles SET is_junk = 1 WHERE id = ?", (article_id,))
    conn.commit()


# ── 主逻辑 ──────────────────────────────────────


def run_filter(
    db_path: str,
    days: int | None = None,
    limit: int | None = None,
    process_all: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """
    运行 LLM 过滤。

    Returns:
        {
            "total": int,          # 总处理数
            "relevant": int,       # 相关文章数
            "junk": int,           # 垃圾文章数
            "errors": int,         # API 调用失败数
            "marked": int,         # 实际标记数（dry_run 时为 0）
        }
    """
    # 延迟导入，避免未安装 beef_crawler 时直接报错
    try:
        from backend.src.apps.beef_crawler.llm_classifier import classify_article
    except ImportError as e:
        logger.error("无法导入 llm_classifier 模块: %s", e)
        logger.error("请确认 backend/beef_crawler/llm_classifier.py 存在且路径正确")
        return {"total": 0, "relevant": 0, "junk": 0, "errors": 0, "marked": 0}

    # 确保 is_junk 列存在
    ensure_is_junk_column(db_path)

    conn = get_connection(db_path)
    articles = query_pending_articles(conn, days=days, limit=limit, process_all=process_all)
    total = len(articles)

    if total == 0:
        logger.info("没有待审核的文章")
        conn.close()
        return {"total": 0, "relevant": 0, "junk": 0, "errors": 0, "marked": 0}

    logger.info("共 %d 条待审核文章", total)
    if dry_run:
        logger.info(">>> DRY-RUN 模式：只输出判断结果，不写数据库 <<<")

    stats = {"total": total, "relevant": 0, "junk": 0, "errors": 0, "marked": 0}

    for idx, row in enumerate(articles, start=1):
        article_id: int = row["id"]
        title: str = row["title"] or ""
        summary: str = row["summary"] or ""
        source: str = row["source"] or ""

        # 进度显示
        progress = f"[{idx}/{total}]"
        title_preview = title[:60] + "..." if len(title) > 60 else title

        logger.info("%s 正在判断: %s", progress, title_preview)

        try:
            result = classify_article(title=title, summary=summary, source=source)
        except Exception as e:
            logger.error("%s API 调用异常: %s", progress, e)
            stats["errors"] += 1
            # 异常后也等待，避免连续冲击
            time.sleep(1.0)
            continue

        relevant: bool = result.get("relevant", False)
        reason: str = result.get("reason", "")
        confidence: float = result.get("confidence", 0.0)

        if relevant:
            logger.info(
                "  ✓ 相关 (置信度=%.2f): %s",
                confidence,
                reason,
            )
            stats["relevant"] += 1
        else:
            logger.warning(
                "  ✗ 不相关 (置信度=%.2f): %s",
                confidence,
                reason,
            )
            stats["junk"] += 1

            if not dry_run:
                try:
                    mark_as_junk(conn, article_id)
                    stats["marked"] += 1
                    logger.info("  → 已标记 is_junk=1 (id=%d)", article_id)
                except Exception as e:
                    logger.error("  → 标记失败 (id=%d): %s", article_id, e)

        # API 限速：每条间隔 1 秒
        if idx < total:
            time.sleep(1.0)

    conn.close()
    return stats


# ── CLI 入口 ────────────────────────────────────


def _build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。"""
    parser = argparse.ArgumentParser(
        description="LLM 智能文章过滤 — 使用 SiliconFlow API 判断文章相关性",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s                      处理今天新入库的文章
  %(prog)s --days 3             处理最近 3 天的文章
  %(prog)s --all                处理所有未审核文章
  %(prog)s --dry-run --limit 10 预览 10 条，不写数据库
  %(prog)s --days 7 --limit 50  最近 7 天最多 50 条
        """,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="预览模式：只输出判断结果，不写数据库",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help="只处理最近 N 天（通过 created_at 字段）的文章（默认: 1）",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        dest="process_all",
        help="处理所有未审核文章（忽略时间限制）",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="最多处理 N 条文章",
    )
    parser.add_argument(
        "--db",
        type=str,
        default=_DEFAULT_DB_PATH,
        help=f"数据库路径（默认: {_DEFAULT_DB_PATH}）",
    )
    return parser


def main() -> None:
    """CLI 主入口。"""
    parser = _build_parser()
    args = parser.parse_args()

    # 检查数据库文件
    db_path: str = args.db
    if not os.path.exists(db_path):
        logger.error("数据库文件不存在: %s", db_path)
        sys.exit(1)

    # 检查 requests 库
    try:
        import requests  # noqa: F401
    except ImportError:
        logger.error("requests 库未安装。请执行: pip install requests")
        sys.exit(1)

    logger.info("=" * 60)
    logger.info("LLM 智能文章过滤")
    logger.info("数据库: %s", db_path)
    logger.info(
        "范围: %s",
        "全部未审核" if args.process_all else f"最近 {args.days or 1} 天",
    )
    if args.limit:
        logger.info("上限: %d 条", args.limit)
    if args.dry_run:
        logger.info("模式: DRY-RUN（预览）")
    logger.info("=" * 60)

    start_time = time.time()
    stats = run_filter(
        db_path=db_path,
        days=args.days,
        limit=args.limit,
        process_all=args.process_all,
        dry_run=args.dry_run,
    )
    elapsed = time.time() - start_time

    # ── 汇总统计 ──
    print()
    print("=" * 60)
    print("  处理完成 — 统计汇总")
    print("=" * 60)
    print(f"  总处理数:     {stats['total']:>5d}")
    print(f"  相关文章:     {stats['relevant']:>5d}")
    print(f"  垃圾文章:     {stats['junk']:>5d}")
    print(f"  API 失败:     {stats['errors']:>5d}")
    if not args.dry_run:
        print(f"  已标记垃圾:   {stats['marked']:>5d}")
    print(f"  耗时:         {elapsed:>6.1f}s")
    if stats["total"] > 0:
        print(f"  平均每条:     {elapsed / stats['total']:>6.1f}s")
    print("=" * 60)

    if args.dry_run:
        print()
        print(">>> 这是 DRY-RUN 预览，数据库未被修改。")
        print(">>> 确认无误后，去掉 --dry-run 参数重新运行以写入结果。")


if __name__ == "__main__":
    main()
