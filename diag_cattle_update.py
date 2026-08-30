
import asyncio
import os
import sys
import time
from datetime import datetime, timezone

# 确保项目根目录在 path 中
sys.path.insert(0, os.getcwd())

from backend.db.engine import SessionLocal
from backend.src.apps.crawler.cattle_global.application.handlers import FetchAllHandler, build_service
from backend.src.apps.crawler.cattle_global.application.job_manager import get_job_manager
from backend.src.apps.crawler.cattle_global.infrastructure.repositories.crawl_log_repository import CrawlLogRepository
from backend.db.models.crawl_log import CrawlStatus

async def diag_update():
    print("=== Cattle Global 一键更新诊断开始 ===")
    db = SessionLocal()
    jm = get_job_manager()
    
    # 1. 检查是否有任务正在运行
    is_running, existing_job_id = await jm.is_any_running()
    if is_running:
        print(f"警告：已有任务正在运行 (job_id={existing_job_id})。")
        job_id = existing_job_id
    else:
        # 2. 触发全量更新 (full_refresh=True 以确保诊断所有字段)
        print("触发全量采集 (full_refresh=True)...")
        service = build_service(db)
        handler = FetchAllHandler(service)
        job_id, _ = await handler.handle_async(ws_broadcast_fn=None, full_refresh=True)
        print(f"任务已启动，Job ID: {job_id}")

    # 3. 监控进度
    print("正在等待采集完成...")
    last_completed = -1
    while True:
        job = await jm.get_job(job_id)
        if not job:
            print("错误：找不到 Job 状态。")
            break
            
        if job.completed != last_completed:
            print(f"进度: {job.completed}/{job.total} (成功: {job.succeeded}, 失败: {job.failed}, 跳过: {job.skipped})")
            last_completed = job.completed
            
        if job.status == "completed":
            print("采集任务已完成。")
            break
            
        if job.status == "interrupted":
            print("任务被中断。")
            break
            
        await asyncio.sleep(2)

    # 4. 分析日志
    print("\n=== 字段入库与上游获取情况跟踪 ===")
    repo = CrawlLogRepository(db)
    
    # 获取本次任务开始后的所有日志
    # 注意：job.started_at 是 ISO 字符串
    start_time = datetime.fromisoformat(job.started_at)
    
    # 我们查询所有源的最近日志，并过滤出本次任务的记录
    # 实际上，crawl_log 中没有 job_id，我们按时间过滤
    
    from backend.src.apps.crawler.cattle_global.infrastructure.source_catalog import SOURCE_CATALOG
    
    failed_fields = []
    skipped_fields = []
    success_count = 0
    
    for source_id, spec in SOURCE_CATALOG.items():
        # 获取该源的最近 5 条日志
        logs = await repo.get_recent_logs(source_id, limit=5)
        
        # 找到本次任务产生的日志（completed_at > start_time）
        recent_logs = [l for l in logs if l.completed_at.replace(tzinfo=timezone.utc) >= start_time]
        
        if not recent_logs:
            # 如果没有日志，可能是还没轮到或者彻底挂了
            # 检查 JobManager 中的状态
            sp = job.sources.get(source_id)
            if sp:
                if sp.status == "failed":
                    failed_fields.append({
                        "source": source_id,
                        "table": "N/A",
                        "error": sp.message,
                        "reason": "上游获取失败或连接异常"
                    })
                elif sp.status == "skipped":
                    skipped_fields.append({
                        "source": source_id,
                        "table": "N/A",
                        "reason": sp.message
                    })
            continue

        for log in recent_logs:
            if log.status == CrawlStatus.FAILED:
                failed_fields.append({
                    "source": log.source_name,
                    "table": log.table_name,
                    "error": log.error_message,
                    "reason": "入库失败或数据处理异常"
                })
            elif log.status == CrawlStatus.SKIPPED:
                skipped_fields.append({
                    "source": log.source_name,
                    "table": log.table_name,
                    "reason": log.error_message
                })
            else:
                success_count += 1

    print(f"\n诊断总结:")
    print(f"- 成功更新字段数: {success_count}")
    print(f"- 失败字段数: {len(failed_fields)}")
    print(f"- 跳过字段数: {len(skipped_fields)}")
    
    if failed_fields:
        print("\n❌ 失败字段详情:")
        for f in failed_fields:
            print(f"  源: {f['source']}, 表: {f['table']}, 原因: {f['reason']}, 错误: {f['error']}")
            
    if skipped_fields:
        print("\n⚠️ 跳过字段详情:")
        for s in skipped_fields:
            print(f"  源: {s['source']}, 原因: {s['reason']}")

    db.close()
    print("\n=== 诊断结束 ===")

if __name__ == "__main__":
    asyncio.run(diag_update())
