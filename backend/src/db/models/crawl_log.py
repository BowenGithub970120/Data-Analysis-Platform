"""采集日志 ORM 模型 —— 记录每次数据采集的执行结果。

对应 crawl_log 表，存储每个数据源的每次采集状态。
用于健康检查 API 和调度器日志追踪。
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.src.db.base import Base


class CrawlStatus(str, enum.Enum):
    """采集状态枚举。"""

    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class CrawlLogORM(Base):
    """采集日志 ORM 模型。

    记录每个数据源每次采集的完整信息：
    - source_name: 数据源名称
    - table_name: 采集的目标表名
    - status: 采集状态（success/failed/skipped）
    - rows_inserted: 本次插入行数
    - error_message: 错误信息（仅 failed 时有值）
    - started_at / completed_at: 采集起止时间
    - created_at: 记录创建时间
    """

    __tablename__ = "crawl_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    source_name: Mapped[str] = mapped_column(String(50), index=True, comment="数据源名称")
    table_name: Mapped[str] = mapped_column(String(100), default="all", comment="表名")
    status: Mapped[CrawlStatus] = mapped_column(
        Enum(CrawlStatus, name="crawl_status_enum", create_type=True),
        default=CrawlStatus.SUCCESS,
        comment="采集状态",
    )
    rows_inserted: Mapped[int] = mapped_column(Integer, default=0, comment="本次插入行数")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="错误信息")
    started_at: Mapped[datetime] = mapped_column(DateTime, comment="采集开始时间")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="采集完成时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, comment="记录创建时间")
    # P1-6: 结构化日志增强字段
    level: Mapped[str] = mapped_column(String(20), default="INFO", nullable=True, comment="日志级别 (INFO/WARN/ERROR)")
    trace_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="请求追踪 ID")
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="采集耗时（毫秒）")
    http_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="外部 API HTTP 状态码")
    # R2/R6: 失败详情结构化字段（异常类型 / 上游 URL）
    exception_type: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="异常类型（如 HTTPStatusError/TimeoutException）"
    )
    upstream_url: Mapped[str | None] = mapped_column(Text, nullable=True, comment="上游请求 URL（失败时便于定位）")

    def __repr__(self) -> str:
        return (
            f"<CrawlLogORM(source={self.source_name!r}, "
            f"table={self.table_name!r}, status={self.status.value!r}, "
            f"rows={self.rows_inserted})>"
        )
