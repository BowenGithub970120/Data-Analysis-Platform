"""
微信公众号相关路由
"""

import logging

from flask import Flask, request

logger = logging.getLogger(__name__)


def register_routes(app: Flask):
    """注册微信公众号相关路由"""

    from backend.src.apps.industry_news_crawler.infrastructure.persistence import database as db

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
        """测试微信 Cookie/Token 是否有效（含真实文章列表接口探测）

        旧版只探测 searchbiz（账号搜索），会误报“有效”；
        真正取文章用的是 appmsg list_ex，必须携带 appmsg_token，
        缺漏时返回 200013。本接口同时探测两者，给出真实结论。
        """
        import json
        import re

        import requests as req_lib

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

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
            "Cookie": cookie,
            "Referer": "https://mp.weixin.qq.com/",
            "Accept": "application/json, */*",
        }
        base = "https://mp.weixin.qq.com/cgi-bin"

        # 1) searchbiz —— 仅验证账号搜索能力
        search_ok = False
        search_msg = ""
        fakeid = ""
        try:
            r = req_lib.get(
                f"{base}/searchbiz",
                params={
                    "action": "search_biz",
                    "begin": "0",
                    "count": "5",
                    "query": "领鲜云冻品",
                    "token": token,
                    "lang": "zh_CN",
                    "f": "json",
                    "ajax": "1",
                },
                headers=headers,
                timeout=15,
            )
            data = r.json()
            ret = data.get("base_resp", {}).get("ret", -1)
            if ret == 0:
                search_ok = True
                search_msg = "账号搜索正常"
                fakeid = (data.get("list") or [{}])[0].get("fakeid", "")
            elif ret == 200003:
                search_msg = "Cookie/Token 已失效（ret=200003）"
            else:
                search_msg = f"账号搜索返回码 {ret}"
        except Exception as e:
            search_msg = f"账号搜索请求失败：{str(e)}"

        # 2) 真实文章列表接口探测 —— 与爬虫实际使用的新端点 appmsgpublish 一致
        #    旧版用 list_ex + appmsg_token 已被微信降权，会返回 200013 freq control；
        #    现代接口 appmsgpublish?sub=list 需要 ticket（从图文素材页 HTML 提取）。
        article_ok = False
        article_msg = ""
        try:
            # 2a) 从图文素材页提取 ticket（与 spider._get_ticket 逻辑一致）
            ticket = ""
            page_headers = {
                **headers,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }
            # 浏览 HTML 页面时去掉 X-Requested-With，否则微信会返回非页面内容
            page_headers.pop("X-Requested-With", None)
            pr = req_lib.get(
                f"{base}/appmsg",
                params={
                    "t": "media/appmsg_list",
                    "action": "list_card",
                    "lang": "zh_CN",
                    "token": token,
                },
                headers=page_headers,
                timeout=15,
            )
            html = pr.text
            # 真正的登录页 <title> 含"登录"且 body 极短
            _title_m = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
            _title = _title_m.group(1).strip() if _title_m else ""
            if "登录" in _title or len(html) < 5000:
                article_msg = "图文素材页疑似登录页，Cookie 无法访问图文素材（需重新登录）"
            else:
                for _pat in [
                    r'data\s*:\s*\{[^}]*?ticket\s*:\s*["\']([0-9a-zA-Z_]{8,})["\']',
                    r'["\']?ticket["\']?\s*[:=]\s*["\']([0-9a-zA-Z_]{8,})["\']',
                ]:
                    m = re.search(_pat, html, re.DOTALL)
                    if m:
                        ticket = m.group(1)
                        break

            # 2b) 调用 appmsgpublish?sub=list 探测文章列表
            article_params = {
                "sub": "list",
                "begin": "0",
                "count": "5",
                "type": "9",
                "query": "",
                "token": token,
                "lang": "zh_CN",
                "f": "json",
                "ajax": "1",
            }
            if fakeid:
                article_params["fakeid"] = fakeid
            if ticket:
                article_params["ticket"] = ticket
            r2 = req_lib.get(f"{base}/appmsgpublish", params=article_params, headers=headers, timeout=15)
            d2 = r2.json()
            ret2 = d2.get("base_resp", {}).get("ret")
            if ret2 == 0:
                # publish_page 是 JSON 字符串，解析后取 publish_list
                pp = d2.get("publish_page", "")
                n = 0
                if pp:
                    try:
                        n = len(json.loads(pp).get("publish_list", []))
                    except Exception:
                        pass
                article_ok = True
                article_msg = f"文章列表接口正常，返回 {n} 篇"
            elif ret2 == 200013:
                article_msg = "文章列表接口返回 200013（频率控制，请等待 5-10 分钟后重试）"
            elif ret2 == 200003:
                article_msg = "Cookie/Token 已失效（ret=200003）"
            else:
                article_msg = f"文章列表接口返回码 {ret2}"
        except Exception as e:
            article_msg = f"文章列表探测失败：{str(e)}"

        valid = bool(search_ok and article_ok)
        if valid:
            msg = "Cookie 和 Token 有效，可正常获取文章！"
        else:
            msg = f"账号搜索：{search_msg}；文章列表：{article_msg}"
        return app.ok(
            {
                "valid": valid,
                "search_ok": search_ok,
                "search_msg": search_msg,
                "article_ok": article_ok,
                "article_msg": article_msg,
                "msg": msg,
            }
        )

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
