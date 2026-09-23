"""
监听（海关数据库）相关路由
"""

from flask import Flask, request


def register_routes(app: Flask):
    """注册监听相关路由"""

    from beef_crawler import database as db

    from backend.src.apps.beef_crawler.schedulers import monitor_scheduler

    @app.route("/api/monitor/crawl", methods=["POST"])
    def trigger_monitor_crawl():
        """触发监听爬虫运行"""
        body = request.get_json(force=True) or {}
        spider_name = body.get("spider")  # 可选：指定爬虫 cifer_query/meat_import_list

        status = monitor_scheduler.get_status()

        # 检查指定爬虫是否在运行
        if spider_name:
            spider_key = spider_name.replace("cifer_query", "cifer").replace("meat_import_list", "meat")
            if status.get(spider_key, {}).get("running"):
                return app.err(f"{spider_name} 任务正在运行中，请稍后再试")
        elif status.get("cifer", {}).get("running") or status.get("meat", {}).get("running"):
            return app.err("监听任务正在运行中，请稍后再试")

        monitor_scheduler.trigger_manual(spider_name)
        return app.ok({"triggered": True, "msg": "监听任务已在后台启动"})

    @app.route("/api/monitor/status", methods=["GET"])
    def get_monitor_status():
        """获取监听爬虫运行状态"""
        return app.ok(monitor_scheduler.get_status())

    @app.route("/api/monitor/cancel", methods=["POST"])
    def cancel_monitor_crawl():
        """取消正在运行的监听爬虫"""
        body = request.get_json(force=True) or {}
        spider_name = body.get("spider")  # 必填：指定爬虫 cifer_query/meat_import_list

        if not spider_name:
            return app.err("请指定要取消的爬虫 (spider)")

        result = monitor_scheduler.cancel_crawl(spider_name)
        if result["cancelled"]:
            return app.ok({"cancelled": True, "msg": result["message"]})
        else:
            return app.err(result["message"])

    @app.route("/api/monitor/enterprises", methods=["GET"])
    def get_monitor_enterprises():
        """获取监听企业数据（全部数据）"""
        enterprises = db.get_all_monitor_enterprises()

        total = len(enterprises)
        cifer_count = sum(1 for e in enterprises if e.get("source") == "海关总署CIFER查询")
        meat_import_count = sum(1 for e in enterprises if e.get("source") == "输华肉类产品名单")

        if enterprises:
            last_update = enterprises[0].get("crawl_time", "")[:10] if enterprises[0].get("crawl_time") else "-"
        else:
            last_update = "-"

        change_records = db.get_monitor_change_records(100)
        # 一次遍历统计，消除五次重复列表推导
        change_counts = {"新增": 0, "取消": 0, "变更": 0}
        for c in change_records:
            ct = c.get("change_type", "")
            if ct in change_counts:
                change_counts[ct] += 1
        new_count = change_counts["新增"]
        removed_count = change_counts["取消"]
        updated_count = change_counts["变更"]

        # 状态分布统计 - 只统计 CIFER 准入工厂
        cifer_enterprises = [e for e in enterprises if e.get("source") == "海关总署CIFER查询"]
        status_map = {}
        for e in cifer_enterprises:
            status = e.get("status") or "未知"
            status_map[status] = status_map.get(status, 0) + 1
        status_distribution = [{"status": k, "count": v} for k, v in status_map.items()]
        # 按数量降序排列
        status_distribution.sort(key=lambda x: x["count"], reverse=True)

        return app.ok(
            {
                "enterprises": enterprises,
                "stats": {
                    "total_enterprises": total,
                    "cifer_count": cifer_count,
                    "meat_import_count": meat_import_count,
                    "last_update": last_update,
                },
                "status_distribution": status_distribution,
                "change_summary": {
                    "total": new_count + removed_count + updated_count,
                    "new_count": new_count,
                    "removed_count": removed_count,
                    "updated_count": updated_count,
                },
                "change_records": change_records,
            }
        )

    @app.route("/api/monitor/filter-options", methods=["GET"])
    def get_monitor_filter_options():
        """获取海关监听数据全库筛选选项（不受分页影响）"""
        return app.ok(db.get_monitor_filter_options())

    @app.route("/api/monitor/schedule/config", methods=["GET"])
    def get_monitor_schedule_config():
        """获取监听定时配置"""
        return app.ok(db.get_monitor_schedule_config())

    @app.route("/api/monitor/schedule/config", methods=["POST"])
    def save_monitor_schedule_config():
        """保存监听定时配置（支持两个数据源独立配置）"""
        body = request.get_json(force=True) or {}

        enabled = bool(body.get("enabled", True))
        interval_hours = float(body.get("interval_hours", 24))

        # 两个数据源的独立配置
        cifer_enabled = bool(body.get("cifer_enabled", True))
        cifer_interval_hours = float(body.get("cifer_interval_hours", 24))
        meat_enabled = bool(body.get("meat_enabled", True))
        meat_interval_hours = float(body.get("meat_interval_hours", 24))

        valid_intervals = [0.5, 1, 3, 6, 12, 24]
        if interval_hours not in valid_intervals:
            return app.err(f"interval_hours 必须是 {valid_intervals} 之一")
        if cifer_interval_hours not in valid_intervals:
            return app.err(f"cifer_interval_hours 必须是 {valid_intervals} 之一")
        if meat_interval_hours not in valid_intervals:
            return app.err(f"meat_interval_hours 必须是 {valid_intervals} 之一")

        config = {
            "enabled": enabled,
            "interval_hours": interval_hours,
            "cifer_enabled": cifer_enabled,
            "cifer_interval_hours": cifer_interval_hours,
            "meat_enabled": meat_enabled,
            "meat_interval_hours": meat_interval_hours,
        }

        db.save_monitor_schedule_config(
            enabled,
            interval_hours,
            cifer_enabled,
            cifer_interval_hours,
            meat_enabled,
            meat_interval_hours,
        )
        monitor_scheduler.restart_scheduler(config)
        return app.ok(config)

    @app.route("/api/monitor/enterprises/batch-delete", methods=["POST"])
    def batch_delete_monitor_enterprises():
        """批量删除监听企业记录"""
        body = request.get_json(force=True) or {}
        ids = body.get("ids", [])
        if not ids or not isinstance(ids, list):
            return app.err("请传入有效的 ids 列表")
        deleted = db.batch_delete_monitor_enterprises(ids)
        return app.ok({"deleted": deleted})
