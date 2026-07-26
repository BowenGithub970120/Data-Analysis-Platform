"""
backend.modules.signal_notifier — 信号通知模块
=================================================

提供策略信号通知的核心能力：
- SignalNotifier: 信号通知分发器
- WebhookAdapters: Webhook 方言适配 (飞书/钉钉/企微/Slack)
- TelegramSender: Telegram Bot 发送
- EmailSender: SMTP 邮件发送
"""

from .notifier import SignalNotifier

__all__ = [
    "SignalNotifier",
]
