"""
统一配置模块测试
================
验证 backend.src.shared.core.config 的配置读取、默认值、数据库路径。
"""

from pathlib import Path


class TestConfigSettings:
    """统一配置读取测试"""

    def test_default_port(self):
        """默认端口 8002"""
        from backend.src.shared.core.config import _Settings

        s = _Settings()
        assert s.PORT == 8002

    def test_custom_port_from_env(self, monkeypatch):
        """从环境变量覆盖端口"""
        import importlib

        import backend.src.shared.core.config as cfg_mod

        monkeypatch.setenv("BACKEND_PORT", "9000")
        # 重新构造类以读取新的环境变量
        _original_settings = cfg_mod.settings
        importlib.reload(cfg_mod)
        try:
            assert cfg_mod.settings.PORT == 9000
        finally:
            # 恢复原始 settings 单例（避免 reload 生成的新实例污染后续测试）
            cfg_mod.settings = _original_settings

    def test_db_dir_is_path(self):
        """DB_DIR 是 Path 对象"""
        from backend.src.shared.core.config import settings

        assert isinstance(settings.DB_DIR, Path)

    def test_db_path_logs(self):
        """日志数据库路径"""
        from backend.src.shared.core.config import settings

        path = settings.DB_PATH_LOGS
        assert path.name == "logs.db"

    def test_get_db_path_method(self):
        """get_db_path 方法"""
        from backend.src.shared.core.config import settings

        path = settings.get_db_path("custom.db")
        assert path.name == "custom.db"

    def test_cors_origins_default(self):
        """CORS 默认来源"""
        from backend.src.shared.core.config import settings

        origins = settings.CORS_ORIGINS
        assert len(origins) > 0
        assert any("localhost" in o for o in origins)

    def test_cors_origins_from_env(self, monkeypatch):
        """CORS 从环境变量读取"""
        import importlib

        import backend.src.shared.core.config as cfg_mod

        monkeypatch.setenv("CORS_ORIGINS", "https://a.com,https://b.com")
        _original_settings = cfg_mod.settings
        importlib.reload(cfg_mod)
        try:
            assert "https://a.com" in cfg_mod.settings.CORS_ORIGINS
            assert "https://b.com" in cfg_mod.settings.CORS_ORIGINS
        finally:
            # 恢复原始 settings 单例（避免 reload 生成的新实例污染后续测试）
            cfg_mod.settings = _original_settings

    def test_mock_realtime_default_false(self, monkeypatch):
        """ENABLE_MOCK_REALTIME 默认 false"""
        monkeypatch.delenv("ENABLE_MOCK_REALTIME", raising=False)
        from backend.src.shared.core.config import _Settings

        s = _Settings()
        assert s.ENABLE_MOCK_REALTIME is False

    def test_ensure_db_dir(self, tmp_path):
        """ensure_db_dir 创建目录（通过设置 DB_DIR_APP）。"""
        from backend.src.shared.core.config import _Settings

        s = _Settings()
        s.DB_DIR_APP = tmp_path / "new_db_dir"
        s.DB_DIR_CRAWLER = tmp_path / "new_db_dir_crawler"
        s.DB_DIR_CATTLE_GLOBAL = tmp_path / "new_db_dir_cattle"
        s.ensure_db_dir()
        assert s.DB_DIR_APP.exists()

    def test_all_db_paths_are_under_db_dir(self):
        """所有业务数据库路径都在 DB_DIR 下（爬虫数据库在 DB_DIR_CRAWLER 下）"""
        from backend.src.shared.core.config import settings

        db_paths = [
            settings.DB_PATH_LOGS,
            settings.DB_PATH_ARTICLE,
            settings.DB_PATH_PROFIT,
        ]
        for p in db_paths:
            assert str(p).startswith(str(settings.DB_DIR)), f"{p} 不在 {settings.DB_DIR} 下"

    def test_crawler_db_paths_are_under_crawler_dir(self):
        """爬虫数据库路径都在 DB_DIR_CRAWLER 下"""
        from backend.src.shared.core.config import settings

        db_paths = [
            settings.DB_PATH_BEEFTOCHINA,
            settings.DB_PATH_MOOKET,
        ]
        for p in db_paths:
            assert str(p).startswith(str(settings.DB_DIR_CRAWLER)), f"{p} 不在 {settings.DB_DIR_CRAWLER} 下"


class TestDbPathUtil:
    """db_path 工具函数测试"""

    def test_get_db_path_returns_string(self):
        """get_db_path 返回字符串"""
        from backend.src.shared.common.db_path import get_db_path

        result = get_db_path("test.db")
        assert isinstance(result, str)

    def test_get_db_path_ends_with_filename(self):
        """get_db_path 结果以文件名结尾"""
        from backend.src.shared.common.db_path import get_db_path

        result = get_db_path("quant_strategy.db")
        assert result.endswith("quant_strategy.db")

    def test_get_db_path_cache(self, tmp_path, monkeypatch):
        """get_db_path 缓存路径"""
        from backend.src.shared.common.db_path import get_db_path

        monkeypatch.setenv("DATABASE_DIR", str(tmp_path / "data"))
        result = get_db_path("cache.db", is_cache=True)
        assert "cache" in result
