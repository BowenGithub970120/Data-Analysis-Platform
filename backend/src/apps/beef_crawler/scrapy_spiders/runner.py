import logging

logger = logging.getLogger(__name__)

"""
Scrapy Runner — 单爬虫子进程启动器

核心问题：
  Twisted reactor 是全局单例，一旦 stop() 后不能再 start()。
  因此所有爬取均通过独立子进程运行，完全隔离 reactor 状态。

此模块仅保留 run_spider()（单爬虫）和 _SINGLE_SPIDER_SCRIPT 供
monitor_scheduler 使用。多爬虫批量运行由 article_scheduler 直接管理。
"""

import json
import logging
import os
import subprocess
import sys
import tempfile

from backend.src.apps.beef_crawler.spider_registry import (
    ARTICLE_SPIDER_NAMES,
    MONITOR_SPIDER_NAMES,
    SPIDER_CLASS_PATHS,
)

logger = logging.getLogger(__name__)

# 项目根目录
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))


# ─────────────────────────────────────────────────────────────
# 单爬虫子进程脚本
# spider_class_paths 由父进程序列化注入，消除硬编码。
# ─────────────────────────────────────────────────────────────

_SINGLE_SPIDER_SCRIPT = """
import sys, os, json, logging, traceback as _tb

# ── 参数校验（防止 argv 异常导致崩溃）──────────────────────────────────
if len(sys.argv) < 4:
    logger.warning(json.dumps({"status": "error", "error": "参数不足，需要: <project_root> <spider_key> <registry_json> [categories_json]"}))
    sys.exit(1)

project_root = sys.argv[1]
spider_key   = sys.argv[2]
sys.path.insert(0, project_root)

# 可选的第5个参数: CIFER categories JSON
# 注意: Popen 传入 [sys.executable, script, root, spider_key, registry, categories]
# 子进程 sys.argv[0]=script, [1]=root, [2]=spider_key, [3]=registry, [4]=categories
_cifer_categories = None
if len(sys.argv) >= 5:
    try:
        _cifer_categories = json.loads(sys.argv[4])
    except (json.JSONDecodeError, Exception):
        pass

logging.basicConfig(
    level=logging.INFO, stream=sys.stderr,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s"
)
logger = logging.getLogger("scrapy_single")

# 从命令行第3个参数读取爬虫注册表（JSON），消除硬编码
_SPIDER_REGISTRY = {}
try:
    _SPIDER_REGISTRY = json.loads(sys.argv[3])
except json.JSONDecodeError as e:
    logger.error(f"[ScrapySingle] 爬虫注册表 JSON 解析失败: {e}，使用空注册表")
except Exception as e:
    logger.error(f"[ScrapySingle] 读取爬虫注册表失败: {e}，使用空注册表")

def _load_class(path):
    parts = path.rsplit(".", 1)
    mod = __import__(parts[0], fromlist=[parts[1]])
    return getattr(mod, parts[1])

try:
    cls_path = _SPIDER_REGISTRY.get(spider_key)
    if cls_path is None:
        logger.warning(json.dumps({"status": "error", "error": f"未知爬虫: {spider_key}"}))
        sys.exit(1)

    # 特殊处理: cifer_query 使用独立 Playwright 模式，不通过 Scrapy
    if spider_key == "cifer_query":
        logger.info(f"[ScrapySingle] {spider_key} 使用独立 Playwright 模式")
        from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders.cifer_query import CiferQuerySpider

        def progress_callback(current_page, total_pages, status="running"):
            try:
                from backend.src.apps.beef_crawler.db_modules.monitor_db import update_monitor_progress
                progress = (current_page / total_pages * 100) if total_pages > 0 else 0
                if status in ("initializing", "opening", "configuring", "loading_data"):
                    update_monitor_progress("cifer", running=True, progress=0,
                                            current_page=0, total_pages=0)
                else:
                    update_monitor_progress("cifer", running=True, progress=progress,
                                            current_page=current_page, total_pages=total_pages)
                logger.debug(f"[CIFER] 进度: {current_page}/{total_pages} ({progress:.1f}%) status={status}")
            except Exception as e:
                logger.error(f"[CIFER] 进度更新失败: {e}")

        # -- 批量写入回调：每1000条或类别结束时触发，直接追加写入数据库 --
        def _cifer_category_commit(cat_code, cat_data, is_final=False):
            # 批次写入：首批（is_final=False 且是该类别第一次提交）时先清除旧数据，后续直接追加
            try:
                from backend.src.apps.beef_crawler.db_modules.monitor_db import (
                    insert_monitor_enterprise,
                    clear_monitor_enterprises_by_source_and_categories,
                )
                from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders.cifer_query import CIFER_CATEGORIES
                cat_label = CIFER_CATEGORIES.get(cat_code, cat_code)

                # 只在该类别第一次写入时清除旧数据（避免多次清除导致重复数据混入）
                if not getattr(_cifer_category_commit, f'_cleared_{cat_code}', False):
                    deleted = clear_monitor_enterprises_by_source_and_categories(
                        "海关总署CIFER查询", [cat_label]
                    )
                    logger.info(f"[CIFER] 批量提交 {cat_label}: 清除 {deleted} 条旧数据")
                    setattr(_cifer_category_commit, f'_cleared_{cat_code}', True)

                success_count = sum(1 for item in cat_data if insert_monitor_enterprise(item))
                flag = "（最终批）" if is_final else ""
                logger.info(f"[CIFER] 批量提交 {cat_label}{flag}: 写入 {success_count}/{len(cat_data)} 条")
            except Exception as e:
                logger.error(f"[CIFER] 批量提交 {cat_code} 失败: {e}")

        spider = CiferQuerySpider(progress_callback=progress_callback, categories=_cifer_categories,
                                  category_commit_callback=_cifer_category_commit)
        spider.HEADLESS = True

        try:
            from backend.src.apps.beef_crawler.db_modules.monitor_db import update_monitor_progress
            update_monitor_progress("cifer", running=True, progress=0,
                                    current_page=0, total_pages=0)
        except Exception as e:
            logger.error(f"[CIFER] 进度初始化失败: {e}")

        data = spider.crawl()

        # ── 无论成功/失败，都确保进度被重置 ────────────────────────
        try:
            from backend.src.apps.beef_crawler.db_modules.monitor_db import update_monitor_progress as _reset
            _reset("cifer", running=False, progress=100 if data else 0,
                    current_page=0, total_pages=0)
        except Exception as _exc:
            logger.exception("Suppressed error in runner")
            pass

        if data:
            from backend.src.apps.beef_crawler.db_modules.monitor_db import (
                insert_monitor_enterprise,
                clear_monitor_enterprises_by_source_and_categories,
                get_all_monitor_enterprises,
                detect_monitor_changes,
            )
            from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders.cifer_query import CIFER_CATEGORIES

            # 汇总成功/失败的类别（从 spider 的 _category_results 获取）
            category_results = getattr(spider, '_category_results', {})
            categories_ok_codes = [cat for cat, status in category_results.items() if status == "ok"]
            categories_fail = [cat for cat, status in category_results.items() if status in ("skip", "fail")]
            # 将代码转换为带完整代码的类别名
            categories_ok = [CIFER_CATEGORIES.get(cat, cat) for cat in categories_ok_codes]
            logger.info(f"[CIFER] 本次爬取类别: ok={categories_ok}, fail={categories_fail}")

            logger.info("[CIFER] 读取旧数据快照...")
            old_enterprises = [
                e for e in get_all_monitor_enterprises()
                if e.get("source") == "海关总署CIFER查询"
            ]
            logger.info(f"[CIFER] 旧快照: {len(old_enterprises)} 条")

            # 如果 category_commit_callback 已经处理了所有类别（批次写入），
            # 则这里只需要写入没有被 callback 覆盖的数据（即 callback 未启用的情况）
            # 通过检查 _cifer_category_commit 的 _cleared_* 属性判断
            already_committed_cats = set()
            for cat_code in categories_ok_codes:
                if getattr(_cifer_category_commit, f'_cleared_{cat_code}', False):
                    already_committed_cats.add(cat_code)

            if already_committed_cats != set(categories_ok_codes):
                # 有部分类别没有经过 callback 写入，用全量兜底写入
                cats_need_write = [c for c in categories_ok_codes if c not in already_committed_cats]
                cats_need_write_labels = [CIFER_CATEGORIES.get(c, c) for c in cats_need_write]
                if cats_need_write_labels:
                    deleted = clear_monitor_enterprises_by_source_and_categories(
                        "海关总署CIFER查询", cats_need_write_labels)
                    logger.info(f"[CIFER] 兜底清空旧数据: 删除 {deleted} 条 (categories={cats_need_write_labels})")
                    remaining_data = [
                        item for item in data
                        if item.get("product_category") in cats_need_write_labels
                    ]
                    success_count = sum(1 for item in remaining_data if insert_monitor_enterprise(item))
                    logger.info(f"[CIFER] 兜底写入 {success_count} 条新数据")
            else:
                logger.info("[CIFER] 所有类别已通过批次回调写入，跳过最终全量写入")

            changes = {"total": 0, "new_count": 0, "removed_count": 0, "updated_count": 0}
            if old_enterprises:
                try:
                    changes = detect_monitor_changes(previous_enterprises=old_enterprises)
                    logger.info(f"[CIFER] 变化检测: 新增={changes['new_count']}, "
                                f"取消={changes['removed_count']}, 变更={changes['updated_count']}")
                except Exception as ce:
                    logger.error(f"[CIFER] 变化检测失败: {ce}")
            else:
                logger.info("[CIFER] 首次爬取，跳过变化检测")

            logger.info(json.dumps({
                "status": "ok",
                "items": len(data),
                "message": f"成功爬取 {len(data)} 条数据 (类别: {categories_ok})",
                "changes": changes,
                "categories_ok": categories_ok,
                "categories_fail": categories_fail,
            }))
        else:
            logger.warning(json.dumps({"status": "error", "error": "未获取到任何数据"}))

    else:
        # 普通 Scrapy 爬虫
        cls = _load_class(cls_path)
        from scrapy.crawler import CrawlerProcess
        from scrapy.settings import Settings
        settings = Settings()
        settings.setmodule("backend.src.apps.beef_crawler.scrapy_spiders.beef_project.settings", priority="project")
        process = CrawlerProcess(settings)
        process.crawl(cls)
        logger.info(f"[ScrapySingle] 开始运行: {spider_key}")
        process.start(stop_after_crawl=True)
        # 从 process.crawlers 获取 stats
        # 注意: Scrapy 2.x 中 stop_after_crawl=True 后 crawlers 可能被清空
        # 回退到默认输出
        logger.info(json.dumps({"status": "ok"}))

except Exception as e:
    logger.error(f"[ScrapySingle] 异常: {e}")
    logger.error(_tb.format_exc())
    logger.warning(json.dumps({"status": "error", "error": str(e), "traceback": _tb.format_exc()}))
    sys.exit(1)
"""


def run_spider(spider_name: str) -> dict:
    """
    在独立子进程中运行单个 Spider。
    spider_class_paths 从 SPIDER_CLASS_PATHS 序列化注入子进程，消除硬编码。

    Returns:
        dict: {"spider": spider_name, "status": "ok"/"error"/"timeout", "error": ...}
    """
    all_spiders = ARTICLE_SPIDER_NAMES + MONITOR_SPIDER_NAMES
    if spider_name not in all_spiders:
        return {"spider": spider_name, "status": "error", "error": f"未知 Spider: {spider_name}"}

    script_file = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", encoding="utf-8", delete=False) as f:
            f.write(_SINGLE_SPIDER_SCRIPT)
            script_file = f.name

        logger.info(f"[ScrapyRunner] 启动单 Spider 子进程: {spider_name}")

        proc = subprocess.Popen(
            [
                sys.executable,
                script_file,
                _PROJECT_ROOT,
                spider_name,
                json.dumps(SPIDER_CLASS_PATHS),  # 注入注册表，消除硬编码
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=_PROJECT_ROOT,
            stdin=subprocess.DEVNULL,
        )

        try:
            stdout_bytes, stderr_bytes = proc.communicate(timeout=7200)
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout_bytes, stderr_bytes = proc.communicate()
            logger.error(f"[ScrapyRunner] {spider_name} 运行超时（>7200s）")
            return {"spider": spider_name, "status": "timeout", "error": "运行超时（>7200s）"}

        stdout_text = stdout_bytes.decode("utf-8", errors="replace")
        stderr_text = stderr_bytes.decode("utf-8", errors="replace")

        if stderr_text:
            for line in stderr_text.splitlines():
                if line.strip():
                    logger.info(f"[ScrapySingle] {line}")

        for line in reversed(stdout_text.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    result = json.loads(line)
                    result["spider"] = spider_name
                    return result
                except json.JSONDecodeError:
                    pass

        return {
            "spider": spider_name,
            "status": "error",
            "error": stderr_text[:300] if stderr_text else "子进程无有效输出",
        }

    except Exception as e:
        logger.error(f"[ScrapyRunner] 启动 {spider_name} 子进程失败: {e}")
        return {"spider": spider_name, "status": "error", "error": str(e)}
    finally:
        if script_file and os.path.exists(script_file):
            try:
                os.unlink(script_file)
            except OSError as e:
                logger.debug(f"[ScrapyRunner] 清理临时脚本失败: {e}")
