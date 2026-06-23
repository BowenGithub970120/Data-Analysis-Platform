"""
量化告警通知发送器
==================
支持邮件、微信（企业微信）、SMS 三种通知渠道。

Author: AI Assistant
"""

from __future__ import annotations

import logging
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import httpx

logger = logging.getLogger(__name__)


class Notifier:
    """多渠道告警通知器。"""

    def __init__(self):
        # 邮件配置
        self.smtp_host = os.getenv("SMTP_HOST", "smtp.qq.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user = os.getenv("SMTP_USER", "")
        self.smtp_pass = os.getenv("SMTP_PASS", "")
        self.smtp_from = os.getenv("SMTP_FROM", self.smtp_user)

        # 微信企业机器人 webhook
        self.wechat_webhook = os.getenv("WECHAT_WEBHOOK_URL", "")

    async def send(self, channels: list[str], message: str, title: str = "量化告警"):
        """向指定渠道发送告警消息。"""
        tasks = []
        if "email" in channels and self.smtp_user:
            tasks.append(self._send_email(title, message))
        if "wechat" in channels and self.wechat_webhook:
            tasks.append(self._send_wechat(message))
        if "sms" in channels:
            tasks.append(self._send_sms(message))

        results = []
        for task in tasks:
            try:
                result = await task
                results.append(result)
            except Exception as e:
                logger.error("告警发送失败: %s", e)
                results.append({"ok": False, "error": str(e)})

        return results

    async def _send_email(self, subject: str, body: str, to_addrs: list[str] | None = None):
        """发送邮件告警。"""
        if not self.smtp_user or not self.smtp_pass:
            return {"ok": False, "error": "未配置 SMTP 邮件服务"}

        recipients = to_addrs or [self.smtp_user]
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self.smtp_from
        msg["To"] = ", ".join(recipients)

        html_body = f"""
        <html><body>
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
            <div style="background: #1a1a2e; color: #e0e0e0; padding: 20px; border-radius: 8px;">
                <h2 style="color: #64b4ff; margin-top: 0;">[WARN] 量化告警通知</h2>
                <pre style="background: #16213e; padding: 16px; border-radius: 6px; color: #a8d8a8; white-space: pre-wrap;">{body}</pre>
                <p style="color: #888; font-size: 12px; margin-bottom: 0;">
                    此邮件由量化交易系统自动发送，请勿回复。
                </p>
            </div>
        </div>
        </body></html>
        """

        msg.attach(MIMEText(body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        try:
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=10) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_pass)
                server.sendmail(self.smtp_from, recipients, msg.as_string())
            logger.info("邮件告警发送成功: %s", subject)
            return {"ok": True, "channel": "email"}
        except Exception as e:
            logger.error("邮件发送失败: %s", e)
            return {"ok": False, "error": str(e), "channel": "email"}

    async def _send_wechat(self, message: str):
        """发送企业微信机器人告警。"""
        if not self.wechat_webhook:
            return {"ok": False, "error": "未配置微信 Webhook"}

        payload = {"msgtype": "text", "text": {"content": message, "mentioned_list": ["@all"]}}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(self.wechat_webhook, json=payload)
                data = resp.json()
                if data.get("errcode") == 0:
                    logger.info("微信告警发送成功")
                    return {"ok": True, "channel": "wechat"}
                else:
                    return {"ok": False, "error": data.get("errmsg"), "channel": "wechat"}
        except Exception as e:
            logger.error("微信发送失败: %s", e)
            return {"ok": False, "error": str(e), "channel": "wechat"}

    async def _send_sms(self, message: str):
        """SMS 发送（预留接口，需配置短信服务商 API）。"""
        sms_api_url = os.getenv("SMS_API_URL", "")
        if not sms_api_url:
            return {"ok": False, "error": "未配置 SMS API"}
        # 预留实现位置
        logger.info("SMS 告警（预留）: %s", message[:50])
        return {"ok": True, "channel": "sms", "note": "SMS 发送为预留接口"}
