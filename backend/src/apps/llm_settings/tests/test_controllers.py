"""
测试 LLM Settings 控制器辅助函数
"""

from backend.src.apps.llm_settings.api.controllers import (
    _SENTINEL_KEEP,
    _api_url,
    _mask_key,
)
from backend.src.apps.llm_settings.api.crypto import _DECRYPT_FAILED_MSG


class TestApiUrl:
    """测试 _api_url() 智能 URL 拼接"""

    # ── Base URL 已含标准版本路径 ──
    def test_base_with_v1(self):
        assert _api_url("https://api.openai.com/v1", "models") == "https://api.openai.com/v1/models"

    def test_base_with_v2(self):
        assert _api_url("https://api.example.com/v2", "models") == "https://api.example.com/v2/models"

    def test_base_with_v3(self):
        assert (
            _api_url("https://api.example.com/v3", "chat/completions") == "https://api.example.com/v3/chat/completions"
        )

    def test_base_with_api_prefix_v1(self):
        # 纯 /api 不含版本段（/vN），按 _api_url 规则「无版本则补 /v1」。
        assert _api_url("https://api.example.com/api", "models") == "https://api.example.com/api/v1/models"

    def test_base_with_api_prefix_v3(self):
        assert (
            _api_url("https://open.bigmodel.cn/api/paas/v3", "chat/completions")
            == "https://open.bigmodel.cn/api/paas/v3/chat/completions"
        )

    # ── v1beta 支持（修复核心） ──
    def test_base_with_v1beta(self):
        """v1beta 路径 — Bug Fix #3: 新版正则支持 v1beta 等版本"""
        assert _api_url("https://api.example.com/v1beta", "models") == "https://api.example.com/v1beta/models"

    def test_base_with_v1beta_trailing_slash(self):
        assert _api_url("https://api.example.com/v1beta/", "models") == "https://api.example.com/v1beta/models"

    def test_base_with_v2alpha(self):
        """v2alpha 也应该匹配"""
        assert _api_url("https://api.example.com/v2alpha", "models") == "https://api.example.com/v2alpha/models"

    # ── Base URL 无版本路径 → 自动补 /v1 ──
    def test_base_without_version(self):
        assert _api_url("https://api.anthropic.com", "models") == "https://api.anthropic.com/v1/models"

    def test_base_without_version_trailing_slash(self):
        assert _api_url("https://api.anthropic.com/", "models") == "https://api.anthropic.com/v1/models"

    def test_base_without_version_subpath(self):
        # 多级子路径且无版本段 → 末尾补 /v1（与 test_base_without_version 同规则）。
        assert (
            _api_url("https://api.example.com/gateway/openai", "models")
            == "https://api.example.com/gateway/openai/v1/models"
        )

    # ── 边界情况 ──
    def test_path_with_params(self):
        assert (
            _api_url("https://api.example.com/v1", "chat/completions?foo=bar")
            == "https://api.example.com/v1/chat/completions?foo=bar"
        )

    def test_base_with_extra_trailing_slashes(self):
        assert _api_url("https://api.example.com/v1///", "models") == "https://api.example.com/v1/models"


class TestMaskKey:
    """测试 _mask_key() 脱敏函数"""

    def test_normal_key(self):
        assert _mask_key("sk-1234567890abcdef") == "sk-1****cdef"

    def test_short_key(self):
        assert _mask_key("short") == "****"

    def test_exactly_eight_chars(self):
        assert _mask_key("12345678") == "****"

    def test_empty_key(self):
        assert _mask_key("") == ""

    def test_key_with_special_chars(self):
        # plain[-4:] = ")xyz"，脱敏保留最后 4 字符（含特殊符号）
        assert _mask_key("sk-!@#$%^&*()xyz") == "sk-!****)xyz"


class TestSentinelKeep:
    """测试 __KEEP__ 哨兵常量"""

    def test_sentinel_value(self):
        assert _SENTINEL_KEEP == "__KEEP__"

    def test_sentinel_not_empty(self):
        assert _SENTINEL_KEEP != ""


class TestDecryptFailedMsg:
    """测试解密失败标记常量"""

    def test_decrypt_failed_constant(self):
        assert _DECRYPT_FAILED_MSG == "__DECRYPT_FAILED__"
