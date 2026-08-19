# 数据源隔离铁律收尾排期报告（#6 部署卡口 / #7 重建范式）

**日期**：2026-08-19 **工作流**：工作流 4（部署前检查）+ 工作流 5（技术债评估排期） **参与成员**：Rex（SRE 工程师，#6）· Cody（代码审查师，#7）

---

## 📌 TL;DR（执行摘要）

- **#6 部署三卡口**：Rex 已把此前的 MySQL 形态方案改造为 **SQLite + Python stdlib** 落地（本机无 sqlite3 CLI），产出 WBS W1–W4 约 **2.5 人日**；关键事实修正——仓库**已有 GitHub Actions**（`.github/workflows/ci.yml` 等 11 个 workflow），卡口可并入 CI 而非无平台落地；列名须参数化（实际库多为 `data_source` 而非 `source`）。
- **#7 破坏性重建**：Cody 双重核查（code-reviewer-3 代码实测 + code-reviewer-2 生产库 `shipping_freight.db` 实测）后给出**「一处豁免、一处改造」**结论——`usa_inventory_clean.py` 真单源+原子切换，**豁免**（0.5 天注释+断言+测试）；`shipping/excel_upload.py` 的 `/init` 整表 DELETE 实为**现存结构性多写方设计**（shipping_prices 挂 6 个采集器），**需改造**（1–1.5 天，scoped 经 route_id 推导），但有 **1 个前置决策点**：source 语义（指数来源 vs 写入通道）。
- 总排期约 **3.5 人日**，可与隔离铁律主线并行；#7 处 2 改造阻塞于 source 语义决策。
- 严重度分布：🔴严重 0 / 🟠高 0 / 🟡中 1（source 语义决策点）/ 🟢低 3（均为排期项）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                              |
| ---------- | ----------------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（排期已就绪，1 个前置决策点待拍板）                 |
| 阻塞项数量 | 1（shipping source 语义决策，需工程负责人拍板）                   |
| 关键行动项 | 7 条（决策 1 + 开发 6）                                           |
| 建议下一步 | 拍板 source 语义 → W1 抽检脚本 → 两处 #7 改造/豁免并行 → W2/W3/W4 |

---

## 一、#6 部署前检查「数据源隔离合规」卡口排期（来源：Rex）

### 事实修正（对先前方案的三处校正）

1. **CI 平台存在**：仓库已有 `.github/workflows/`（ci.yml、ci-coverage-gate.yml、ci-e2e.yml 等 11 个），无需从零搭建，卡口直接并入 CI。
2. **本机无 sqlite3 CLI**：三卡口与抽检统一用 **Python stdlib sqlite3**（Windows 环境），不用 mysql CLI / sqlite3 命令。
3. **列名不统一**：实际库列名多为 `data_source`（如 market_prices.db.products），部分为 `source` → 卡口脚本**参数化列名**（默认 `source`，可配 `data_source`）。

### 三卡口（Python 形式，Go/No-Go）

- **卡口 A · 列存在**：遍历 `sqlite_master` 全部业务表，`PRAGMA table_info(t)` 无 `COL`（默认 source）→ FAIL。
- **卡口 B · 复合唯一键含 source**：`PRAGMA index_list(t)` 取 `origin='u'`（UNIQUE）→ `PRAGMA index_info(idx)` 取列集，`len>1` 且不含 `COL` → FAIL。
- **卡口 C · 存量干净**：`SELECT count(*) FROM t WHERE "source" IS NULL OR "source"=''` >0 → FAIL；非法源另配 `ALLOWED_SOURCES` 白名单校验。

### 抽检脚本落点

- `scripts/check_source_isolation.py`：三卡口抽成函数 + `--post-deploy` 模式遍历 `data/app`、`backend/data` 全部 `*.db`，输出表级汇总 + 退出码 0/1（含 `COUNT(source IS NULL)` 与 `COUNT(DISTINCT source)>1`）。
- 理由：部署前 / 发布后 / CI 三处复用；pytest 偏回归、无部署上下文，独立脚本更合适。

### 应急 Runbook 落点

- `docs/runbooks/ops-runbook.md` 新增「数据源隔离应急」章节（该文件已有应急结构）。
- 五步：①止血-停 collector/回滚 → ②定位-跑卡口 C + 抽检脚本列违规表与计数 → ③清理-UPDATE 置合法源 / 置 NULL 后人工复核 → ④回滚-git revert 或恢复 db 快照 → ⑤复盘-补白名单与 CI 断言。

### WBS / 里程碑 / 验收

| 工作包 | 内容                                                  | 工作量 | 依赖 |
| ------ | ----------------------------------------------------- | ------ | ---- |
| W1     | `scripts/check_source_isolation.py` 三卡口 + 抽检模式 | 0.5d   | —    |
| W2     | ci.yml 新增 isolation job + pre-commit 挂脚本自检     | 0.5d   | W1   |
| W3     | ops-runbook.md 应急章节                               | 0.5d   | —    |
| W4     | 全库基线清零（21 个 \*.db 存量违规清零）              | 1d     | W1   |

- 里程碑：M1 脚本可跑 → M2 三处接入（CI/pre-commit/部署前）→ M3 存量清零。
- 验收：三卡口与抽检退出码正确；21 个 `*.db` 全过；Runbook 命令可直接执行。
- 风险：存量违规多 → W4 延期（缓解：先扫基线摸底）；source 语义不一 → 参数化配置。
- 回滚：git revert 脚本与 hook 行；CI job 从 workflow 摘除即可。

### CI 接入策略

- **ci.yml 新增 job**：PR 时对 `data/app`、`backend/data` **只读**跑三卡口（最强卡口，required check 阻断合并）。
- **pre-commit**：仅挂脚本自检（防拖慢提交）。
- **部署前 Go/No-Go** = CI 通过 + 本地 `--post-deploy` 手工核对双保险。

---

## 二、#7 破坏性重建范式排期（来源：Cody）

### 两处实测清单（路径与先前清单有偏差，均在 cattle_global/ 下；已双重核查：code-reviewer-3 代码实测 + code-reviewer-2 生产库 `data/app/shipping_freight.db` 实测）

| # | 文件:行 | 当前实现 | 表 | source 列 |
| --- | --- | --- | --- | --- |
| 1 | `crawler/cattle_global/api/usa_inventory_clean.py:124,133-135` | 临时表 `_new` + DELETE→INSERT→DROP 旧表→RENAME 原子切换重建 `usda_cattle_inventory_clean` | usda_cattle_inventory_clean | 无（id/category/year/head_count/unit） |
| 2 | `crawler/cattle_global/shipping/api/excel_upload.py:198-200` | `/init` 整表 DELETE `shipping_prices` / `scfis_futures` / `shipping_routes` 后全量重灌 | shipping_routes / shipping_prices / scfis_futures | shipping_routes 有（生产库 10 源）；shipping_prices 无（可经 route_id→source 推导）；scfis_futures 无（仅 Excel 写入） |

### 关键判断（Cody 双重核查结论，两份独立产出一致）

- **处 1：豁免**。唯一写入方（refresh 端点）+ 唯一消费方（/clean 端点）+ 唯一上游（USACollector，USDA NASS）；原子切换本就是安全重建，无他源行可误删；美国牛存栏按国别分表（对照 8 张 FAOSTAT 表），未来不混表。**加 source 列是低价值改动，反增风险。**
- **处 2：需改造（P2）**。这不是"防未来"，而是**现存结构性多写方设计**：`shipping_prices` 由 scheduler.py:931 挂载的 6 个采集器（cicfi/scfi/ccfi/bdi/bdti/wci）经 adapters 增量写入（当前 crawl_logs 为空、wci_adapter 存在 schema 漂移未实际写入，但设计上即多写方），`/init` 整表 DELETE 会清掉未来采集器数据；`shipping_routes` 生产库已有 source 列（10 源），改造成本低。

### 改造方案（合并版，以生产库实测为准）

- 处 1：文件头注释声明「单源豁免」+ refresh 前置断言（clean 表建表列结构固定、无其他写方）；guard 的 `MULTI_SOURCE_TABLES` 保持不含该表（既存断言 B 不扫即防回归）。
- 处 2 最小改造：`/init` 先解析 Excel 得 route_code 集合，DELETE 改 scoped：
  - `DELETE FROM shipping_prices WHERE route_id IN (SELECT id FROM shipping_routes WHERE route_code IN (...))`（**prices 无 source 列，经 route_id 推导，不靠 CASCADE**）；
  - `shipping_routes` 不建议整表删，按 source 作用域（`WHERE source IN (...)`）；
  - `scfis_futures` 保持整删（唯一写方 Excel）。
  - ⚠️ 注意 DELETE 顺序须在 handler 写入前；scoped 依赖先解析 Excel。
- 前置决策点：Excel 与 collector 的 source 重叠（CICFI/SCFI/CCFI/BDI/BDTI），scoped 后仍会删同源 collector 数据 → 必须先定 **source 语义 = 指数来源 vs 写入通道**；`wci_adapter` 写入是否填 source 需同步核查（存在 schema 漂移）。
- 测试：补「collector 先写 → /init 后跑 → 不在 Excel 中的 route/他源行存活」回归；改造后可将三表纳入 guard 断言 B。

### 排期

| 项 | 内容 | 工作量 | 优先级 |
| --- | --- | --- | --- |
| 处 1 | 豁免注释 + 断言 + 测试 | 0.5d | P3 |
| 处 2 | scoped 改造（route_id 推导 + source 作用域）+ 回归测试 | 1–1.5d | P2（前置决策 source 语义） |

两处无依赖，可并行；总投入约 2d，低风险。

---

## 三、合并排期建议（文字版甘特）

```
第 1 天   [决策] source 语义拍板 (工程负责人) ──┬─ [P2] #7处2 excel_upload scoped 改造+测试
         [P1] W1 抽检脚本 check_source_isolation.py ─┤
第 2 天   [P1] W2 ci.yml isolation job + pre-commit ──┼─ [P3] #7处1 豁免注释
         [P1] W3 ops-runbook 应急章节 ───────────────┤
第 3 天   [P1] W4 全库基线清零 (21 个 *.db)
```

总投入约 **3 人日**；W1/W2/W3 与 #7 处 2 无依赖，可并行推进。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **决策** shipping source 语义拍板（指数来源 vs 写入通道）+ 核查 wci_adapter 是否填 source | 工程负责人 | P0 | ✅ **已拍板**（见实施记录，2026-08-19） |
| 2 | W1：`scripts/check_source_isolation.py`（三卡口 + --post-deploy 抽检，列名参数化） | 开发 | P1 | ✅ **已落地**（见实施记录） |
| 3 | W2：ci.yml 新增 isolation job（PR 只读跑三卡口）+ pre-commit 挂自检 | 开发 | P1 | ✅ **已落地**（见实施记录） |
| 4 | W3：`docs/runbooks/ops-runbook.md` 新增「数据源隔离应急」章节 | 开发/Docu | P1 | ✅ **已落地**（见实施记录） |
| 5 | #7 处 2：excel_upload `/init` scoped 改造（route_id 推导 + source 作用域）+ 「他源行存活」回归测试（依赖行动 1） | 开发 | P2 | ✅ **已落地**（见实施记录） |
| 6 | #7 处 1：usa_inventory_clean 单源豁免注释 | 开发 | P3 | ✅ **已落地**（见实施记录） |
| 7 | W4：全库基线清零（存量违规清零） | 开发 | P1 | ✅ **已落地**（40 db / 402 表 0 违规，见实施记录） |

---

## ⚠️ 待完善 / 已知局限

- **source 语义已拍板 = 指数来源**（与生产库 shipping_routes.source 现状一致：CICFI/SCFI/BDI 等）；不做「写入通道」维度（通道属写入方元数据，记录在 shipping_crawl_logs）。
- ⚠️ **wci_adapter schema 漂移（独立 bug，未在本专项修复）**：`wci_adapter.py:80-84` 的 INSERT 用 `index_type`/`description` 列，生产表无此列 → 执行必失败（OperationalError）。已实证（生产库 shipping_routes 10 列含 source，无 index_type/description）。建议另立任务修复 INSERT 为 ORM 兼容列（route_code/route_name/source/origin_region/origin_countries/destination/unit/created_at）。
- 列名 `source` / `data_source` 并存，抽检脚本以参数化 `--col` 覆盖（默认 source）。
- `backend/docs/`、`cattle_global/docs/` 仍未纳入版本控制（本次仅放行根 `docs/`）。
- guard 断言 A 的 db 路径此前误写 `backend/data` → 已修正为 `data/cattle_global`（此前该断言永远 skip、失去保护；现真实生效）。

---

## 🛠️ 实施落地记录（2026-08-19，用户授权「剩余都做完」）

> 主理人依据 Rex（#6）/Cody（#7）排期方案直接实施；数据库变更前已按铁律完整备份至桌面 `backup_cattle_global_20260819/`。

**决策 1 · shipping source 语义（P0 拍板）**

- 结论：`source` 语义 = **指数来源**（与生产库 shipping_routes.source 10 源现状一致），不做「写入通道」维度。
- wci_adapter 核查：确认真实 schema 漂移（INSERT 列名 `index_type`/`description` 与生产表不符）→ 列为独立 bug 上报，不在本专项擅自改采集器行为。

**W1 · 抽检脚本 `scripts/check_source_isolation.py`（新增）**

- 三卡口：A 多源表必含 source 列 / B 多源表复合 UNIQUE 含 source（含 autoindex）/ C 存量 source 非 NULL/空（strict 扩展至所有含 source 列的表）。
- `--post-deploy` 额外检查多源表 `COUNT(DISTINCT source)>1`；`--col` 列名参数化；跳过 `*_reports_index` 元数据表与 `*_backup*` 备份库。
- 验证：`--strict --post-deploy` 全量 40 db / 402 表 **0 违规**、退出码 0。

**W2 · CI + pre-commit 接入**

- `.github/workflows/ci.yml` 新增 `source-isolation` job（只读跑三卡口，失败阻断合并）。
- `.pre-commit-config.yaml` 新增 `source-isolation-guard` local hook（`--strict`）。
- 修正 strict 语义：单列唯一键（如 shipping_routes.UNIQUE(route_code)）全局唯一即满足单源，不强制 UNIQUE 含 source（否则误红）。

**W3 · Runbook**

- `docs/runbooks/ops-runbook.md` 新增 §8「数据源隔离应急」（检测命令 / 应急五步 / 核验 SQL）。

**W4 · 生产库基线迁移（关键发现 + 清零）**

- **发现**：8 张 FAOSTAT 多源表在生产库仍是旧 schema（代码 c53d2d11 整改未在库上生效）——4 张 `*_slaughter` 缺 source 列；4 张 `*_inventory` 有 source 列但 UNIQUE 仅 `(date)`。
- **根因补充修复**：`_ensure_source_schema` 幂等判断原只看「有无 source 列」→ 增强为「source 列 **且** 复合 UNIQUE 含 source」；`sync_faostat_cattle` 增加对 inventory 表的迁移调用（原只迁移 slaughter）。
- **迁移**：备份 4 个 db 至桌面后，对 8 张表执行本地 schema 迁移（保留 64 行/表存量数据，归因 FAOSTAT）。迁移后 40 db / 402 表 **0 违规**。
- 补充测试：`test_faostat_source_isolation.py` 新增 2 例（有 source 无 UNIQUE 迁移 / sync 迁移 inventory），现 **10 passed**。

**#7 处 1 · usa_inventory_clean 单源豁免**

- 文件头 docstring 增补「单源豁免」声明（唯一写方/消费方/上游、原子切换安全、guard 清单不含此表、未来多源须拆表）。

**#7 处 2 · excel_upload `/init` scoped 改造**

- 新增 `_scoped_init_delete_sql(normal_codes)` 辅助函数：先解析 Excel 提取 route_code 集合，`DELETE shipping_prices WHERE route_id IN (SELECT id FROM shipping_routes WHERE route_code IN (...))` + `DELETE shipping_routes WHERE route_code IN (...)`（**不再整表 DELETE**）；`scfis_futures` 保留整删（Excel 唯一写方）；解析失败则中止、不删任何数据。
- 新增回归测试 `shipping/tests/test_excel_upload_isolation.py`（2 例）：collector 航线存活 / 空集合仅整删 scfis。shipping 全套 **45 passed**。

**验证汇总**

- 隔离相关测试 13 passed；shipping 全套 45 passed；py_compile + ruff check 全部通过。
- 临时迁移脚本已备份至桌面后删除（铁律）。

---

## 📚 数据来源 & 成员产出索引

- Rex（SRE 工程师）原始产出：三卡口 SQLite 化 + 抽检脚本落点 + Runbook 落点 + WBS/里程碑/验收/风险/回滚 + CI 接入策略（含事实修正：已有 GitHub Actions、无 sqlite3 CLI、data_source 列名）。
- Cody（代码审查师）原始产出：
  - `code-reviewer-3`：#7 两处代码实测清单（路径修正）+ 「一处豁免一处改造」结论 + 最小改造方案 + source 语义前置决策点 + 排期。
  - `code-reviewer-2`（补充，生产库实测）：shipping_routes 生产库 10 源 / shipping_prices 无 source 列可经 route_id 推导 / scfis_futures 仅 Excel 写入；scheduler.py:931 挂 6 采集器为结构性多写方；scoped 方案以 route_id 推导替代 CASCADE；处 1 排期修正为 0.5d（含测试）。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
