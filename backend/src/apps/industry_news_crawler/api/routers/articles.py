"""
文章相关路由
"""

from flask import Flask, request


def register_routes(app: Flask):
    """注册文章相关路由"""

    from backend.src.apps.industry_news_crawler.infrastructure.persistence import database as db

    @app.route("/api/articles", methods=["GET"])
    def get_articles():
        keyword = request.args.get("keyword", "").strip()
        source = request.args.get("source", "").strip()
        category = request.args.get("category", "").strip()
        product_type = request.args.get("product_type", "").strip()
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 20))
        sort_by = request.args.get("sort_by", "publish_time")
        order = request.args.get("order", "desc")
        date_from = request.args.get("date_from", "").strip()
        date_to = request.args.get("date_to", "").strip()
        result = db.query_articles(
            keyword, source, category, product_type, page, page_size, sort_by, order, date_from, date_to
        )
        return app.ok(result)

    @app.route("/api/sources", methods=["GET"])
    def get_sources():
        """获取所有来源名称列表（用于前端筛选器）"""
        return app.ok(db.get_all_sources())

    @app.route("/api/articles/filter-options", methods=["GET"])
    def get_filter_options():
        """获取文章筛选器全量选项（来源、分类、产品类型），基于全库数据。"""
        return app.ok(db.get_filter_options())

    @app.route("/api/stats", methods=["GET"])
    def get_stats():
        return app.ok(db.get_stats())

    @app.route("/api/articles/<int:article_id>", methods=["DELETE"])
    def delete_article(article_id):
        """删除单篇文章"""
        deleted = db.delete_article(article_id)
        if deleted:
            return app.ok({"deleted": True})
        return app.err("文章不存在", 404)

    @app.route("/api/articles/batch-delete", methods=["POST"])
    def batch_delete_articles():
        """批量删除文章"""
        body = request.get_json(force=True) or {}
        ids = body.get("ids", [])
        if not ids or not isinstance(ids, list):
            return app.err("ids 参数无效，需为非空数组")
        ids = [int(i) for i in ids if str(i).isdigit()]
        if not ids:
            return app.err("ids 中没有有效的数字 ID")
        count = db.batch_delete_articles(ids)
        return app.ok({"deleted": count})
