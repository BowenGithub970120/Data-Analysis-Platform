"""Schema 反射器 —— 分析 14 个源 DB 的完整 schema。

输出结构化信息供 ORM 代码生成、迁移计划、验证脚本使用。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, inspect, MetaData, text

from backend.core.config import settings

logger = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Data Classes
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@dataclass
class ColumnInfo:
    """单列 schema 信息。"""

    name: str
    type: str
    nullable: bool
    primary_key: bool
    default: str | None = None


@dataclass
class TableInfo:
    """单表 schema 信息。"""

    name: str
    source: str  # 数据源名（如 'argentina'）
    full_name: str  # 统一命名：{source}_{name}
    columns: list[ColumnInfo] = field(default_factory=list)
    row_count: int = 0
    indexes: list[str] = field(default_factory=list)


@dataclass
class SourceSchema:
    """单个数据源的完整 schema。"""

    source: str
    db_path: Path
    table_count: int
    total_rows: int
    tables: list[TableInfo] = field(default_factory=list)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SchemaReflector
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class SchemaReflector:
    """反射所有源 DB 的 schema 信息。

    使用 SQLAlchemy inspect() 获取列名、类型、约束等元数据，
    并通过 COUNT(*) 获取行数。

    Usage:
        reflector = SchemaReflector(settings.CATTLE_GLOBAL_SOURCE_DIR)
        schemas = reflector.reflect_all()
        reflector.export_report(Path("schema_report.json"))
        plan = reflector.get_migration_plan()
    """

    _SOURCE_DB_MAP: dict[str, str] = {
        "argentina": "cattle_argentina.db",
        "brazil": "cattle_brazil.db",
        "usa": "cattle_usa.db",
        "australia": "cattle_australia.db",
        "canada": "cattle_canada.db",
        "europe": "cattle_europe.db",
        "new_zealand": "cattle_new_zealand.db",
        "uruguay": "cattle_uruguay.db",
        "climate": "cattle_climate.db",
        "comtrade": "cattle_comtrade.db",
        "fao": "cattle_fao.db",
        "mla": "cattle_mla.db",
        "oecd": "cattle_oecd.db",
        "owid": "cattle_owid.db",
    }

    def __init__(self, source_dir: Path | None = None) -> None:
        self.source_dir = Path(source_dir) if source_dir else settings.CATTLE_GLOBAL_SOURCE_DIR

    # ━━━ Public API ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def reflect_all(self) -> list[SourceSchema]:
        """反射所有源 DB，返回结构化 schema 信息。

        Returns:
            14 个 SourceSchema 对象的列表
        """
        results: list[SourceSchema] = []
        for source_name, db_file in self._SOURCE_DB_MAP.items():
            db_path = self.source_dir / db_file
            if not db_path.exists():
                logger.warning("Source DB not found, skipping: %s", db_path)
                continue
            try:
                schema = self._reflect_source(source_name, db_path)
                results.append(schema)
                logger.info(
                    "Reflected %s: %d tables, %d rows",
                    source_name, schema.table_count, schema.total_rows,
                )
            except Exception as exc:
                logger.error("Failed to reflect %s: %s", source_name, exc)
        return results

    def export_report(self, output_path: Path) -> None:
        """导出 schema 报告为 JSON 文件。

        Args:
            output_path: 输出 JSON 文件路径
        """
        schemas = self.reflect_all()
        report: dict[str, Any] = {
            "generated_by": "SchemaReflector",
            "total_sources": len(schemas),
            "total_tables": sum(s.table_count for s in schemas),
            "total_rows": sum(s.total_rows for s in schemas),
            "sources": [],
        }
        for schema in schemas:
            src_data: dict[str, Any] = {
                "source": schema.source,
                "db_path": str(schema.db_path),
                "table_count": schema.table_count,
                "total_rows": schema.total_rows,
                "tables": [],
            }
            for table in schema.tables:
                tbl_data: dict[str, Any] = {
                    "name": table.name,
                    "full_name": table.full_name,
                    "row_count": table.row_count,
                    "indexes": table.indexes,
                    "columns": [],
                }
                for col in table.columns:
                    tbl_data["columns"].append({
                        "name": col.name,
                        "type": col.type,
                        "nullable": col.nullable,
                        "primary_key": col.primary_key,
                        "default": col.default,
                    })
                src_data["tables"].append(tbl_data)
            report["sources"].append(src_data)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str))
        logger.info("Schema report exported to %s", output_path)

    def get_migration_plan(self) -> list[dict[str, Any]]:
        """生成迁移计划 —— 按表大小降序排列，大表优先。

        大表优先迁移有助于：
        - 早期发现瓶颈
        - 长耗时表不阻塞小表

        Returns:
            迁移计划列表，每项包含 source、table、full_name、row_count
        """
        schemas = self.reflect_all()
        plan: list[dict[str, Any]] = []
        for schema in schemas:
            for table in schema.tables:
                plan.append({
                    "source": schema.source,
                    "table": table.name,
                    "full_name": table.full_name,
                    "row_count": table.row_count,
                    "db_path": str(schema.db_path),
                    "column_count": len(table.columns),
                })
        plan.sort(key=lambda x: x["row_count"], reverse=True)
        logger.info(
            "Migration plan: %d tables, largest=%s (%d rows)",
            len(plan),
            plan[0]["full_name"] if plan else "N/A",
            plan[0]["row_count"] if plan else 0,
        )
        return plan

    def get_table_names(self) -> list[str]:
        """返回所有迁移后的完整表名列表（{source}_{table_name}）。"""
        schemas = self.reflect_all()
        names: list[str] = []
        for schema in schemas:
            for table in schema.tables:
                names.append(table.full_name)
        return sorted(names)

    # ━━━ Private ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _reflect_source(self, source: str, db_path: Path) -> SourceSchema:
        """反射单个源 DB 的完整 schema。

        Args:
            source: 数据源名称
            db_path: SQLite 数据库文件路径

        Returns:
            SourceSchema 包含该数据源所有表的信息
        """
        engine = create_engine(f"sqlite:///{db_path}")
        inspector = inspect(engine)

        table_names = inspector.get_table_names()
        tables: list[TableInfo] = []
        total_rows: int = 0

        for tbl_name in table_names:
            full_name = f"{source}_{tbl_name}"

            # 反射列信息
            columns: list[ColumnInfo] = []
            for col_info in inspector.get_columns(tbl_name):
                columns.append(ColumnInfo(
                    name=col_info["name"],
                    type=str(col_info["type"]),
                    nullable=col_info.get("nullable", True),
                    primary_key=bool(col_info.get("primary_key", False)),
                    default=str(col_info["default"]) if col_info.get("default") is not None else None,
                ))

            # 获取索引
            indexes: list[str] = []
            for idx in inspector.get_indexes(tbl_name):
                indexes.append(idx.get("name", ""))

            # 获取行数
            row_count: int = 0
            try:
                with engine.connect() as conn:
                    # 使用参数化查询 —— 表名无法参数化，但通过 inspect 验证了表名是合法的
                    result = conn.execute(
                        text(f'SELECT COUNT(*) FROM "{tbl_name}"')
                    )
                    row_count = result.scalar_one()
            except Exception as exc:
                logger.warning("Failed to count rows for %s.%s: %s", source, tbl_name, exc)

            total_rows += row_count
            tables.append(TableInfo(
                name=tbl_name,
                source=source,
                full_name=full_name,
                columns=columns,
                row_count=row_count,
                indexes=indexes,
            ))

        engine.dispose()
        return SourceSchema(
            source=source,
            db_path=db_path,
            table_count=len(tables),
            total_rows=total_rows,
            tables=tables,
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CLI Entry Point
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    reflector = SchemaReflector()
    schemas = reflector.reflect_all()

    print(f"\n{'='*60}")
    print(f"Schema Reflection Report")
    print(f"{'='*60}")
    print(f"Sources analyzed: {len(schemas)}")
    print(f"Total tables:    {sum(s.table_count for s in schemas)}")
    print(f"Total rows:      {sum(s.total_rows for s in schemas):,}")
    print(f"{'='*60}\n")

    for schema in schemas:
        print(f"  [{schema.source:>15s}] {schema.table_count:3d} tables, {schema.total_rows:>10,d} rows")
        for table in schema.tables[:3]:  # 只显示前 3 张表
            print(f"      {table.full_name:<45s} {table.row_count:>10,d} rows  ({len(table.columns)} cols)")
        if schema.table_count > 3:
            print(f"      ... and {schema.table_count - 3} more tables")

    # 导出 JSON 报告
    report_path = Path(__file__).parent / "schema_report.json"
    reflector.export_report(report_path)
    print(f"\nFull report: {report_path}")
