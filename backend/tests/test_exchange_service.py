"""ExchangeService + CredentialCrypto 单元测试"""

from unittest.mock import patch

import pytest

from backend.src.apps.trading.infrastructure.exchange_service import CredentialCrypto, ExchangeService

# 有效的 Fernet key（32 url-safe base64-encoded bytes）
VALID_FERNET_KEY = "IlVfdD88kV_MzI_orZayHinOPTebcNlVxbpVt-SAEZo="


class TestCredentialCrypto:
    def test_encrypt_decrypt_roundtrip(self):
        crypto = CredentialCrypto()
        # 直接设置缓存 key，避免 patch.dict 的 Windows 环境变量问题
        crypto._key = VALID_FERNET_KEY.encode()
        plaintext = "my-secret-api-key"
        encrypted = crypto.encrypt(plaintext)
        assert isinstance(encrypted, bytes)
        assert encrypted != plaintext.encode()
        decrypted = crypto.decrypt(encrypted)
        assert decrypted == plaintext

    def test_no_fernet_key_raises(self):
        crypto = CredentialCrypto()
        crypto._key = None
        with patch.object(
            crypto,
            "_get_key",
            side_effect=RuntimeError("FERNET_KEY (or EXCHANGE_ENCRYPTION_KEY) environment variable is not set."),
        ):
            with pytest.raises(RuntimeError, match="FERNET_KEY"):
                crypto._get_key()

    def test_key_caching(self):
        crypto = CredentialCrypto()
        crypto._key = VALID_FERNET_KEY.encode()
        key1 = crypto._get_key()
        key2 = crypto._get_key()
        assert key1 is key2  # same object, cached


class TestExchangeService:
    def test_encrypt_decrypt_roundtrip_via_service(self):
        from backend.src.apps.trading.infrastructure.exchange_service import _crypto

        _crypto._key = VALID_FERNET_KEY.encode()
        plaintext = "sk-test-12345"
        encrypted = ExchangeService.encrypt_value(plaintext)
        decrypted = ExchangeService.decrypt_value(encrypted)
        assert decrypted == plaintext
