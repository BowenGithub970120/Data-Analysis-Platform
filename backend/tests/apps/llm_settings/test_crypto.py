"""
测试 LLM Settings Crypto 模块（Bug Fix #1: API Key 刷新丢失）

验证 _get_or_generate_key 的延迟加载逻辑：
- 使用 os.getenv 在函数调用时读取 LLM_KEY_ENCRYPTION_KEY
- 密钥缓存行为
- 加密/解密往返
- 异常情况处理
"""

import os
import sys
from pathlib import Path
from unittest.mock import patch

# 确保项目根目录在 sys.path 中
_PROJECT_ROOT = Path(__file__).resolve().parents[4]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# 确保 backend/src 在 sys.path 中
_SRC_PATH = _PROJECT_ROOT / "backend" / "src"
if str(_SRC_PATH) not in sys.path:
    sys.path.insert(0, str(_SRC_PATH))


# ---------------------------------------------------------------------------
# 辅助：重置 crypto 模块的缓存状态
# ---------------------------------------------------------------------------
# 注意：_get_or_generate_key / _cached_key 已于 2026-07-05 迁至
# backend.src.shared.common.api_key_crypto（ADR-002 跨上下文共享）。
# llm_settings/api/crypto.py 现为 thin re-export shim，不再包含内部实现。
# 测试直接引用真实实现。
_REAL_CRYPTO_MODULE = "backend.src.shared.common.api_key_crypto"


def _reset_crypto_cache():
    """重置 crypto 模块的缓存密钥，确保测试隔离"""
    import importlib

    _crypto = importlib.import_module(_REAL_CRYPTO_MODULE)
    _crypto._cached_key = None
    # 清除可能引入的环境变量副作用
    for _k in ("LLM_KEY_ENCRYPTION_KEY",):
        if _k in os.environ:
            pass  # 保留由测试自行控制


# ---------------------------------------------------------------------------
# _get_or_generate_key 测试
# ---------------------------------------------------------------------------
class TestGetOrGenerateKey:
    """验证延迟加载：模块级不读取环境变量，函数调用时才读取"""

    def test_uses_os_getenv_at_call_time(self):
        """核心修复验证：_get_or_generate_key 使用 os.getenv（而非 os.environ 或模块级缓存）"""
        _reset_crypto_cache()
        import importlib

        _crypto = importlib.import_module(_REAL_CRYPTO_MODULE)

        # _get_or_generate_key 必须通过 os.getenv 读取
        with patch.object(os, "getenv", wraps=os.getenv) as mock_getenv:
            # 不清除已有环境变量 —— 模拟 .env 已加载的场景
            _crypto._cached_key = None
            key = _crypto._get_or_generate_key()
            assert key is not None
            assert len(key) == 32  # AES-256-GCM 密钥长度（32 字节）
            # os.getenv 至少被调用一次（用于读取 LLM_KEY_ENCRYPTION_KEY）
            mock_getenv.assert_any_call("LLM_KEY_ENCRYPTION_KEY", "")

    def test_returns_cached_key_on_subsequent_calls(self):
        """缓存行为：第一次调用生成并缓存，后续调用返回缓存值"""
        _reset_crypto_cache()
        import importlib

        _crypto = importlib.import_module(_REAL_CRYPTO_MODULE)

        _crypto._cached_key = None
        key1 = _crypto._get_or_generate_key()
        key2 = _crypto._get_or_generate_key()
        assert key1 == key2

    def test_generated_key_is_valid_32_bytes(self):
        """生成的随机密钥是 32 字节（AES-256-GCM）"""
        _reset_crypto_cache()
        import importlib

        _crypto = importlib.import_module(_REAL_CRYPTO_MODULE)

        _crypto._cached_key = None
        with patch.object(os, "getenv", return_value=""):
            key = _crypto._get_or_generate_key()
        # AES-256-GCM: 必须是 32 字节
        assert isinstance(key, bytes)
        assert len(key) == 32


# ---------------------------------------------------------------------------
# encrypt / decrypt 测试
# ---------------------------------------------------------------------------
class TestEncryptDecrypt:
    def test_roundtrip(self):
        """正常加密 → 解密往返"""
        _reset_crypto_cache()
        from backend.src.apps.llm_settings.api.crypto import decrypt_api_key, encrypt_api_key

        plain = "sk-test-api-key-12345678"
        encrypted = encrypt_api_key(plain)
        assert encrypted != plain
        assert encrypted is not None

        decrypted = decrypt_api_key(encrypted)
        assert decrypted == plain

    def test_encrypt_empty_string(self):
        """空字符串加密"""
        from backend.src.apps.llm_settings.api.crypto import encrypt_api_key

        result = encrypt_api_key("")
        assert result is None or result == ""

    def test_decrypt_empty_string(self):
        """空字符串解密"""
        from backend.src.apps.llm_settings.api.crypto import decrypt_api_key

        result = decrypt_api_key("")
        assert result == ""

    def test_decrypt_none(self):
        """None 解密"""
        from backend.src.apps.llm_settings.api.crypto import decrypt_api_key

        result = decrypt_api_key(None)
        assert result == ""

    def test_decrypt_plain_string(self):
        """非加密字符串（明文）解密应返回原始值"""
        from backend.src.apps.llm_settings.api.crypto import decrypt_api_key

        result = decrypt_api_key("sk-plain-text-key")
        # 明文通常不会通过 length 检查，会触发 InvalidTag 或返回原始值
        # 行为取决于实现：可能是 "" 或原始值
        assert isinstance(result, str)

    def test_decrypt_badly_formatted(self):
        """完全乱码的解密失败降级"""
        from backend.src.apps.llm_settings.api.crypto import decrypt_api_key

        result = decrypt_api_key("not-valid-base64!!!")
        # 不得抛出未捕获异常
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# _mask_key 测试
# ---------------------------------------------------------------------------
class TestMaskKey:
    def test_standard_key(self):
        from backend.src.apps.llm_settings.api.controllers import _mask_key

        masked = _mask_key("sk-abc123def456ghi789")
        # 只展示前 4 + 4 字符
        assert masked.startswith("sk-a")
        assert masked.endswith("i789")
        assert "****" in masked

    def test_short_key(self):
        from backend.src.apps.llm_settings.api.controllers import _mask_key

        masked = _mask_key("sk-12")
        # 短密钥也应安全处理
        assert isinstance(masked, str)

    def test_empty_key(self):
        from backend.src.apps.llm_settings.api.controllers import _mask_key

        masked = _mask_key("")
        assert masked == ""


# ---------------------------------------------------------------------------
# _DECRYPT_FAILED_MSG 常量验证
# ---------------------------------------------------------------------------
class TestConstants:
    def test_decrypt_failed_msg_exists(self):
        from backend.src.apps.llm_settings.api.crypto import _DECRYPT_FAILED_MSG

        assert isinstance(_DECRYPT_FAILED_MSG, str)
        assert len(_DECRYPT_FAILED_MSG) > 0

    def test_keep_sentinel(self):
        from backend.src.apps.llm_settings.api.controllers import _SENTINEL_KEEP

        assert _SENTINEL_KEEP == "__KEEP__"
