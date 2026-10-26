"""
单元测试: backend/src/apps/monitor/infrastructure/alert_engine/notifier.py

覆盖要点：
- Notifier 初始化和配置
- Notifier.send (multi-channel)
- Notifier._send_email
- Notifier._send_wechat
- Notifier._send_sms

注：量化告警调度器（AlertScheduler）已于 2026-05-21 迁移至 APScheduler，
    原 TestAlertScheduler 测试类已移除。
    告警调度相关测试请参阅 tests/apps/scheduler/ 目录。
    notifier 配置自重构后改读 settings 单例（pydantic，导入期固化）——
    patch os.getenv 不再生效，必须 patch settings 属性（项目已知陷阱）。
"""

import contextlib
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ── Notifier 测试 ──────────────────────────────────────────────────────────


class TestNotifier:
    # 测试用旧 env 键名 → settings 字段名映射（SMTP_PASS 等历史命名）
    _ENV_TO_FIELD = {
        "SMTP_HOST": "SMTP_HOST",
        "SMTP_PORT": "SMTP_PORT",
        "SMTP_USER": "SMTP_USER",
        "SMTP_PASS": "SMTP_PASSWORD",
        "SMTP_FROM": "SMTP_FROM",
        "WECHAT_WEBHOOK_URL": "WECHAT_WEBHOOK_URL",
        "SMS_API_URL": "SMS_API_URL",
    }

    def _make_notifier(self, **env_overrides):
        """构造 Notifier：patch settings 字段注入测试配置（仅在构造期生效，
        Notifier.__init__ 会把配置拷进实例属性）。"""
        defaults = {
            "SMTP_HOST": "smtp.test.com",
            "SMTP_PORT": 587,
            "SMTP_USER": "test@test.com",
            "SMTP_PASSWORD": "test-pass",
            "SMTP_FROM": "noreply@test.com",
            "WECHAT_WEBHOOK_URL": "https://hooks.example.com/wechat",
        }
        for key, value in env_overrides.items():
            defaults[self._ENV_TO_FIELD.get(key, key)] = value

        from backend.src.shared.core.config import settings

        with contextlib.ExitStack() as stack:
            for field, value in defaults.items():
                stack.enter_context(patch.object(settings, field, value))
            from backend.src.apps.monitor.infrastructure.alert_engine.notifier import Notifier

            return Notifier()

    @pytest.mark.asyncio
    async def test_send_no_channels(self):
        notifier = self._make_notifier()
        results = await notifier.send([], "test message")
        assert results == []

    @pytest.mark.asyncio
    async def test_send_email_no_config(self):
        notifier = self._make_notifier(SMTP_USER="", SMTP_PASS="")
        results = await notifier.send(["email"], "test")
        # SMTP_USER is empty, email channel skipped, results empty
        assert results == []

    @pytest.mark.asyncio
    async def test_send_wechat_no_config(self):
        notifier = self._make_notifier(WECHAT_WEBHOOK_URL="")
        results = await notifier.send(["wechat"], "test")
        assert results == []

    @pytest.mark.asyncio
    async def test_send_sms_no_config(self):
        notifier = self._make_notifier()

        from backend.src.shared.core.config import settings

        # SMS 未配置 API → 诚实失败（Q-P0.8：不把未配置伪装成成功）
        with patch.object(settings, "SMS_API_URL", ""):
            result = await notifier._send_sms("test message")
        assert result.get("ok") is False
        assert "未配置" in result.get("error", "")

    @pytest.mark.asyncio
    async def test_send_email_success(self):
        notifier = self._make_notifier()
        with patch("backend.src.apps.monitor.infrastructure.alert_engine.notifier.smtplib.SMTP") as mock_smtp:
            mock_server = MagicMock()
            mock_smtp.return_value.__enter__ = MagicMock(return_value=mock_server)
            mock_smtp.return_value.__exit__ = MagicMock(return_value=False)

            results = await notifier.send(["email"], "alert body", "alert title")
            assert results[0]["ok"] is True
            assert results[0]["channel"] == "email"
            mock_server.login.assert_called_once()
            mock_server.sendmail.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_email_failure(self):
        notifier = self._make_notifier()
        with patch("backend.src.apps.monitor.infrastructure.alert_engine.notifier.smtplib.SMTP") as mock_smtp:
            mock_smtp.side_effect = Exception("connection refused")

            results = await notifier.send(["email"], "body")
            assert results[0]["ok"] is False
            assert "connection refused" in results[0]["error"]

    @pytest.mark.asyncio
    async def test_send_wechat_success(self):
        notifier = self._make_notifier()
        mock_response = MagicMock()
        mock_response.json.return_value = {"errcode": 0, "errmsg": "ok"}

        with patch("backend.src.apps.monitor.infrastructure.alert_engine.notifier.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__ = AsyncMock(
                return_value=MagicMock(post=AsyncMock(return_value=mock_response))
            )
            mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

            results = await notifier.send(["wechat"], "test message")
            assert results[0]["ok"] is True
            assert results[0]["channel"] == "wechat"

    @pytest.mark.asyncio
    async def test_send_wechat_error_response(self):
        notifier = self._make_notifier()
        mock_response = MagicMock()
        mock_response.json.return_value = {"errcode": 1, "errmsg": "invalid webhook"}

        with patch("backend.src.apps.monitor.infrastructure.alert_engine.notifier.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__ = AsyncMock(
                return_value=MagicMock(post=AsyncMock(return_value=mock_response))
            )
            mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

            results = await notifier.send(["wechat"], "test message")
            assert results[0]["ok"] is False
            assert "invalid webhook" in results[0]["error"]

    @pytest.mark.asyncio
    async def test_send_wechat_exception(self):
        notifier = self._make_notifier()

        with patch("backend.src.apps.monitor.infrastructure.alert_engine.notifier.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__ = AsyncMock(side_effect=Exception("network error"))
            mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

            results = await notifier.send(["wechat"], "test message")
            assert results[0]["ok"] is False
            assert "network error" in results[0]["error"]

    @pytest.mark.asyncio
    async def test_send_multiple_channels(self):
        notifier = self._make_notifier(SMTP_USER="", SMTP_PASS="", WECHAT_WEBHOOK_URL="")
        results = await notifier.send(["email", "wechat", "sms"], "multi channel test")
        # email and wechat skipped, only sms placeholder runs
        assert len(results) == 1

    def test_notifier_defaults(self):
        from backend.src.shared.core.config import settings

        with contextlib.ExitStack() as stack:
            for field, value in {
                "SMTP_HOST": "smtp.qq.com",
                "SMTP_PORT": 587,
                "SMTP_USER": "",
                "SMTP_PASSWORD": "",
                "SMTP_FROM": "",
                "WECHAT_WEBHOOK_URL": "",
            }.items():
                stack.enter_context(patch.object(settings, field, value))
            from backend.src.apps.monitor.infrastructure.alert_engine.notifier import Notifier

            n = Notifier()
            assert n.smtp_host == "smtp.qq.com"
            assert n.smtp_port == 587
