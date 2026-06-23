"""
微信公众号相关路由
"""

import logging

from flask import Flask, request

logger = logging.getLogger(__name__)


def register_routes(app: Flask):
    """注册微信公众号相关路由"""

    from beef_crawler import database as db

    @app.route("/api/wechat/config", methods=["GET"])
    def get_wechat_config():
        """获取微信公众平台 Cookie/Token 配置（Cookie 内容脱敏返回）"""
        config = db.get_wechat_config()
        cookie_preview = ""
        if config.get("cookie"):
            raw = config["cookie"]
            cookie_preview = raw[:50] + ("..." if len(raw) > 50 else "")
        return app.ok(
            {
                "configured": config["configured"],
                "token": config.get("token", ""),
                "cookie_preview": cookie_preview,
                "updated_at": config.get("updated_at", ""),
                "note": config.get("note", ""),
            }
        )

    @app.route("/api/wechat/config", methods=["POST"])
    def save_wechat_config():
        """保存微信公众平台 Cookie/Token 配置"""
        body = request.get_json(force=True) or {}
        cookie = body.get("cookie", "").strip()
        token = body.get("token", "").strip()
        if not cookie or not token:
            return app.err("cookie 和 token 均不能为空")
        db.save_wechat_config(cookie, token)
        return app.ok({"saved": True, "msg": "微信配置已保存"})

    @app.route("/api/wechat/test", methods=["POST"])
    def test_wechat_config():
        """测试微信 Cookie/Token 是否有效"""
        try:
            body = request.get_json(force=True, silent=True) or {}
        except Exception as _exc:
            logger.exception("Suppressed error in wechat")
            body = {}
        cookie = (body.get("cookie") or "").strip()
        token = (body.get("token") or "").strip()
        if not cookie or not token:
            config = db.get_wechat_config()
            cookie = config.get("cookie", "") or ""
            token = config.get("token", "") or ""
        if not cookie or not token:
            return app.err("Cookie 或 Token 未配置")

        import requests as req_lib

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
            "Cookie": cookie,
            "Referer": "https://mp.weixin.qq.com/",
            "Accept": "application/json, */*",
        }
        url = "https://mp.weixin.qq.com/cgi-bin/searchbiz"
        params = {
            "action": "search_biz",
            "begin": "0",
            "count": "1",
            "query": "领鲜云冻品",
            "token": token,
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        }
        try:
            r = req_lib.get(url, params=params, headers=headers, timeout=15)
            data = r.json()
            ret = data.get("base_resp", {}).get("ret", -1)
            if ret == 0:
                return app.ok({"valid": True, "msg": "Cookie 和 Token 有效！"})
            elif ret == 200003:
                return app.ok({"valid": False, "msg": "Cookie 或 Token 已失效，请重新登录微信公众平台并更新"})
            else:
                return app.ok({"valid": False, "msg": f"验证失败，返回码：{ret}"})
        except Exception as e:
            return app.err(f"测试请求失败：{str(e)}")

    @app.route("/api/wechat/accounts", methods=["GET"])
    def get_wechat_accounts():
        """获取所有监控的公众号账号列表"""
        return app.ok(db.get_wechat_accounts())

    @app.route("/api/wechat/accounts", methods=["POST"])
    def add_wechat_account():
        """新增监控公众号"""
        body = request.get_json(force=True) or {}
        name = body.get("name", "").strip()
        gh_id = body.get("gh_id", "").strip()
        if not name or not gh_id:
            return app.err("name 和 gh_id 均不能为空")
        try:
            account = db.add_wechat_account(name, gh_id)
            return app.ok(account)
        except ValueError as e:
            return app.err(str(e))

    @app.route("/api/wechat/accounts/<int:account_id>", methods=["DELETE"])
    def delete_wechat_account(account_id):
        """删除监控公众号"""
        deleted = db.delete_wechat_account(account_id)
        if deleted:
            return app.ok({"deleted": True})
        return app.err("账号不存在", 404)

    @app.route("/api/wechat/accounts/<int:account_id>/toggle", methods=["POST"])
    def toggle_wechat_account(account_id):
        """启用 / 禁用监控公众号"""
        body = request.get_json(force=True) or {}
        enabled = bool(body.get("enabled", True))
        updated = db.update_wechat_account_enabled(account_id, enabled)
        if updated:
            return app.ok({"enabled": enabled})
        return app.err("账号不存在", 404)
