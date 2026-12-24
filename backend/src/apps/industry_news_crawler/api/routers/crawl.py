# DEPRECATED: 旧 Flask 路由，已由 FastAPI /api/article-crawler/* 替代，2026-12-24 确认废弃
# 取证：生产服务为 FastAPI（router_registry.register_routers(app: FastAPI)），活路径为
# market_data.api.beef.article_crawler（prefix="/api/article-crawler"）。本文件的 Flask
# @app.route("/api/crawl/*") 从未被生产 import（grep industry_news_crawler.api 无匹配），
# 仅保留作历史参考，不再挂载。请勿在此文件新增端点。
"""
爬虫控制相关路由
"""

from flask import Flask, request


def register_routes(app: Flask):
    """注册爬虫控制相关路由"""

    from backend.src.apps.industry_news_crawler.application.scheduling import article_scheduler as sched
    from backend.src.apps.industry_news_crawler.infrastructure.persistence import database as db

    @app.route("/api/crawl/manual", methods=["POST"])
    def manual_crawl():
        import time

        start_time = time.time()

        status = sched.get_status()
        get_status_time = time.time() - start_time

        if status["running"]:
            return app.err("爬取任务正在运行中，请稍后再试")

        trigger_start = time.time()
        result = sched.trigger_manual()
        trigger_time = time.time() - trigger_start

        total_time = time.time() - start_time
        app.logger.info(
            f"[API /crawl/manual] get_status: {get_status_time:.3f}s, trigger_manual: {trigger_time:.3f}s, total: {total_time:.3f}s"
        )

        if not result.get("triggered"):
            return app.ok({"triggered": False, "msg": result.get("msg", "触发失败")})

        return app.ok({"triggered": True, "msg": result.get("msg", "爬取任务已在后台启动")})

    @app.route("/api/crawl/stop", methods=["POST"])
    def stop_crawl():
        """停止当前正在运行的爬取任务"""
        result = sched.stop_crawl()
        if result.get("stopped"):
            return app.ok({"stopped": True, "msg": "已请求停止爬取任务"})
        else:
            return app.ok({"stopped": False, "msg": result.get("msg", "没有正在运行的爬取任务")})

    @app.route("/api/crawl/status", methods=["GET"])
    def crawl_status():
        """获取爬虫运行状态（合并调度器状态和进度追踪）"""
        sched_status = sched.get_status()
        progress = db.get_crawl_progress()
        return app.ok(
            {
                "running": sched_status.get("running", False) or progress.get("running", False),
                "state": sched_status.get("state", "idle"),
                "start_error": sched_status.get("start_error"),
                "current_spider": progress.get("current_spider", ""),
                "total_spiders": progress.get("total_spiders", 0),
                "completed_spiders": progress.get("completed_spiders", 0),
                "progress_percent": progress.get("progress_percent", 0),
                "spider_progress": progress.get("spider_progress", {}),
                "last_run": sched_status.get("last_run"),
                "last_result": sched_status.get("last_result"),
            }
        )

    @app.route("/api/crawl/logs", methods=["GET"])
    def crawl_logs():
        limit = int(request.args.get("limit", 10))
        return app.ok(db.get_crawl_logs(limit))

    @app.route("/api/crawl/progress", methods=["GET"])
    def get_crawl_progress():
        """获取当前爬取进度（详细接口）"""
        progress = db.get_crawl_progress()
        return app.ok(progress)
