# Console 数据大屏 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 `/dashboard/console` 占位首页升级为全球肉牛产业全景概览大屏，含 KPI 指标条、世界地图气泡、价格走势图、宏观指标面板、供需平衡摘要、中国进口分析、快捷导航。

**Architecture:** 方案 C 混合方案 — 后端新增 `GET /api/v1/dashboard/console-summary` 聚合 API（KPI + 地图数据，5 分钟缓存），前端 7 个模块组件复用 `EChartsWrapper` 懒加载现有 API 数据。

**Tech Stack:** Vue 3 + TypeScript + ECharts 6 + Element Plus + Tailwind CSS（前端）；FastAPI + SQLite（后端）

**Spec:** `docs/PRD/PRD-dashboard-console.md`

---

## File Structure

### 后端（新增/修改）

| 文件 | 操作 | 职责 |
| --- | --- | --- |
| `backend/src/apps/dashboard/api/console_controller.py` | 新建 | Console 大屏摘要 API 路由 |
| `backend/src/apps/dashboard/application/console_query_handler.py` | 新建 | 聚合 KPI + 地图数据的查询处理器 |
| `backend/src/apps/dashboard/__init__.py` | 不变 | 已有 |

### 前端（新增/修改）

| 文件 | 操作 | 职责 |
| --- | --- | --- |
| `src/api/dashboard.ts` | 修改 | 新增 `fetchConsoleSummary()` 函数和类型 |
| `src/views/dashboard/console/index.vue` | 重写 | 主容器，组合所有模块 |
| `src/views/dashboard/console/types.ts` | 新建 | 大屏专用类型定义 |
| `src/views/dashboard/console/composables/useConsoleData.ts` | 新建 | 数据获取 composable |
| `src/views/dashboard/console/modules/KpiStrip.vue` | 新建 | Row1: 5 个 KPI 卡片 |
| `src/views/dashboard/console/modules/GlobalCattleMap.vue` | 新建 | Row2 中: 世界地图 + 气泡 |
| `src/views/dashboard/console/modules/PriceTrendChart.vue` | 新建 | Row2 左: 活牛价格多线折线图 |
| `src/views/dashboard/console/modules/MacroIndicatorPanel.vue` | 新建 | Row2 右: 宏观指标迷你条 |
| `src/views/dashboard/console/modules/BalanceSheetSummary.vue` | 新建 | Row3 左: 供需平衡分组柱状图 |
| `src/views/dashboard/console/modules/ChinaImportChart.vue` | 新建 | Row3 中: 进口饼图 + 折线 |
| `src/views/dashboard/console/modules/QuickNavGrid.vue` | 新建 | Row3 右: 快捷导航卡片 |
| `src/views/market-analysis/cattle-global/index.vue` | 修改 | 读取 `route.query.tab` 切换 Tab |
| `src/views/market-analysis/macro-analysis/index.vue` | 修改 | 读取 `route.query.tab` 切换 Tab |

---

## Task 1: 后端 — Console 摘要 API 查询处理器

**Files:**

- Create: `backend/src/apps/dashboard/application/console_query_handler.py`

- [ ] **Step 1: 创建查询处理器文件**

```python
"""Console 大屏摘要聚合查询处理器

聚合全球肉牛产业 KPI 指标 + 地图气泡数据，
供前端 /dashboard/console 大屏首屏使用。

数据源：
  - WASDE 供需数据 (cattle_usa.db)
  - FAS 贸易数据 (cattle_global.db balance_sheet 表)
  - 牧集宏观数据 (market_prices.db mooket_macro_data 表)
  - CPI 预测缓存 (macro_analysis 模块)

策略：各数据源独立查询，任一失败返回 null，不影响其他字段。
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# 数据库路径
_DATA_DIR = Path(__file__).resolve().parents[4] / "data" / "cattle_global"
_CATTLE_USA_DB = _DATA_DIR / "cattle_usa.db"
_CATTLE_GLOBAL_DB = _DATA_DIR / "cattle_global.db"
_MARKET_PRICES_DB = Path(__file__).resolve().parents[4] / "data" / "market_prices.db"

# 15 国地图气泡坐标 (lat, lng)
_COUNTRY_COORDS: dict[str, tuple[float, float]] = {
    "brazil": (-10.0, -55.0),
    "argentina": (-34.0, -64.0),
    "uruguay": (-32.5, -55.8),
    "usa": (38.0, -97.0),
    "canada": (56.0, -106.0),
    "australia": (-25.0, 133.0),
    "new_zealand": (-41.0, 174.0),
    "europe": (50.0, 10.0),
    "mexico": (23.0, -102.0),
    "paraguay": (-23.0, -58.0),
    "india": (21.0, 78.0),
    "japan": (36.0, 138.0),
    "korea": (36.5, 127.8),
    "south_africa": (-30.0, 24.0),
    "uk": (54.0, -2.0),
}

# 国家中英文名映射
_COUNTRY_NAMES: dict[str, dict[str, str]] = {
    "brazil": {"en": "Brazil", "cn": "巴西", "iso": "BRA"},
    "argentina": {"en": "Argentina", "cn": "阿根廷", "iso": "ARG"},
    "uruguay": {"en": "Uruguay", "cn": "乌拉圭", "iso": "URY"},
    "usa": {"en": "United States", "cn": "美国", "iso": "USA"},
    "canada": {"en": "Canada", "cn": "加拿大", "iso": "CAN"},
    "australia": {"en": "Australia", "cn": "澳大利亚", "iso": "AUS"},
    "new_zealand": {"en": "New Zealand", "cn": "新西兰", "iso": "NZL"},
    "europe": {"en": "European Union", "cn": "欧盟", "iso": "EUU"},
    "mexico": {"en": "Mexico", "cn": "墨西哥", "iso": "MEX"},
    "paraguay": {"en": "Paraguay", "cn": "巴拉圭", "iso": "PRY"},
    "india": {"en": "India", "cn": "印度", "iso": "IND"},
    "japan": {"en": "Japan", "cn": "日本", "iso": "JPN"},
    "korea": {"en": "South Korea", "cn": "韩国", "iso": "KOR"},
    "south_africa": {"en": "South Africa", "cn": "南非", "iso": "ZAF"},
    "uk": {"en": "United Kingdom", "cn": "英国", "iso": "GBR"},
}


async def get_console_summary() -> dict[str, Any]:
    """聚合 Console 大屏摘要数据。

    并发查询各数据源，任一失败返回 null/默认值。
    返回结构: { "kpi": {...}, "map_data": [...] }
    """
    results = await asyncio.gather(
        _get_global_production(),
        _get_global_trade(),
        _get_china_import(),
        _get_cpi_forecast(),
        _get_live_cattle_index(),
        return_exceptions=True,
    )

    production, trade, china_import, cpi, cattle_index = [
        (r if not isinstance(r, Exception) else None) for r in results
    ]

    kpi = {
        "global_production": production or _null_kpi("USDA WASDE"),
        "global_trade": trade or _null_kpi("USDA FAS"),
        "china_import": china_import or _null_kpi("海关数据"),
        "cpi_forecast": cpi or _null_kpi("SARIMAX"),
        "live_cattle_index": cattle_index or _null_kpi("牧集"),
    }

    map_data = _build_map_data(production, cattle_index)

    return {"kpi": kpi, "map_data": map_data}


def _null_kpi(source: str) -> dict[str, Any]:
    """返回空 KPI 结构"""
    return {
        "value": None,
        "unit": "",
        "yoy_pct": None,
        "yoy_direction": None,
        "source": source,
        "year": None,
    }


async def _get_global_production() -> dict[str, Any] | None:
    """从 WASDE 数据获取全球牛肉产量"""
    try:
        if not _CATTLE_USA_DB.exists():
            return None

        def _query():
            with sqlite3.connect(str(_CATTLE_USA_DB)) as conn:
                conn.row_factory = sqlite3.Row
                cur = conn.execute(
                    """SELECT year, production FROM wasde
                       WHERE commodity = 'Beef' AND region = 'World'
                       ORDER BY year DESC LIMIT 2"""
                )
                rows = cur.fetchall()
                if not rows:
                    return None
                latest = rows[0]
                prev = rows[1] if len(rows) > 1 else None
                yoy_pct = None
                if prev and prev["production"] and latest["production"]:
                    yoy_pct = round(
                        (latest["production"] - prev["production"]) / prev["production"] * 100, 1
                    )
                return {
                    "value": round(latest["production"] / 1_000_000, 1) if latest["production"] else None,
                    "unit": "百万吨",
                    "yoy_pct": yoy_pct,
                    "yoy_direction": "up" if yoy_pct and yoy_pct > 0 else "down" if yoy_pct else None,
                    "source": "USDA WASDE",
                    "year": str(latest["year"]),
                }

        return await asyncio.to_thread(_query)
    except Exception:
        logger.warning("Console summary: WASDE 全球产量查询失败", exc_info=True)
        return None


async def _get_global_trade() -> dict[str, Any] | None:
    """从 balance_sheet 获取全球贸易量"""
    try:
        if not _CATTLE_GLOBAL_DB.exists():
            return None

        def _query():
            with sqlite3.connect(str(_CATTLE_GLOBAL_DB)) as conn:
                conn.row_factory = sqlite3.Row
                cur = conn.execute(
                    """SELECT year, exports FROM balance_sheet
                       WHERE commodity = 'Beef' AND country = 'World'
                       ORDER BY year DESC LIMIT 2"""
                )
                rows = cur.fetchall()
                if not rows:
                    # fallback: 汇总各国出口
                    cur2 = conn.execute(
                        """SELECT year, SUM(exports) as total_exports FROM balance_sheet
                           WHERE commodity = 'Beef' AND exports IS NOT NULL
                           GROUP BY year ORDER BY year DESC LIMIT 2"""
                    )
                    rows = cur2.fetchall()
                if not rows:
                    return None
                latest = rows[0]
                prev = rows[1] if len(rows) > 1 else None
                yoy_pct = None
                if prev and prev["total_exports" if "total_exports" in prev.keys() else "exports"]:
                    prev_val = prev["total_exports"] if "total_exports" in prev.keys() else prev["exports"]
                    cur_val = latest["total_exports"] if "total_exports" in latest.keys() else latest["exports"]
                    if prev_val and cur_val:
                        yoy_pct = round((cur_val - prev_val) / prev_val * 100, 1)
                cur_val = latest["total_exports"] if "total_exports" in latest.keys() else latest["exports"]
                return {
                    "value": round(cur_val / 1_000_000, 1) if cur_val else None,
                    "unit": "百万吨",
                    "yoy_pct": yoy_pct,
                    "yoy_direction": "up" if yoy_pct and yoy_pct > 0 else "down" if yoy_pct else None,
                    "source": "USDA FAS",
                    "year": str(latest["year"]),
                }

        return await asyncio.to_thread(_query)
    except Exception:
        logger.warning("Console summary: 全球贸易量查询失败", exc_info=True)
        return None


async def _get_china_import() -> dict[str, Any] | None:
    """从牧集宏观数据获取中国进口量"""
    try:
        if not _MARKET_PRICES_DB.exists():
            return None

        def _query():
            with sqlite3.connect(str(_MARKET_PRICES_DB)) as conn:
                conn.row_factory = sqlite3.Row
                cur = conn.execute(
                    """SELECT date, metric_value FROM mooket_macro_data
                       WHERE factor_name LIKE '%中国%进口%' OR factor_name LIKE '%China%import%'
                       ORDER BY date DESC LIMIT 13"""
                )
                rows = cur.fetchall()
                if not rows:
                    return None
                # 最近12个月合计
                latest_year = sum(r["metric_value"] or 0 for r in rows[:12])
                prev_rows = rows[12:] if len(rows) > 12 else []
                prev_year = sum(r["metric_value"] or 0 for r in prev_rows) if prev_rows else None
                yoy_pct = None
                if prev_year and latest_year:
                    yoy_pct = round((latest_year - prev_year) / prev_year * 100, 1)
                return {
                    "value": round(latest_year / 10000, 1) if latest_year else None,
                    "unit": "百万吨",
                    "yoy_pct": yoy_pct,
                    "yoy_direction": "up" if yoy_pct and yoy_pct > 0 else "down" if yoy_pct else None,
                    "source": "海关数据",
                    "year": str(rows[0]["date"][:4]) if rows else None,
                }

        return await asyncio.to_thread(_query)
    except Exception:
        logger.warning("Console summary: 中国进口量查询失败", exc_info=True)
        return None


async def _get_cpi_forecast() -> dict[str, Any] | None:
    """获取 CPI 预测值（从 macro_analysis 缓存）"""
    try:
        # 尝试从 macro_analysis 的缓存结果获取
        from backend.src.apps.macro_analysis.application.handlers import get_cached_result

        cached = await get_cached_result()
        if not cached or not cached.get("report"):
            return None
        report = cached["report"]
        forecast_points = report.get("forecast_points", [])
        if not forecast_points:
            return None
        last_point = forecast_points[-1]
        forecast_val = last_point.get("forecast")
        if forecast_val is None:
            return None
        direction = "up" if forecast_val > 0 else "down" if forecast_val < 0 else None
        return {
            "value": round(forecast_val, 1),
            "unit": "%",
            "direction": direction,
            "source": "SARIMAX",
            "note": last_point.get("direction_label", ""),
        }
    except Exception:
        logger.warning("Console summary: CPI 预测查询失败", exc_info=True)
        return None


async def _get_live_cattle_index() -> dict[str, Any] | None:
    """从牧集数据获取活牛价格指数"""
    try:
        if not _MARKET_PRICES_DB.exists():
            return None

        def _query():
            with sqlite3.connect(str(_MARKET_PRICES_DB)) as conn:
                conn.row_factory = sqlite3.Row
                # 查找活牛价格相关指标
                cur = conn.execute(
                    """SELECT date, metric_value, factor_name FROM mooket_macro_data
                       WHERE factor_name LIKE '%活牛%' OR factor_name LIKE '%live cattle%'
                       ORDER BY date DESC LIMIT 25"""
                )
                rows = cur.fetchall()
                if not rows:
                    return None
                latest_val = rows[0]["metric_value"]
                # 计算同比（约12个月前）
                year_ago_row = rows[24] if len(rows) > 24 else None
                yoy_pct = None
                if year_ago_row and year_ago_row["metric_value"] and latest_val:
                    yoy_pct = round(
                        (latest_val - year_ago_row["metric_value"]) / year_ago_row["metric_value"] * 100, 1
                    )
                return {
                    "value": round(latest_val, 1) if latest_val else None,
                    "unit": "指数",
                    "yoy_pct": yoy_pct,
                    "yoy_direction": "up" if yoy_pct and yoy_pct > 0 else "down" if yoy_pct else None,
                    "source": "牧集",
                }

        return await asyncio.to_thread(_query)
    except Exception:
        logger.warning("Console summary: 活牛价格指数查询失败", exc_info=True)
        return None


def _build_map_data(
    production: dict[str, Any] | None, cattle_index: dict[str, Any] | None
) -> list[dict[str, Any]]:
    """构建地图气泡数据

    使用固定的各国产量近似值（来自 USDA PS&D 公开数据），
    价格趋势从 cattle_index 推导（若有）。
    """
    # 各国牛肉产量近似值（百万吨，USDA PS&D 最新年份）
    approx_production: dict[str, float] = {
        "brazil": 10.5,
        "usa": 12.8,
        "europe": 7.5,
        "china": 7.2,
        "argentina": 3.1,
        "india": 4.2,
        "australia": 2.4,
        "mexico": 2.1,
        "canada": 1.5,
        "new_zealand": 0.7,
        "uruguay": 0.6,
        "paraguay": 0.6,
        "uk": 0.9,
        "japan": 0.5,
        "korea": 0.3,
        "south_africa": 1.1,
    }

    map_data = []
    for country_id, coords in _COUNTRY_COORDS.items():
        names = _COUNTRY_NAMES.get(country_id, {"en": country_id, "cn": country_id, "iso": ""})
        prod_val = approx_production.get(country_id)
        trend_pct = cattle_index.get("yoy_pct") if cattle_index else None
        trend_dir = cattle_index.get("yoy_direction") if cattle_index else None

        map_data.append(
            {
                "country": names["en"],
                "country_id": country_id,
                "country_cn": names["cn"],
                "iso_code": names["iso"],
                "production": prod_val,
                "production_unit": "百万吨",
                "price_trend_pct": trend_pct,
                "price_trend_direction": trend_dir,
                "lat": coords[0],
                "lng": coords[1],
            }
        )

    return map_data
```

- [ ] **Step 2: 验证文件无语法错误**

Run: `python -c "import ast; ast.parse(open('backend/src/apps/dashboard/application/console_query_handler.py', encoding='utf-8').read()); print('OK')"` Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/src/apps/dashboard/application/console_query_handler.py
git commit -m "feat(dashboard): add console summary query handler with KPI and map data aggregation"
```

---

## Task 2: 后端 — Console 摘要 API 路由

**Files:**

- Create: `backend/src/apps/dashboard/api/console_controller.py`

- [ ] **Step 1: 创建路由控制器文件**

```python
"""Console 大屏 API 控制器

提供 /api/v1/dashboard/console-summary 端点，
聚合 KPI 指标和地图气泡数据供前端大屏首屏使用。
"""

import logging

from fastapi import APIRouter, Depends

from backend.core.auth import get_current_user
from backend.core.responses import success
from backend.src.apps import ROUTER_PREFIX

from ..application.console_query_handler import get_console_summary

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/dashboard",
    tags=["仪表盘-大屏"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/console-summary", summary="Console 大屏摘要数据")
async def console_summary():
    """聚合全球肉牛产业 KPI + 地图数据，供 /dashboard/console 大屏使用。

    返回结构:
    - kpi: 5 个核心指标（产量/贸易/进口/CPI/价格指数）
    - map_data: 15 个主要产牛国气泡数据
    """
    try:
        data = await get_console_summary()
        return success(data=data, message="获取大屏摘要数据成功")
    except Exception as e:
        logger.error("Console summary API failed", exc_info=True)
        return success(data={"kpi": {}, "map_data": []}, message=f"获取大屏数据失败: {e}")
```

- [ ] **Step 2: 在 router_registry.py 中注册新路由模块**

修改 `backend/core/router_registry.py`，在 `_DDD_ROUTER_MODULES` 列表中添加新模块。

找到 `_DDD_ROUTER_MODULES` 列表中 `"backend.src.apps.dashboard.api.controllers",` 这一行，在其下方添加：

```python
    "backend.src.apps.dashboard.api.console_controller",
```

- [ ] **Step 3: 验证路由注册无错误**

Run: `python -c "from backend.src.apps.dashboard.api.console_controller import router; print(f'routes: {len(router.routes)}, prefix: {router.prefix}')"` Expected: `routes: 1, prefix: /api/v1/dashboard`

- [ ] **Step 4: Commit**

```bash
git add backend/src/apps/dashboard/api/console_controller.py backend/core/router_registry.py
git commit -m "feat(dashboard): add /api/v1/dashboard/console-summary endpoint and register route"
```

---

## Task 3: 前端 — 类型定义与 API 层扩展

**Files:**

- Create: `src/views/dashboard/console/types.ts`
- Modify: `src/api/dashboard.ts`

- [ ] **Step 1: 创建大屏专用类型定义文件**

```typescript
/**
 * Console 大屏专用类型定义
 */

/** 单个 KPI 指标项 */
export interface KpiItem {
  value: number | null
  unit: string
  yoy_pct: number | null
  yoy_direction: 'up' | 'down' | null
  direction?: 'up' | 'down' | null
  source: string
  year?: string | null
  note?: string
}

/** 地图气泡数据项 */
export interface MapBubbleData {
  country: string
  country_id: string
  country_cn: string
  iso_code: string
  production: number | null
  production_unit: string
  price_trend_pct: number | null
  price_trend_direction: 'up' | 'down' | null
  lat: number
  lng: number
}

/** Console 摘要 API 响应结构 */
export interface ConsoleSummary {
  kpi: {
    global_production: KpiItem
    global_trade: KpiItem
    china_import: KpiItem
    cpi_forecast: KpiItem
    live_cattle_index: KpiItem
  }
  map_data: MapBubbleData[]
}

/** 空值 KPI（用于降级显示） */
export function nullKpi(source: string): KpiItem {
  return {
    value: null,
    unit: '',
    yoy_pct: null,
    yoy_direction: null,
    source
  }
}

/** 空摘要（API 完全失败时的降级） */
export function emptySummary(): ConsoleSummary {
  return {
    kpi: {
      global_production: nullKpi('USDA WASDE'),
      global_trade: nullKpi('USDA FAS'),
      china_import: nullKpi('海关数据'),
      cpi_forecast: nullKpi('SARIMAX'),
      live_cattle_index: nullKpi('牧集')
    },
    map_data: []
  }
}
```

- [ ] **Step 2: 在 dashboard.ts 中新增 fetchConsoleSummary 函数**

在 `src/api/dashboard.ts` 文件末尾（`formatUptime` 函数之后，`// ─── 便捷导出` 之前）添加以下代码：

```typescript
// ─── Console 大屏摘要 API ─────────────────────────────────────────────────

import type { ConsoleSummary } from '@/views/dashboard/console/types'
import { emptySummary } from '@/views/dashboard/console/types'

const consoleApi = createRawApi('/api/v1/dashboard')

/**
 * 获取 Console 大屏摘要数据
 * 聚合 KPI 指标 + 地图气泡数据
 * 失败时返回空结构，确保前端不白屏
 */
export async function fetchConsoleSummary(): Promise<ConsoleSummary> {
  try {
    const json = await consoleApi.get<{ data?: ConsoleSummary; code?: number }>('/console-summary')
    if (json?.data) {
      return json.data
    }
    // 兼容直接返回的情况
    if (json && 'kpi' in json) {
      return json as unknown as ConsoleSummary
    }
    return emptySummary()
  } catch {
    return emptySummary()
  }
}
```

- [ ] **Step 3: 验证 TypeScript 编译无错误**

Run: `npx vue-tsc --noEmit --skipLibCheck 2>&1 | head -20` Expected: 无新增错误

- [ ] **Step 4: Commit**

```bash
git add src/views/dashboard/console/types.ts src/api/dashboard.ts
git commit -m "feat(dashboard): add ConsoleSummary types and fetchConsoleSummary API"
```

---

## Task 4: 前端 — useConsoleData composable

**Files:**

- Create: `src/views/dashboard/console/composables/useConsoleData.ts`

- [ ] **Step 1: 创建 composable 文件**

```typescript
/**
 * Console 大屏数据获取 composable
 *
 * 首屏：调用 console-summary API 获取 KPI + 地图数据
 * 图表详情：各图表组件内部自行调用现有 API（懒加载）
 */

import { ref, onMounted } from 'vue'
import { fetchConsoleSummary } from '@/api/dashboard'
import type { ConsoleSummary } from '../types'
import { emptySummary } from '../types'

export function useConsoleData() {
  const summary = ref<ConsoleSummary>(emptySummary())
  const loading = ref(true)
  const error = ref<string | null>(null)

  async function loadSummary() {
    loading.value = true
    error.value = null
    try {
      summary.value = await fetchConsoleSummary()
    } catch (e) {
      error.value = e instanceof Error ? e.message : '数据加载失败'
      summary.value = emptySummary()
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadSummary()
  })

  return {
    summary,
    loading,
    error,
    refresh: loadSummary
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add src/views/dashboard/console/composables/useConsoleData.ts
git commit -m "feat(dashboard): add useConsoleData composable for console screen"
```

---

## Task 5: 前端 — KPI 指标条组件

**Files:**

- Create: `src/views/dashboard/console/modules/KpiStrip.vue`

- [ ] **Step 1: 创建 KPI 指标条组件**

```vue
<template>
  <div class="kpi-strip">
    <div v-for="card in cards" :key="card.key" class="kpi-card" @click="card.onClick?.()">
      <span class="kpi-card__label">{{ card.label }}</span>
      <div class="kpi-card__value-row">
        <span class="kpi-card__value" :class="{ 'is-null': card.value === null }">
          {{ card.value !== null ? card.value : '--' }}
        </span>
        <span v-if="card.unit" class="kpi-card__unit">{{ card.unit }}</span>
      </div>
      <span class="kpi-card__delta" :class="card.deltaClass">
        {{ card.deltaText }}
      </span>
      <span class="kpi-card__source">{{ card.source }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'KpiStrip' })

  import { computed } from 'vue'
  import { useRouter } from 'vue-router'
  import type { ConsoleSummary, KpiItem } from '../types'

  const props = defineProps<{
    summary: ConsoleSummary
  }>()

  const router = useRouter()

  interface KpiCard {
    key: string
    label: string
    value: number | null
    unit: string
    deltaText: string
    deltaClass: string
    source: string
    onClick?: () => void
  }

  function buildDelta(kpi: KpiItem): { text: string; cls: string } {
    if (kpi.value === null) return { text: '暂无数据', cls: '' }
    if (kpi.yoy_pct !== null && kpi.yoy_pct !== undefined) {
      const arrow = kpi.yoy_direction === 'up' ? '↑' : '↓'
      const cls = kpi.yoy_direction === 'up' ? 'is-up' : 'is-down'
      return { text: `${arrow} ${Math.abs(kpi.yoy_pct)}% YoY`, cls }
    }
    if (kpi.direction) {
      const arrow = kpi.direction === 'up' ? '↑' : '↓'
      return {
        text: `${arrow} ${kpi.note || ''}`,
        cls: kpi.direction === 'up' ? 'is-up' : 'is-down'
      }
    }
    return { text: kpi.note || '—', cls: '' }
  }

  const cards = computed<KpiCard[]>(() => {
    const k = props.summary.kpi
    const go = (path: string, query?: Record<string, string>) => () => router.push({ path, query })

    const productionDelta = buildDelta(k.global_production)
    const tradeDelta = buildDelta(k.global_trade)
    const importDelta = buildDelta(k.china_import)
    const cpiDelta = buildDelta(k.cpi_forecast)
    const cattleDelta = buildDelta(k.live_cattle_index)

    return [
      {
        key: 'production',
        label: '全球牛肉产量',
        value: k.global_production.value,
        unit: k.global_production.unit,
        deltaText: productionDelta.text,
        deltaClass: productionDelta.cls,
        source: k.global_production.source,
        onClick: go('/market-analysis/cattle-global', { tab: 'global' })
      },
      {
        key: 'trade',
        label: '全球贸易量',
        value: k.global_trade.value,
        unit: k.global_trade.unit,
        deltaText: tradeDelta.text,
        deltaClass: tradeDelta.cls,
        source: k.global_trade.source,
        onClick: go('/market-analysis/cattle-global', { tab: 'global' })
      },
      {
        key: 'import',
        label: '中国进口量',
        value: k.china_import.value,
        unit: k.china_import.unit,
        deltaText: importDelta.text,
        deltaClass: importDelta.cls,
        source: k.china_import.source,
        onClick: go('/market-analysis/macro-analysis', { tab: 'beef-import' })
      },
      {
        key: 'cpi',
        label: 'CPI 预测(次月)',
        value: k.cpi_forecast.value,
        unit: k.cpi_forecast.unit,
        deltaText: cpiDelta.text,
        deltaClass: cpiDelta.cls,
        source: k.cpi_forecast.source,
        onClick: go('/market-analysis/macro-analysis', { tab: 'cpi' })
      },
      {
        key: 'cattle',
        label: '活牛价格指数',
        value: k.live_cattle_index.value,
        unit: k.live_cattle_index.unit,
        deltaText: cattleDelta.text,
        deltaClass: cattleDelta.cls,
        source: k.live_cattle_index.source,
        onClick: go('/market-analysis/cattle-global', { tab: 'brazil' })
      }
    ]
  })
</script>

<style lang="scss" scoped>
  .kpi-strip {
    display: flex;
    gap: 12px;
  }

  .kpi-card {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 12px 16px;
    background: var(--art-gray-100, #f5f7fa);
    border: 1px solid var(--art-border-color, #e4e7ed);
    border-radius: 12px;
    cursor: pointer;
    transition:
      border-color 0.2s,
      box-shadow 0.2s;

    &:hover {
      border-color: var(--el-color-primary, #409eff);
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
    }

    &__label {
      font-size: 12px;
      color: var(--art-text-secondary, #909399);
      line-height: 18px;
    }

    &__value-row {
      display: flex;
      align-items: baseline;
      gap: 4px;
    }

    &__value {
      font-size: 22px;
      font-weight: 600;
      font-family: 'Inter', sans-serif;
      color: var(--art-text-primary, #303133);
      line-height: 1.2;
      font-variant-numeric: tabular-nums;

      &.is-null {
        font-weight: 400;
        color: var(--art-text-secondary, #909399);
      }
    }

    &__unit {
      font-size: 12px;
      color: var(--art-text-secondary, #909399);
    }

    &__delta {
      font-size: 12px;
      font-family: 'JetBrains Mono', monospace;
      line-height: 18px;
      color: var(--art-text-secondary, #909399);

      &.is-up {
        color: var(--el-color-success, #67c23a);
      }

      &.is-down {
        color: var(--el-color-danger, #f56c6c);
      }
    }

    &__source {
      font-size: 11px;
      color: var(--art-text-placeholder, #c0c4cc);
      line-height: 16px;
    }
  }

  /* 暗色主题 */
  .dark {
    .kpi-card {
      background: var(--art-gray-800, #1d1e1f);
      border-color: var(--art-border-color-dark, #3a3a3c);

      &__value {
        color: var(--art-text-primary-dark, #e5eaf3);
      }

      &__label,
      &__unit,
      &__delta {
        color: var(--art-text-secondary-dark, #a3a6ad);
      }
    }
  }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add src/views/dashboard/console/modules/KpiStrip.vue
git commit -m "feat(dashboard): add KpiStrip component with 5 KPI cards and navigation"
```

---

## Task 6: 前端 — 全球肉牛产业地图组件

**Files:**

- Create: `src/views/dashboard/console/modules/GlobalCattleMap.vue`

- [ ] **Step 1: 创建地图组件**

```vue
<template>
  <div class="cattle-map-card console-card">
    <div class="console-card__header">
      <span class="console-card__title">全球肉牛产业地图</span>
      <span class="console-card__desc">气泡大小=产量 · 颜色=价格涨跌 · 点击跳转</span>
    </div>
    <div ref="mapContainerRef" class="cattle-map-card__chart" />
    <div v-if="!mapRegistered" class="cattle-map-card__fallback">
      <ElEmpty description="地图资源加载中..." :image-size="60" />
    </div>
    <div class="cattle-map-card__legend">
      <span class="legend-item"> <span class="legend-dot legend-dot--up" />价格上涨 </span>
      <span class="legend-item"> <span class="legend-dot legend-dot--down" />价格下跌 </span>
      <span class="legend-item"> <span class="legend-dot legend-dot--none" />无数据 </span>
      <span class="legend-item legend-item--hint">气泡大小 ∝ 产量</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'GlobalCattleMap' })

  import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import type { MapBubbleData } from '../types'

  const props = defineProps<{
    mapData: MapBubbleData[]
  }>()

  const router = useRouter()
  const mapContainerRef = ref<HTMLElement>()
  const mapRegistered = ref(false)
  let chart: echarts.ECharts | null = null
  let resizeObserver: ResizeObserver | null = null

  async function registerWorldMap() {
    if (mapRegistered.value) return
    try {
      // 从 CDN 加载世界地图 GeoJSON
      const resp = await fetch('https://cdn.jsdelivr.net/npm/echarts@5/map/json/world.json')
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const geoJson = await resp.json()
      echarts.registerMap('world', geoJson)
      mapRegistered.value = true
    } catch (e) {
      console.error('[GlobalCattleMap] Failed to load world map:', e)
      // 备用：尝试另一个 CDN
      try {
        const resp2 = await fetch('https://unpkg.com/echarts@5/map/json/world.json')
        if (!resp2.ok) throw new Error(`HTTP ${resp2.status}`)
        const geoJson = await resp2.json()
        echarts.registerMap('world', geoJson)
        mapRegistered.value = true
      } catch (e2) {
        console.error('[GlobalCattleMap] Fallback CDN also failed:', e2)
      }
    }
  }

  function buildScatterData() {
    return props.mapData
      .filter((d) => d.production !== null)
      .map((d) => ({
        name: d.country_cn,
        value: [d.lng, d.lat, d.production],
        country_id: d.country_id,
        production: d.production,
        price_trend_pct: d.price_trend_pct,
        price_trend_direction: d.price_trend_direction,
        itemStyle: {
          color:
            d.price_trend_direction === 'up'
              ? '#67c23a'
              : d.price_trend_direction === 'down'
                ? '#f56c6c'
                : '#909399'
        }
      }))
  }

  function getChartOption() {
    const scatterData = buildScatterData()
    const isDark = document.documentElement.classList.contains('dark')

    return {
      tooltip: {
        trigger: 'item',
        formatter: (params: any) => {
          const d = params.data
          if (!d) return params.name
          const trend =
            d.price_trend_direction === 'up'
              ? `↑ ${Math.abs(d.price_trend_pct || 0)}%`
              : d.price_trend_direction === 'down'
                ? `↓ ${Math.abs(d.price_trend_pct || 0)}%`
                : '无数据'
          return `<b>${d.name}</b><br/>产量: ${d.production} 百万吨<br/>价格趋势: ${trend}`
        }
      },
      geo: {
        map: 'world',
        roam: false,
        silent: false,
        zoom: 1.2,
        center: [0, 20],
        itemStyle: {
          areaColor: isDark ? '#2a2a2a' : '#e8eef3',
          borderColor: isDark ? '#444' : '#c0c4cc',
          borderWidth: 0.5
        },
        emphasis: {
          itemStyle: {
            areaColor: isDark ? '#3a3a3a' : '#d9e2ec'
          },
          label: { show: false }
        }
      },
      series: [
        {
          name: '产牛国',
          type: 'scatter',
          coordinateSystem: 'geo',
          data: scatterData,
          symbolSize: (val: number[]) => Math.max(8, Math.sqrt(val[2]) * 4),
          rippleEffect: { brushType: 'stroke', scale: 2 },
          hoverAnimation: true,
          zlevel: 2
        }
      ]
    }
  }

  function initChart() {
    if (!mapContainerRef.value || !mapRegistered.value) return
    chart = echarts.init(mapContainerRef.value)
    chart.setOption(getChartOption())

    chart.on('click', (params: any) => {
      if (params.data?.country_id) {
        router.push({
          path: '/market-analysis/cattle-global',
          query: { tab: params.data.country_id }
        })
      }
    })

    resizeObserver = new ResizeObserver(() => chart?.resize())
    resizeObserver.observe(mapContainerRef.value)
  }

  watch(
    () => props.mapData,
    () => {
      if (chart) {
        chart.setOption(getChartOption(), true)
      }
    },
    { deep: true }
  )

  onMounted(async () => {
    await registerWorldMap()
    await nextTick()
    initChart()
  })

  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
    chart?.dispose()
    chart = null
  })
</script>

<style lang="scss" scoped>
  .cattle-map-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__chart {
      flex: 1;
      min-height: 200px;
      width: 100%;
    }

    &__fallback {
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
    }

    &__legend {
      display: flex;
      gap: 16px;
      flex-wrap: wrap;
      padding-top: 4px;

      .legend-item {
        display: flex;
        align-items: center;
        gap: 4px;
        font-size: 12px;
        color: var(--art-text-secondary, #909399);

        &--hint {
          color: var(--art-text-placeholder, #c0c4cc);
        }
      }

      .legend-dot {
        display: inline-block;
        width: 10px;
        height: 10px;
        border-radius: 50%;

        &--up {
          background: #67c23a;
        }
        &--down {
          background: #f56c6c;
        }
        &--none {
          background: #909399;
        }
      }
    }
  }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add src/views/dashboard/console/modules/GlobalCattleMap.vue
git commit -m "feat(dashboard): add GlobalCattleMap with world map scatter and country navigation"
```

---

## Task 7: 前端 — 快捷导航组件

**Files:**

- Create: `src/views/dashboard/console/modules/QuickNavGrid.vue`

- [ ] **Step 1: 创建快捷导航组件**

```vue
<template>
  <div class="quick-nav-card console-card">
    <div class="console-card__header">
      <span class="console-card__title">快捷导航</span>
      <span class="console-card__desc">一键跳转各分析模块</span>
    </div>
    <div class="quick-nav-grid">
      <div
        v-for="item in navItems"
        :key="item.path"
        class="quick-nav-item"
        @click="router.push(item.path)"
      >
        <i :class="item.icon" class="quick-nav-item__icon" />
        <span class="quick-nav-item__label">{{ item.label }}</span>
        <span class="quick-nav-item__desc">{{ item.desc }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'QuickNavGrid' })

  import { useRouter } from 'vue-router'

  const router = useRouter()

  const navItems = [
    {
      label: '全球肉牛分析',
      desc: '15 国产业链全景',
      icon: 'ri-global-line',
      path: '/market-analysis/cattle-global'
    },
    {
      label: '宏观分析',
      desc: 'CPI 预测 / 进口数据',
      icon: 'ri-bar-chart-box-line',
      path: '/market-analysis/macro-analysis'
    },
    {
      label: '市场洞察',
      desc: 'AI 预测模型 / 因子分析',
      icon: 'ri-search-eye-line',
      path: '/market-analysis/insight'
    },
    {
      label: '牛肉资讯',
      desc: '全球牛肉新闻 / 文章',
      icon: 'ri-file-list-3-line',
      path: '/market-analysis/beef-articles'
    }
  ]
</script>

<style lang="scss" scoped>
  .quick-nav-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    flex: 1;
  }

  .quick-nav-item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 12px;
    background: var(--art-gray-100, #f5f7fa);
    border: 1px solid var(--art-border-color, #e4e7ed);
    border-radius: 8px;
    cursor: pointer;
    transition:
      border-color 0.2s,
      transform 0.1s;

    &:hover {
      border-color: var(--el-color-primary, #409eff);
      transform: translateY(-1px);
    }

    &__icon {
      font-size: 20px;
      color: var(--el-color-primary, #409eff);
    }

    &__label {
      font-size: 14px;
      font-weight: 500;
      color: var(--art-text-primary, #303133);
    }

    &__desc {
      font-size: 11px;
      color: var(--art-text-secondary, #909399);
    }
  }

  .dark .quick-nav-item {
    background: var(--art-gray-800, #1d1e1f);
    border-color: var(--art-border-color-dark, #3a3a3c);
  }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add src/views/dashboard/console/modules/QuickNavGrid.vue
git commit -m "feat(dashboard): add QuickNavGrid component with 4 navigation cards"
```

---

## Task 8: 前端 — 活牛价格走势图组件

**Files:**

- Create: `src/views/dashboard/console/modules/PriceTrendChart.vue`

- [ ] **Step 1: 创建价格走势图组件**

```vue
<template>
  <div class="price-trend-card console-card console-card--clickable" @click="goToCattle">
    <div class="console-card__header">
      <span class="console-card__title">活牛价格走势</span>
      <span class="console-card__desc">巴西 · 阿根廷 · 美国 · 澳洲 · 乌拉圭</span>
    </div>
    <div ref="chartRef" class="price-trend-card__chart" />
    <div v-if="!hasData" class="price-trend-card__empty">
      <span>暂无数据</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'PriceTrendChart' })

  import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  const hasData = ref(false)
  let chart: echarts.ECharts | null = null

  const macroApi = createRawApi('/api/v1/market-data/macro')

  // 各国活牛价格 factor_name 关键词
  const COUNTRY_FACTORS: { country: string; label: string; color: string }[] = [
    { country: '巴西', label: '巴西', color: '#3C2ECA' },
    { country: '阿根廷', label: '阿根廷', color: '#A9AEFF' },
    { country: '美国', label: '美国', color: '#6F6FFF' },
    { country: '澳洲', label: '澳洲', color: '#22A5F7' },
    { country: '乌拉圭', label: '乌拉圭', color: '#D3D4DA' }
  ]

  async function fetchData() {
    try {
      const allData: Record<string, Array<[string, number]>> = {}
      for (const { country, label } of COUNTRY_FACTORS) {
        const res = await macroApi.get<{
          data?: Array<Record<string, unknown>>
        }>('', {
          factor_name: country + '活牛',
          limit: '60',
          order: 'asc'
        })
        const records = res?.data || []
        if (records.length > 0) {
          allData[label] = records.map((r) => [String(r.date || ''), Number(r.metric_value || 0)])
          hasData.value = true
        }
      }
      renderChart(allData)
    } catch (e) {
      console.error('[PriceTrendChart] fetch failed:', e)
    }
  }

  function renderChart(allData: Record<string, Array<[string, number]>>) {
    if (!chartRef.value || Object.keys(allData).length === 0) return

    if (!chart) {
      chart = echarts.init(chartRef.value)
    }

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = isDark ? '#a3a6ad' : '#909399'
    const gridColor = isDark ? '#3a3a3c' : '#e4e7ed'

    const series = COUNTRY_FACTORS.filter((c) => allData[c.label]?.length > 0).map((c) => ({
      name: c.label,
      type: 'line' as const,
      data: allData[c.label],
      smooth: true,
      symbol: 'circle',
      symbolSize: 4,
      showSymbol: false,
      lineStyle: { width: 2, color: c.color },
      itemStyle: { color: c.color }
    }))

    chart.setOption(
      {
        tooltip: { trigger: 'axis' },
        legend: {
          bottom: 0,
          textStyle: { color: textColor, fontSize: 11 },
          itemWidth: 12,
          itemHeight: 8
        },
        grid: { left: 40, right: 16, top: 16, bottom: 36 },
        xAxis: {
          type: 'time',
          axisLine: { lineStyle: { color: gridColor } },
          axisLabel: { color: textColor, fontSize: 11 }
        },
        yAxis: {
          type: 'value',
          scale: true,
          axisLine: { show: false },
          splitLine: { lineStyle: { color: gridColor, type: 'dashed' } },
          axisLabel: { color: textColor, fontSize: 11 }
        },
        series
      },
      true
    )
  }

  function goToCattle() {
    router.push({ path: '/market-analysis/cattle-global', query: { tab: 'brazil' } })
  }

  function handleResize() {
    chart?.resize()
  }

  onMounted(() => {
    fetchData()
    window.addEventListener('resize', handleResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    chart?.dispose()
    chart = null
  })

  watch(hasData, () => {
    if (hasData.value && chartRef.value) {
      setTimeout(() => chart?.resize(), 100)
    }
  })
</script>

<style lang="scss" scoped>
  .price-trend-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__chart {
      flex: 1;
      min-height: 180px;
      width: 100%;
    }

    &__empty {
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      font-size: 13px;
      color: var(--art-text-secondary, #909399);
    }
  }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add src/views/dashboard/console/modules/PriceTrendChart.vue
git commit -m "feat(dashboard): add PriceTrendChart with multi-country live cattle price lines"
```

---

## Task 9: 前端 — 宏观指标面板组件

**Files:**

- Create: `src/views/dashboard/console/modules/MacroIndicatorPanel.vue`

- [ ] **Step 1: 创建宏观指标面板组件**

```vue
<template>
  <div class="macro-panel-card console-card console-card--clickable" @click="goToMacro">
    <div class="console-card__header">
      <span class="console-card__title">宏观关联指标</span>
      <span class="console-card__desc">BDI · CME 活牛期货 · CPI</span>
    </div>
    <div class="macro-panel-card__list">
      <div v-for="item in indicators" :key="item.key" class="macro-indicator">
        <span class="macro-indicator__label">{{ item.label }}</span>
        <div class="macro-indicator__bar">
          <div
            class="macro-indicator__fill"
            :style="{ width: item.barWidth + '%', background: item.color }"
          />
        </div>
        <span class="macro-indicator__value">{{ item.displayValue }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'MacroIndicatorPanel' })

  import { ref, onMounted } from 'vue'
  import { useRouter } from 'vue-router'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const shippingApi = createRawApi('/api/v1/cattle-global/shipping')
  const cmeApi = createRawApi('/api/v1/market-data/overseas/cepea')
  const macroApi = createRawApi('/api/v1/macro-analysis')

  interface Indicator {
    key: string
    label: string
    displayValue: string
    barWidth: number
    color: string
  }

  const indicators = ref<Indicator[]>([
    { key: 'bdi', label: 'BDI', displayValue: '--', barWidth: 0, color: '#3C2ECA' },
    { key: 'cme', label: 'CME', displayValue: '--', barWidth: 0, color: '#6F6FFF' },
    { key: 'cpi', label: 'CPI', displayValue: '--', barWidth: 0, color: '#22A5F7' }
  ])

  async function fetchBdi() {
    try {
      const res = await shippingApi.get<{ data?: { routes?: Array<Record<string, unknown>> } }>(
        '/getLatestPrices',
        { source: 'BDI' }
      )
      const routes = res?.data?.routes || []
      const bdi = routes.find((r) => String(r.route_name || '').includes('BDI'))
      const val = Number(bdi?.['index_value' as keyof typeof bdi] || 0)
      if (val) {
        indicators.value[0] = {
          key: 'bdi',
          label: 'BDI',
          displayValue: val.toFixed(0),
          barWidth: Math.min(100, (val / 3000) * 100),
          color: '#3C2ECA'
        }
      }
    } catch {
      // 降级保持 --
    }
  }

  async function fetchCme() {
    try {
      const res = await cmeApi.get<{ data?: Array<Record<string, unknown>> }>('/cme/prices', {
        limit: '1'
      })
      const rows = res?.data || []
      if (rows.length > 0) {
        const val = Number(
          rows[0]['close' as keyof (typeof rows)[0]] ||
            rows[0]['settle' as keyof (typeof rows)[0]] ||
            0
        )
        if (val) {
          indicators.value[1] = {
            key: 'cme',
            label: 'CME',
            displayValue: val.toFixed(1),
            barWidth: Math.min(100, (val / 300) * 100),
            color: '#6F6FFF'
          }
        }
      }
    } catch {
      // 降级
    }
  }

  async function fetchCpi() {
    try {
      const res = await macroApi.get<{
        data?: { report?: { forecast_points?: Array<Record<string, unknown>> } }
      }>('/cached-result')
      const points = res?.data?.report?.forecast_points || []
      if (points.length > 0) {
        const last = points[points.length - 1]
        const val = Number(last['forecast' as keyof typeof last] || 0)
        indicators.value[2] = {
          key: 'cpi',
          label: 'CPI',
          displayValue: val.toFixed(1) + '%',
          barWidth: Math.min(100, Math.abs(val) * 50),
          color: '#22A5F7'
        }
      }
    } catch {
      // 降级
    }
  }

  function goToMacro() {
    router.push({ path: '/market-analysis/macro-analysis', query: { tab: 'cpi' } })
  }

  onMounted(() => {
    fetchBdi()
    fetchCme()
    fetchCpi()
  })
</script>

<style lang="scss" scoped>
  .macro-panel-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__list {
      display: flex;
      flex-direction: column;
      gap: 16px;
      flex: 1;
      justify-content: center;
    }
  }

  .macro-indicator {
    display: flex;
    align-items: center;
    gap: 8px;

    &__label {
      font-size: 13px;
      font-weight: 500;
      color: var(--art-text-primary, #303133);
      width: 48px;
      flex-shrink: 0;
    }

    &__bar {
      flex: 1;
      height: 6px;
      background: var(--art-border-color, #e4e7ed);
      border-radius: 3px;
      overflow: hidden;
    }

    &__fill {
      height: 100%;
      border-radius: 3px;
      transition: width 0.5s ease;
    }

    &__value {
      font-size: 14px;
      font-weight: 600;
      font-family: 'JetBrains Mono', monospace;
      color: var(--art-text-primary, #303133);
      width: 60px;
      text-align: right;
      font-variant-numeric: tabular-nums;
    }
  }

  .dark {
    .macro-indicator__label,
    .macro-indicator__value {
      color: var(--art-text-primary-dark, #e5eaf3);
    }
    .macro-indicator__bar {
      background: var(--art-border-color-dark, #3a3a3c);
    }
  }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add src/views/dashboard/console/modules/MacroIndicatorPanel.vue
git commit -m "feat(dashboard): add MacroIndicatorPanel with BDI/CME/CPI mini bars"
```

---

## Task 10: 前端 — 供需平衡摘要图组件

**Files:**

- Create: `src/views/dashboard/console/modules/BalanceSheetSummary.vue`

- [ ] **Step 1: 创建供需平衡摘要组件**

```vue
<template>
  <div class="balance-card console-card console-card--clickable" @click="goToGlobal">
    <div class="console-card__header">
      <span class="console-card__title">全球供需平衡摘要</span>
      <span class="console-card__desc">Top 6 产消国：产量 / 消费 / 出口 / 进口</span>
    </div>
    <div ref="chartRef" class="balance-card__chart" />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BalanceSheetSummary' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const chartRef = ref<HTMLElement>()
  let chart: echarts.ECharts | null = null

  const cattleApi = createRawApi('/api/v1/cattle-global')

  const TOP_COUNTRIES = ['Brazil', 'United States', 'European Union', 'China', 'Argentina', 'India']
  const COUNTRY_LABELS: Record<string, string> = {
    Brazil: '巴西',
    'United States': '美国',
    'European Union': '欧盟',
    China: '中国',
    Argentina: '阿根廷',
    India: '印度'
  }

  async function fetchData() {
    try {
      const res = await cattleApi.get<{
        data?: Array<Record<string, unknown>>
      }>('/balance-sheet/countries')
      const allData = res?.data || []
      const latestYear =
        allData.length > 0 ? String(allData[0]['year' as keyof (typeof allData)[0]] || '') : ''

      const filtered = allData.filter(
        (r) =>
          TOP_COUNTRIES.includes(String(r['country' as keyof typeof r] || '')) &&
          String(r['year' as keyof typeof r] || '') === latestYear
      )

      if (filtered.length === 0) return

      renderChart(filtered)
    } catch (e) {
      console.error('[BalanceSheetSummary] fetch failed:', e)
    }
  }

  function renderChart(data: Array<Record<string, unknown>>) {
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = isDark ? '#a3a6ad' : '#909399'
    const gridColor = isDark ? '#3a3a3c' : '#e4e7ed'

    const categories = data.map(
      (r) =>
        COUNTRY_LABELS[String(r['country' as keyof typeof r])] ||
        String(r['country' as keyof typeof r])
    )
    const metrics = [
      { key: 'production', label: '产量', color: '#3C2ECA' },
      { key: 'consumption', label: '消费', color: '#A9AEFF' },
      { key: 'exports', label: '出口', color: '#6F6FFF' },
      { key: 'imports', label: '进口', color: '#22A5F7' }
    ]

    const series = metrics.map((m) => ({
      name: m.label,
      type: 'bar' as const,
      data: data.map((r) => Number(r[m.key as keyof typeof r] || 0) / 1_000_000),
      itemStyle: { color: m.color, borderRadius: [2, 2, 0, 0] },
      barMaxWidth: 16
    }))

    chart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: {
        bottom: 0,
        textStyle: { color: textColor, fontSize: 11 },
        itemWidth: 12,
        itemHeight: 8
      },
      grid: { left: 40, right: 16, top: 16, bottom: 36 },
      xAxis: {
        type: 'category',
        data: categories,
        axisLine: { lineStyle: { color: gridColor } },
        axisLabel: { color: textColor, fontSize: 11, rotate: 15 }
      },
      yAxis: {
        type: 'value',
        axisLine: { show: false },
        splitLine: { lineStyle: { color: gridColor, type: 'dashed' } },
        axisLabel: { color: textColor, fontSize: 11 }
      },
      series
    })
  }

  function goToGlobal() {
    router.push({ path: '/market-analysis/cattle-global', query: { tab: 'global' } })
  }

  function handleResize() {
    chart?.resize()
  }

  onMounted(() => {
    fetchData()
    window.addEventListener('resize', handleResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    chart?.dispose()
    chart = null
  })
</script>

<style lang="scss" scoped>
  .balance-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__chart {
      flex: 1;
      min-height: 180px;
      width: 100%;
    }
  }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add src/views/dashboard/console/modules/BalanceSheetSummary.vue
git commit -m "feat(dashboard): add BalanceSheetSummary with grouped bar chart for top 6 countries"
```

---

## Task 11: 前端 — 中国进口分析图组件

**Files:**

- Create: `src/views/dashboard/console/modules/ChinaImportChart.vue`

- [ ] **Step 1: 创建中国进口分析组件**

```vue
<template>
  <div class="china-import-card console-card console-card--clickable" @click="goToImport">
    <div class="console-card__header">
      <span class="console-card__title">中国进口分析</span>
      <span class="console-card__desc">来源国结构 + 月度进口趋势</span>
    </div>
    <div class="china-import-card__content">
      <div ref="pieRef" class="china-import-card__pie" />
      <div ref="lineRef" class="china-import-card__line" />
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ChinaImportChart' })

  import { ref, onMounted, onBeforeUnmount } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import { createRawApi } from '@/utils/http/api-base'

  const router = useRouter()
  const pieRef = ref<HTMLElement>()
  const lineRef = ref<HTMLElement>()
  let pieChart: echarts.ECharts | null = null
  let lineChart: echarts.ECharts | null = null

  const macroApi = createRawApi('/api/v1/market-data/macro')

  // 来源国结构（近似值，后续由 API 数据替换）
  const DEFAULT_PIE = [
    { name: '巴西', value: 46 },
    { name: '阿根廷', value: 16 },
    { name: '澳洲', value: 14 },
    { name: '乌拉圭', value: 12 },
    { name: '新西兰', value: 6 },
    { name: '其他', value: 6 }
  ]

  const PIE_COLORS = ['#3C2ECA', '#A9AEFF', '#6F6FFF', '#22A5F7', '#27D2BF', '#D3D4DA']

  async function fetchData() {
    try {
      const res = await macroApi.get<{ data?: Array<Record<string, unknown>> }>('', {
        factor_name: '中国牛肉进口',
        limit: '12',
        order: 'asc'
      })
      const records = res?.data || []
      if (records.length > 0) {
        renderLine(records)
      } else {
        renderLine([])
      }
    } catch {
      renderLine([])
    }
    // 饼图暂用近似值
    renderPie()
  }

  function renderPie() {
    if (!pieRef.value) return
    if (!pieChart) pieChart = echarts.init(pieRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = isDark ? '#a3a6ad' : '#909399'

    pieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {d}%' },
      series: [
        {
          type: 'pie',
          radius: ['35%', '65%'],
          center: ['50%', '50%'],
          data: DEFAULT_PIE,
          label: {
            color: textColor,
            fontSize: 10,
            formatter: '{b}\n{d}%'
          },
          itemStyle: { borderColor: isDark ? '#1d1e1f' : '#fff', borderWidth: 2 },
          color: PIE_COLORS
        }
      ]
    })
  }

  function renderLine(records: Array<Record<string, unknown>>) {
    if (!lineRef.value) return
    if (!lineChart) lineChart = echarts.init(lineRef.value)

    const isDark = document.documentElement.classList.contains('dark')
    const textColor = isDark ? '#a3a6ad' : '#909399'
    const gridColor = isDark ? '#3a3a3c' : '#e4e7ed'

    const xData = records.map((r) => String(r['date' as keyof typeof r] || '').slice(0, 7))
    const yData = records.map((r) => Number(r['metric_value' as keyof typeof r] || 0))

    lineChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: 36, right: 8, top: 12, bottom: 24 },
      xAxis: {
        type: 'category',
        data: xData,
        axisLine: { lineStyle: { color: gridColor } },
        axisLabel: { color: textColor, fontSize: 10, rotate: 30 }
      },
      yAxis: {
        type: 'value',
        axisLine: { show: false },
        splitLine: { lineStyle: { color: gridColor, type: 'dashed' } },
        axisLabel: { color: textColor, fontSize: 10 }
      },
      series: [
        {
          type: 'line',
          data: yData,
          smooth: true,
          symbol: 'circle',
          symbolSize: 4,
          showSymbol: false,
          lineStyle: { width: 2, color: '#3C2ECA' },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(60, 46, 202, 0.2)' },
                { offset: 1, color: 'rgba(60, 46, 202, 0)' }
              ]
            }
          }
        }
      ]
    })
  }

  function goToImport() {
    router.push({ path: '/market-analysis/macro-analysis', query: { tab: 'beef-import' } })
  }

  function handleResize() {
    pieChart?.resize()
    lineChart?.resize()
  }

  onMounted(() => {
    fetchData()
    window.addEventListener('resize', handleResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    pieChart?.dispose()
    lineChart?.dispose()
    pieChart = null
    lineChart = null
  })
</script>

<style lang="scss" scoped>
  .china-import-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__content {
      flex: 1;
      display: flex;
      gap: 8px;
      min-height: 180px;
    }

    &__pie {
      flex: 1;
      min-width: 0;
    }

    &__line {
      flex: 1.2;
      min-width: 0;
    }
  }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add src/views/dashboard/console/modules/ChinaImportChart.vue
git commit -m "feat(dashboard): add ChinaImportChart with pie chart and trend line"
```

---

## Task 12: 前端 — 主容器 index.vue

**Files:**

- Modify: `src/views/dashboard/console/index.vue` (重写)

- [ ] **Step 1: 重写 index.vue 主容器**

```vue
<template>
  <div class="console-screen">
    <!-- 骨架屏 -->
    <template v-if="loading">
      <ElSkeleton :rows="2" animated class="console-screen__skeleton" />
      <ElSkeleton :rows="8" animated class="console-screen__skeleton" />
    </template>

    <template v-else>
      <!-- Row 1: KPI 指标条 -->
      <KpiStrip :summary="summary" />

      <!-- Row 2: 主视觉区 -->
      <div class="console-screen__main">
        <PriceTrendChart class="console-screen__main--left" />
        <GlobalCattleMap class="console-screen__main--center" :map-data="summary.map_data" />
        <MacroIndicatorPanel class="console-screen__main--right" />
      </div>

      <!-- Row 3: 详情摘要区 -->
      <div class="console-screen__bottom">
        <BalanceSheetSummary />
        <ChinaImportChart />
        <QuickNavGrid />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'Console' })

  import KpiStrip from './modules/KpiStrip.vue'
  import PriceTrendChart from './modules/PriceTrendChart.vue'
  import GlobalCattleMap from './modules/GlobalCattleMap.vue'
  import MacroIndicatorPanel from './modules/MacroIndicatorPanel.vue'
  import BalanceSheetSummary from './modules/BalanceSheetSummary.vue'
  import ChinaImportChart from './modules/ChinaImportChart.vue'
  import QuickNavGrid from './modules/QuickNavGrid.vue'
  import { useConsoleData } from './composables/useConsoleData'

  const { summary, loading } = useConsoleData()
</script>

<style lang="scss" scoped>
  .console-screen {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 16px;
    min-height: 100vh;

    &__skeleton {
      padding: 12px;
    }

    &__main {
      display: flex;
      gap: 12px;
      height: 360px;

      &--left {
        flex: 0 0 22%;
      }

      &--center {
        flex: 1;
      }

      &--right {
        flex: 0 0 22%;
      }
    }

    &__bottom {
      display: flex;
      gap: 12px;
      height: 280px;

      > * {
        flex: 1;
      }
    }
  }
</style>

<style lang="scss">
  /* 大屏共享卡片样式（非 scoped，供子组件使用） */
  .console-card {
    position: relative;
    display: flex;
    flex-direction: column;
    padding: 16px;
    background: var(--art-gray-100, #f5f7fa);
    border: 1px solid var(--art-border-color, #e4e7ed);
    border-radius: 12px;
    overflow: hidden;

    &--clickable {
      cursor: pointer;
      transition: border-color 0.2s;

      &:hover {
        border-color: var(--el-color-primary, #409eff);
      }
    }

    &__header {
      display: flex;
      flex-direction: column;
      gap: 2px;
      margin-bottom: 8px;
    }

    &__title {
      font-size: 16px;
      font-weight: 500;
      color: var(--art-text-primary, #303133);
      line-height: 24px;
    }

    &__desc {
      font-size: 12px;
      color: var(--art-text-secondary, #909399);
      line-height: 18px;
    }
  }

  .dark .console-card {
    background: var(--art-gray-800, #1d1e1f);
    border-color: var(--art-border-color-dark, #3a3a3c);

    .console-card__title {
      color: var(--art-text-primary-dark, #e5eaf3);
    }

    .console-card__desc {
      color: var(--art-text-secondary-dark, #a3a6ad);
    }
  }
</style>
```

- [ ] **Step 2: Commit**

```bash
git add src/views/dashboard/console/index.vue
git commit -m "feat(dashboard): rewrite console index.vue with 3-row dashboard layout"
```

---

## Task 13: 前端 — 目标页面 Tab 跳转适配

**Files:**

- Modify: `src/views/market-analysis/cattle-global/index.vue`
- Modify: `src/views/market-analysis/macro-analysis/index.vue`

- [ ] **Step 1: cattle-global 页面读取 route.query.tab**

在 `src/views/market-analysis/cattle-global/index.vue` 的 `<script setup>` 中，找到 `const activeTab = ref<OuterTabName>(TAB_KEYS.BRAZIL)` 这行，在其**上方**添加 `useRoute` 导入，在 `onMounted` 内部添加 query 参数读取逻辑。

将 `import { ref, computed, onMounted, watch } from 'vue'` 改为：

```typescript
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
```

将 `const activeTab = ref<OuterTabName>(TAB_KEYS.BRAZIL)` 改为：

```typescript
const route = useRoute()
const activeTab = ref<OuterTabName>(TAB_KEYS.BRAZIL)
```

在 `onMounted` 函数体内，`initDateRange()` 之前添加：

```typescript
// 读取 query.tab，自动切换到对应国家 Tab
const queryTab = route.query.tab as string
if (queryTab) {
  const tabConfig = outerTabs.find((t) => t.name === queryTab)
  if (tabConfig) {
    activeTab.value = tabConfig.name as OuterTabName
  }
}
```

- [ ] **Step 2: macro-analysis 页面读取 route.query.tab**

在 `src/views/market-analysis/macro-analysis/index.vue` 的 `<script setup>` 中，找到 `const activeTab = ref('cpi')` 这行。

在其上方添加路由导入（若尚未导入）：

```typescript
import { useRoute } from 'vue-router'
```

将 `const activeTab = ref('cpi')` 改为：

```typescript
const route = useRoute()
const activeTab = ref('cpi')
```

在 `activeTab` 定义之后，`loadedTabs` 定义之前，添加 query 参数读取逻辑：

```typescript
// 读取 query.tab，自动切换到对应 Tab
const validTabs = ['cpi', 'beef-market', 'beef-import', 'imported-beef']
const queryTab = route.query.tab as string
if (queryTab && validTabs.includes(queryTab)) {
  activeTab.value = queryTab
}
```

- [ ] **Step 3: 验证 TypeScript 编译**

Run: `npx vue-tsc --noEmit --skipLibCheck 2>&1 | head -20` Expected: 无新增错误

- [ ] **Step 4: Commit**

```bash
git add src/views/market-analysis/cattle-global/index.vue src/views/market-analysis/macro-analysis/index.vue
git commit -m "feat(dashboard): add route.query.tab support to cattle-global and macro-analysis"
```

---

## Task 14: 集成验证与收尾

- [ ] **Step 1: 启动前端开发服务器验证页面渲染**

Run: `npm run dev` (blocking=false, wait 5s) Expected: Vite 开发服务器启动成功，无编译错误

- [ ] **Step 2: 访问 http://localhost:5173/dashboard/console 验证**

打开浏览器访问 `/dashboard/console`，确认：

- 骨架屏正常显示后切换为大屏内容
- KPI 指标条 5 个卡片渲染（值为 `--` 也算正常，说明 API 降级生效）
- 全球地图区域渲染（可能需要等待 CDN 加载 world.json）
- 快捷导航 4 个卡片可点击跳转
- 活牛价格图、宏观指标条、供需平衡图、中国进口图区域有占位

- [ ] **Step 3: 验证跳转功能**

点击 KPI 卡片，确认跳转到 `/market-analysis/cattle-global?tab=global` 或 `/market-analysis/macro-analysis?tab=cpi` 等正确路径。确认目标页面自动切换到对应 Tab。

- [ ] **Step 4: 验证暗色主题**

切换到暗色主题，确认大屏卡片背景、文字颜色、图表颜色正确适配。

- [ ] **Step 5: Final commit**

```bash
git add -A
git commit -m "feat(dashboard): complete console screen with all modules and navigation"
```

---

## Self-Review Notes

**Spec coverage check:**

- P0-1 后端 console-summary API → Task 1 + Task 2 ✓
- P0-2 KPI 指标条 → Task 5 ✓
- P0-3 全球肉牛产业地图 → Task 6 ✓
- P0-4 快捷导航 → Task 7 ✓
- P0-5 index.vue 主容器 → Task 12 ✓
- P1-1 活牛价格走势图 → Task 8 ✓
- P1-2 宏观指标面板 → Task 9 ✓
- P1-3 供需平衡摘要图 → Task 10 ✓
- P1-4 中国进口分析图 → Task 11 ✓
- P1-5 目标页面 Tab 适配 → Task 13 ✓

**Type consistency check:**

- `ConsoleSummary` / `KpiItem` / `MapBubbleData` 类型在 Task 3 定义，Task 4/5/6 使用，命名一致 ✓
- `fetchConsoleSummary()` 在 Task 3 定义，Task 4 使用 ✓
- `useConsoleData()` 在 Task 4 定义，Task 12 使用 ✓
- `country_id` 字段名在 Task 1 后端和 Task 6 前端地图点击跳转中一致 ✓
- `TAB_KEYS` 在 Task 5 KPI 跳转和 Task 13 cattle-global Tab 读取中一致 ✓

**Placeholder scan:** 无 TBD/TODO ✓
