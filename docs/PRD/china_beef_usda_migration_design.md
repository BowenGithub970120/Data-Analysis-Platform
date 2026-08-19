# 中国牛肉供需平衡表 — USDA PSD 混合数据源改造 系统设计 + 任务分解

> **Architect**: Bob  
> **日期**: 2026-07-14  
> **项目**: `cattle-global` — China beef balance sheet: hardcoded → USDA PSD hybrid  
> **技术栈**: Python 3.x + FastAPI + SQLite + Vue 3 (前端不变)

---

## Part A: 系统设计

### 1. 实现方案 + 框架选型

#### 1.1 改造策略总览

```
现状：china_beef_inputs.py (16字段×9年硬编码) → china_beef_calculator.py (公式引擎) → china_beef.py (API) → 前端 ChinaBeefSection.vue

改造后：
  ┌─ USDA PSD API ──────────────────────────────────────────┐
  │  Imports (attr 57) ───→ psd_raw (SQLite, CH) ──────────┤
  │  Exports (attr 88) ───→ psd_raw (SQLite, CH) ──────────┤
  │  Total Domestic Consumption (attr 86) ──→ psd_raw ─────┤
  └─────────────────────────────────────────────────────────┘
                              ↓ (从 DB 读取, 替代硬编码中对应字段)
  china_beef_inputs.py (13字段硬编码保留, 3字段从USDA读取)
                              ↓
  china_beef_calculator.py (公式引擎不变)
                              ↓
  china_beef.py (API 不变)
                              ↓
  前端 ChinaBeefSection.vue (不变)
```

#### 1.2 核心技术挑战

| 挑战 | 描述 | 决策 |
| --- | --- | --- |
| **USDA 数据就绪性** | `psd_raw` 表中 CH 数据是否已拉取？ | 在 `usda_psd_puller.py` 的 `pull_all()` 中 `TARGET_COUNTRIES` 已包含 CH（第 111 行），但需确认 DB 中实际数据存在性。若不存在，先运行一次 pull。 |
| **单位一致性** | USDA 单位是千吨 CWE，硬编码单位是千吨 | 一致，无需转换（都使用千吨） |
| **国内消费量口径差异** | USDA "Total Domestic Consumption" vs 中国模型推导消费量 | 先校验差异，保留硬编码为主（中国模型更精确），USDA 仅作为参考对比 |
| **优雅降级** | USDA API 不可用时 | psd_raw 中 CH 无数据时回退到硬编码（保持现有行为） |
| **微创改造** | 最小化对现有代码的改动 | 只新增一个模块 + 修改 API 路由中的输入构建逻辑，其余不变 |

#### 1.3 框架和库选型

| 功能 | 选型 | 理由 |
| --- | --- | --- |
| **数据读取** | 复用 `GlobalPsdRepository` | 已有 `get_raw_by_country()` 可直接读取 CH 的 `psd_raw` 数据 |
| **数据适配** | 新增 `china_usda_bridge.py` | 轻量适配层，从 `psd_raw` 提取 Imports/Exports/Consumption → 注入到 `YearInput` |
| **校验引擎** | 纯 Python + pandas（可选） | 独立脚本，不耦合到 API 请求路径。pandas 仅用于校验报表的可选生成 |
| **公式引擎** | 复用 `china_beef_calculator.py` | 完全不变，只修改其输入来源 |
| **API 路由** | 复用 `china_beef.py` | 仅修改 `_build_china_table_data()` 中数据读取方式 |
| **前端** | 不变 | `ChinaBeefSection.vue` 零改动 |
| **新增依赖** | **无** | 全部复用现有框架 (FastAPI, SQLite, pydantic) |

#### 1.4 架构模式

```
层架构（DDD 模块化单体风格）：
  infrastructure/
    db/
      global_psd_repository.py    [复用] 读取 CH 的 psd_raw
    services/
      china_beef_inputs.py        [修改] 硬编码中 进口量/出口量/国内消费量 改为可选覆盖
      china_beef_calculator.py    [不变] 公式引擎
      china_usda_bridge.py        [新建] USDA→YearInput 适配桥
    adapters/
      usda_psd.py                 [不变] USDA API 适配器
  api/
    china_beef.py                 [修改] _build_china_table_data() 调用 bridge
  scripts/
    china_usda_validate.py        [新建] 独立校验脚本
```

---

### 2. 文件列表及相对路径

#### 2.1 新建文件

| # | 文件路径 | 说明 |
| --- | --- | --- |
| 1 | `backend/src/apps/crawler/cattle_global/infrastructure/services/china_usda_bridge.py` | USDA → YearInput 适配桥：从 psd_raw 读取 CH 的 Imports/Exports/Consumption，返回覆盖后的 YearInput 字典 |
| 2 | `backend/src/apps/crawler/cattle_global/scripts/china_usda_validate.py` | 独立校验脚本：三层校验（进口/出口精确对比、消费量口径对比、趋势一致性） |
| 3 | `backend/src/apps/crawler/cattle_global/scripts/__init__.py` | scripts 包初始化文件 |

#### 2.2 修改文件

| # | 文件路径 | 改动说明 |
| --- | --- | --- |
| 4 | `backend/src/apps/crawler/cattle_global/infrastructure/services/china_beef_inputs.py` | 将 `BASE_INPUTS` 的构建方式改为：先加载硬编码，再可选地从 USDA 覆盖 进口量/出口量/国内消费量。保持向后兼容（USDA 数据缺失时回退硬编码） |
| 5 | `backend/src/apps/crawler/cattle_global/api/china_beef.py` | `_build_china_table_data()` 中调用 `china_usda_bridge` 获取混合数据源，而非直接使用 `CHINA_BASE_INPUTS` |
| 6 | `backend/src/apps/crawler/cattle_global/api/balance_sheet.py` | （可选）在 `get_balance_sheet("CH")` 中添加对中国数据源的注释说明（CH 数据来源混合） |

#### 2.3 不变文件（确认清单）

| 文件                       | 原因                                       |
| -------------------------- | ------------------------------------------ |
| `china_beef_calculator.py` | 公式引擎完全不变，只改变输入来源           |
| `usda_psd.py`              | USDA 适配器不变，CH 数据已通过现有管道拉取 |
| `usda_psd_puller.py`       | 拉取器不变，CH 已在 TARGET_COUNTRIES 中    |
| `global_psd_repository.py` | 仓储层不变                                 |
| `global_psd_db.py`         | DB schema 不变                             |
| `ChinaBeefSection.vue`     | 前端零改动                                 |
| `balance_sheet/models.py`  | 模型不变                                   |

---

### 3. 数据结构和接口

```mermaid
classDiagram
    class YearInput {
        +float 期初存栏
        +float 期初奶用母牛存栏
        +float 期初肉用母牛存栏
        +float 期初育肥公牛存栏
        +float 实际新生犊牛量
        +float 损失量
        +float 净损失
        +float 实际期末奶用母牛存栏
        +float 实际期末肉用母牛存栏
        +float 实际期末育肥公牛存栏
        +float 总屠宰量千头
        +float 胴体重
        +float 进口量
        +float 出口量
        +float 国内消费量
        +float 供需缺口
    }

    class ChinaUsdaBridge {
        +build_hybrid_inputs() dict~str, YearInput~
        +get_usda_imports() dict~int, float~
        +get_usda_exports() dict~int, float~
        +get_usda_consumption() dict~int, float~
        +has_usda_data() bool
    }

    class GlobalPsdRepository {
        +get_raw_by_country(iso_code, commodity_code) list~dict~
        +get_years_for_country(iso_code, commodity_code) list~int~
    }

    class ValidationReport {
        +str country
        +list~ValidationRow~ imports_compare
        +list~ValidationRow~ exports_compare
        +list~ValidationRow~ consumption_compare
        +bool imports_pass
        +bool exports_pass
        +bool consumption_trend_pass
        +generate_summary() str
        +to_dict() dict
    }

    class ValidationRow {
        +int year
        +float hardcoded_value
        +float usda_value
        +float diff_abs
        +float diff_pct
        +bool pass
        +bool is_forecast
    }

    ChinaUsdaBridge --> GlobalPsdRepository : 读取 psd_raw
    ChinaUsdaBridge --> YearInput : 构建混合输入
    ValidationReport --> ValidationRow : 包含
```

**关键接口签名**：

```python
# china_usda_bridge.py

def build_hybrid_inputs(
    base_inputs: dict[str, YearInput],
    *,
    use_usda_imports: bool = True,
    use_usda_exports: bool = True,
    use_usda_consumption: bool = False,  # 默认不用 USDA 消费量（口径差异）
) -> dict[str, YearInput]:
    """构建混合数据源：13 字段保留硬编码，3 字段可选从 USDA 覆盖。

    Args:
        base_inputs: 硬编码 BASE_INPUTS
        use_usda_imports: 进口量是否用 USDA 覆盖（默认 True）
        use_usda_exports: 出口量是否用 USDA 覆盖（默认 True）
        use_usda_consumption: 国内消费量是否用 USDA 覆盖（默认 False）

    Returns:
        混合后的 YearInput 字典（深拷贝，不修改原数据）
    """

def has_usda_data_for_china() -> bool:
    """检查 psd_raw 中是否有中国的 USDA 数据。

    Returns:
        True 如果至少有 1 条 CH 记录
    """

def get_usda_value_for_year(
    attribute_id: int,  # 57=Imports, 88=Exports, 86=Consumption
    year: int,
) -> float | None:
    """从 psd_raw 读取中国某年度某个 USDA 指标值。

    Returns:
        值（千吨），无数据时返回 None
    """

# china_usda_validate.py

def run_validation(
    base_inputs: dict[str, YearInput],
    *,
    tolerance_historical: float = 0.05,   # 历史年 5%
    tolerance_forecast: float = 0.10,      # 预测年 10%
) -> ValidationReport:
    """运行三层校验，返回校验报告。"""

def print_report(report: ValidationReport) -> None:
    """控制台打印校验报告。"""

def export_report_csv(report: ValidationReport, path: str) -> None:
    """导出校验报告为 CSV。"""
```

---

### 4. 程序调用流程

#### 4.1 改造后 API 调用流程（GET /china/table-data）

```mermaid
sequenceDiagram
    participant Client as 前端 ChinaBeefSection
    participant API as china_beef.py
    participant Bridge as china_usda_bridge.py
    participant Repo as GlobalPsdRepository
    participant DB as psd_raw (SQLite)
    participant Calc as china_beef_calculator.py
    participant Inputs as china_beef_inputs.py

    Client->>API: GET /api/v1/cattle-global/china/table-data
    API->>Bridge: build_hybrid_inputs(BASE_INPUTS)
    Bridge->>Repo: has_usda_data_for_china()
    Repo->>DB: SELECT COUNT(*) FROM psd_raw WHERE country_code='CH'
    DB-->>Repo: count >= 0
    Repo-->>Bridge: bool

    alt USDA 数据可用
        Bridge->>Repo: get_raw_by_country('CH')
        Repo->>DB: SELECT * FROM psd_raw WHERE country_code='CH'
        DB-->>Repo: [rows with Imports/Exports/Consumption]
        Repo-->>Bridge: raw records
        Bridge->>Bridge: 提取 Imports(attr 57)/Exports(attr 88)/Consumption(attr 86)
        Bridge->>Bridge: 覆盖 YearInput.进口量 / YearInput.出口量
        Note over Bridge: 国内消费量默认不覆盖（use_usda_consumption=False）
    else USDA 数据缺失
        Bridge->>Bridge: 回退到纯硬编码（记录 WARNING 日志）
    end

    Bridge-->>API: dict[str, YearInput] (混合数据源)
    API->>Calc: calculate_all(hybrid_inputs)
    Calc-->>API: dict[str, YearCalculated]
    API->>API: _build_china_table_data() 构建 4 段表
    API-->>Client: JSON (theoreticalCycle + excessCulling + endingInventory + supplyDemand)
```

#### 4.2 校验脚本流程（独立运行）

```mermaid
sequenceDiagram
    participant User as 分析师/开发者
    participant Script as china_usda_validate.py
    participant Repo as GlobalPsdRepository
    participant DB as psd_raw (SQLite)
    participant Inputs as china_beef_inputs.py
    participant Calc as china_beef_calculator.py

    User->>Script: python -m scripts.china_usda_validate
    Script->>Inputs: 加载 BASE_INPUTS
    Inputs-->>Script: dict[str, YearInput] (硬编码)

    Script->>Repo: get_raw_by_country('CH')
    Repo->>DB: SELECT * FROM psd_raw WHERE country_code='CH'
    DB-->>Repo: raw records
    Repo-->>Script: [Imports, Exports, Consumption, Production, ...]

    Note over Script: === 第一层：进口量/出口量精确对比 ===
    Script->>Script: 逐年度对比 hardcoded vs USDA
    Script->>Script: 历史年(2021-2024): diff < 5%?
    Script->>Script: 预测年(2025E-2029E): diff < 10%?

    Note over Script: === 第二层：国内消费量口径对比 ===
    Script->>Script: USDA Consumption vs 硬编码国内消费量
    Script->>Script: 标注口径差异（不判 pass/fail）

    Note over Script: === 第三层：趋势一致性 ===
    Script->>Script: USDA Production vs 中国模型牛肉总产量
    Script->>Script: 计算 Pearson 相关系数

    Script-->>User: 控制台打印校验报告（表格）
    Script-->>User: 可选导出 CSV
```

---

### 5. 待明确事项

| # | 事项 | 状态 | 建议 |
| --- | --- | --- | --- |
| 1 | **`psd_raw` 表中 CH 数据是否已拉取** | ⚠️ 需确认 | 实施前先查询 DB：`SELECT COUNT(*) FROM psd_raw WHERE country_code='CH'`。若为 0，需先触发一次 `UsdaPsdPuller.pull_all(countries=['CH'])` |
| 2 | **国内消费量口径** | ⚠️ 需分析 | USDA "Total Domestic Consumption" = Production + Imports - Exports + Beginning Stocks - Ending Stocks。中国模型消费量可能包含库存变动调整。默认策略：不替换，仅校验对比 |
| 3 | **2029E 预测值** | ⚠️ 需确认 | USDA 是否已有 2029 年预测？若 USDA 无 2029 数据，该年仍使用硬编码（回退逻辑） |
| 4 | **进口量/出口量替换后，供需缺口是否重算** | ⚠️ 需决策 | 当前供需缺口是硬编码输入参数（非公式计算）。替换进口量后，建议将供需缺口改为公式计算：`供需缺口 = 总供给 - 国内消费量 - 出口量`，或保持硬编码不变 |
| 5 | **校验脚本触发方式** | ⚠️ 需确认 | 建议：手动 CLI 运行 + 可选的 CI 集成（数据更新后自动跑）。不耦合到 API 请求路径 |

---

## Part B: 任务分解

### 6. 依赖包列表

**无新增 Python 依赖**。全部复用现有框架：

- `pydantic` — 已有（YearInput 模型）
- `sqlite3` — Python 标准库
- `logging` — Python 标准库
- `dataclasses` — Python 标准库

校验脚本可选依赖（仅用于 CSV 导出，无需安装）：

- `csv` — Python 标准库

---

### 7. 任务列表（按实现顺序）

| Task ID | 任务名称 | 源文件 | 依赖 | 优先级 |
| --- | --- | --- | --- | --- |
| **T01** | 项目基础设施：确认 CH 数据就绪 + 新建 bridge 模块骨架 | `infrastructure/services/china_usda_bridge.py`, `scripts/__init__.py`, `scripts/china_usda_validate.py` | 无 | P0 |
| **T02** | 数据适配桥实现 + API 路由集成 | `infrastructure/services/china_usda_bridge.py`, `infrastructure/services/china_beef_inputs.py`, `api/china_beef.py` | T01 | P0 |
| **T03** | 独立校验脚本实现（三层校验 + 报告输出） | `scripts/china_usda_validate.py` | T01 | P1 |
| **T04** | 集成测试 + 端到端验证 | `api/china_beef.py`（不修改）, `ChinaBeefSection.vue`（不修改） | T02, T03 | P1 |

> **说明**：严格控制为 4 个任务，每个任务至少包含 2 个文件，T01 为基础模块，T02/T03 可部分并行（T03 校验脚本依赖 T01 的 bridge 骨架但独立于 T02 的 API 集成）。

---

### 8. 共享知识（跨文件约定）

```
【数据读取约定】
- 所有 USDA 数据读取统一通过 GlobalPsdRepository.get_raw_by_country('CH')
- 不直接操作 SQLite 连接
- commodity_code 固定为 '0111000' (Beef and Veal)

【单位约定】
- 所有数值单位为千吨 (1000 MT)
- USDA 数据与硬编码数据单位一致，无需转换
- YearInput 所有字段均为 float，无单位标注

【USDA attribute_id 映射】
- attr_id=57 → Imports (进口量)
- attr_id=88 → Exports (出口量)
- attr_id=86 → Total Domestic Consumption (国内消费总量)
- attr_id=28 → Production (产量，仅用于第三层趋势校验)

【优雅降级策略】
- USDA 数据缺失 → WARNING 日志 + 回退硬编码
- API 不抛异常，始终返回可渲染的数据
- 前端无感知（数据格式不变）

【日志规范】
- logger = logging.getLogger(__name__)
- INFO: 数据源选择（"using USDA imports for CH"）
- WARNING: 回退到硬编码（"USDA data unavailable, falling back to hardcoded"）
- DEBUG: 逐年度值对比

【校验阈值】
- 历史年 (2021-2024): 差异容忍 5%
- 预测年 (2025E-2029E): 差异容忍 10%
- 校验不通过 → WARNING 日志，不阻塞数据流

【向后兼容】
- china_beef_inputs.py 中 BASE_INPUTS 硬编码字典保持原样不动
- 新增 build_hybrid_inputs() 返回深拷贝，不修改 BASE_INPUTS
- 若 bridge 模块导入失败 → 回退到纯硬编码（try/except）
```

---

### 9. 任务依赖图

```mermaid
graph TD
    T01["T01: 基础设施<br/>bridge骨架 + 校验脚本骨架<br/>确认CH数据就绪"]
    T02["T02: 数据适配桥 + API集成<br/>china_usda_bridge.py 实现<br/>china_beef_inputs.py 修改<br/>china_beef.py 修改"]
    T03["T03: 校验脚本实现<br/>三层校验 + 报告输出"]
    T04["T04: 集成测试 + 端到端验证<br/>API 响应验证<br/>前端展示不变确认"]

    T01 --> T02
    T01 --> T03
    T02 --> T04
    T03 --> T04
```

---

## 附录 A: 字段映射速查表

| USDA attribute_id | USDA attribute_name | 硬编码 YearInput 字段 | 映射策略 |
| :-: | --- | --- | --- |
| 57 | Imports | 进口量 | ✅ 直接替换（use_usda_imports=True） |
| 88 | Exports | 出口量 | ✅ 直接替换（use_usda_exports=True） |
| 86 | Total Domestic Consumption | 国内消费量 | ⚠️ 校验对比，默认不替换（use_usda_consumption=False） |
| 28 | Production | （无直接对应） | 🔍 仅用于第三层趋势校验 |
| — | — | 期初存栏 ~ 供需缺口（其余 13 字段） | ❌ USDA 无对应，保留硬编码 |

## 附录 B: 关键设计决策记录

| 决策 | 理由 |
| --- | --- |
| **不修改 china_beef_calculator.py** | 公式引擎与数据源解耦，只改输入 |
| **不修改前端** | API 返回格式不变，前端零感知 |
| **bridge 为独立模块** | 数据适配逻辑集中在单一模块，便于测试和替换 |
| **校验脚本独立可运行** | 不耦合到 API 路径，分析师可手动运行 |
| **默认不替换国内消费量** | USDA "Total Domestic Consumption" 口径与中国模型可能不同，需先校验 |
| **深拷贝 BASE_INPUTS** | 确保 build_hybrid_inputs() 的幂等性和线程安全 |
