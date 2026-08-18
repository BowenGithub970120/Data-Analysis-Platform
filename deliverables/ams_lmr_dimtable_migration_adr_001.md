# ADR-001: ams_lmr 维度表化（sections 维度表 + 在线迁移）

**状态:** Proposed **日期:** 2026-08-09

> 配套运行清单：`deliverables/ams_lmr_dimtable_migration_ops_plan.md`（SRE 维护，权威 runbook）本 ADR 为设计决策与 schema/迁移方案，不含实现代码；运行步骤以 runbook 为准。

## 背景 / Context

`ams_lmr_boxed_beef_cuts` 当前约 10,832 行，使用自由文本 `section_name`（`TEXT NOT NULL DEFAULT ''`，大小写敏感），`quality_grade` 由 `section_name` 子串硬匹配推导（`usda_ams_lmr.py` L714–722）。每次 `fetch_ams_lmr` 启动先调 `_migrate_cuts_unique`，用 `RENAME → 建表 → 拷贝 → DROP` 模式给 cuts 表补齐 `(report_date, section_name, cut_description, quality_grade)` UNIQUE 约束。

痛点：

- `section_name` 自由文本导致前端「明细切块」tab 按 `distinct(section_name)` 精确分组，任何大小写/拼写漂移都会裂分出多余分组；
- `quality_grade` 推导逻辑散落在采集代码，无法作为稳定维度复用；
- 无法支撑未来「按标准段 / 按 grade」的聚合与筛选。

目标：引入 `ams_lmr_sections` 维度表，将 `section_name` 规范为稳定 slug、将 `quality_grade` 改为维度表 lookup；**在线迁移、不丢数据、幂等、可回滚**。范围仅 `ams_lmr_boxed_beef_cuts` 及其来源 adapter/API，不动汇总表 `ams_lmr_boxed_beef`。

## 决策 / Decision

| 维度 | 选项 A：RENAME 原地迁移（本次采用） | 选项 B：ADD COLUMN + UPDATE | 选项 C：影子表双写 |
| --- | --- | --- | --- |
| 改动面 | 重建 cuts 表 + 新建 sections 表 | 仅加列 + UPDATE | 新建影子表 + 双写 |
| 不丢数据 | 拷贝保留全量行 | 原地 UPDATE，行数不变 | 双写保证 |
| 迁移锁窗口 | 1–5 秒（拷贝 10,832 行） | <10 ms 元数据 + 0.1–2 s UPDATE | 取决于双写实现 |
| 幂等 | 靠 `_cuts_has_slug_unique` 守卫跳过 | 靠列存在检查跳过 | 天然 |
| 回滚 | 整体备份恢复（库内不留快照） | 整体/定向回滚 | 切回旧表 |
| 并发风险 | RENAME 模式娇贵，需暂停采集 | 较稳 | 较稳 |
| 复杂度 | 中 | 低 | 高 |
| 与既有 `_migrate_cuts_unique` 一致 | 是（同模式） | 否 | 否 |

**决策：采用选项 A（`RENAME → 建表 → 拷贝 → DROP`）**，理由：

1. 与既有 `_migrate_cuts_unique` 同一迁移模式，团队经验可复用；
2. 一次性把 cuts 表重建为带 `section_slug` 的最终形态，避免 ADD COLUMN 后还要再跑一次大 UPDATE 的历史残留；
3. 回滚模型清晰（恢复备份 + 重启）。

代价：RENAME 模式比 ADD COLUMN 娇贵，迁移窗口必须暂停 `ams_lmr` 调度并禁止手动 fetch（见风险与协作点）。

## 目标 Schema

### 表 `ams_lmr_sections`（维度表，标准段）

```sql
CREATE TABLE ams_lmr_sections (
  slug          TEXT PRIMARY KEY,            -- 规范 slug，如 'choice_cuts'
  section_name  TEXT NOT NULL UNIQUE,        -- 规范展示名，如 'Choice Cuts'
  quality_grade TEXT NOT NULL DEFAULT '',    -- 'Choice' | 'Select' | 'Choice-Select' | ''
  sort_order    INTEGER NOT NULL DEFAULT 0,
  is_active     INTEGER NOT NULL DEFAULT 1
);
```

Seed（6 行，来自当前 `DISTINCT section_name`）：

| slug                   | section_name           | quality_grade |
| ---------------------- | ---------------------- | ------------- |
| choice_cuts            | Choice Cuts            | Choice        |
| select_cuts            | Select Cuts            | Select        |
| choice_and_select_cuts | Choice and Select Cuts | Choice-Select |
| ground_beef            | Ground Beef            | ''            |
| blended_ground_beef    | Blended Ground Beef    | ''            |
| beef_trimmings         | Beef Trimmings         | ''            |

### 表 `ams_lmr_boxed_beef_cuts`（迁移后）

- 保留全部现有列（含 UNIQUE 四元组 `(report_date, section_name, cut_description, quality_grade)`）。
- 新增 `section_slug TEXT NOT NULL`，语义外键指向 `ams_lmr_sections(slug)`（SQLite 不强制 FK）。
- `section_name` 归一为规范展示名（与 `ams_lmr_sections.section_name` 一致）。
- `quality_grade` 改为由 `section_slug` 维度 lookup 得到（与原子串推导结果逐行一致）。

### 索引

- 现有 UNIQUE `(report_date, section_name, cut_description, quality_grade)` 保留。
- 新增 `INDEX idx_cuts_slug ON ams_lmr_boxed_beef_cuts(section_slug)`。

## 在线迁移流程（Python，挂 fetch_ams_lmr 幂等自跑）

### 函数 `_migrate_cuts_dimension(conn)`

```python
def _migrate_cuts_dimension(conn):
    cur = conn.cursor()
    # 0) 自愈守卫（必须最先于幂等守卫）：修复「RENAME 后、CREATE 前崩溃」致主表消失、
    #    _cuts_old 成唯一副本的残留态；否则幂等守卫会在主表缺失时抛 OperationalError 死循环
    _heal_crashed_rename(conn)
    # 1) 幂等守卫：已迁移则直接返回（秒级跳过）
    if _cuts_has_slug_unique(cur):
        return
    # 1) slug 单射性兜底（任何 DDL 之前；失败则库零改动中止）
    _assert_slug_injective(cur)
    # 2) 建维度表 + seed（IF NOT EXISTS / INSERT OR IGNORE，重跑安全）
    cur.execute("CREATE TABLE IF NOT EXISTS ams_lmr_sections ("
                "slug TEXT PRIMARY KEY, section_name TEXT NOT NULL UNIQUE, "
                "quality_grade TEXT NOT NULL DEFAULT '', "
                "sort_order INTEGER NOT NULL DEFAULT 0, "
                "is_active INTEGER NOT NULL DEFAULT 1)")
    _seed_sections(cur)
    # 3) RENAME → 建新表（含 section_slug）→ 拷贝 → DROP 旧表
    cur.execute("ALTER TABLE ams_lmr_boxed_beef_cuts RENAME TO _cuts_old")
    cur.execute("""CREATE TABLE ams_lmr_boxed_beef_cuts (
        report_date TEXT, section_name TEXT, cut_description TEXT,
        quality_grade TEXT, ...,
        section_slug TEXT NOT NULL,
        UNIQUE(report_date, section_name, cut_description, quality_grade)
    )""")
    cur.execute("""INSERT OR IGNORE INTO ams_lmr_boxed_beef_cuts
        SELECT o.*, s.slug
        FROM _cuts_old o
        JOIN ams_lmr_sections s ON s.section_name = o.section_name""")
    cur.execute("DROP TABLE _cuts_old")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_cuts_slug "
                "ON ams_lmr_boxed_beef_cuts(section_slug)")
    conn.commit()
```

`_assert_slug_injective(cur)`：对 `SELECT DISTINCT section_name` 逐个算 slug，断言 `len(slugs) == len(set(slugs))`；因为 slug 基于 `LOWER`，大小写变体（如 `"Choice Cuts"` vs `"choice cuts"`）会塌缩为同 slug → 该断言**一并捕获 (a) 大小写变体与 (b) slugify 撞车**两类碰撞。不满足即抛错返回——此时任意 DDL 尚未执行，**库处于零改动状态**，可安全恢复或排查，不会半途 `IntegrityError`。

`_cut_grade_from_section_name` 等推导逻辑搬入维度表 seed；迁移后的 `quality_grade` 一律由 `section_slug` lookup，确保与原子串推导结果逐行一致（由 runbook 1.4 红线 + 2.3 对账覆盖）。

`_heal_crashed_rename(conn)`（🟠 合入前必改，共享 helper，`_migrate_cuts_unique` 与 `_migrate_cuts_dimension` 两处 RENAME 开头都调）：

```python
def _heal_crashed_rename(conn):
    cur = conn.cursor()
    main = _table_exists(conn, 'ams_lmr_boxed_beef_cuts')
    old  = _table_exists(conn, '_cuts_old')
    if not main and old:
        # 崩溃在 RENAME 之后、CREATE 之前：_cuts_old 是唯一副本，先救回主表
        cur.execute("ALTER TABLE _cuts_old RENAME TO ams_lmr_boxed_beef_cuts")
        cur.execute("DROP TABLE IF EXISTS _cuts_old")  # 已 rename 走，no-op 兜底
        conn.commit()
    elif main and old:
        # 主表在，_cuts_old 为残留旧副本 → 丢之（主表为权威）
        cur.execute("DROP TABLE IF EXISTS _cuts_old")
        conn.commit()
    elif not main and not old:
        # fail loud：此态无法自动恢复，提示值班从备份恢复、切勿手动 DROP 误伤
        raise RuntimeError(
            "ams_lmr_boxed_beef_cuts AND _cuts_old both missing - unrecoverable; "
            "restore cattle_usa.db from .pre-dim backup (do NOT manually DROP anything)")
    # main and not old → 正常态，不动
```

⚠️ 必须是 **restore-then-drop**：在主表已消失时裸 `DROP TABLE IF EXISTS _cuts_old` 会直接丢弃唯一副本、造成数据丢失。自愈后主表恢复为「RENAME 前」状态，`_cuts_has_slug_unique` 返回 False，迁移照常继续——崩溃可自愈，无需人工介入。

**审查补强点（落地补丁须遵守，已与 code-reviewer 对齐）**：

1. 助手签名统一为 `_table_exists(conn, name)`（与 runbook / 实现一致；勿传 cursor）。
2. `not main and not old` 分支 **fail loud**，错误信息对值班可操作——点明「从 `.pre-dim` 备份恢复 `cattle_usa.db`、切勿手动 DROP 任何表误伤」。
3. 即便将来采纳 `BEGIN IMMEDIATE` 根因加固，本守卫作为零成本防御纵深**保留不删**。
4. 救回的 `_cuts_old` 是崩溃前的迁移前快照（RENAME 后、CREATE 前无任何部分写入），救回后重跑迁移是安全的精确回放，无半截数据。

### 视图 / 兼容

保持 `ams_lmr_boxed_beef_cuts` 表名与列名不变（仅新增 `section_slug`、归一 `section_name`/`quality_grade`），API `api/ams_lmr.py` 无需改查询契约；前端「明细切块」tab 的 `distinct(section_name)` 分组收敛为规范段名。

### `_migrate_sections` 与 fetch 集成

将 `_migrate_cuts_dimension(conn)` 挂到 `fetch_ams_lmr`，**紧随 `_migrate_cuts_unique` 之后**调用。达成目标态后，`_cuts_has_slug_unique` 守卫使后续 fetch 秒级跳过——天然幂等、可自愈。

## 无数据丢失保证

- RENAME→拷贝用 `INSERT OR IGNORE`，保留 `_cuts_old` 全量行直至 `DROP`（DROP 在最后一步）。
- 行数守恒：迁移后 `COUNT(*)` == 迁移前（10,832），由 runbook 2.2 行数对账铁指标保证。
- 增量路径：迁移后新写入行经改造后的插入逻辑直接写 `section_slug` + 维度 lookup grade，与历史行一致。

## 回滚

- 首选：整体恢复 `cattle_usa.db` 备份（`cp ... .pre-dim-<ts>`，含 `.backup` 变体）+ 重启（生产 `reload=False`）。**库内不留可逆快照**——故迁移须排在「一次成功常规采集之后」的维护窗口，使最坏情况恢复丢失数据量最小。
- 定向回滚（值算错、列/表可留）：反向 UPDATE 还原 `section_slug`=NULL、`section_name` 原大小写、`quality_grade` 子串推导值。
- 维度表新建失败降级：插入代码先尝试维度 lookup，catch 或维度表为空时回退子串推导（现状逻辑），保证采集/查询可工作。

## 风险

| 风险 | 缓解 |
| --- | --- |
| (a) 大小写 / slugify 撞 UNIQUE → IntegrityError | 1.4(a) SQL 门禁 + `_assert_slug_injective` 双层防御，DDL 前干净中止 |
| (b) 迁移与增量采集并发（RENAME 模式） | 迁移窗口暂停 `ams_lmr` 调度 + 禁手动 fetch；可选 `BEGIN IMMEDIATE` 串行化 |
| (c) 代码改动未随重启上线 → 新行 `section_slug`=NULL | 代码改动 + 重启与迁移 + 暂停采集同步上线；2.3 slug 非空率对账 |
| (d) 回滚丢增量 | 迁移排在成功采集后窗口；恢复后按需补 `full_refresh` |
| (e) 🟠 RENAME 中途崩溃（RENAME 后、CREATE 前）→ 主表消失、`_cuts_old` 唯一副本；PRAGMA 守卫检测不到，每轮 fetch 死循环崩 | 迁移函数开头加 `_heal_crashed_rename` 自愈守卫（restore-then-drop）；runbook 2.1 pre-flight 加查 `_cuts_old` 残留=0、3.4 已订正。该守卫为合入前必改项 |

## 验证

- 2.1 Pre-flight：备份 + 撞键预检空集 + 行数/grade 基线（含一键 bash PASS/FAIL）。
- 2.2 执行中：每阶段影响行数、行数守恒、UNIQUE 零撞键。
- 2.3 上线后：grade/section 分布前后一致、slug 非空率 100%、前端 tab + API 验证、24h 观察。
- 4.x 长期：维度表为空/未知段、grade 异常、slug 空率突增告警。

## 影响

- 变容易：前端分组稳定、grade 作为维度复用、未来聚合筛选。
- 变困难：引入维度表 seed 需维护（新增/更名段时人工补映射）；迁移本身有 RENAME 窗口需运维配合。
- 需重新审视：采集插入逻辑（改走维度 lookup + 降级路径）、前端契约（规范段名）。

## 协作点（与 ops / runbook 对齐）

- 备份命名 `cattle_usa.db.pre-dim-<ts>`（含 `.backup` 变体）与 runbook 对齐。
- `reload=False` 必须手动重启；迁移挂 `fetch_ams_lmr` 幂等自跑。
- 写锁 1–5 秒，WAL 下读不阻塞；迁移窗口暂停采集 + 禁手动 fetch（RENAME 模式必选护栏）。
- 不丢数据：原地迁移保留全量、增量走新写入路径。
- 🟠 RENAME 崩溃窗口：runbook 2.1 pre-flight 已加 `_cuts_old` 残留检查（#5）、3.4 已订正「重跑即续完不成立」；代码侧 `_heal_crashed_rename` 自愈守卫为合入前必改（见风险 (e)）。

## 加固 / 可选（Hardening, Optional）

- 把 `_migrate_cuts_dimension(conn)` 整体包在 `BEGIN IMMEDIATE ... COMMIT` 内（在 `_assert_slug_injective` 守卫之后、RENAME 之前起事务），用 SQLite 写锁将「并发迁移」串行化。即便运维暂停被遗漏，第二个 fetch 进程的 `BEGIN IMMEDIATE` 会阻塞到第一个提交，随后 `_cuts_has_slug_unique` 守卫使其跳过——双保险，成本极低。
- 因为 SQLite 支持事务性 DDL，`BEGIN IMMEDIATE ... COMMIT` 还使整个迁移（RENAME/CREATE/INSERT/DROP）成为**原子操作**：任一步失败可整体回滚，进一步降低 RENAME 模式的中断风险。
- 此加固**不改动主流程**：幂等守卫与暂停采集护栏仍为权威前置；`BEGIN IMMEDIATE` 仅作为被遗漏时的兜底。
- 与 runbook 1.3「可选双保险」一致；**建议采纳**。
- **与 (e) RENAME 崩溃窗口的关系**：`BEGIN IMMEDIATE` 把整个迁移包成单事务，从根上消除「RENAME 已提交、CREATE 未执行」的崩溃窗口（崩溃回滚到 RENAME 前）。但它是**可选**加固；而 `_heal_crashed_rename` 自愈守卫是 **🟠 合入前必改**（覆盖未采用 BEGIN IMMEDIATE 的路径）。两者互补：自愈兜底必做，BEGIN IMMEDIATE 进一步消除窗口。
