"""阿根廷 cattle 适配器 _safe_identifier 回归测试。

背景：2026-09-07 修复。旧实现要求列名首字符必须为字母/下划线，
导致以数字开头的合法列名（如 IPCVA pie 表价格区间列 "390_430"）被错误
降级成 "col"，INSERT 拼出错误列名、整表 0 行入库。本测试锁定修复后的行为。
"""

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters import (
    argentina_ipcva,
    argentina_mag,
)


@pytest.mark.parametrize(
    "value,expected",
    [
        # 以数字开头的价格区间列（核心回归点）
        ("390_430", "390_430"),
        # 带西语变音的契约列名（é 属 isalnum）
        ("Novillo_de_Exportación", "Novillo_de_Exportación"),
        ("Especiales", "Especiales"),
        # 空串 → 回退 fallback
        ("", "col"),
        # 含 SQL 危险字符 → 回退 fallback（防注入）
        ("a;b", "col"),
        ("col with space", "col"),
    ],
)
def test_ipcva_safe_identifier(value, expected):
    assert argentina_ipcva._safe_identifier(value) == expected


def test_ipcva_safe_identifier_matches_mag():
    """mag 模块使用同一修复，行为应一致（防止同类缺陷复现）。"""
    for value, expected in [
        ("390_430", "390_430"),
        ("a;b", "col"),
        ("", "col"),
    ]:
        assert argentina_mag._safe_identifier(value) == expected
