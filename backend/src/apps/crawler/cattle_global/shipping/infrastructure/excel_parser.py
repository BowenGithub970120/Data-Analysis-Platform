"""Excel 解析器 —— 使用 openpyxl 解析 shipping_data.xlsx。

解析规则（与系统设计一致）：
  - Row 1: 主标题（跳过）
  - Row 2: 指标名称（用于匹配 indicator_registry）
  - Row 3: 频率（跳过）
  - Row 4: 单位（可选读取）
  - Row 5+: 数据行，Col A = 日期，Col B+ = 指标值
  - 空值/None → 跳过该数据点
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field
from datetime import date, datetime

import openpyxl

logger = logging.getLogger(__name__)


@dataclass
class ParsedExcelData:
    """Excel 解析结果。

    Attributes:
        dates: 日期列表（Col A 的日期序列）
        indicators: 指标数据字典，key=指标名称，value=按日期对齐的值列表
                    None 表示该日期该指标无数据
        units: Row4 的单位字典，key=指标名称，value=单位字符串（可选）
    """

    dates: list[date] = field(default_factory=list)
    indicators: dict[str, list[float | None]] = field(default_factory=dict)
    units: dict[str, str] = field(default_factory=dict)


def parse_excel(file_content: bytes) -> ParsedExcelData:
    """解析 Excel 文件内容。

    使用 openpyxl 的 read-only 模式以提高大文件解析性能。

    Args:
        file_content: Excel 文件的字节内容

    Returns:
        ParsedExcelData 包含日期、指标数据和单位信息

    Raises:
        ValueError: 文件格式无效或内容为空
        openpyxl.utils.exceptions.InvalidFileException: 文件不是有效的 xlsx
    """
    workbook = openpyxl.load_workbook(io.BytesIO(file_content), data_only=True)
    ws = workbook.active

    if ws.max_row < 5 or ws.max_column < 2:
        raise ValueError(
            f"Excel 数据不足：需要至少 5 行（标题+指标名+频率+单位+1行数据）和 2 列（日期+至少1个指标），"
            f"实际行={ws.max_row}，列={ws.max_column}"
        )

    # ── 1. 读取 Row 2：指标名称（Col B+） ──────────────────────────────
    indicator_names: dict[int, str] = {}  # col_idx → indicator_name
    for col in range(2, ws.max_column + 1):
        val = ws.cell(row=2, column=col).value
        if val is not None and isinstance(val, str) and val.strip() and val.strip() != "指标名称":
            indicator_names[col] = val.strip()

    if not indicator_names:
        raise ValueError("Excel Row2 未找到任何指标名称")

    # ── 2. 读取 Row 4：单位（可选） ──────────────────────────────────
    units: dict[str, str] = {}
    for col, name in indicator_names.items():
        val = ws.cell(row=4, column=col).value
        if val is not None:
            units[name] = str(val).strip()

    # ── 3. 初始化指标数据容器 ──────────────────────────────────────
    indicators: dict[str, list[float | None]] = {name: [] for name in indicator_names.values()}
    dates: list[date] = []

    # ── 4. 逐行读取数据（Row 5+） ──────────────────────────────────
    for row in range(5, ws.max_row + 1):
        # Col A = 日期
        date_cell = ws.cell(row=row, column=1).value
        if date_cell is None:
            continue  # 跳过无日期的行

        # 尝试解析日期
        parsed_date = _parse_date(date_cell)
        if parsed_date is None:
            logger.debug("Row %d: 无法解析日期 %r，跳过", row, date_cell)
            continue

        dates.append(parsed_date)

        # 读取各指标值
        for col, name in indicator_names.items():
            cell_val = ws.cell(row=row, column=col).value
            if cell_val is None:
                indicators[name].append(None)
            else:
                try:
                    indicators[name].append(float(cell_val))
                except (ValueError, TypeError):
                    logger.debug("Row %d Col %d: 无法解析数值 %r，记为 None", row, col, cell_val)
                    indicators[name].append(None)

    workbook.close()

    logger.info(
        "Excel 解析完成: %d 个日期, %d 个指标, 共 %d 条数据",
        len(dates),
        len(indicator_names),
        len(dates) * len(indicator_names),
    )

    return ParsedExcelData(dates=dates, indicators=indicators, units=units)


def _parse_date(value: object) -> date | None:
    """将单元格值解析为 date 对象。

    支持：
      - datetime 对象 → .date()
      - date 对象 → 直接返回
      - 字符串 → 尝试 ISO 格式解析
      - 数字 → 尝试作为 Excel 序列号解析（openpyxl 已处理，通常不会到这里）

    Args:
        value: 单元格原始值

    Returns:
        date 对象或 None
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        value_str = value.strip()
        if not value_str:
            return None
        # 尝试 ISO 格式
        try:
            return date.fromisoformat(value_str)
        except ValueError:
            pass
        # 尝试常见中文格式
        for fmt in ("%Y/%m/%d", "%Y-%m-%d", "%Y年%m月%d日", "%m/%d/%Y"):
            try:
                return datetime.strptime(value_str, fmt).date()
            except ValueError:
                continue
        logger.warning("无法解析日期字符串: %r", value_str)
        return None
    return None
