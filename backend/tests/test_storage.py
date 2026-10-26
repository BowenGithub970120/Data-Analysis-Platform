"""
测试 backend.src.shared.common.storage — Supabase Storage 上传/删除工具
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from backend.src.shared.common.storage import (
    delete_from_storage,
    get_service_supabase,
    upload_to_storage,
)
from backend.src.shared.core.config import settings


class TestGetServiceSupabase:
    @patch("backend.src.shared.common.storage.create_client")
    def test_success(self, mock_create, monkeypatch):
        # get_service_supabase 读 pydantic settings 单例，setenv 对单例无效，须直接 patch 字段
        monkeypatch.setattr(settings, "SUPABASE_URL", "https://test.supabase.co")
        monkeypatch.setattr(settings, "SUPABASE_SERVICE_KEY", "test-role-key")
        mock_client = MagicMock()
        mock_create.return_value = mock_client
        client = get_service_supabase()
        assert client is mock_client

    def test_no_config(self, monkeypatch):
        monkeypatch.delenv("SUPABASE_URL", raising=False)
        monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
        client = get_service_supabase()
        assert client is None

    def test_missing_key(self, monkeypatch):
        monkeypatch.setenv("SUPABASE_URL", "https://test.supabase.co")
        monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
        client = get_service_supabase()
        assert client is None


class TestUploadToStorage:
    @pytest.mark.asyncio
    @patch("backend.src.shared.common.storage.get_service_supabase")
    async def test_no_client(self, mock_get_client):
        mock_get_client.return_value = None
        result = await upload_to_storage(b"data", "test.jpg")
        assert result["error"] is not None
        assert result["url"] == ""

    @pytest.mark.asyncio
    @patch("backend.src.shared.common.storage.get_service_supabase")
    async def test_success(self, mock_get_client):
        mock_client = MagicMock()
        mock_storage = MagicMock()
        mock_storage.upload.return_value = [{"Key": "test.jpg"}]
        mock_storage.get_public_url.return_value = "https://cdn.supabase.co/test.jpg"
        mock_client.storage.from_.return_value = mock_storage
        mock_get_client.return_value = mock_client

        result = await upload_to_storage(b"data", "test.jpg")
        assert result["error"] is None
        assert "test.jpg" in result["path"]

    @pytest.mark.asyncio
    @patch("backend.src.shared.common.storage.get_service_supabase")
    async def test_upload_error(self, mock_get_client):
        mock_client = MagicMock()
        mock_storage = MagicMock()
        mock_storage.upload.side_effect = Exception("Upload failed")
        mock_client.storage.from_.return_value = mock_storage
        mock_get_client.return_value = mock_client

        result = await upload_to_storage(b"data", "test.jpg")
        assert result["error"] is not None

    @pytest.mark.asyncio
    @patch("backend.src.shared.common.storage.get_service_supabase")
    async def test_dict_result(self, mock_get_client):
        mock_client = MagicMock()
        mock_storage = MagicMock()
        mock_storage.upload.return_value = {"Key": "test.jpg"}
        mock_storage.get_public_url.return_value = {"publicUrl": "https://cdn/test.jpg"}
        mock_client.storage.from_.return_value = mock_storage
        mock_get_client.return_value = mock_client

        result = await upload_to_storage(b"data", "test.jpg")
        assert result["error"] is None


class TestDeleteFromStorage:
    @pytest.mark.asyncio
    @patch("backend.src.shared.common.storage.get_service_supabase")
    async def test_no_client(self, mock_get_client):
        mock_get_client.return_value = None
        result = await delete_from_storage("test.jpg")
        assert not result["success"]
        assert result["error"] is not None

    @pytest.mark.asyncio
    @patch("backend.src.shared.common.storage.get_service_supabase")
    async def test_success(self, mock_get_client):
        mock_client = MagicMock()
        mock_storage = MagicMock()
        mock_storage.remove.return_value = None
        mock_client.storage.from_.return_value = mock_storage
        mock_get_client.return_value = mock_client

        result = await delete_from_storage("test.jpg")
        assert result["success"]

    @pytest.mark.asyncio
    @patch("backend.src.shared.common.storage.get_service_supabase")
    async def test_delete_error(self, mock_get_client):
        mock_client = MagicMock()
        mock_storage = MagicMock()
        mock_storage.remove.side_effect = Exception("Delete failed")
        mock_client.storage.from_.return_value = mock_storage
        mock_get_client.return_value = mock_client

        result = await delete_from_storage("test.jpg")
        assert not result["success"]
