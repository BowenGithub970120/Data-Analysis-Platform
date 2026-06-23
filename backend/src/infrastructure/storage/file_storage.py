"""文件存储实现"""

import hashlib
from pathlib import Path

import aiofiles


class FileStorage:
    """
    文件存储封装

    支持本地存储和 S3 兼容存储。
    """

    def __init__(self, base_path: str = "./storage", base_url: str = "/storage"):
        self.base_path = Path(base_path)
        self.base_url = base_url
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _full_path(self, path: str) -> Path:
        """获取完整路径"""
        return self.base_path / path

    async def upload(self, path: str, content: bytes, overwrite: bool = False) -> str:
        """
        上传文件

        Args:
            path: 存储路径
            content: 文件内容
            overwrite: 是否覆盖

        Returns:
            str: 文件访问URL
        """
        full_path = self._full_path(path)

        # 检查是否存在
        if full_path.exists() and not overwrite:
            raise FileExistsError(f"File already exists: {path}")

        # 创建目录
        full_path.parent.mkdir(parents=True, exist_ok=True)

        # 写入文件
        async with aiofiles.open(full_path, "wb") as f:
            await f.write(content)

        return f"{self.base_url}/{path}"

    async def download(self, path: str) -> bytes | None:
        """下载文件"""
        full_path = self._full_path(path)
        if not full_path.exists():
            return None

        async with aiofiles.open(full_path, "rb") as f:
            return await f.read()

    async def delete(self, path: str) -> bool:
        """删除文件"""
        full_path = self._full_path(path)
        if full_path.exists():
            full_path.unlink()
            return True
        return False

    async def exists(self, path: str) -> bool:
        """检查文件是否存在"""
        return self._full_path(path).exists()

    async def get_url(self, path: str) -> str:
        """获取文件访问URL"""
        return f"{self.base_url}/{path}"

    async def get_size(self, path: str) -> int:
        """获取文件大小（字节）"""
        full_path = self._full_path(path)
        return full_path.stat().st_size if full_path.exists() else 0

    async def compute_hash(self, path: str) -> str | None:
        """计算文件 MD5 哈希"""
        full_path = self._full_path(path)
        if not full_path.exists():
            return None

        md5 = hashlib.md5()
        async with aiofiles.open(full_path, "rb") as f:
            while chunk := await f.read(8192):
                md5.update(chunk)
        return md5.hexdigest()


# 预定义的存储路径常量
class StoragePaths:
    """存储路径常量"""

    STRATEGIES = "strategies/"  # 策略代码
    BACKTEST_RESULTS = "backtest/"  # 回测结果
    MARKET_DATA = "market_data/"  # 市场数据
    REPORTS = "reports/"  # 报表文件
    EXPORTS = "exports/"  # 导出文件
