"""临时文件管理器。

为需要下载文件的 adapter 提供统一的临时文件创建和清理机制。
基于 tempfile 标准库，支持上下文管理器。
"""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)


class TempFileManager:
    """管理 adapter 下载过程中的临时文件。

    使用方式：
        # 上下文管理器（推荐）
        async with TempFileManager() as tm:
            path = tm.create_temp_file(suffix=".xlsx")
            # ... 使用 path ...

        # 手动模式
        tm = TempFileManager()
        path = tm.create_temp_file(suffix=".csv")
        # ...
        tm.cleanup_all()
    """

    def __init__(self, base_dir: Path | str | None = None):
        """初始化临时文件管理器。

        Args:
            base_dir: 临时文件存放目录。默认为 data/cattle_global/temp/
        """
        if base_dir is None:
            base_dir = Path(__file__).resolve().parent.parent.parent.parent.parent / "data" / "cattle_global" / "temp"
        self._base_dir = Path(base_dir)
        self._base_dir.mkdir(parents=True, exist_ok=True)
        self._files: list[Path] = []

    def create_temp_file(self, suffix: str = ".tmp", prefix: str = "cattle_") -> Path:
        """创建一个受管理的临时文件。

        Args:
            suffix: 文件后缀（如 ".xlsx", ".csv"）
            prefix: 文件名前缀

        Returns:
            临时文件的 Path 对象
        """
        fd, path = tempfile.mkstemp(suffix=suffix, prefix=prefix, dir=str(self._base_dir))
        os.close(fd)  # 立即关闭 fd，由调用方自行打开
        file_path = Path(path)
        self._files.append(file_path)
        return file_path

    def register(self, path: Path | str) -> Path:
        """注册一个已有文件，使其被管理器追踪清理。

        Args:
            path: 文件路径

        Returns:
            Path 对象
        """
        p = Path(path)
        self._files.append(p)
        return p

    def cleanup_all(self) -> int:
        """清理所有受管理的临时文件。

        Returns:
            成功清理的文件数量
        """
        count = 0
        for f in self._files:
            try:
                if f.exists():
                    f.unlink()
                    count += 1
            except OSError as e:
                logger.warning("Failed to remove temp file %s: %s", f, e)
        self._files.clear()
        return count

    def cleanup_old(self, older_than_hours: float = 24) -> int:
        """清理临时目录中超过指定时间的文件（不限于受管理文件）。

        Args:
            older_than_hours: 文件保留时间（小时）

        Returns:
            清理的文件数量
        """
        import time

        cutoff = time.time() - older_than_hours * 3600
        count = 0
        for f in self._base_dir.iterdir():
            if f.is_file():
                try:
                    if f.stat().st_mtime < cutoff:
                        f.unlink()
                        count += 1
                except OSError as e:
                    logger.warning("Failed to remove stale temp file %s: %s", f, e)
        return count

    def get_temp_dir(self) -> Path:
        """获取临时文件目录路径。"""
        return self._base_dir

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        self.cleanup_all()
        return False  # 不抑制异常
