"""Shipping 数据获取适配器层。

每个数据源的 HTTP+解析逻辑封装为独立 adapter 纯函数，
通过 Collector._fetch_external() 钩子调用。

适配器：
- cicfi_adapter  — CICFI 中国进口集装箱运价指数（SSE 中文站 HTML 解析）
- scfi_adapter   — SCFI 上海出口集装箱运价指数（SSE 中文站 HTML 解析）
- ccfi_adapter   — CCFI 中国出口集装箱运价指数（SSE 中文站/英文站 HTML 解析）
- bdi_adapter    — BDI 波罗的海干散货指数（stockq.org HTML 解析）
- bdti_adapter   — BDTI 波罗的海油轮运价指数（stockq.org HTML 解析）

每个 adapter 函数签名：async fetch_xxx(db_path: str) -> dict[str, int]
返回 {"inserted": N, "skipped": N, "errors": N}
"""

from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdi_adapter import fetch_bdi
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.bdti_adapter import fetch_bdti
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.ccfi_adapter import fetch_ccfi
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.cicfi_adapter import fetch_cicfi
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.scfi_adapter import fetch_scfi

__all__ = [
    "fetch_cicfi",
    "fetch_scfi",
    "fetch_ccfi",
    "fetch_bdi",
    "fetch_bdti",
]
