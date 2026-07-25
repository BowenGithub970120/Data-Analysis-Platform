"""采集检查点 ORM 模型 —— 持久化增量采集的断点信息。

对应领域实体 CrawlCheckpoint，存储每个数据源每张表的最后采集位置。
"""

from datetime import datetime

from sqlalchemy import String, Text, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base


class CrawlCheckpointORM(Base):
    """采集检查点 ORM 模型。

    记录每个 (source_name, table_name) 组合的增量采集状态：
    - last_key: 最后采集的关键字（如最大时间戳、自增 ID）
    - last_fetched: 最后采集时间
    - total_rows: 累计行数
    - extra_state: 灵活扩展字段（JSON 字符串）
    - incremental_column: 增量采集列名（如 "date", "rowid"）
    """

    __tablename__ = "crawl_checkpoint"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    source_name: Mapped[str] = mapped_column(String(50), index=True, comment="数据源名称")
    table_name: Mapped[str] = mapped_column(String(100), comment="表名")
    last_key: Mapped[str | None] = mapped_column(Text, nullable=True, comment="最后采集的关键字")
    last_fetched: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="最后采集时间"
    )
    total_rows: Mapped[int] = mapped_column(Integer, default=0, comment="累计行数")
    extra_state: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="额外状态信息（JSON）"
    )
    incremental_column: Mapped[str] = mapped_column(
        String(50), default="date", server_default="date", comment="增量采集列名"
    )

    def __repr__(self) -> str:
        return (
            f"<CrawlCheckpointORM(source={self.source_name!r}, "
            f"table={self.table_name!r}, rows={self.total_rows})>"
        )
