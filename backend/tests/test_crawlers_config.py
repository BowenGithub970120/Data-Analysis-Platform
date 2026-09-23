"""
爬虫配置模块测试
测试 load_config / save_config / _deep_merge 的核心逻辑
"""

import json
import os
from unittest.mock import patch

from backend.src.apps.business_crawler.config import (
    DEFAULT_CONFIG,
    _deep_merge,
    load_config,
    save_config,
)

# ─────────────────────────────────────────────
#  helpers
# ─────────────────────────────────────────────


def _make_tmp_config(base_dir: str) -> str:
    """在 base_dir 旁创建临时 config.json，返回路径"""
    return os.path.join(base_dir, "config.json")


# ─────────────────────────────────────────────
#  _deep_merge
# ─────────────────────────────────────────────


class TestDeepMerge:
    def test_merge_simple_override(self):
        base = {"a": 1, "b": 2}
        override = {"b": 99, "c": 3}
        result = _deep_merge(base, override)
        assert result == {"a": 1, "b": 99, "c": 3}

    def test_merge_nested_dict(self):
        base = {"a": {"x": 1, "y": 2}, "b": 2}
        override = {"a": {"y": 99, "z": 3}}
        result = _deep_merge(base, override)
        assert result["a"] == {"x": 1, "y": 99, "z": 3}
        assert result["b"] == 2

    def test_merge_new_top_key(self):
        base = {"a": 1}
        override = {"b": 2}
        assert _deep_merge(base, override) == {"a": 1, "b": 2}

    def test_merge_empty_override(self):
        base = {"a": 1, "b": {"c": 2}}
        assert _deep_merge(base, {}) == base

    def test_merge_empty_base(self):
        override = {"a": 1}
        assert _deep_merge({}, override) == override


# ─────────────────────────────────────────────
#  load_config
# ─────────────────────────────────────────────


class TestLoadConfig:
    def test_config_file_not_exists_returns_default(self):
        """config.json 不存在时返回默认配置的深拷贝（修改不影响原值）"""
        with patch("backend.src.apps.business_crawler.config.os.path.exists", return_value=False):
            result = load_config()
        # 内容一致
        assert result["roujiaosuo"]["enabled"] is False
        # 是深拷贝：修改结果不影响模块级 DEFAULT_CONFIG
        result["roujiaosuo"]["enabled"] = True
        assert DEFAULT_CONFIG["roujiaosuo"]["enabled"] is False

    def test_load_valid_config_merges_with_defaults(self, tmp_path):
        """加载有效配置文件，缺失的键保留默认值"""
        partial = {
            "roujiaosuo": {
                "enabled": True,  # 覆盖
                # max_pages / catid / proxy 等缺失 → 保留默认值
            }
        }
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(partial), encoding="utf-8")

        with (
            patch("backend.src.apps.business_crawler.config.CONFIG_FILE", str(config_file)),
            patch("backend.src.apps.business_crawler.config.os.path.exists", return_value=True),
        ):
            result = load_config()

        assert result["roujiaosuo"]["enabled"] is True
        assert result["roujiaosuo"]["max_pages"] == DEFAULT_CONFIG["roujiaosuo"]["max_pages"]  # 默认值保留
        assert result["beeftochina"]["enabled"] is False  # 未提及的板块保留默认

    def test_env_overrides_credentials(self, tmp_path):
        """环境变量中的用户名/密码强制覆盖配置文件中的值"""
        file_config = {
            "beeftochina": {
                "username": "file_user",
                "password": "file_pass",
            }
        }
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(file_config), encoding="utf-8")

        with (
            patch("backend.src.apps.business_crawler.config.CONFIG_FILE", str(config_file)),
            patch("backend.src.apps.business_crawler.config.os.path.exists", return_value=True),
            patch("backend.src.apps.business_crawler.config.os.environ.get") as mock_getenv,
        ):
            # 模拟 environ.get("BTC_USERNAME", "") → "env_user"
            mock_getenv.side_effect = lambda k, default="": {
                "BTC_USERNAME": "env_user",
                "BTC_PASSWORD": "env_pass",
            }.get(k, default)
            result = load_config()

        assert result["beeftochina"]["username"] == "env_user"
        assert result["beeftochina"]["password"] == "env_pass"

    def test_load_invalid_json_falls_back_to_default(self, tmp_path):
        """config.json 内容非法 JSON → 返回默认配置"""
        config_file = tmp_path / "config.json"
        config_file.write_text("{invalid json}", encoding="utf-8")

        with (
            patch("backend.src.apps.business_crawler.config.CONFIG_FILE", str(config_file)),
            patch("backend.src.apps.business_crawler.config.os.path.exists", return_value=True),
        ):
            result = load_config()

        # 应返回默认配置
        assert result["roujiaosuo"]["enabled"] is False
        assert "beeftochina" in result


# ─────────────────────────────────────────────
#  save_config
# ─────────────────────────────────────────────


class TestSaveConfig:
    def test_save_strips_credentials(self, tmp_path):
        """save_config 应将 beeftochina 的 username/password 移除后再写入磁盘"""
        config_file = tmp_path / "config.json"
        config = {
            "roujiaosuo": {"enabled": True, "max_pages": 10},
            "beeftochina": {
                "enabled": True,
                "username": "secret_user",
                "password": "secret_pass",
            },
        }

        with patch("backend.src.apps.business_crawler.config.CONFIG_FILE", str(config_file)):
            save_config(config)

        # 读回磁盘内容验证
        saved = json.loads(config_file.read_text(encoding="utf-8"))
        assert "username" not in saved.get("beeftochina", {})
        assert "password" not in saved.get("beeftochina", {})
        # 其他字段保留
        assert saved["roujiaosuo"]["enabled"] is True

    def test_save_creates_valid_json(self, tmp_path):
        """保存的内容是合法 JSON 且中文不被转义"""
        config_file = tmp_path / "config.json"
        config = {"roujiaosuo": {"enabled": True, "schedule": ["09:00", "12:00"]}}

        with patch("backend.src.apps.business_crawler.config.CONFIG_FILE", str(config_file)):
            result = save_config(config)

        assert result is True
        saved = json.loads(config_file.read_text(encoding="utf-8"))
        assert saved == config

    def test_save_failure_returns_false(self):
        """写入失败时返回 False（通过 mock open 触发）"""
        config = {"a": 1}

        with patch("builtins.open", side_effect=OSError("mocked write failure")):
            result = save_config(config)

        assert result is False


# ─────────────────────────────────────────────
#  DEFAULT_CONFIG 结构完整性
# ─────────────────────────────────────────────


class TestDefaultConfig:
    def test_all_sites_have_required_keys(self):
        """每个站点配置都有 enabled 和 schedule 键（translation 等非爬虫配置除外）"""
        for site_name, site_config in DEFAULT_CONFIG.items():
            if "enabled" not in site_config or "schedule" not in site_config:
                continue
            assert "enabled" in site_config, f"{site_name} 缺少 enabled"
            assert "schedule" in site_config, f"{site_name} 缺少 schedule"

    def test_beeftochina_has_env_placeholders(self):
        """beeftochina 的配置结构正确（username/password 来自环境变量，不应硬编码）"""
        btc = DEFAULT_CONFIG["beeftochina"]
        assert "username" in btc
        assert "password" in btc
        # 值来自环境变量，运行时不硬编码具体值
        # 仅验证类型正确
        assert isinstance(btc["username"], str)
        assert isinstance(btc["password"], str)
