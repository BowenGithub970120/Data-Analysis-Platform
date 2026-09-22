"""Cattle Global ORM 模型层 —— 仅保留 checkpoint 领域基础设施表。

数据查询不再通过 unified.db 反射表，改为 API 用 sqlite3 直连源 DB。
Checkpoint 保留在 cattle_global.db 的 crawl_checkpoint 表中。
"""

from backend.src.db.models.cattle_global.checkpoint import CrawlCheckpointORM  # noqa: F401
