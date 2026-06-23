"""
数据库路径统一管理

所有数据库路径通过此模块获取，禁止在 Router 中硬编码路径。

用法：
    from backend.utils.db_path import get_db_path
    db_path = get_db_path("quant_strategy.db")
"""

from backend.core.config import settings


def get_db_path(db_filename: str, is_cache: bool = False) -> str:
    """
    获取数据库文件的统一路径（绝对路径）。

    :param db_filename: 数据库文件名（如：base_data.db）
    :param is_cache: 是否为缓存数据库
    :return: 完整绝对路径
    """
    if is_cache:
        from pathlib import Path

        cache_dir = Path(settings.DB_DIR) / "cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        return str((cache_dir / db_filename).resolve())

    settings.ensure_db_dir()
    return str(settings.get_db_path(db_filename))
