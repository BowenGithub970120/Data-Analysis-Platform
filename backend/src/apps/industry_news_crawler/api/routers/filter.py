"""
过滤规则配置路由
提供关键词组和爬虫过滤配置的 CRUD API
"""

import logging

from flask import Flask, request

logger = logging.getLogger(__name__)


def register_routes(app: Flask):
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.filter_db import (
        create_group,
        delete_group,
        get_all_groups,
        get_all_spider_configs,
        update_group,
        update_spider_config,
    )

    # ── 关键词组 ──────────────────────────────────────────────

    @app.route("/api/filter/groups", methods=["GET"])
    def list_groups():
        """获取所有关键词组"""
        return app.ok(get_all_groups())

    @app.route("/api/filter/groups", methods=["POST"])
    def add_group():
        """新建关键词组"""
        body = request.get_json(force=True) or {}
        name = (body.get("name") or "").strip()
        if not name:
            return app.err("name 不能为空")
        keywords = body.get("keywords", [])
        if not isinstance(keywords, list):
            return app.err("keywords 必须为数组")
        weight = int(body.get("weight", 2))
        is_exclude = bool(body.get("is_exclude", False))
        description = body.get("description", "")
        try:
            group = create_group(name, description, keywords, weight, is_exclude)
            return app.ok(group)
        except Exception as e:
            if "UNIQUE" in str(e):
                return app.err(f"关键词组名称已存在: {name}")
            return app.err(str(e))

    @app.route("/api/filter/groups/<int:group_id>", methods=["PUT"])
    def edit_group(group_id: int):
        """更新关键词组"""
        body = request.get_json(force=True) or {}
        allowed = {"name", "description", "keywords", "weight", "is_exclude", "enabled"}
        kwargs = {k: v for k, v in body.items() if k in allowed}
        result = update_group(group_id, **kwargs)
        if result is None:
            return app.err("关键词组不存在", 404)
        return app.ok(result)

    @app.route("/api/filter/groups/<int:group_id>", methods=["DELETE"])
    def remove_group(group_id: int):
        """删除关键词组"""
        ok = delete_group(group_id)
        if not ok:
            return app.err("关键词组不存在", 404)
        return app.ok({"deleted": True})

    # ── 爬虫过滤配置 ──────────────────────────────────────────

    @app.route("/api/filter/spiders", methods=["GET"])
    def list_spider_configs():
        """获取所有爬虫的过滤配置（含关联的关键词组详情）"""
        configs = get_all_spider_configs()
        groups = {g["id"]: g for g in get_all_groups()}
        # 为每个爬虫配置附上关联组的详情
        for cfg in configs:
            cfg["groups"] = [groups[gid] for gid in cfg["group_ids"] if gid in groups]
        return app.ok({"configs": configs, "all_groups": list(groups.values())})

    @app.route("/api/filter/spiders/<spider_name>", methods=["PUT"])
    def edit_spider_config(spider_name: str):
        """更新爬虫的过滤配置"""
        body = request.get_json(force=True) or {}
        enabled = bool(body.get("enabled", True))
        min_score = int(body.get("min_score", 1))
        group_ids = body.get("group_ids", [])
        if not isinstance(group_ids, list):
            return app.err("group_ids 必须为数组")
        result = update_spider_config(spider_name, enabled, min_score, group_ids)
        if result is None:
            return app.err("爬虫配置不存在", 404)
        return app.ok(result)

    # ── 规则预览（测试用）────────────────────────────────────

    @app.route("/api/filter/preview", methods=["POST"])
    def preview_filter():
        """测试标题在指定爬虫规则下的评分结果"""
        body = request.get_json(force=True) or {}
        title = (body.get("title") or "").strip()
        spider_name = body.get("spider_name", "")
        if not title:
            return app.err("title 不能为空")
        from backend.src.apps.industry_news_crawler.domain.services.processors.content_filter import (
            calc_relevance_for_spider,
            filter_article,
        )

        keep, reason = filter_article({"title": title}, spider_name=spider_name)
        score, details = calc_relevance_for_spider(title, spider_name or "__global__")
        return app.ok(
            {
                "title": title,
                "spider_name": spider_name,
                "keep": keep,
                "reason": reason,
                "score": score,
                "details": details,
            }
        )

    # ── AI 分类配置 ────────────────────────────────────────────

    @app.route("/api/filter/ai/status", methods=["GET"])
    def ai_classifier_status():
        """获取 AI 分类器的配置状态和各引擎是否已配置 Key"""
        from backend.src.apps.industry_news_crawler.domain.services.ai_classifier import get_engine_status

        return app.ok(get_engine_status())

    @app.route("/api/filter/ai/config", methods=["POST"])
    def save_ai_config():
        """
        保存 AI 分类配置到 .env 文件。
        注意：修改后需重启服务才能从环境变量重新读取 Key。
        """
        import os
        from pathlib import Path

        body = request.get_json(force=True) or {}

        env_path = Path(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))) / ".env"

        # 读取现有 .env 内容
        existing: dict = {}
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, _, v = line.partition("=")
                    existing[k.strip()] = v.strip()

        # 更新 AI 相关字段
        update_map = {
            "AI_CLASSIFIER_ENABLED": str(body.get("enabled", False)).lower(),
            "AI_CLASSIFIER_ENGINE": body.get("engine", "gemini"),
        }
        for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "SILICONFLOW_API_KEY"):
            val = body.get(key, "").strip()
            if val:  # 只写非空值，避免覆盖已有 Key 为空
                update_map[key] = val

        existing.update(update_map)

        # 写回 .env
        lines = [f"{k}={v}" for k, v in existing.items()]
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        # 同步更新当前进程的 os.environ 和 config（无需重启）
        for k, v in update_map.items():
            os.environ[k] = v
        try:
            import importlib

            import backend.src.apps.industry_news_crawler.infrastructure.config as cfg_mod

            importlib.reload(cfg_mod)
        except Exception as _exc:
            logger.exception("Suppressed error in filter")
            pass

        from backend.src.apps.industry_news_crawler.domain.services.ai_classifier import get_engine_status

        return app.ok({"saved": True, **get_engine_status()})

    @app.route("/api/filter/ai/test", methods=["POST"])
    def test_ai_classifier():
        """用一个标题实测 AI 分类效果（不受 enabled 开关限制）"""
        body = request.get_json(force=True) or {}
        title = (body.get("title") or "").strip()
        if not title:
            return app.err("title 不能为空")

        from backend.src.apps.industry_news_crawler.domain.services.ai_classifier import (
            classify_title,
            get_engine_status,
        )

        status = get_engine_status()

        # 测试接口允许在未启用时测试，但必须至少配置一个 Key
        if not status.get("any_configured"):
            return app.err("未配置 API Key，请先保存任一引擎的 Key")

        result = classify_title(title)
        return app.ok(result)
