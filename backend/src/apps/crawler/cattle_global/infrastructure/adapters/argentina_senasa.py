"""阿根廷 SENASA 数据下载适配器。

数据来源：argentina.gob.ar 公开文件（XLS/XLSX/PDF）。
下载方式：HTTP GET → 本地文件保存 → 源 DB。

迁移自 cattle_global/src/argentina/download_senasa.py。

注意：此 adapter 仅负责下载文件到本地目录，
后续的 XLS/PDF 解析需要在源 DB 写入阶段处理。
"""

from __future__ import annotations

import logging
import os

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.cattle_global.infrastructure.temp_file_manager import TempFileManager

logger = logging.getLogger(__name__)

SOURCE = "argentina_senasa"

# SENASA 文件列表（URL, 文件名, 描述）
SENASA_FILES = [
    # Carnes (beef) exports/imports
    ("https://www.argentina.gob.ar/sites/default/files/carn1808.xlsx", "carn1808.xlsx", "牛肉贸易"),
    ("https://www.argentina.gob.ar/sites/default/files/crns1808.xlsx", "crns1808.xlsx", "牛肉贸易(比较)"),
    ("https://www.argentina.gob.ar/files/carn1712xls", "carn1712.xls", "牛肉贸易"),
    ("https://www.argentina.gob.ar/files/crns17122xls", "crns1712.xls", "牛肉贸易(比较)"),
    ("https://www.argentina.gob.ar/files/carn1612xls", "carn1612.xls", "牛肉贸易"),
    ("https://www.argentina.gob.ar/files/crns16121xls-4", "crns1612.xls", "牛肉贸易(比较)"),
    ("https://www.argentina.gob.ar/files/carn1512xls", "carn1512.xls", "牛肉贸易"),
    ("https://www.argentina.gob.ar/files/crns15122xls-0", "crns1512.xls", "牛肉贸易(比较)"),
    ("https://www.argentina.gob.ar/files/carn1412xls", "carn1412.xls", "牛肉贸易"),
    ("https://www.argentina.gob.ar/files/crns14123xls-0", "crns1412.xls", "牛肉贸易(比较)"),
    ("https://www.argentina.gob.ar/files/carn13121xls", "carn1312.xls", "牛肉贸易"),
    ("https://www.argentina.gob.ar/files/crns13124xls-0", "crns1312.xls", "牛肉贸易(比较)"),
    # Lácteos (dairy)
    ("https://www.argentina.gob.ar/sites/default/files/lact1808.xlsx", "lact1808.xlsx", "乳制品贸易"),
    ("https://www.argentina.gob.ar/files/lact1712xls", "lact1712.xls", "乳制品贸易"),
    ("https://www.argentina.gob.ar/files/lact1612xls", "lact1612.xls", "乳制品贸易"),
    ("https://www.argentina.gob.ar/files/lact1512xls", "lact1512.xls", "乳制品贸易"),
    ("https://www.argentina.gob.ar/files/lact14121xls", "lact1412.xls", "乳制品贸易"),
    ("https://www.argentina.gob.ar/files/lact13121xls", "lact1312.xls", "乳制品贸易"),
]


async def fetch_argentina_senasa(source_db_path: str) -> dict:
    """下载 SENASA 牛肉/乳制品 XLS/XLSX 文件到本地目录。

    Args:
        source_db_path: 源 DB 路径（用于推导下载目录）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    client = HttpClient(delay=1.0, max_retries=3, timeout=60)

    # 使用 TempFileManager 管理下载的临时文件
    tm = TempFileManager()
    download_dir = str(tm.get_temp_dir())

    ok = 0
    skip = 0
    fail = 0

    for url, fname, desc in SENASA_FILES:
        fpath = os.path.join(download_dir, fname)
        tm.register(fpath)
        if os.path.exists(fpath) and os.path.getsize(fpath) > 0:
            logger.debug("SENASA %s: skip (exists)", fname)
            skip += 1
            continue

        try:
            data = await client.get_bytes(url)
            if len(data) > 1000:
                with open(fpath, "wb") as f:
                    f.write(data)
                logger.info("SENASA %s: downloaded %d bytes", fname, len(data))
                ok += 1
            else:
                logger.warning("SENASA %s: too small (%d bytes)", fname, len(data))
                fail += 1
        except Exception as e:
            logger.warning("SENASA %s: download failed: %s", fname, e)
            fail += 1

    # 下载完成后清理临时文件
    tm.cleanup_all()
    return {"inserted": ok, "skipped": skip, "errors": fail}
