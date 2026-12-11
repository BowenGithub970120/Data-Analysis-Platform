"""
Flask 路由模块
按功能模块拆分路由，便于维护和扩展
"""

from flask import Flask


# 路由注册函数
def register_routes(app: Flask):
    """注册所有路由到 Flask 应用"""

    from . import articles, crawl, monitor, system, wechat
    from . import filter as filter_routes

    # 注册各模块路由
    articles.register_routes(app)
    crawl.register_routes(app)
    wechat.register_routes(app)
    monitor.register_routes(app)
    system.register_routes(app)
    filter_routes.register_routes(app)

    # 静态文件托管已由主项目（Vite + art-supabase-pro）负责，此处不再注册
    # 爬虫服务仅暴露 /api/* 路由
    return app
