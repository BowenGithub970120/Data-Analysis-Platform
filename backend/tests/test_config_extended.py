"""
测试 backend.src.shared.core.config — 配置扩展测试 (Pydantic Settings, CORS, DB URLs)
"""

from __future__ import annotations

import pytest

from backend.src.shared.core.config import _DATABASE_DIR, _parse_cors, _Settings


class TestParseCors:
    def test_single_origin(self):
        result = _parse_cors("http://localhost:3000")
        assert result == ["http://localhost:3000"]

    def test_multiple_origins(self):
        result = _parse_cors("http://a.com, http://b.com")
        assert result == ["http://a.com", "http://b.com"]

    def test_whitespace_handling(self):
        result = _parse_cors("  http://a.com  ,  http://b.com  ")
        assert result == ["http://a.com", "http://b.com"]

    def test_empty_string(self):
        result = _parse_cors("")
        assert result == []

    def test_trailing_comma(self):
        result = _parse_cors("http://a.com,")
        assert result == ["http://a.com"]


class TestSettingsDefaults:
    """Tests for _Settings default values.

    NOTE: We avoid @patch.dict(os.environ, {}, clear=True) because on Windows
    some env vars (e.g. ACC_PRODUCT_CONFIG_V3) exceed 32767 chars, causing
    ValueError during patch.dict teardown. Instead, we use monkeypatch to
    only delete/set the specific keys we care about.
    """

    def test_default_port(self, monkeypatch):
        monkeypatch.delenv("BACKEND_PORT", raising=False)
        s = _Settings()
        assert s.PORT == 8002

    def test_default_host(self, monkeypatch):
        monkeypatch.delenv("HOST", raising=False)
        s = _Settings()
        assert s.HOST == "0.0.0.0"

    def test_default_app_env(self, monkeypatch):
        monkeypatch.delenv("APP_ENV", raising=False)
        s = _Settings()
        assert s.APP_ENV == "development"

    def test_debug_defaults_false(self, monkeypatch):
        monkeypatch.delenv("DEBUG", raising=False)
        s = _Settings()
        assert s.DEBUG is False

    def test_is_production_false_for_development(self, monkeypatch):
        s = _Settings(APP_ENV="development")
        assert s.IS_PRODUCTION is False

    def test_is_production_true(self, monkeypatch):
        s = _Settings(APP_ENV="production")
        assert s.IS_PRODUCTION is True

    def test_default_cors_origins_list(self, monkeypatch):
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
        s = _Settings()
        origins = s.CORS_ORIGINS
        assert isinstance(origins, list)
        assert "http://localhost:5173" in origins

    def test_default_cache_config(self, monkeypatch):
        monkeypatch.delenv("REDIS_URL", raising=False)
        s = _Settings()
        cfg = s.get_cache_config()
        assert "cache" in cfg
        assert cfg["cache"]["enable_cache"] is True
        assert cfg["cache"]["ttl"] == 300
        assert cfg["cache"]["memory_cache_size"] == 200
        assert "redis_url" not in cfg["cache"]

    def test_postgres_defaults(self, monkeypatch):
        monkeypatch.delenv("POSTGRES_HOST", raising=False)
        s = _Settings()
        assert s.POSTGRES_HOST == "localhost"
        assert s.POSTGRES_PORT == 5432

    def test_cache_ttl_default(self, monkeypatch):
        monkeypatch.delenv("CACHE_TTL", raising=False)
        s = _Settings()
        assert s.CACHE_TTL == 300

    def test_alert_scheduler_interval(self, monkeypatch):
        monkeypatch.delenv("ALERT_SCHEDULER_INTERVAL", raising=False)
        s = _Settings()
        assert s.ALERT_SCHEDULER_INTERVAL == 60

    def test_ai_pipeline_defaults(self, monkeypatch):
        monkeypatch.delenv("AI_PIPELINE_LLM_BASE_URL", raising=False)
        s = _Settings()
        assert s.AI_PIPELINE_LLM_BASE_URL == "https://api.openai.com/v1"
        assert s.AI_PIPELINE_LLM_MODEL == "gpt-4o"
        assert s.AI_PIPELINE_MAX_ROUNDS == 5
        assert s.AI_PIPELINE_EARLY_STOP_SCORE == 82.0

    def test_translate_engine_default(self, monkeypatch):
        monkeypatch.delenv("TRANSLATE_ENGINE", raising=False)
        s = _Settings()
        assert s.TRANSLATE_ENGINE == "baidu"

    def test_enable_mock_default_false(self, monkeypatch):
        monkeypatch.delenv("ENABLE_MOCK_REALTIME", raising=False)
        s = _Settings()
        assert s.ENABLE_MOCK_REALTIME is False

    def test_beef_crawler_port_default(self, monkeypatch):
        monkeypatch.delenv("BEEF_CRAWLER_PORT", raising=False)
        s = _Settings()
        assert s.BEEF_CRAWLER_PORT == 5000


class TestSettingsEnvOverrides:
    def test_port_from_env(self, monkeypatch):
        monkeypatch.setenv("BACKEND_PORT", "9000")
        s = _Settings()
        assert s.PORT == 9000

    def test_app_env_from_env(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "staging")
        s = _Settings()
        assert s.APP_ENV == "staging"

    def test_debug_from_env(self, monkeypatch):
        monkeypatch.setenv("DEBUG", "true")
        s = _Settings()
        assert s.DEBUG is True

    def test_supabase_url_from_env(self, monkeypatch):
        monkeypatch.setenv("SUPABASE_URL", "https://my.supabase.co")
        s = _Settings()
        assert s.SUPABASE_URL == "https://my.supabase.co"

    def test_cache_config_with_redis(self, monkeypatch):
        monkeypatch.setenv("REDIS_URL", "redis://localhost:6379")
        s = _Settings()
        cfg = s.get_cache_config()
        assert cfg["cache"]["redis_url"] == "redis://localhost:6379"
        assert cfg["cache"]["redis_ttl"] == 3600

    def test_cache_ttl_from_env(self, monkeypatch):
        monkeypatch.setenv("CACHE_TTL", "600")
        s = _Settings()
        assert s.CACHE_TTL == 600


class TestSettingsCorsValidation:
    def test_comma_string(self, monkeypatch):
        monkeypatch.setenv("CORS_ORIGINS", "http://a.com,http://b.com")
        s = _Settings()
        assert s.CORS_ORIGINS == ["http://a.com", "http://b.com"]

    def test_allowed_origins_compat(self, monkeypatch):
        monkeypatch.setenv("CORS_ORIGINS", "http://default.com")
        monkeypatch.setenv("ALLOWED_ORIGINS", "http://legacy.com")
        s = _Settings()
        assert "http://legacy.com" in s.CORS_ORIGINS
        assert "http://default.com" not in s.CORS_ORIGINS

    def test_production_rejects_wildcard(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("CORS_ORIGINS", "*")
        with pytest.raises(ValueError, match="不允许包含"):
            _Settings()


class TestSettingsDatabaseURL:
    def test_default_sqlite_url(self, monkeypatch):
        monkeypatch.delenv("DATABASE_URL", raising=False)
        s = _Settings()
        url = s.DATABASE_URL
        assert url.startswith("sqlite+aiosqlite:///")
        assert "unified.db" in url

    def test_default_sync_sqlite_url(self, monkeypatch):
        monkeypatch.delenv("SYNC_DATABASE_URL", raising=False)
        s = _Settings()
        url = s.SYNC_DATABASE_URL
        assert url.startswith("sqlite:///")
        assert "unified.db" in url

    def test_database_url_from_env(self, monkeypatch):
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@host:5432/db")
        s = _Settings()
        assert s.DATABASE_URL == "postgresql+asyncpg://user:pass@host:5432/db"

    def test_sync_database_url_from_env(self, monkeypatch):
        monkeypatch.setenv("SYNC_DATABASE_URL", "postgresql://user:pass@ep.io/db")
        s = _Settings()
        assert s.SYNC_DATABASE_URL == "postgresql://user:pass@ep.io/db"

    def test_postgres_url_from_settings(self, monkeypatch):
        monkeypatch.setenv("POSTGRES_PASSWORD", "secret")
        s = _Settings(POSTGRES_HOST="pg.example.com", POSTGRES_USER="admin")
        url = s.DATABASE_URL
        assert url.startswith("postgresql+asyncpg://admin:secret@pg.example.com:5432/art_quant")


class TestSettingsDBPaths:
    def test_db_dir(self, monkeypatch):
        monkeypatch.delenv("DB_DIR", raising=False)
        s = _Settings()
        assert s.DB_DIR == _DATABASE_DIR

    def test_db_path_logs(self, monkeypatch):
        monkeypatch.delenv("DB_DIR", raising=False)
        s = _Settings()
        assert s.DB_PATH_LOGS.name == "logs.db"

    def test_db_path_article(self, monkeypatch):
        monkeypatch.delenv("DB_DIR", raising=False)
        s = _Settings()
        assert s.DB_PATH_ARTICLE.name == "article_management.db"

    def test_db_path_dict(self, monkeypatch):
        monkeypatch.delenv("DB_DIR", raising=False)
        s = _Settings()
        assert s.DB_PATH_DICT.name == "unified.db"

    def test_get_db_path(self, monkeypatch):
        monkeypatch.delenv("DB_DIR", raising=False)
        s = _Settings()
        path = s.get_db_path("my_data.db")
        assert path == s.DB_DIR / "my_data.db"


class TestSettingsUtils:
    def test_ensure_db_dir_creates_directory(self, monkeypatch):
        monkeypatch.delenv("DB_DIR", raising=False)
        s = _Settings()
        s.ensure_db_dir()
        assert s.DB_DIR.exists()

    def test_extra_ignored(self):
        s = _Settings(APP_ENV="staging")
        assert not hasattr(s, "NONEXISTENT_FIELD")


class TestSettingsGlobal:
    def test_global_settings_instance(self):
        from backend.src.shared.core.config import settings

        assert settings is not None
        assert isinstance(settings.PORT, int)
