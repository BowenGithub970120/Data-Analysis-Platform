"""Cattle Global 分页上限配置 —— CP2 调整。

历史分页上限 100（= 50000 行）过大，全表拉取会 OOM。
CP2 收紧到 8 页（= 8 × 500 = 4000 行）以满足 PRD §7.1
"95% 请求走采样" + T10 性能要求。

大表（nass_cattle_data / euro_meat_prod / mla_report6_indicators_by_saleyard /
inac_weekly_dressing_dcp3_bdd）已切到 /sample 顶层接口，常规分页不再需要全量。

调整日期：2026-07-08（CP2）
"""

from __future__ import annotations

# 分页最大页数（CP2: 100 → 8）
# 配合 page_size=500 → 单次最大拉取 4000 行
MAX_PAGE: int = 8

# 单次分页最大条数（保留 le=10000，跨国源带 filter 时仍可拿全）
MAX_PAGE_SIZE: int = 10000

# 采样接口单次 topN 上限（防 OOM；URU 周度出肉率 13 年 30K 行需要放宽）
SAMPLE_TOP_N_LIMIT: int = 50000
