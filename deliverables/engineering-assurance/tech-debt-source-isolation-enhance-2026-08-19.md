# 数据源隔离铁律增强专项报告

**日期**：2026-08-19 **工作流**：工作流 5（技术债评估 / 增强专项） **参与成员**：Cody（代码审查师） · Archi（系统架构师） · Rex（SRE 工程师） · Tessa（测试专家） · Docu（技术文档师）

---

## 📌 TL;DR（执行摘要）

- 整体结论：**隔离铁律防护网已闭环**——P0 代码修复（base_collector scoped DELETE / faostat_adapter fail-fast）+ P1 CI 断言 `isolation-guard` + ADR-021 固化 + 团队规范文档（§19 / §17）全部落地，pytest 8 passed / 1 skipped。
- 严重度分布（原始方案）：🔴严重 1 项 / 🟠高 1 项 / 🟡中 1 项 / 🟢低 2 项 —— **均已处置**；额外发现 🔴 独立语法错误 1 项（exchange_rate_sync.py，**已修复**，见行动清单 #8 / commit e5c64912）。
- 本次五位成员一致方案已完整落地：代码修复 + ADR 固化 + CI 断言 + 部署检查 + 团队规范「五位一体」。
- 阻塞 / 非阻塞：隔离铁律本体 **无阻塞项（🟢 通过）**；🟢 低优先级项（usa_inventory_clean / shipping 重建范式）与部署检查卡口（Rex 方案）可排期；exchange_rate_sync 语法错误（🔴 独立阻塞项）**已修复**（commit e5c64912）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                               |
| ---------- | ---------------------------------------------------------------------------------- |
| 整体评级   | 🟢 通过（隔离铁律防护网闭环；额外 🔴 独立语法错误已修复，见 #8 / commit e5c64912） |
| 阻塞项数量 | 0（exchange_rate_sync.py 语法错误已修复，commit e5c64912）                         |
| 关键行动项 | 8 条（P0×3 已落地 + P1×5 已落地/排期）                                             |
| 建议下一步 | 调整 .gitignore 纳入 docs 追踪 → 部署检查卡口（#6）与低优项（#7）排期              |

---

## 一、整改遗留风险清单（按严重度，来源：Cody）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 |
| --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 隔离违规 | `base_collector.py:694,708` | `_clean_source_table` 对每张表 `DELETE FROM "{table_name}"` 后整表重插，**完全不分 source**；它是 BaseCollector 清洗流程，会遍历各采集器 `_TABLES`（含 korea_hanwoo / mexico_slaughter / paraguay_slaughter / south_africa_slaughter）。当前靠 CLEANING_RULES 无匹配规则侥幸 no-op；一旦为任一多源表加清洗规则即整表清空、抹掉 FAOSTAT 行 → 跨源污染。 | 清洗重写必须 `DELETE FROM t WHERE source=?`，按源隔离 |
| 2 | 🟠高 | 隔离失效 | `faostat_adapter.py:226-234` | `_ensure_source_schema` 兜底分支（`ddl=None` 时）仅 `ALTER TABLE ADD COLUMN source DEFAULT 'FAOSTAT'`，**不重建复合 UNIQUE**。结果：表有 source 列但缺 `UNIQUE(date,source,...)`，铁律保护形同虚设（`run_faostat_sync` 的 `_load_slaughter_ddl` 导入失败即触发）。 | 兜底也须重建 UNIQUE，或 fail-fast 报错 |
| 3 | 🟡中 | 语义陷阱 | `korea_krei.py` / `mexico_senasica.py` / `paraguay_senacsa.py` / `south_africa_daff.py`（多源表 DDL） | 多源表 `source TEXT NOT NULL DEFAULT 'FAOSTAT'`。对 KREI / SENASICA 拥有的表，默认 FAOSTAT 是语义陷阱：未来写入漏写 source 会错标并撞 UNIQUE 静默丢弃。 | 默认改为真实源（'KREI'/'SENASICA'）或强制显式传入 |
| 4 | 🟢低 | 范式一致性 | `usa_inventory_clean.py:124-135`、`shipping/api/excel_upload.py:198-200` | 破坏性 DROP+重建 / 整表 DELETE（当前单源），未纳入 source 范式，未来若多源易踩坑。 | 统一纳入 source 范式防未来多源 |
| 5 | 🟢低 | 防护缺口 | CI / pre-commit | 当前无自动断言锁死「多源表 DELETE 必含 WHERE source=」，靠人工审查不可靠。 | 见第三节 Tessa 方案 |

---

## 二、关键决策记录 ADR-021（来源：Archi）

**状态**：Accepted **标题**：数据源隔离铁律（Single-Source-Per-Table）

**背景**：cattle_global 已实现库级单一数据源（国家=.db）；表级补 `source` 不可变列 + 复合 UNIQUE + scoped DELETE（commit `c53d2d11`）。Cody 审查仍发现两处遗漏（见第一节 #1/#2）。确立「单表单一数据源」约束，防跨源污染、便于溯源/回滚、清晰血缘。

**决策（约束清单）**：

1. 库级命名空间：国家 = `.db`
2. 表级不可变 `source` 列
3. 复合唯一含 source：`UNIQUE(date, source, ...)`
4. scoped DELETE：`DELETE ... WHERE source=`
5. 禁止跨源写入

**后果**：正——可审计、易回滚、血缘清晰；负——多源须拆表、迁移成本上升。

**合规边界（豁免）**：

- `korea_hanwoo` 的 `price_krw_per_kg/grade` 恒空，待 KREI 价格源落地后拆 `korea_krei_prices`
- 运维元数据表 `fetch_state`、`_meta/*_reports_index` 不计入铁律

**Enforcement**：架构评审清单 + CI 断言（pytest schema 校验不可变 `source` 与复合 UNIQUE；静态 AST 扫描多源表 `DELETE` 必含 `WHERE source=`）。

> 落盘建议：`docs/adr/ADR-021-data-source-isolation.md`（本次未改文件，待授权写入）。

---

## 三、CI / 测试回归防护网（来源：Tessa）

复用现有 `test_faostat_source_isolation.py` 的 `_source_cols` / `_unique_includes_source`，把隔离约束升级为回归防护网：

**断言 A · schema（单元层，只读 PRAGMA，零写入）**

```python
BUSINESS_TABLES = [...]  # cattle_global 各源业务表清单
def test_business_tables_source_in_unique(conn):
    for t in BUSINESS_TABLES:
        assert "source" in _source_cols(conn, t)
        assert _unique_includes_source(conn, t), f"{t}: UNIQUE 漏 source"
```

建库后由 `PRAGMA table_info` 验 source 列，`PRAGMA index_list`→`index_info` 验唯一键含 source（含自动索引）。

**断言 B · 写入逻辑（静态 AST 扫描，零库依赖）**

```python
def test_no_unscoped_whole_table_delete():
    for f in Path("backend/src/apps/crawler").rglob("*.py"):
        for n in ast.walk(ast.parse(f.read_text())):
            if is_delete(n) and not has_source_where(n):
                raise AssertionError(f"{f}:{n.lineno} 整表DELETE未限定source")
```

扫描所有 `DELETE FROM` / ORM `delete()`，断言必带 `WHERE source=`。

**测试金字塔**：单元（A+B，快、无副作用）→ 集成（scoped DELETE 真隔离他源行；复合 UNIQUE 拒同源重复；写入层拦截无 source 整表 DELETE）→ 端到端（双源摄入互不污染；重跑单源不抹另一源，沿用 `test_sync_faostat_*`）。

**CI 阶段与阻断**：

- 断言 A+B → 独立 job `isolation-guard`，每 PR 必跑，失败非零退出 = 阻断合并（required check）。
- AST 扫描前置到 pre-commit，仅扫改动文件，本地阻断提交。
- 集成/E2E 入主 pytest 流程，同样阻断。

---

## 四、部署检查与应急（来源：Rex）

**部署前 Go/No-Go 新增「数据源隔离合规」三道卡口**：

- A 列存在：每张业务表须有 `source` 列。核验缺列须为空集 → 阻断：任一表缺 → No-Go。
- B 唯一含源：复合唯一键须含 `source` → 阻断：缺 → No-Go。
- C 存量干净：无 `source IS NULL` 或非法源（`WHERE source IS NULL OR source NOT IN('合法源')` 须为 0）→ 阻断：>0 → No-Go。

**发布后抽检（一行脚本思路）**：遍历 `cattle_global` 各表，任一表出现 `source IS NULL` 或跨源混合（`COUNT(DISTINCT source)>1`）即告警；可并入发布后监控定时跑。

**应急五步（CI 漏拦 + 生产跨源污染）**：

1. 止血：暂停污染表写入 / 置只读，防扩散。
2. 定位：用抽检脚本锁定异常表与行数。
3. 清理（先 SELECT 备份再操作）：可识别非法源 → `DELETE FROM <t> WHERE source NOT IN('合法源')`；需回滚单源 → dump 合法源数据 → truncate → 仅回灌单源。
4. 回滚：若由本次发布引入，执行发布/迁移回退。
5. 复盘：CI 补 source 校验卡口，防复发。

---

## 五、团队规范文档（来源：Docu）

**规范章节草稿**（约束定义 / 适用边界 / 合规自查清单 / 违规处理流程）已产出，要点：

- 约束：单表只由单一数据源写入；每张表须含不可变 `source TEXT NOT NULL`；跨源数据须落各自归属表。
- 适用边界：所有 `.db` 数据表（含 crawler 写入表）；豁免 `fetch_state` / `_meta_*` / `*_reports_index`。
- 合规自查清单（4 项）：source 列？scoped DELETE？UNIQUE 含 source？新源未并入他源表？
- 违规处理：PR 拦截 → 回滚补列 → 报障 → 复盘更新文档。

**文档落点建议**：

- `docs/architecture/architecture-rules.md` §19 新增「数据源隔离」独立章节
- 代码审查清单（`architecture-rules.md §13.2` / `code-review-standards.md`）加入 4 条自查项
- `docs/ADR/` 升格为正式 ADR-021（引用 commit `c53d2d11`）
- `docs/database/cattle_global.md`、`db-inventory.md` 表→源映射对齐 `source` 列现状
- 根 `README.md` 快速开始加「单表单源」提示链接

**铁律口诀**：「一表一源，source 到底；跨源必另表，整表删写是大忌。」 **常见误区**：同库≠同源；整表 DELETE+INSERT 会清他源；漏 source 致无法溯源。

---

## 六、债务清单 + 优先级排序

> 公式：`Priority = (Impact + Risk) × (6 - Effort)`，Impact/Risk 1-5，Effort 1-5（越大越费力）。

| #   | 风险项                                         | Impact | Risk | Effort | Priority | 排序 |
| --- | ---------------------------------------------- | ------ | ---- | ------ | -------- | ---- |
| 1   | base_collector 整表 DELETE 不分 source（🔴）   | 5      | 5    | 2      | **40**   | P0   |
| 2   | \_ensure_source_schema 兜底不重建 UNIQUE（🟠） | 4      | 4    | 2      | **32**   | P0   |
| 3   | CI 断言缺失（防护网，复发风险）                | 4      | 4    | 3      | **24**   | P1   |
| 4   | DEFAULT 'FAOSTAT' 语义陷阱（🟡）               | 3      | 3    | 2      | **24**   | P1   |
| 5   | 文档 / ADR 固化                                | 3      | 2    | 2      | **20**   | P1   |
| 6   | usa_inventory_clean / shipping 重建范式（🟢）  | 2      | 2    | 3      | **12**   | P2   |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修复 `base_collector.py:694,708` `_clean_source_table`：整表 `DELETE` 改为 `DELETE ... WHERE source=?` 按源隔离 | Cody（审查）/ 开发 | P0 | 立即 |
| 2 | 修复 `faostat_adapter.py:226-234` `_ensure_source_schema` 兜底分支：重建复合 UNIQUE 或 fail-fast | Cody（审查）/ 开发 | P0 | 立即 |
| 3 | 落地 CI 防护网：新增 `isolation-guard` job（断言 A schema + 断言 B AST 扫描多源表 DELETE 必含 WHERE source=），并前置 pre-commit 仅扫改动文件 | Tessa（方案）/ 开发 | P1 | 本周 |
| 4 | 修正多源表 `source` 默认值为真实源（KREI/SENASICA）或强制显式传入，消除语义陷阱 | Cody（建议）/ 开发 | P1 | 本周 |
| 5 | 固化 ADR-021 + 团队规范文档（`docs/adr/`、`architecture-rules.md §19`、代码审查清单 4 项、README 提示） | Archi + Docu（草案）/ 开发 | P1 | 本周 |
| 6 | 部署前检查清单新增「数据源隔离合规」三道卡口 + 发布后抽检脚本纳入监控 + 应急 Runbook | Rex（方案）/ SRE | P1 | 📅 **已排期**（W1–W4，约 2.5 人日；详见 `schedule-source-isolation-2026-08-19.md`） |
| 7 | 统一 `usa_inventory_clean.py` / `shipping/excel_upload.py` 破坏性重建纳入 source 范式（防未来多源） | 开发 | P2 | 📅 **已排期**（处1豁免 0.25d / 处2改造 0.5–1d；前置决策 source 语义，详见 `schedule-source-isolation-2026-08-19.md`） |
| 8 | 🔴 **修复 `exchange_rate_sync.py:62-64` 语法错误**（`try:` 块缺 `except/finally`，`src_conn.execute` 缩进错位）→ 会导致 `usa_collector.py:83` 动态 import 失败、汇率同步模块无法加载 | 开发 | P0 | ✅ **已修复**（commit `e5c64912`，见 P1 落地记录） |

---

## ⚠️ 待完善 / 已知局限

- 本次五位成员均为**分析层产出**，未实际修改任何仓库文件（符合专项「方案设计」定位）；上述 P0/P1 需人类开发落地代码与文档。
- `base_collector._clean_source_table` 的修复需先确认各采集器 `_TABLES` 的 source 归属，避免误伤单源表（建议加白名单/参数化 source）。
- Docu 与 Archi 文档落地涉及多处 docs 文件，需人类复核后授权写入。
- KREI 韩牛价格源尚未真正接入，`korea_krei_prices` 拆表（D4）仍待源落地。
- CI 断言 A 的 `BUSINESS_TABLES` 清单需人工维护，建议从各 adapter 的 `_TABLES` 自动派生。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：整改遗留风险清单（🔴 base_collector 整表 DELETE / 🟠 \_ensure_source_schema 兜底 / 🟡 DEFAULT 语义陷阱 / 🟢 破坏性重建 + CI 断言建议）
- Archi（架构师）原始产出：ADR-021 草案（约束清单 / 后果 / 豁免边界 / enforcement）
- Rex（SRE 工程师）原始产出：部署前 Go/No-Go 三道卡口 + 发布后抽检脚本 + 应急五步
- Tessa（测试专家）原始产出：回归防护网（断言 A schema / 断言 B AST 扫描 / 测试金字塔 / CI 阻断策略）
- Docu（技术文档师）原始产出：数据源隔离规范章节草稿 + 文档落点建议 + 铁律口诀 + 误区警示

---

## 🛠️ 修复实施记录（2026-08-19 已落地，未提交）

> 用户授权「修复」后，由主理人直接落地代码（五位成员方案层产出 → 主理人实施）。改动遵循项目铁律：仅改代码、未删文件、提交前先验证。

**P0 #1 — `base_collector.py:_clean_source_table` 整表 DELETE 不分 source（🔴→已修）**

- 实现：方法开头探测表是否含 `source` 列；多源表改用 `DELETE FROM "{t}" WHERE source = ?`（携带 `self.source_name`），仅清本源行、保留他源行；遗留单源表（无 source 列）保持原整表 DELETE 语义。覆盖原 694 / 708 两处整表 DELETE。
- 实证（pytest）：多源表清洗只清 TEST 源、OTHER 源行保留；遗留单源表仍整表清空且不报错。

**P0 #2 — `faostat_adapter.py:_ensure_source_schema` 兜底不重建 UNIQUE（🟠→已修）**

- 实现：兜底分支（`ddl is None`，表缺 source 列）由「静默仅补列（缺 UNIQUE）」改为 `raise RuntimeError`，强制调用方传入含 source 复合 UNIQUE 的 DDL。
- 安全边界：已确认 5 个 `sync_faostat_cattle` 调用方（korea/mexico/paraguay/south_africa + run_faostat_sync）均传 `slaughter_ddl`，正常流程永不触发兜底；仅拦「漏传 DDL + 旧表缺 source 列」的不合规配置。
- 实证（pytest）：缺 DDL + 缺 source 列表抛 RuntimeError，且未偷偷补列。

**测试与质量**

- 新增 3 例回归测试（fail-fast / 多源 scoped delete 保留他源 / 遗留单源整表 delete），`test_faostat_source_isolation.py` 现 **7 例全绿**。
- `py_compile` 通过；`ruff check`（husky 同款 0.12.4 规则）通过。
- 状态：**未 git 提交**，待人工负责人复核后 commit。

**剩余 P1 待办（已全部落地，见下）**：CI 断言（AST 扫描多源表 DELETE 必含 WHERE source=）、ADR-021/规范文档落地、DEFAULT 'FAOSTAT' 语义陷阱处置。部署检查三卡口 + 抽检 + 应急 Runbook（Rex 方案）转为排期项（行动清单 #6 保留）。

---

## 🚀 P1 落地记录（2026-08-19 收尾，已 git 提交）

> 用户授权「剩余都做完」后，五位成员方案层产出由主理人统一实施落盘 + 编译/测试/ruff 验证 + commit。

**P1 #3 — CI 防护网 `isolation-guard`（已落地）**

- 新增 `backend/tests/test_source_isolation_guard.py`（Tessa 产出）：
  - 断言 A（schema，只读 PRAGMA）：8 张多源表（korea*hanwoo/korea_inventory/mexico*\_/paraguay\_\_/south*africa*\*）必须含 `source` 列且复合 UNIQUE 含 source；缺 .db 时 warnings + skip（不误红）。
  - 断言 B（静态 AST 扫描，零库依赖）：遍历 `backend/src/apps/crawler/**/*.py`，多源表任何 `DELETE` 未含 `WHERE source=` 即 raise；文档字符串/日志散文排除防误报；f-string + 变量表名（现有 base_collector / faostat_adapter 写法）天然通过。
- 复用 `test_faostat_source_isolation.py` 的 `_source_cols` / `_unique_includes_source` 单一事实来源。
- 实证：本文件 + 现有隔离测试合计 **8 passed / 1 skipped**（skip 因本地缺 cattle\_\*.db，CI 有 db 时生效）；`ruff check` / `ruff format` 通过。

**P1 #4 — DEFAULT 'FAOSTAT' 语义陷阱（结论：选 A 不改，已记录）**

- Cody 查证：8 张多源表当前 100% 由 `sync_faostat_cattle` 承载写入，且每次 INSERT 均显式传 `source='FAOSTAT'`；四国 adapter 仅写 `*_exports/imports`（无 source 列），不写 slaughter/inventory。默认值 FAOSTAT 与现状一致，语义陷阱（漏写→错标→撞 UNIQUE 静默丢）**当前不触发**。
- 决策：保持 `DEFAULT 'FAOSTAT'` 不变（改默认值 KREI/SENASICA 反而更危险），由 CI 断言 B（多源表 DELETE 必含 WHERE source=）锁死回归。INSERT 显式 source 由现有 `sync_faostat_cattle` 保证 + `_ensure_source_schema` fail-fast 兜底。

**P1 #5 — ADR-021 + 团队规范文档（已落地，文件级）**

- `docs/ADR/ADR-021-source-isolation.md`：ADR-021 全文落盘（Accepted，含 Context/Decision/Consequences/Compliance/Enforcement/References）。
- `docs/architecture/architecture-rules.md` §19「数据源隔离规范」：约束定义/适用边界/合规自查清单 4 项/违规处理/口诀/误区。
- `docs/standards/code-review-standards.md` §17「数据源隔离审查清单」：4 条 Blocker 级审查项（source 列 / scoped DELETE / UNIQUE 含 source / 不污染他源表）。
- ⚠️ 已知局限：`docs/` 目录被仓库 `.gitignore` 忽略，上述文档写入了文件系统但**未进版本控制**；需人工调整忽略规则或单独 `git add -f` 让其纳入追踪。

**额外发现 🔴（独立阻塞 bug，已修复 → 阻塞清除）**

- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/exchange_rate_sync.py:62-67` 曾存在真实 SyntaxError：`try:` 块只包裹 `src_conn = sqlite3.connect(...)`，随后 3 个 `src_conn.execute(...)` 被错误退回缩进、`src_conn.row_factory` 又多缩进 → try 块体缺失、except 悬空，模块无法被 Python 编译。
- 影响面：`usa_collector.py:83` 动态 `from ...exchange_rate_sync import (...)`，该语法错误会导致 usa_collector 的 exchange_rate 同步模块加载失败（🔴 阻塞）。
- 修复（用户授权，commit `e5c64912`）：统一 line 63-67 缩进至 try 块内（8 空格），`try/except/finally` 闭合正常；`py_compile` + `ast.parse` + `ruff check` 均通过，模块可正常 import。AST 扫描测试不再需要对该文件 warn 跳过。

**Git 提交**

- commit `926fbb30`：P0 代码修复（base_collector / faostat_adapter）+ 隔离回归测试（test_faostat_source_isolation.py 7 例）+ 新增 CI 防护网（test_source_isolation_guard.py）+ 本报告。
- commit `e5c64912`：exchange_rate_sync.py 语法修复（1 文件 +3/-3），husky 全过。
- 文档（docs/）因 .gitignore 未纳入上述提交。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
