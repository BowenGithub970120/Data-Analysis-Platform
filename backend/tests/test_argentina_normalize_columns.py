"""P3 根因修复回归测试：阿根廷列名归一化（小写 + 去重音）。

验证 _base_repositories.normalize_column_name / normalize_columns 与前端消费端
（argentina-data.ts / argentina-labels.ts / extractors-core.ts）约定的归一化键逐字一致：

  - 'Período'                 -> 'periodo'
  - 'TRANSFORMACIÓN / Faena Total País (Cabezas)'
                             -> 'transformacion / faena total pais (cabezas)'
  - 同表重名 'Periodo' + 'Período' + 'categoria'
                             -> ['periodo', 'periodo_2', 'categoria']  (碰撞追加 _N)
  - 'p_r_e_c_i_o_s_prom'     -> 'p_r_e_c_i_o_s_prom'  (已小写，保持原样)

对应 frontend 改造清单与 column_normalization_map.txt（31 阿根廷表零碰撞）。
"""

from backend.src.apps.crawler.cattle_global.infrastructure.repositories._base_repositories import (
    normalize_column_name,
    normalize_columns,
)


def test_normalize_column_name_strips_accent_and_lowercases():
    # 前端 argentina-data.ts 现以 'periodo' 作为时间轴键读取
    assert normalize_column_name("Período") == "periodo"


def test_normalize_column_name_keeps_slashes_parens_spaces():
    # 长列名（含空格/斜杠/括号）仅去大小写与重音组合标记，结构与空格逐字保留
    assert (
        normalize_column_name("TRANSFORMACIÓN / Faena Total País (Cabezas)")
        == "transformacion / faena total pais (cabezas)"
    )


def test_normalize_columns_appends_suffix_on_collision():
    # 同表内 'Periodo' 与 'Período' 归一化后均为 'periodo'，发生碰撞追加 _2（未来防御）
    assert normalize_columns(["Periodo", "Período", "categoria"]) == [
        "periodo",
        "periodo_2",
        "categoria",
    ]


def test_normalize_column_name_preserves_already_lowercase():
    # 已小写的列名（如采集器特殊字段 p_r_e_c_i_o_s_prom）应原样保留，不做二次破坏
    assert normalize_column_name("p_r_e_c_i_o_s_prom") == "p_r_e_c_i_o_s_prom"
