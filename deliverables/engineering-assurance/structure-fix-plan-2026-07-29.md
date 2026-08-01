# 项目结构修复方案

**日期**：2026-07-29 **工作流**：系统设计（项目结构重组） **参与成员**：Archi（架构师）、Cody（代码审查师）

---

## 📌 TL;DR（执行摘要）

- 基于 `project-structure-audit.html` 审查结论，制定 4 阶段 13 天的分步修复方案
- 实际需要**移动/删除**的问题 8 个，需要**仅文档化**的问题 5 个，需**额外评估**的问题 2 个
- 🔴 高风险（3 项）：crawler 双轨合并、utils/cattle-global 提取、database/ 重组（涉及硬编码路径）
- 🟡 中风险（5 项）：scripts 重组、ocr_libs 清理、store 平铺、命名统一、deliverables 清理
- 🟢 低风险（5 项）：空壳删除、空目录删除、分层文档添加、data/ 文档化、backtrader 文档化
- 关键决策：Legacy backtrader_engine **不删除**（是 DDD 层的底层引擎），api/repositories **不合并**（是分层架构）

---

## 🎯 核心结论卡片

| 项目       | 内容                                                       |
| ---------- | ---------------------------------------------------------- |
| 整体评级   | 🟡 分阶段执行，4 Phase / 13 天                             |
| 需执行操作 | 8 个文件移动/删除任务                                      |
| 仅文档化   | 5 个问题（添加分层约定文档）                               |
| 关键风险   | 🔴 3 项（crawler 迁移、cattle-global 提取、database 重组） |

---

## 决策摘要（与审计报告的关键差异）

| 审计报告声称 | 实际验证 | 方案决策 |
| --- | --- | --- |
| backtrader_engine 是废弃 Legacy | DDD backtest 通过 engine_adapter 桥接调用它 | **不删除**，添加 ADR-021 记录分层设计 |
| api/ 与 repositories/ 10 文件重复 | 仅 4 文件同名，且 repositories 是 api 的上层封装 | **不合并**，添加分层文档 |
| composables/hooks/logic 应合并 | 三者职责不同（通用/业务/协调器） | **不合并**，添加分层文档 |
| use-field-perm 与 useFieldPerm 重复 | 内容不同，前者是后者的包装器 | 重命名 use-field-perm → useFormFieldPerm |
| easyxt_core 是空壳 | 有 12KB+5KB 实质代码，被 8 个路由引用 | **保留**，后续评估迁入 DDD |
| database/data/ 有 .db 文件 | 实际上零 .db 文件 | 仅重组 database/ 目录结构 |

---

## Phase 1：安全清理（Day 1-2，零风险）

### P2#15: 删除 `logs/` 空目录

```
rm -rf logs/
```

- 引用分析：无代码引用，应用运行时会自动创建
- 风险：零

### P1#11: 删除 `config/` 空目录

```
rm -rf config/
```

- ports.json 已在上轮清理中删除，目录完全为空
- 前端配置在 `src/config/`（14 个文件），后端配置在 `.env.local`
- 风险：零

### P0#1: 删除 `backend/modules/` 空壳目录

```
rm -rf backend/modules/
```

- **引用分析**（Cody 验证）：`grep -rl "from modules\." backend/` 返回空，零外部引用
- 所有子目录功能已迁入 DDD：
  - `alert_engine/` → `src/apps/monitor/infrastructure/alert_engine/`
  - `experiment/` → `src/apps/backtest/infrastructure/experiment/`
  - `live_trading/` → `src/apps/trading/infrastructure/live_trading/`
  - `paper_trade_engine/` → `src/apps/trading/infrastructure/paper_trade_engine/`
  - `pyfolio_integration/` → `src/apps/backtest/infrastructure/pyfolio_integration/`
  - `signal_notifier/` → `src/apps/monitor/infrastructure/signal_notifier/`
  - `work_nodes/` → `src/apps/workflow/infrastructure/nodes/`
  - `workflow_engine/` → `src/apps/workflow/infrastructure/engine/`
  - `factor_engine/` → `src/apps/strategies/infrastructure/factor_engine/`
  - `easyxt/` → `src/apps/market_data/infrastructure/easyxt/`
- ⚠️ `backend/easyxt_core/` 有实质代码（alpha_factors 12KB、easy_xt_adapter 5KB），被 `routers/system/easyxt/` 8 个路由文件引用 → **保留**
- 风险：零（确认无引用后删除）

---

## Phase 2：前端统一（Day 3-5，中风险，需 import 更新）

### P2#13: 重命名 `use-field-perm.ts` → `useFormFieldPerm.ts`

**引用链**（Cody 分析）：

```
use-field-perm.ts → import { useFieldPerm } from './useFieldPerm' (line 28)
                   → 导出 useFormFieldPerm, createStaticFieldPermChecker
useFieldPerm.ts   → 导出 useFieldPerm, useFieldPermCached
hooks/index.ts    → 两处 barrel export
```

**操作**：

```bash
cd src/hooks/core/
git mv use-field-perm.ts useFormFieldPerm.ts
```

**引用更新**：

| 文件 | 变更 |
| --- | --- |
| `src/hooks/index.ts:71` | `'./core/use-field-perm'` → `'./core/useFormFieldPerm'` |
| `src/hooks/core/useFormFieldPerm.ts:28` | `'./useFieldPerm'` 保持不变（路径相同） |

- 风险：低（仅 1 处引用需更新）

### P2#14: store 子目录模块合并为平铺

**store 合并**：

| 源路径 | 目标路径 | 操作 |
| --- | --- | --- |
| `store/modules/futures-discount/main.ts` | `store/modules/futures-discount.ts` | 合并（单文件模块） |
| `store/modules/macro-analysis/main.ts` | `store/modules/macro-analysis.ts` | 合并（单文件模块） |
| `store/modules/market-insight/` (3 文件) | `store/modules/market-insight.ts` | 合并为单文件 |
| `store/modules/market-sktime/` (6 文件) | `store/modules/market-sktime/` | **保留子目录**（6 文件过大），统一入口为 index.ts |

**types 决策**：**保持现状**。cattle-global/ 子目录（8 文件）复杂度合理，barrel 文件 `cattle-global.ts` 有 100+ 引用，不建议动。

⚠️ **发现遗漏**：barrel `cattle-global.ts` 缺少 `macro` 的 re-export，需补充：

```typescript
// src/types/cattle-global.ts 末尾添加
export * from './cattle-global/macro'
```

**引用更新**：store 合并后需更新所有 `@/store/modules/futures-discount/main` → `@/store/modules/futures-discount` 的引用路径。

- 风险：中（需批量更新 import 路径）

### P0#3 + P1#7: 添加分层约定文档（不执行文件移动）

**决策**：api/ 和 repositories/ 不合并，composables/hooks/logic 不合并。

创建以下文档：

- `src/api/README.md` — 说明 api/ 为底层 HTTP 调用层
- `src/repositories/README.md` — 说明 repositories/ 为 Repository 模式封装层，依赖 api/
- `src/hooks/README.md` — 说明 hooks/ = 通用基础 composable（跨域复用）
- `src/composables/README.md` — 说明 composables/ = 业务级共享 composable
- `src/logic/README.md` — 说明 logic/ = 业务协调器（Coordinator 模式）

- 风险：零（仅添加文档）

---

## Phase 3：后端合并（Day 6-8，高风险，需功能验证）

### P0#2: crawler Legacy → DDD 迁移

**引用链**（Cody 分析，关键发现）：

```
backend/src/apps/crawler/domain/services.py (10处引用!):
  lines 152, 159, 212, 219, 234, 244, 306, 368, 409
  → from backend.crawlers.scheduler import crawler_scheduler

backend/core/lifespan.py:158
  → from backend.crawlers.scheduler import crawler_scheduler

backend/core/scheduler_init.py:33,62
  → from backend.crawlers.scheduler import crawler_scheduler

backend/routers/beef/translate.py
  → from backend.crawlers.config import ...
```

**文件迁移计划**：

| 源路径 | 目标路径 | 操作 |
| --- | --- | --- |
| `backend/crawlers/mooket_*.py` (8 个) | `backend/src/apps/crawler/infrastructure/legacy_mooket/` | git mv |
| `backend/crawlers/niuxiaohao/` | `backend/src/apps/crawler/infrastructure/legacy_niuxiaohao/` | git mv |
| `backend/crawlers/roujiaosuo/` | `backend/src/apps/crawler/infrastructure/legacy_roujiaosuo/` | git mv |
| `backend/crawlers/beeftochina/` | `backend/src/apps/crawler/infrastructure/legacy_beeftochina/` | git mv |
| `backend/crawlers/miniapp/` | `backend/src/apps/crawler/infrastructure/legacy_miniapp/` | git mv |
| `backend/crawlers/anti_crawl.py` | `backend/src/apps/crawler/infrastructure/anti_crawl.py` | git mv |
| `backend/crawlers/config.py` | `backend/src/apps/crawler/infrastructure/crawler_config.py` | git mv |
| `backend/crawlers/scheduler.py` | `backend/src/apps/crawler/infrastructure/crawler_scheduler.py` | git mv |
| `backend/crawlers/stealth_utils.py` | `backend/src/apps/crawler/infrastructure/stealth_utils.py` | git mv |
| `backend/crawlers/__init__.py` | — | 删除 |

**需要更新的引用**（🔴 重点关注）：

| 文件                                          | 变更                           | 引用数 |
| --------------------------------------------- | ------------------------------ | ------ |
| `backend/src/apps/crawler/domain/services.py` | 更新 10 处 scheduler import    | 10     |
| `backend/core/lifespan.py`                    | 更新 crawlers.scheduler import | 1      |
| `backend/core/scheduler_init.py`              | 更新 crawlers.scheduler import | 2      |
| `backend/routers/beef/translate.py`           | 更新 crawlers.config import    | 1      |
| `backend/tests/test_crawlers_config.py`       | 更新 import 路径               | 1      |

- 风险：🔴 高（services.py 中 10 处引用是关键路径）
- 验证：迁移后运行爬虫集成测试

### Backtrader 决策：不删除，添加 ADR

```
# 不删除 backend/backtrader_engine/
# 创建 docs/ADR/ADR-021-backtrader-layered-architecture.md
```

DDD `backtest/` 通过 `engine_adapter.py` 桥接模式调用 Legacy `backtrader_engine/`，这是分层架构而非重复代码。Legacy 层含 100+ 策略库，迁移成本极高且无收益。

- 风险：零（仅添加 ADR 文档）

### P1#8: `utils/cattle-global/` 提取为 `modules/cattle-global/`

**引用链**（Cody 分析，关键发现）：

- 被 `views/market-analysis/cattle-global/` 下的组件深度引用
- 内部依赖链：fetcher → extractors → aggregator → echarts builders
- 高度耦合，但职责明确（完整的业务功能模块）

**目标结构**：

```
src/modules/cattle-global/
  utils/          ← 数据清洗、提取器、fetcher、helpers
  aggregators/    ← 各国聚合器
  charts/         ← 图表构建器（合并 echarts/ 子目录）
  labels/         ← 标签/字典数据
  __tests__/      ← 测试
```

**文件迁移**：

```bash
git mv src/utils/cattle-global/ src/modules/cattle-global/
# 然后在 modules/cattle-global/ 内按子目录分类
```

**需要更新的引用**：全局搜索 `@/utils/cattle-global` → `@/modules/cattle-global`

- 风险：🔴 高（影响面大，需批量替换大量 import）
- 建议：使用 IDE 全局重构或 `sed` 脚本批量替换

---

## Phase 4：外围整理（Day 9-13，中风险）

### P0#5: scripts/ 重组（105 脚本 → 8 分类子目录）

**分类方案**：

| 目标子目录           | 匹配特征        | 示例                                             |
| -------------------- | --------------- | ------------------------------------------------ |
| `scripts/crawl/`     | 爬虫采集        | `collect_liniers.py`, `four_accounts_crawler.py` |
| `scripts/data/`      | 数据初始化/导入 | `agridata_init.py`, `init_p0_climate_data.py`    |
| `scripts/fix/`       | 修复脚本        | `fix_print.py`, `fix_except_no_as.py`            |
| `scripts/migration/` | 数据迁移        | `migrate_batch1_to_pg.py`                        |
| `scripts/analysis/`  | 分析/报告       | `analyze_cattle_dbs.py`                          |
| `scripts/generate/`  | 代码/图表生成   | `generate_cattle_charts.py`                      |
| `scripts/ops/`       | 运维/检查       | `backup_sqlite.py`, `check_data_freshness.py`    |
| `scripts/tooling/`   | 开发工具        | `rename_tool.py`, `cleanup_accounts.py`          |

**多版本归档**：

| 保留                           | 归档                        | 原因               |
| ------------------------------ | --------------------------- | ------------------ |
| `add_accounts_safe.py`         | `add_accounts_v2.py`        | 确认 safe 版是最新 |
| `agridata_init_v2.py`          | `agridata_init.py`          | v2 是升级版        |
| `wechat_price_extractor_v2.py` | `wechat_price_extractor.py` | v2 是升级版        |
| `xinxue_image_ocr_v6.py`       | —                           | 仅 v6，无旧版      |

- 风险：中（scripts 被 scheduler 通过命令行调用，非 import 引用）
- 注意：移动后需更新 cron/scheduler 中的命令行路径

### P1#9: scripts/ocr_libs/ vendored 依赖清理

**引用链**（Cody 分析）：

```
wechat_price_extractor_v2.py:27
  sys.path.insert(0, str(SCRIPT_DIR / "ocr_libs"))

xinxue_image_ocr_v6.py:25-27  ← 🔴 硬编码绝对路径!
  OCR_LIB_DIR = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs")
```

**操作**：

1. 识别 ocr_libs 中的 Python 包版本（PIL, numpy, torch, easyocr, ddddocr）
2. 创建 `requirements_ocr.txt` 添加对应依赖
3. 更新 `xinxue_image_ocr_v6.py` 移除硬编码绝对路径，改为标准 import
4. 更新 `wechat_price_extractor_v2.py` 移除 sys.path.insert
5. 删除 `scripts/ocr_libs/` 目录（释放 ~100MB+）

- 风险：中（需确认 pip 版本与 vendored 版本兼容）
- ⚠️ `xinxue_image_ocr_v6.py` 硬编码了绝对路径，是最高优先修复项

### P1#10: database/ 目录重组

**引用链**（Cody 分析，🔴 高风险项）：

```
backend/src/apps/market_insight/domain/constants.py:45
  CONFIG_FILE = Path(__file__).resolve().parents[3] / "database" / "data" / "market_insight_config.json"
  ← parents[3] 硬编码了相对层级！

backend/core/db_init.py:27,33
  → from backend.src.apps.backtest.infrastructure.profit_service import init_profit_db
  → 调用 database/init_profit_db.py 中的函数
```

**目标结构**：

```
database/
  init/
    init_profit_db.py
  samples/
    market_insight/
    bond_premium/
  config/
    market_insight_config.json
    mooket_qrcode_status.json
  uploads/
    beef_import_source.xlsx
    market_insight_source.xlsx
  models/
    market_sktime_models/
```

**需要更新的引用**：

| 文件                            | 变更                                          |
| ------------------------------- | --------------------------------------------- |
| `backend/.../constants.py:45`   | `parents[3]` → `parents[3]`（需确认层级不变） |
| `backend/core/db_init.py:27,33` | 更新 init_profit_db import 路径               |

- 风险：🔴 高（constants.py 的 parents[3] 层级敏感，移动即断裂）

### P1#12: deliverables 清理，统一 docs/ 为文档入口

```
# 1. deliverables/engineering-assurance/ → docs/engineering-assurance/
# 2. 删除 deliverables/ 目录
# 3. docs/ 为唯一文档入口
```

- 风险：低（deliverables 内容已基本迁移）

### P0#4: data/ 文档化（不移动 .db 文件）

**决策**：当前按域分组（app/、cattle_global/、crawler/、scheduler/）已合理。`cattle_global.db` 同名出现在两处是因为它们是不同的数据库文件（app 域 vs cattle_global 域）。

在 `data/README.md` 中记录每个 .db 文件的用途和所属模块。

- 风险：零（仅添加文档）

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | Phase 1: 删除 logs/、config/、backend/modules/ 空壳 | 开发者 | P0 | Day 1-2 |
| 2 | Phase 2: use-field-perm → useFormFieldPerm 重命名 | 开发者 | P1 | Day 3 |
| 3 | Phase 2: store 子目录模块合并为平铺 | 开发者 | P1 | Day 4 |
| 4 | Phase 2: 添加 api/repositories/hooks/composables/logic 分层文档 | 开发者 | P2 | Day 5 |
| 5 | Phase 3: crawler Legacy → DDD 迁移（含 15 处引用更新） | 开发者 | P0 | Day 6-7 |
| 6 | Phase 3: utils/cattle-global → modules/cattle-global 提取 | 开发者 | P1 | Day 8 |
| 7 | Phase 3: 创建 ADR-021 backtrader 分层设计文档 | 开发者 | P2 | Day 8 |
| 8 | Phase 4: scripts/ 重组（105 脚本分类 + 多版本归档） | 开发者 | P1 | Day 9-10 |
| 9 | Phase 4: database/ 目录重组（修复 constants.py parents[3]） | 开发者 | P1 | Day 11 |
| 10 | Phase 4: ocr_libs vendored 依赖清理 | 开发者 | P2 | Day 12 |
| 11 | Phase 4: deliverables 清理 + docs/ 统一入口 | 开发者 | P2 | Day 13 |
| 12 | Phase 4: data/ 添加 README 文档 | 开发者 | P3 | Day 13 |

---

## ⚠️ 待完善 / 已知局限

- `backend/easyxt_core/` 暂不迁移，需后续评估是否迁入 DDD `market_data` 模块
- `scripts/` 中可能有未被 scheduler 追踪的 cron 调用，重组前需全面排查
- `database/constants.py:45` 的 `parents[3]` 硬编码层级在重组 database/ 后需精确验证
- `xinxue_image_ocr_v6.py` 的绝对路径硬编码是技术债，需在 ocr_libs 清理中一并修复
- `src/types/cattle-global.ts` barrel 文件遗漏 macro re-export，已纳入修复清单

---

## 📚 数据来源 & 成员产出索引

- Archi（架构师）方案：`C:\Users\Scarcity\.workbuddy\plans\cosmic-pulse-tesla.md`
- Cody（代码审查师）引用分析：完整交叉依赖分析（本报告已整合）
- 审计报告原始数据：`deliverables/engineering-assurance/audit-review-project-structure-2026-07-29.md`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。所有文件移动前请确保已备份。
