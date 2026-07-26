"""
测试 LLM Settings API Schemas
"""

import pytest
from pydantic import ValidationError

from backend.src.apps.llm_settings.api.schemas import (
    BUILTIN_PROVIDER_TYPES,
    LLMProviderCreate,
    LLMProviderUpdate,
    TestConnectionRequest,
)


class TestLLMProviderCreate:
    def test_valid_create(self):
        req = LLMProviderCreate(
            name="火山引擎",
            slug="volcano",
            provider_type="openai_compat",
            base_url="https://api.volcengine.com/v1",
        )
        assert req.name == "火山引擎"
        assert req.api_key == ""  # default

    def test_slug_pattern_rejects_spaces(self):
        with pytest.raises(ValidationError):
            LLMProviderCreate(
                name="Test",
                slug="invalid slug",
                provider_type="openai_compat",
                base_url="https://api.example.com/v1",
            )

    def test_slug_pattern_allows_dash(self):
        req = LLMProviderCreate(
            name="Test",
            slug="my-provider",
            provider_type="openai_compat",
            base_url="https://api.example.com/v1",
        )
        assert req.slug == "my-provider"

    def test_empty_name_rejected(self):
        with pytest.raises(ValidationError):
            LLMProviderCreate(
                name="",
                slug="empty-name",
                provider_type="openai_compat",
                base_url="https://api.example.com/v1",
            )


class TestLLMProviderUpdate:
    def test_api_key_keep_sentinel_allowed(self):
        """__KEEP__ 哨兵值能通过验证"""
        req = LLMProviderUpdate(
            name="Test",
            slug="test",
            provider_type="openai_compat",
            base_url="https://api.example.com/v1",
            api_key="__KEEP__",
        )
        assert req.api_key == "__KEEP__"

    def test_api_key_empty_allowed(self):
        """空字符串能通过验证（表示清空或保持原值）"""
        req = LLMProviderUpdate(
            name="Test",
            slug="test",
            provider_type="openai_compat",
            base_url="https://api.example.com/v1",
        )
        assert req.api_key == ""


class TestTestConnectionRequest:
    def test_minimal_fields(self):
        """最简字段：providerType + baseUrl"""
        req = TestConnectionRequest(providerType="openai_compat", baseUrl="https://api.example.com/v1")
        assert req.provider_type == "openai_compat"
        assert req.api_key == ""
        assert req.provider_id is None

    def test_with_provider_id(self):
        """带 providerId 字段（Bug Fix #2）"""
        req = TestConnectionRequest(
            providerType="openai_compat",
            baseUrl="https://api.example.com/v1",
            apiKey="",
            providerId="uuid-123",
        )
        assert req.provider_id == "uuid-123"
        assert req.api_key == ""

    def test_with_all_fields(self):
        req = TestConnectionRequest(
            providerType="anthropic",
            baseUrl="https://api.anthropic.com",
            apiKey="sk-test",
            providerId="uuid-456",
        )
        assert req.provider_type == "anthropic"
        assert req.api_key == "sk-test"
        assert req.provider_id == "uuid-456"

    def test_alias_mapping(self):
        """测试 alias 映射正确（camelCase → snake_case）"""
        req = TestConnectionRequest(
            providerType="ollama",
            baseUrl="http://127.0.0.1:11434",
        )
        data = req.model_dump(by_alias=True)
        assert "providerType" in data
        assert "baseUrl" in data
        assert "apiKey" in data
        assert "providerId" in data


class TestProviderTypeInfo:
    def test_builtin_types_count(self):
        assert len(BUILTIN_PROVIDER_TYPES) == 3

    def test_ollama_type_exists(self):
        types = [t.type for t in BUILTIN_PROVIDER_TYPES]
        assert "ollama" in types
        assert "openai_compat" in types
        assert "anthropic" in types

    def test_serialization(self):
        pt = BUILTIN_PROVIDER_TYPES[0]
        data = pt.model_dump(by_alias=True)
        assert "type" in data
        assert "label" in data
        assert "description" in data
        assert "defaultBaseUrl" in data
        assert "headersHint" in data
