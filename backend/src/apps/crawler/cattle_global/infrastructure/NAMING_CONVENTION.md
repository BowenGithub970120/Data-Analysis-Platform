# Cattle Global 命名规范

## 核心原则

所有 adapter 的命名以 Collector 的 `source_name` 为基准，确保文件名、函数名、SOURCE 常量三者一致。

## Adapter 文件命名

格式：`{country}_{source}.py`

| 数据源          | source_name   | 文件名                                                        |
| --------------- | ------------- | ------------------------------------------------------------- |
| 阿根廷 MAGyP    | argentina     | `argentina_magyp.py`                                          |
| 阿根廷 SENASA   | argentina     | `argentina_senasa.py`                                         |
| 澳大利亚 ABS    | australia     | `australia_abs.py`                                            |
| 澳大利亚 MLA    | australia     | `australia_mla.py`                                            |
| 巴西 CEPEA      | brazil        | `brazil_cepea.py`                                             |
| 巴西 SECEX      | brazil        | `brazil_secex.py`                                             |
| 加拿大 StatCan  | canada        | `canada_adapter.py`                                           |
| UN Comtrade     | comtrade      | `comtrade_adapter.py`                                         |
| 欧盟 Eurostat   | europe        | `eurostat_agri.py`, `eurostat_comext.py`, `eurostat_herds.py` |
| 新西兰 Stats NZ | new_zealand   | `new_zealand_adapter.py`                                      |
| 乌拉圭 INAC     | uruguay       | `uruguay_adapter.py`                                          |
| 美国 USDA       | usa           | `usa_adapter.py`                                              |
| 全球气候        | climate       | `climate_adapter.py`                                          |
| FAO/OECD/OWID   | fao/oecd/owid | `remaining_sources.py`                                        |

## Adapter 函数命名

格式：`fetch_{source_name}` 或 `fetch_{source_name}_{subsource}`

示例：

- `fetch_argentina_magyp()`
- `fetch_argentina_senasa()`
- `fetch_australia_abs()`
- `fetch_australia_mla()`
- `fetch_brazil_cepea()`
- `fetch_brazil_secex()`
- `fetch_canada()`
- `fetch_comtrade()`
- `fetch_new_zealand()`
- `fetch_uruguay()`
- `fetch_usa()`

## SOURCE 常量命名

格式：`"{country}_{source}"` (小写+下划线)

示例：

- `SOURCE = "argentina_magyp"`
- `SOURCE = "argentina_senasa"`
- `SOURCE = "australia_abs"`
- `SOURCE = "australia_mla"`
- `SOURCE = "brazil_cepea"`
- `SOURCE = "brazil_secex"`
- `SOURCE = "canada"`
- `SOURCE = "comtrade"`
- `SOURCE = "europe_agri"`
- `SOURCE = "europe_comext"`
- `SOURCE = "europe_herds"`
- `SOURCE = "new_zealand"`
- `SOURCE = "uruguay"`
- `SOURCE = "usa"`

## 新增数据源 Checklist

1. 创建 adapter 文件：`{country}_{source}.py`
2. 定义 `SOURCE` 模块级常量
3. 实现 `async def fetch_{country}_{source}(source_db_path: str) -> dict`
4. 在 `adapters/__init__.py` 中注册 import 和 `__all__`
5. 在对应 Collector 的 `_fetch_external()` 中 import 并调用
6. 在 `shared/config.py` 中添加 API Key 映射（如需要）
7. 在 `backend/core/config.py` 中添加 DB 路径属性

## 违规示例（禁止）

- ❌ 文件名与 source_name 不一致：`abs_cattle.py` (应为 `australia_abs.py`)
- ❌ 函数名缺少国家前缀：`fetch_mla()` (应为 `fetch_australia_mla()`)
- ❌ SOURCE 值使用缩写：`SOURCE = "mla"` (应为 `SOURCE = "australia_mla"`)
- ❌ 在 `__init__.py` 中使用 `as` 别名：`import fetch_comtrade as fetch_comtrade_trade`

## 前端 API 约定（createRawApi 响应解包）

> 已踩坑（2026-08）：AMS LMR 端点曾因前端把整个 `ApiResponse` wrapper 当数组 `.map`，导致活牛价格 + 盒装牛肉两个 tab 真实数据线上不渲染。务必遵守以下约定。

- 本项目 `createRawApi` **不解包 `data` 字段**：后端 `ApiResponse.data = { items, ... }`，业务层必须显式取 `res.data.items`（见 `src/api/market/cattle-global.ts` 的 `unwrapList<T>()`）。
- 列表端点统一返回 `{ items, total, page, page_size }`；`total` 为过滤后的真实总数， `page_size = 0` 表示返回全部（向后兼容）。错误时 `success=false`，业务层应 `console.warn` 而非静默成空数组（否则 UI 误显「暂无数据」）。
- 其它使用 `createRawApi` 的列表端点（如 `getCftcCot`/`getColdStorage`/`getNassCropProgress`）仍返回 wrapper 对象、由聚合层读 `.data`/`.success`，**不要**与「直接返回 domain 数组」的 AMS LMR 系列混用同一解析路径。

## AMS LMR 端点与两表职责

端点前缀：`/api/v1/cattle-global/ams-lmr/`

| 端点 | 表 | 职责 |
| --- | --- | --- |
| `/cattle-prices` | `ams_lmr_cattle_prices` | 活牛价格（直接交易/远期合同） |
| `/boxed-beef` | `ams_lmr_boxed_beef` | 周级汇总 cutout 时间序列（Choice/Select×重量区间、primal 部位） |
| `/boxed-beef-cuts` | `ams_lmr_boxed_beef_cuts` | 明细切块（Choice/Select Cuts、Ground/Blended Ground Beef、Beef Trimmings） |

- `/boxed-beef-cuts` 支持过滤：`section_name`（6 类原文枚举）、`quality_grade` （Choice / Select / Choice/Select）；支持分页：`page`、`page_size`（默认 0=全部）。返回 `{ items, total, page, page_size }`，前端自行按 `section_name` 分组/翻页。
- `section_name` 6 类原文枚举：**Choice Cuts / Select Cuts / Choice and Select Cuts / Ground Beef / Blended Ground Beef / Beef Trimmings**。该列为自由文本（SQLite 大小写敏感），写入时沿用 API `reportSection` 原值，过滤/分组须精确匹配。
- `quality_grade` 由段名子串推导：`choice`→Choice、`select`→Select、两者皆有→`Choice/Select`； `[8] Choice and Select Cuts` 段统一为 `Choice/Select`，按单等级（如 `Choice`）过滤时**不会**命中该合并段（属预期语义）。
- 回填命令：`fetch_ams_lmr(full_refresh=True)`（经对应 Collector 触发）；回滚：清/重建 `ams_lmr_boxed_beef_cuts` 表后重跑 full_refresh。
- UNIQUE 约束：`ams_lmr_boxed_beef_cuts` 为 `(report_date, section_name, cut_description, quality_grade)`，含 `quality_grade` 以避免合并段同描述不同等级被静默丢行。

## AMS LMR section 维度表（维表化，修复 #8 / #10）

> 审查中发现两条 🟡 中危同源项：#8 `quality_grade` 在插入路径用 `section_name.lower()` 子串硬匹配推导，USDA 更名段名会静默丢等级且逻辑散落难维护；#10 `section_name` 直接存 API 自由文本，SQLite 大小写敏感，大小写变体会分裂存储与前端分组、UNIQUE 不兜底。本次引入维度表 `ams_lmr_sections`，把「段」抽象为大小写无关的规范键，从源头消除这两类问题。

### 维度表 `ams_lmr_sections` 职责

| 列              | 职责                                          |
| --------------- | --------------------------------------------- |
| `slug`          | 主键，大小写无关的规范键（如 `choice_cuts`）  |
| `display_name`  | 规范展示名（如 `Choice Cuts`）                |
| `quality_grade` | 等级真相源（Choice / Select / Choice/Select） |
| `sort_order`    | 前端下拉排序                                  |
| `needs_review`  | `1` = 自动创建、待人工校准                    |

### `section_slug` 派生规则

`lowercase → 去首尾空格 → 非字母数字连续段替换为单个 "_" → 去首尾 "_"`；空结果兜底为 `__unspecified__`。

示例：`"Choice Cuts"` / `"choice cuts"` / `"CHOICE CUTS"` 三者均归并为同一规范键 `choice_cuts`，从而统一大小写变体、消除存储与分组分裂。

### 等级新推导流程

- 写入时按 `slug` 查维度表，取回 `display_name` 与 `quality_grade`，不再依赖段名子串硬编码。
- 未知段：自动 `upsert` 入库并置 `needs_review=1`，**不再静默成空**（杜绝 #8 的丢等级问题）。
- `_SECTION_CACHE` 为模块级缓存；`fetch` 启动时由 `_load_section_cache` 提前加载。

### cuts 表（`ams_lmr_boxed_beef_cuts`）变更

- 新增 `section_slug` 列作为规范键：软引用（建索引但不设硬 FK）。
- UNIQUE 由 `(report_date, section_name, cut_description, quality_grade)` 改为 `(report_date, section_slug, cut_description, quality_grade)`。
- `section_name` / `quality_grade` 保留为反范式冗余：读取无需 JOIN，前端 `section_name` 过滤/分组零改动（兼容既有前端逻辑，详见上节「AMS LMR 端点与两表职责」）。

### 迁移说明（在线、幂等）

固定顺序，避免拷贝时空 slug 触发 UNIQUE 静默丢行：

1. `ADD COLUMN section_slug`；
2. 归一填充 slug（按规则全量回填）；
3. `RENAME` 重建表、改 UNIQUE 约束。

迁移挂载在 `fetch_ams_lmr` 的 `_migrate_cuts_unique` 之后，每次启动幂等自愈。

> ⚠️ 上线前必须：① **文件备份**；② **暂停 ams_lmr 采集**（避免 RENAME 期间并发写导致的 schema 损坏）。回滚以备份覆盖恢复。

### API 变更

- `GET /boxed-beef-cuts` 新增 `section_slug` 过滤参数（稳定键过滤，白名单 `_ALLOWED_FILTER_COLS` 已含）。
- 返回 payload 新增 `section_slug` 字段。

### 已知局限 / 后续

- **反范式代价**：改维度表的 `grade` / `display` 后，历史行不会自动更新；需重跑 `_normalize_cuts_rows`（幂等）将变更向后传播。
- **新 USDA 段**：在 `_CURATED_SECTIONS` 中扩展，或依赖 upsert + 人工校准 `needs_review`。
