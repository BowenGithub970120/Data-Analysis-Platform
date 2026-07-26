"""
公共验证器
============

为含日期字段的工作流节点 InputModel 提供统一的日期格式与范围校验。
"""

from datetime import datetime


def validate_date_format(v: str) -> str:
    """验证日期格式 YYYYMMDD 或 YYYY-MM-DD

    Args:
        v: 日期字符串

    Returns:
        原始日期字符串（校验通过后原样返回）

    Raises:
        ValueError: 日期为空或格式无效
    """
    if not v:
        raise ValueError("日期不能为空")
    try:
        datetime.strptime(v, "%Y%m%d")
    except ValueError:
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"日期格式无效: {v}，请使用 YYYYMMDD 或 YYYY-MM-DD 格式")
    return v


def _normalize_date(v: str) -> str:
    """将日期字符串统一为 YYYYMMDD 格式

    Args:
        v: 日期字符串（支持 YYYYMMDD 或 YYYY-MM-DD）

    Returns:
        YYYYMMDD 格式的日期字符串
    """
    if "-" in v:
        return v[:4] + v[5:7] + v[8:10]
    return v


def validate_date_range(start: str, end: str, max_years: int = 3) -> None:
    """验证日期范围

    Args:
        start: 开始日期
        end: 结束日期
        max_years: 最大允许年限，默认 3 年

    Raises:
        ValueError: 结束日期不晚于开始日期、跨度过长、或结束日期超过今天
    """
    start_norm = _normalize_date(start)
    end_norm = _normalize_date(end)

    start_dt = datetime.strptime(start_norm, "%Y%m%d")
    end_dt = datetime.strptime(end_norm, "%Y%m%d")

    if end_dt <= start_dt:
        raise ValueError(f"结束日期({end})必须晚于开始日期({start})")

    days = (end_dt - start_dt).days
    max_days = max_years * 365
    if days > max_days:
        raise ValueError(f"时间跨度过长({days}天)，最多支持{max_years}年({max_days}天)")

    if end_dt > datetime.now():
        raise ValueError(f"结束日期({end})不能超过今天")
