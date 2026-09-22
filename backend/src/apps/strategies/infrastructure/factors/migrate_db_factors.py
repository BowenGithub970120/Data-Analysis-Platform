"""
DB 自定义因子 → 文件迁移工具
=============================
将 SQLite factor_definitions 表中的用户自定义因子导出为
backend/factors/custom/ 下的 .py 文件（带元数据头注释），
使统一因子注册表能自动发现它们。

用法：
    python -m backend.src.apps.strategies.infrastructure.factors.migrate_db_factors [--dry-run]
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

logger = logging.getLogger(__name__)

FACTORS_CUSTOM_DIR = Path(__file__).resolve().parent / "custom"

# ---------------------------------------------------------------------------
# 因子引擎导入路径（迁移过渡期常量）
# P4 迁移 factor_engine 到 src/apps/strategies/infrastructure/ 后只需修改此处
# ---------------------------------------------------------------------------
_FACTOR_ENGINE_IMPORT_PATH = "backend.src.apps.strategies.infrastructure.factor_engine"


def migrate_db_factors(dry_run: bool = False) -> list[str]:
    """将 DB 自定义因子导出为 .py 文件。

    Returns:
        写入的文件路径列表
    """
    try:
        from backend.src.apps.strategies.infrastructure.factor_engine.models.factor_definition import FactorDefinition
        from backend.src.db.engine import get_sync_session
    except ImportError:
        logger.error("[migrate_db_factors] 无法导入 DB 模块")
        return []

    FACTORS_CUSTOM_DIR.mkdir(parents=True, exist_ok=True)
    written: list[str] = []

    with get_sync_session() as session:
        rows = session.query(FactorDefinition).filter(FactorDefinition.code_type != "builtin").all()

        for row in rows:
            name = row.name or f"factor_{row.id}"
            code = row.code or ""
            code_type = row.code_type or "公式"
            category = row.category or "custom"
            description = row.description or ""

            if not code.strip():
                logger.debug("[migrate] 跳过空代码因子: %s", name)
                continue

            safe_name = "".join(c if c.isalnum() or c == "_" else "_" for c in name)
            file_path = FACTORS_CUSTOM_DIR / f"{safe_name}.py"

            # 检查是否已存在同名文件（避免覆盖手工编辑的版本）
            if file_path.exists():
                logger.info("[migrate] 跳过已存在文件: %s", file_path)
                continue

            if code_type == "Python":
                content = (
                    f"# name: {name}\n"
                    f"# label: {name}\n"
                    f"# category: {category}\n"
                    f"# description: {description}\n"
                    f"# code_type: Python\n"
                    f"# implemented: true\n"
                    f"# source: DB迁移 (id={row.id})\n\n"
                    f"{code}\n"
                )
            else:
                # 公式模式
                content = (
                    f"# name: {name}\n"
                    f"# label: {name}\n"
                    f"# category: {category}\n"
                    f"# description: {description}\n"
                    f"# formula: {code}\n"
                    f"# code_type: 公式\n"
                    f"# implemented: true\n"
                    f"# source: DB迁移 (id={row.id})\n\n"
                    f'"""\n自定义因子: {name}\n分类: {category}\n描述: {description}\n"""\n'
                    f"from {_FACTOR_ENGINE_IMPORT_PATH}.generate import FactorBase\n"
                    f"import pandas as pd\n\n\n"
                    f"class {safe_name.title().replace('_', '')}Factor(FactorBase):\n"
                    f'    """{description}"""\n'
                    f'    name = "{name}"\n'
                    f'    description = "{description}"\n'
                    f'    category = "{category}"\n\n'
                    f"    def compute(self, df: pd.DataFrame) -> pd.Series:\n"
                    f"        from {_FACTOR_ENGINE_IMPORT_PATH}.generate.formula_engine import FormulaEngine\n"
                    f"        engine = FormulaEngine()\n"
                    f'        return engine.eval(df, """{code}""")\n'
                )

            if dry_run:
                logger.info("[dry-run] 将写入: %s", file_path)
            else:
                file_path.write_text(content, encoding="utf-8")
                logger.info("[migrate] 已写入: %s", file_path)

            written.append(str(file_path))

    return written


def main() -> None:
    parser = argparse.ArgumentParser(description="迁移 DB 自定义因子到文件系统")
    parser.add_argument("--dry-run", action="store_true", help="仅预览，不实际写入")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    result = migrate_db_factors(dry_run=args.dry_run)

    if args.dry_run:
        logger.info(f"[dry-run] 将迁移 {len(result)} 个因子")
    else:
        logger.info(f"已迁移 {len(result)} 个因子到 {FACTORS_CUSTOM_DIR}")


if __name__ == "__main__":
    main()
