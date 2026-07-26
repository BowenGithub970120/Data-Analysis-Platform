"""国内散养肉牛成本收益 —— Excel 解析器。

解析同花顺 iFinD 导出的 Excel 文件，提取 49 个指标 × 19 年的成本收益数据。

Excel 格式：
- Sheet 名: "散养肉牛成本收益"
- 预期列数: 50 (1 年份列 + 49 指标列)
- 数据起始行: 2 (0-indexed，跳过表头)
- 年份列: 0 (第一列)
- 每行 = 一个年份 × 50 个值
- 年份范围: 2006-2024
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

from backend.src.apps.crawler.cattle_global.infrastructure.services.cost_benefit_config import (
    get_indicator_by_col,
)

logger = logging.getLogger(__name__)

# ━━━ 常量 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_SHEET_NAME = "散养肉牛成本收益"
_EXPECTED_COLUMNS = 50
_DATA_START_ROW = 4  # 0-indexed，跳过 Row0(索引), Row1(表头), Row2(频率), Row3(单位)
_YEAR_COL = 0


# ━━━ 数据结构 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@dataclass
class IndicatorRow:
    """单条指标数据行。"""

    indicator_name: str
    unit: str
    year: int
    value: float | None
    category: str


@dataclass
class ParseResult:
    """Excel 解析结果。"""

    rows: list[IndicatorRow] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    years: list[int] = field(default_factory=list)
    indicator_count: int = 0


# ━━━ 解析器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class CostBenefitParser:
    """同花顺 iFinD 散养肉牛成本收益 Excel 解析器。

    用法:
        parser = CostBenefitParser()
        result = parser.parse(Path("data.xlsx"))
        for row in result.rows:
            logger.info(row.indicator_name, row.year, row.value)
    """

    def parse(self, file_path: Path) -> ParseResult:
        """解析 Excel 文件。

        Args:
            file_path: Excel 文件路径

        Returns:
            ParseResult 包含所有解析出的数据行、警告、年份列表
        """
        try:
            import openpyxl
        except ImportError:
            raise ImportError("需要安装 openpyxl: pip install openpyxl")

        result = ParseResult()

        try:
            wb = openpyxl.load_workbook(file_path, data_only=True, read_only=True)
        except Exception as exc:
            raise ValueError(f"无法打开 Excel 文件: {file_path} — {exc}") from exc

        if _SHEET_NAME not in wb.sheetnames:
            available = ", ".join(wb.sheetnames)
            raise ValueError(f"Sheet '{_SHEET_NAME}' 不存在。可用的 Sheet: {available}")

        ws = wb[_SHEET_NAME]
        all_rows = list(ws.iter_rows(values_only=True))

        if len(all_rows) <= _DATA_START_ROW:
            raise ValueError(f"数据行数不足，至少需要 {_DATA_START_ROW + 1} 行")

        # 跳过头行，从 _DATA_START_ROW 开始读数据
        data_rows = all_rows[_DATA_START_ROW:]
        years_found: list[int] = []

        for row in data_rows:
            if not row or len(row) < _EXPECTED_COLUMNS:
                continue

            # 第一列 = 年份
            year_val = row[_YEAR_COL]
            if year_val is None:
                continue

            try:
                if hasattr(year_val, "year"):
                    year = year_val.year
                else:
                    year = int(year_val)
            except (ValueError, TypeError):
                continue

            years_found.append(year)

            # 解析 49 个指标列
            for col_idx in range(1, _EXPECTED_COLUMNS):
                val = row[col_idx]
                if val is None:
                    continue

                indicator_info = get_indicator_by_col(col_idx - 1)  # col 0 = year
                if indicator_info is None:
                    continue

                name, unit, category = indicator_info

                try:
                    numeric_val = float(val)
                except (ValueError, TypeError):
                    result.warnings.append(f"非数值数据: year={year}, col={col_idx}, indicator={name}, value={val}")
                    continue

                result.rows.append(
                    IndicatorRow(
                        indicator_name=name,
                        unit=unit,
                        year=year,
                        value=numeric_val,
                        category=category,
                    )
                )

        wb.close()

        result.years = sorted(set(years_found))
        result.indicator_count = len(set(r.indicator_name for r in result.rows))

        # ── 恒等式校验（仅告警不阻断）──
        self._validate_identity(result)

        logger.info(
            "Parsed %s: %d rows, %d indicators, years %d-%d",
            file_path.name,
            len(result.rows),
            result.indicator_count,
            result.years[0] if result.years else 0,
            result.years[-1] if result.years else 0,
        )

        return result

    def _validate_identity(self, result: ParseResult) -> None:
        """恒等式校验。

        校验规则（仅告警不阻断）：
        - 净利润 ≈ 产值合计 - 总成本
        - 成本利润率 ≈ 净利润 / 总成本 * 100
        - 生产成本 ≈ 物质与服务费用 + 人工成本
        - 总成本 ≈ 生产成本 + 土地成本
        """
        import math

        # 按年份分组
        year_data: dict[int, dict[str, float]] = {}
        for row in result.rows:
            year_data.setdefault(row.year, {})[row.indicator_name] = row.value or 0

        tolerance = 0.01  # 容忍 1% 误差

        for year, vals in year_data.items():
            # 净利润 ≈ 产值合计 - 总成本
            output = vals.get("产值合计", 0)
            total_cost = vals.get("总成本", 0)
            net_profit = vals.get("净利润", 0)
            expected_profit = output - total_cost
            if total_cost > 0 and not math.isclose(net_profit, expected_profit, rel_tol=tolerance):
                result.warnings.append(
                    f"恒等式校验(净利润): year={year}, "
                    f"期望={expected_profit:.2f}, 实际={net_profit:.2f}, "
                    f"差值={expected_profit - net_profit:.2f}"
                )

            # 成本利润率 ≈ 净利润 / 总成本 * 100
            profit_rate = vals.get("成本利润率", 0)
            if total_cost > 0:
                expected_rate = (net_profit / total_cost) * 100
                if not math.isclose(profit_rate, expected_rate, rel_tol=tolerance):
                    result.warnings.append(
                        f"恒等式校验(成本利润率): year={year}, 期望={expected_rate:.2f}%, 实际={profit_rate:.2f}%"
                    )

            # 生产成本 ≈ 物质与服务费用 + 人工成本
            material = vals.get("物质与服务费用", 0)
            labor = vals.get("人工成本", 0)
            production_cost = vals.get("生产成本", 0)
            expected_pc = material + labor
            if expected_pc > 0 and not math.isclose(production_cost, expected_pc, rel_tol=tolerance):
                result.warnings.append(
                    f"恒等式校验(生产成本): year={year}, 期望={expected_pc:.2f}, 实际={production_cost:.2f}"
                )

            # 总成本 ≈ 生产成本 + 土地成本
            land = vals.get("土地成本", 0)
            expected_total = production_cost + land
            if expected_total > 0 and not math.isclose(total_cost, expected_total, rel_tol=tolerance):
                result.warnings.append(
                    f"恒等式校验(总成本): year={year}, 期望={expected_total:.2f}, 实际={total_cost:.2f}"
                )
