# AMS LMR Boxed Beef 明细切块 · Schema/数据迁移 可运维性评估与上线清单

> 评估对象：`ams_lmr_boxed_beef_cuts`（当前 ≈10,832 行）→ 引入维度表 `ams_lmr_sections`，将 `section_name` 规范为稳定 slug、将 `quality_grade` 改为维度表查找；在线迁移、不丢数据、幂等、可回滚。范围：仅 `ams_lmr_boxed_beef_cuts` 及其来源 adapter/API，不动汇总表 `ams_lmr_boxed_beef`。本文为**纯评估 + 运行清单**，不含迁移实现代码。所有 SQL 均为运维 runbook 命令，非迁移脚本本身。

---

## 0. 已核对的代码事实（评估依据）

| 项 | 出处 | 对迁移的影响 |
| --- | --- | --- |
| `section_name TEXT NOT NULL DEFAULT ''`，自由文本、大小写敏感 | `usda_ams_lmr.py` DDL L131 | 归一化会改变该列值，影响 UNIQUE 与前端分组 |
| `quality_grade` 由 `section_name` 子串硬匹配推导 | `usda_ams_lmr.py` L714–722 | 迁移把推导逻辑搬到维度表；必须保证结果一致 |
| UNIQUE `(report_date, section_name, cut_description, quality_grade)` | DDL L140 | 大小写/ grade 归一若使两行撞键，UPDATE 会 IntegrityError |
| `fetch_ams_lmr` 每次启动先调 `_migrate_cuts_unique` | L237–238 | 新迁移函数**也应挂到 `fetch_ams_lmr`**，否则重跑不会自愈 |
| fetch 连接：`journal_mode=WAL` + `synchronous=OFF` | L225–226 | 读不阻塞写；但写与写互斥（全库写锁） |
| API 读连接 `timeout=30` | `api/ams_lmr.py` L34 | 迁移期间读请求照样响应，不受影响 |
| DB 路径 `data/cattle_global/cattle_usa.db` | `api/ams_lmr.py` L27 | 备份/恢复的目标文件 |
| `start_simple.py`：`reload = (APP_ENV=="development")` | L28 | 生产默认 `reload=False` → 改代码/表结构必须手动重启 |
| 前端「明细切块」tab：`cutsSections = distinct(section_name)` 精确匹配 | `AmsLmrSection.vue` L269–275 | `section_name` 值变化会直接改变下拉分组 |

---

## 1. 可运维性评估

### 1.1 在线迁移的锁表/阻塞时长估算

SQLite 单文件库的写操作对**整个数据库加写锁**（WAL 下读不被阻塞，但写与写互斥）。本迁移的写操作分解（10,832 行基准）：

| 步骤 | 操作 | 写锁耗时估算（本地盘/WAL/sync=OFF） |
| --- | --- | --- |
| A | `CREATE TABLE ams_lmr_sections` | <10 ms |
| B | 从 `DISTINCT section_name` 填充维度表（≈6 行） | <10 ms |
| C | `ALTER TABLE … ADD COLUMN section_slug` | **仅改元数据，不重写表**，<10 ms |
| D | 大 `UPDATE`：重算 slug + 重算 grade + 大小写归一（10,832 行） | **主导项**，SSD 上约 0.1–2 s；保守（机械盘/sync=FULL）几秒 |
| E（备选） | 若用 RENAME→CREATE→INSERT OR IGNORE SELECT 模式 | 拷贝 10,832 行约 1–3 s |

- **结论（当前规模）**：单写者持有写锁的窗口约 **1–5 秒**。期间：
  - **读（API 查询）完全不受影响**（WAL 读不阻塞写）——前端可继续访问。
  - **其他写者（正在进行的 `fetch_ams_lmr`）会被阻塞或立即 `SQLITE_BUSY` 报错**，无数据损坏（SQLite 事务性保证），但会很吵。
- **建议在采集空闲窗口做**：虽然秒级，但这是「写锁 + 结构变更」操作，应避开每日采集高峰；同时**暂停 `ams_lmr` 采集任务**以彻底消除写竞争（见 1.3）。
- **是否分批 UPDATE**：10,832 行单次 UPDATE 完全可行。但强烈建议脚本**支持分块提交（如每 1,000 行一提交）**，理由：① 每语句锁窗口更短、对偶发读峰值更友好；② 有进度可观测点；③ 未来数据增长到 10 万+ 行时（UPDATE 可能 10–30 s、百万行达分钟级）天然可扩展。当前规模分批不是必须的，但是「不翻车」的廉价保险。
- **推荐采用 ADD COLUMN + UPDATE 模式（步骤 C+D）**，而非 RENAME 模式：本迁移不改列集/UNIQUE，ADD COLUMN 最廉价、风险最低；RENAME 模式仅作为「若后续要改 UNIQUE/删列」的备选（沿用 `_migrate_cuts_unique` 先例）。

### 1.2 幂等性检查点（重跑安全性）

迁移脚本重跑必须安全——本库已有先例（`_migrate_cuts_unique` 靠 `PRAGMA index_list` 判断是否已迁移而提前返回）。对新迁移逐一核对：

| 检查点 | 是否重跑安全 | 实现要求 |
| --- | --- | --- |
| 维度表 `ams_lmr_sections` 已存在 | 安全 | `CREATE TABLE IF NOT EXISTS` |
| 维度表重复行 | 安全 | 用 `INSERT OR IGNORE` / upsert on `(slug)`（或 on `(section_name)` 唯一键）填充，重跑不增重复 |
| `section_slug` 列已存在 | 安全 | ADD COLUMN 前用 `PRAGMA table_info(ams_lmr_boxed_beef_cuts)` 检查，列已存在则跳过（否则 ALTER 报错） |
| 大 UPDATE 重跑 | 安全（幂等） | slug/grade/大小写是 `section_name` 的确定性函数；重跑只是重算相同值。前提是**维度表 seed 稳定**（不要每次从当前数据重新生成 slug，避免数据变化导致 slug 漂移） |
| 行数不增不减 | 安全 | 采用**原地 UPDATE**（非重建重插），行数天然不变；若走 RENAME 模式则必须 `INSERT OR IGNORE` + 匹配的 UNIQUE，避免丢行/重行 |
| ⚠️ 大小写归一引发的 UNIQUE 撞键 | **重跑会失败** | 见 1.4 红线——必须先预处理撞键，否则第 2 次 UPDATE 仍会 IntegrityError |
| 自愈能力 | 安全 | 将 `_migrate_sections(conn)` 挂到 `fetch_ams_lmr`（紧随 `_migrate_cuts_unique` 之后），使每次 fetch 自动补迁移，天然幂等 |

### 1.3 与增量采集并发的风险

`fetch_ams_lmr` 支持 `full_refresh` 与增量两种模式，且挂在 `ams_lmr` 采集器（daily + 手动触发入口）。迁移中途触发 fetch 的后果：

- **迁移使用 ADD COLUMN + UPDATE（无 RENAME）**：不碰表结构改名，撞锁风险低。但大 UPDATE 持写锁期间，并发 fetch 的写会 `SQLITE_BUSY`→被计入 `errors`，本次 fetch 静默无产出或报错；**不会损坏数据**（事务边界）。
- **若迁移误用 RENAME/CREATE/DROP 模式**：并发 fetch 也可能同时做 DDL → **schema 损坏风险显著升高**，绝对禁止在采集运行时做 RENAME。本次 ADR-001 即采用 `RENAME→建表→拷贝→DROP` 模式，因此**迁移窗口内必须暂停 `ams_lmr` 调度（且禁止手动 fetch）**，确保同一时刻只有一个 fetch 在执行迁移，杜绝两个进程同时对同一表 RENAME 造成 schema 损坏。
- **可选双保险（belt-and-suspenders，非必须）**：把 `_migrate_cuts_dimension` 整体包在 `BEGIN IMMEDIATE ... COMMIT` 内，用 SQLite 写锁把「并发迁移」串行化——即便暂停被遗漏，第二个进程也会阻塞到第一个提交、随后看到「已迁移」而跳过。成本极低、收益是双保险；建议 ADR 采纳。
- **迁移后、后端代码未重启前触发 fetch（最危险窗口）**：旧插入逻辑仍按 `section_name` 子串推导 grade，但因未写入 `section_slug`，**新行 `section_slug` 为 NULL** → 与已迁移历史行不一致。必须由「代码改动 + 重启」与「迁移 + 暂停采集」同步上线来消除。
- **结论**：迁移窗口内**暂停 `ams_lmr` daily 任务 + 禁止手动触发 fetch**；API（只读）可保持在线；迁移后再恢复采集。

### 1.4 上线前红线（必须先排查）

1. **大小写变体撞 UNIQUE（SQL 门禁，1.4(a)）**：不同 casing 的同一段名（如 `"Choice Cuts"` vs `"choice cuts"`）归一后会撞 `(report_date, section_name, cut_description, quality_grade)` UNIQUE → `UPDATE` 第 2 行 `IntegrityError`。**正确预检 SQL（按去重原始写法计数，避免误报）**：
   ```sql
   SELECT LOWER(section_name) AS k,
          COUNT(DISTINCT section_name) AS n_casing
   FROM ams_lmr_boxed_beef_cuts
   GROUP BY LOWER(section_name)
   HAVING COUNT(DISTINCT section_name) > 1;
   -- 空结果 = 通过
   ```
   > ⚠️ 旧式 `HAVING COUNT(*)>1` 会**误报全部 6 个段**（每段几千行，`COUNT(*)` 必 >1），必须用 `COUNT(DISTINCT section_name)`。若命中：先人工去重/合并，再归一；或在迁移里用 `ON CONFLICT DO NOTHING` 容错并告警。
2. **slugify 撞键（应用侧兜底，1.4(b)）**：不同 `section_name` slugify 后相同（如 `"Choice Cuts"` 与 `"Choice-Cuts"` 都→`choice_cuts`）→ 维度表 `(slug)` 唯一键冲突。SQL 无法干净复现 slugify，**必须由代码侧 `_assert_slug_injective` 覆盖**：迁移函数内、任何 DDL 之前对 `SELECT DISTINCT section_name` 逐个算 slug，断言 slug 集合与原始名集合等势；一旦失败直接抛错返回，**库处于「零改动」状态**（不会半途 `IntegrityError`）。
   - **双层防御**：runbook 1.4(a) SQL 门禁 = 仅抓大小写变体；`_assert_slug_injective`（DDL 前、零改动中止）= 全量覆盖 (a)+(b)。任一不通过，迁移在污染库之前干净中止。
3. **grade 分布一致性**：维度表 lookup 必须与现状子串逻辑产出**完全一致**的 grade（Choice/Select/Choice-Select），Ground/Blended Ground Beef/Beef Trimmings 的 grade 仍为 `''`。否则 UNIQUE 与前端筛选异常。

> **真实库证据（当前 `cattle_usa.db`，10,832 行）**：6 个 distinct 段（Choice Cuts / Select Cuts / Ground Beef / Blended Ground Beef / Choice and Select Cuts / Beef Trimmings）无空值、无大小写变体、slug 互异无 slugify 撞车 → 1.4(a) 与 `_assert_slug_injective` **今天都通过**，首次 fetch 一次过。预检的真正价值是防御**未来** USDA 更名 / 新增段——届时若触发，迁移会在 DDL 前干净中止（不污染库），由人工校准维度表后再跑。

---

## 2. 部署 / 上线检查清单（Go / No-Go）

> 铁律：**任何删数据 / 改结构操作前，先对 `cattle_usa.db` 做完整备份。**

### 2.1 迁移前（Pre-flight）

- [ ] **完整备份**（二选一，务必成功）：
  - 文件级：`cp data/cattle_global/cattle_usa.db data/cattle_global/cattle_usa.db.pre-dim-$(date +%Y%m%d_%H%M%S)`（命名与 ADR-001 对齐）
  - 或 SQLite 在线备份（wal 下也安全）：`sqlite3 data/cattle_global/cattle_usa.db ".backup 'data/cattle_global/cattle_usa.db.pre-dim'"`
  - 校验备份大小 ≈ 原文件：`ls -l data/cattle_global/cattle_usa.db*`
- [ ] **WAL 落盘**：`sqlite3 data/cattle_global/cattle_usa.db "PRAGMA wal_checkpoint(TRUNCATE);"`（避免备份漏掉 -wal 未合并内容）
- [ ] **确认当前行数**：`SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts;`（记录基线，预期 ≈10,832）
- [ ] **确认无进行中采集任务**：停掉 `ams_lmr` daily 调度；确认无手动 fetch 在跑（检查进程/调度器状态）
- [ ] **预检 1.4 红线**：跑 1.4 的撞键预检 SQL，结果为空才继续；否则先处理
- [ ] **枚举实际 distinct section_name（含大小写）**：`SELECT section_name, COUNT(*) FROM ams_lmr_boxed_beef_cuts GROUP BY section_name ORDER BY section_name;` → 用于敲定维度表 6 个标准段的 slug 与 grade 映射
- [ ] **记录 grade 基线**：`SELECT quality_grade, COUNT(*) FROM ams_lmr_boxed_beef_cuts GROUP BY quality_grade;`
- [ ] **确认迁移函数已挂入 `fetch_ams_lmr`**（与 `_migrate_cuts_unique` 并列调用），且所有幂等守卫就位（C 列存在检查 / 维度表 IF NOT EXISTS / INSERT OR IGNORE）
- [ ] **确认插入代码也已改造**：新行写入 `section_slug`（维度 lookup）+ grade（维度 lookup），并对「维度表缺失/为空」有降级（回退子串推导），与迁移一起随重启上线

#### Pre-flight 一键脚本（copy-paste 即出 go/no-go）

手动 SQL（逐条复制运行，关注括号里的期望值）：

```sql
-- 0) 尚处迁移前态（section_slug 列不存在）
SELECT COUNT(*) FROM pragma_table_info('ams_lmr_boxed_beef_cuts') WHERE name='section_slug';  -- 期望 0
-- 1) 行数基线
SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts;  -- 期望 10832
-- 2) distinct 段数
SELECT COUNT(DISTINCT section_name) FROM ams_lmr_boxed_beef_cuts;  -- 期望 6
-- 3) 1.4(a) 大小写变体预检（修正版，COUNT(DISTINCT)）
SELECT LOWER(section_name) k, COUNT(DISTINCT section_name) n
FROM ams_lmr_boxed_beef_cuts GROUP BY LOWER(section_name) HAVING COUNT(DISTINCT section_name)>1;  -- 期望空集
-- 4) grade 基线（供 2.3 对账）
SELECT quality_grade, COUNT(*) FROM ams_lmr_boxed_beef_cuts GROUP BY quality_grade;  -- 期望 选择/优选 两类
-- 5) 无残留半迁移 _cuts_old（期望 0，详见 3.4；>0 表示上次迁移在 RENAME 后崩溃）
SELECT COUNT(*) FROM sqlite_master WHERE name='_cuts_old';  -- 期望 0
```

或一键 bash（自动判 PASS/FAIL，FAIL 直接 abort 维护窗口，值守零判断负担）：

```bash
#!/usr/bin/env bash
set -euo pipefail
DB="data/cattle_global/cattle_usa.db"
echo "== Pre-flight: ams_lmr dimension-table migration =="
slug_col=$(sqlite3 "$DB" "SELECT COUNT(*) FROM pragma_table_info('ams_lmr_boxed_beef_cuts') WHERE name='section_slug';")
rows=$(sqlite3 "$DB" "SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts;")
distinct_sec=$(sqlite3 "$DB" "SELECT COUNT(DISTINCT section_name) FROM ams_lmr_boxed_beef_cuts;")
case_var=$(sqlite3 "$DB" "SELECT COUNT(*) FROM (SELECT LOWER(section_name) k, COUNT(DISTINCT section_name) n FROM ams_lmr_boxed_beef_cuts GROUP BY LOWER(section_name) HAVING COUNT(DISTINCT section_name)>1);")
stale=$(sqlite3 "$DB" "SELECT COUNT(*) FROM sqlite_master WHERE name='_cuts_old';")
echo "section_slug col exists (expect 0) : $slug_col"
echo "total rows        (expect 10832)   : $rows"
echo "distinct sections (expect 6)       : $distinct_sec"
echo "case-variant groups (expect 0)     : $case_var"
echo "_cuts_old residual   (expect 0)    : $stale   <- 见 3.4 半迁移恢复"
echo "-- grade baseline --"
sqlite3 -header -column "$DB" "SELECT quality_grade, COUNT(*) AS n FROM ams_lmr_boxed_beef_cuts GROUP BY quality_grade;"
# 10832 为当前基线；若库已按预期增量增长，改为当前实际行数再判
if [ "$slug_col" = "0" ] && [ "$rows" = "10832" ] && [ "$distinct_sec" = "6" ] && [ "$case_var" = "0" ] && [ "$stale" = "0" ]; then
  echo "PRE-FLIGHT: PASS"
else
  echo "PRE-FLIGHT: FAIL -> abort 维护窗口，勿继续"
  exit 1
fi
```

**Go / No-Go 门槛**：备份成功 + 行数已记 + 无采集在跑 + 撞键预检为空 + 降级逻辑就位 → **GO**。

### 2.2 迁移中（Execution）

- [ ] 在采集暂停窗口内执行迁移（推荐：直接触发一次 `fetch_ams_lmr` 以走 `_migrate_sections` 自愈路径；或用一次性脚本，但要与前者等价）
- [ ] **执行顺序对账**：
  1. `CREATE TABLE ams_lmr_sections IF NOT EXISTS` → 验证：`SELECT COUNT(*) FROM ams_lmr_sections;`（预期 = distinct section 数，≈6）
  2. 填充维度表（INSERT OR IGNORE / upsert）→ 验证：逐行比对 seed 的 slug/grade 与 1.4 敲定的映射
  3. `ADD COLUMN section_slug`（带 `PRAGMA table_info` 守卫）→ 验证：`PRAGMA table_info(ams_lmr_boxed_beef_cuts);` 含 `section_slug`
  4. 大 UPDATE（重算 slug + grade + 大小写归一；建议分块提交）→ 验证每步影响行数 = 总行数（无 IntegrityError）
- [ ] **行数对账（铁指标）**：`SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts;` == 迁移前基线（10,832）→ 不一致立即中止进入回滚
- [ ] **UNIQUE 完整性对账**：`SELECT COUNT(*) FROM (SELECT 1 FROM ams_lmr_boxed_beef_cuts GROUP BY report_date, section_name, cut_description, quality_grade HAVING COUNT(*)>1);` == 0（无撞键残留）
- [ ] **日志/可观测点**：迁移脚本打印每阶段「开始/影响行数/耗时」；关注是否出现 `IntegrityError`/`SQLITE_BUSY`；WAL 下读请求应无 5xx
- [ ] **遇错即停**：任一阶段报错 → 停止、保留现场、进入第 3 节回滚，不要裸重试

### 2.3 迁移后（Post-flight / 上线）

- [ ] **重启后端进程**：`start_simple.py` 默认 `reload=False`，必须手动重启（kill 旧 uvicorn + 重新 `python backend/start_simple.py`）使新插入逻辑 + 迁移生效
- [ ] **grade 分布对账**（前后对比）：
  ```sql
  SELECT quality_grade, COUNT(*) FROM ams_lmr_boxed_beef_cuts GROUP BY quality_grade ORDER BY 2 DESC;
  ```
  与迁移前基线对比：Choice/Select/Choice-Select 计数应一致；Ground/Blended Ground Beef/Beef Trimmings 仍为空（`''`）
- [ ] **section 分组对账**（前后对比）：
  ```sql
  SELECT section_name, COUNT(*) FROM ams_lmr_boxed_beef_cuts GROUP BY section_name ORDER BY 2 DESC;
  SELECT section_slug, COUNT(*) FROM ams_lmr_boxed_beef_cuts GROUP BY section_slug ORDER BY 2 DESC;
  ```
  归一后 `section_name` distinct 数应收敛为 ≈6；`section_slug` distinct 数 = 标准段数（无 NULL、无重复）
- [ ] **slug 非空率**：`SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts WHERE section_slug IS NULL OR section_slug='';` == 0
- [ ] **前端「明细切块」tab 验证**：加载页面 → 明细段下拉应列出规范段名（如 Choice Cuts / Select Cuts / Choice and Select Cuts / Ground Beef / Blended Ground Beef / Beef Trimmings）；切换段、翻页、按 grade 筛选均正常；分组渲染无误
- [ ] **API 验证**：`GET /boxed-beef-cuts?section_name=Choice Cuts` 与 `?quality_grade=Choice` 返回符合预期
- [ ] **恢复采集**：确认一切正常后，重新启用 `ams_lmr` daily 任务
- [ ] **观察 24h**：次日采集跑完后复跑第 1 节对账 SQL，确认新插入行的 `section_slug` 非空、grade 分布稳定

---

## 3. 回滚方案

### 3.1 首选：从备份整体恢复（最干净、保证一致）

迁移可能改动 3 处：维度表、新增列、历史行值。整体恢复 `cattle_usa.db` 可一次性还原全部。

- 停采集（避免恢复后被新 fetch 又写脏）。
- 恢复：`cp data/cattle_global/cattle_usa.db.bak data/cattle_global/cattle_usa.db`（或 `.restore`）。
- 重启 `start_simple.py`。
- ⚠️ **代价**：恢复点之后的任何新插入（若迁移后已恢复采集并跑过）会丢失 → 因此迁移应放在**紧邻一次成功采集后 / 采集空闲窗口**，使「恢复备份」丢失量最小化；恢复后按需补一次 `full_refresh` 或增量。

### 3.2 定向回滚（仅改值、想保留迁移后新插入）

若只是 slug/grade/大小写值算错、但新增列与维度表本身可留：

- 反向 UPDATE：把 `section_slug` 置回 NULL、`section_name` 还原为原始大小写、`quality_grade` 还原为子串推导值（需迁移前已 SELECT 留存原始值快照，或用备份库 `SELECT … EXCEPT` 比对导出）。
- 保留 `ams_lmr_sections` 表（无害）或 `DROP TABLE ams_lmr_sections`（维度表仅新建失败时有意义，见 3.3）。

### 3.3 维度表新建失败时的降级

- 若 `CREATE TABLE ams_lmr_sections` 或填充失败、但 cuts 表值更新已部分成功：
  - **保留旧插入逻辑作为降级路径**：插入代码应先尝试维度表 lookup，catch 异常或维度表为空时**回退到 `section_name` 子串推导 grade**（即现状逻辑）。这样即使维度表不可用，采集与查询仍可工作，只是 `section_slug` 为 NULL。
  - 若需彻底移除 `section_slug` 列（SQLite 旧版本不支持 `DROP COLUMN`）：用 RENAME→CREATE（不含该列）→INSERT OR IGNORE SELECT→DROP 旧表（沿用 `_migrate_cuts_unique` 模式）。
- 维度表失败 ≠ 必须整体回滚；优先「降级 + 告警 + 择机重试建表」。

### 3.4 迁移中断恢复（RENAME 模式特有风险）

本次 ADR-001 采用 `RENAME 主表→_cuts_old` + `CREATE 新表` 模式。`synchronous=OFF` + WAL 下 **RENAME 即持久提交**，因此存在一个真实崩溃窗口（进程在 RENAME 之后、CREATE 之前被杀/panic）——即 code-review 🟠 高项指出的幂等缺口：

- **现象**：主表消失、`_cuts_old` 残留（数据**未丢**）。
- **重跑为何不直接续完**：恢复代码（`_seed_sections` / `_assert_slug_injective`）先查询**主表**——主表已不存在 → 抛 `OperationalError` → 整段 fetch 失败；且 PRAGMA 幂等守卫假设主表存在，**检测不到这种「半完成」状态**。于是每次 fetch 都崩，直到人工介入。
- **代码侧修复（🟠 必做，代价极低）**：在 RENAME 类迁移函数开头加**自愈合**逻辑——先 restore 主表，再清残留。已与 code-review 对齐为以下**通用例程**，两处 RENAME 共用：
  ```python
  def _self_heal_cuts_rename(conn):
      main = _table_exists(conn, "ams_lmr_boxed_beef_cuts")
      old  = _table_exists(conn, "_cuts_old")
      if not main and old:
          # 主表被崩溃的迁移 RENAME 掉，_cuts_old 是唯一副本 → 救回
          conn.execute("ALTER TABLE _cuts_old RENAME TO ams_lmr_boxed_beef_cuts")
      if _table_exists(conn, "_cuts_old"):
          conn.execute("DROP TABLE IF EXISTS _cuts_old")
  ```

  - `_table_exists(conn, name)` 查 `sqlite_master`（或 `PRAGMA table_info`）判断表是否存在。
  - `_migrate_cuts_unique`(L220-221) 与 `_migrate_cuts_dimension`(L418-419) **各自开头调用同一个 `_self_heal_cuts_rename(conn)`**，不要只加一处。
  - 语义：主表不在且 `_cuts_old` 在 → 救回唯一副本；主表在（含崩溃在 CREATE 之后、仅残留 `_cuts_old`）→ 仅清残留副本。幂等、零丢数风险。
  - ⚠️ **不要只写 `DROP TABLE IF EXISTS _cuts_old`**：若主表已因崩溃消失、而 `_cuts_old` 是唯一副本，盲目 DROP 会**直接丢数据**。必须先 restore 主表，再 DROP 残留。
  - 建议写入 ADR-001「迁移实现约束」：作为该表所有 RENAME 式迁移的硬规范（已同步 code-review / architect）。
- **人工恢复（修复合入前 / 应急）**：
  1. 确认状态：`SELECT name FROM sqlite_master WHERE type='table' AND name IN ('ams_lmr_boxed_beef_cuts','_cuts_old');`
  2. 救回主表：`ALTER TABLE _cuts_old RENAME TO ams_lmr_boxed_beef_cuts;`
  3. 重跑迁移（或等下一 fetch 自愈）。
- **pre-flight 已加 `_cuts_old` 残留守卫**（见 2.1 检查 #5）：若 >0 说明上次迁移在 RENAME 后崩溃，先按上述人工恢复再继续。
- **根本规避**：此窗口是 RENAME 模式的固有问题；**优先用 ADD COLUMN 模式**（无 RENAME、不删主表）可从根上消除。ADR 选了 RENAME，故上述自愈合守卫为**必选项**。

---

## 4. 监控 / 对账建议

### 4.1 迁移后一次性数据质量对账 SQL

```sql
-- 1) 行数守恒
SELECT (SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts) AS total_rows;

-- 2) grade 非空占比（Ground/Trimmings 空属正常，故看分布而非单纯非空率）
SELECT quality_grade, COUNT(*) AS n,
       ROUND(100.0*COUNT(*)/(SELECT COUNT(*) FROM ams_lmr_boxed_beef_cuts),2) AS pct
FROM ams_lmr_boxed_beef_cuts GROUP BY quality_grade ORDER BY n DESC;

-- 3) section 去重后数量（slug 应 = 标准段数，无 NULL）
SELECT COUNT(DISTINCT section_slug) AS distinct_slug,
       SUM(CASE WHEN section_slug IS NULL OR section_slug='' THEN 1 ELSE 0 END) AS null_slug
FROM ams_lmr_boxed_beef_cuts;

-- 4) UNIQUE 零撞键校验
SELECT COUNT(*) AS collision_rows
FROM (SELECT 1 FROM ams_lmr_boxed_beef_cuts
      GROUP BY report_date, section_name, cut_description, quality_grade
      HAVING COUNT(*)>1);

-- 5) 维度表健康
SELECT COUNT(*) AS dim_rows, COUNT(DISTINCT slug) AS dim_slugs FROM ams_lmr_sections;
```

判定阈值：① `total_rows` == 基线；② `collision_rows` == 0；③ `null_slug` == 0；④ `distinct_slug` == 标准段数（≈6）；⑤ grade 分布与基线一致。

### 4.2 长期告警建议（建议挂入现有 `core/alert_engine` / monitor 体系）

- **维度表为空 / 未知 section**：当 `ams_lmr_boxed_beef_cuts` 出现 `section_name` 在 `ams_lmr_sections` 中无对应 mapping（或 `section_slug IS NULL`）→ 告警。新段名未入维度表会被静默归为未知，需人工补映射。
- **grade 异常**：Choice/Select/Choice-Select 段出现 `quality_grade=''`、或 Ground/Trimmings 段出现非空 grade → 告警（说明维度映射错位）。
- **slug 空率突增**：`null_slug` 比例 > 阈值（如 >0，稳态应为 0）→ 告警（提示插入逻辑降级路径被触发或维度表不可用）。
- **采集后一致性**：每次 `fetch_ams_lmr` 完成后跑一次轻量对账（行数增量合理、无新增撞键），异常进错误计数（现有 `errors` 字段已可观测）。
- **前端契约**：在「明细切块」tab 增加 `cutsSections` 为空/段数异常的前端兜底提示，避免静默空态。

### 4.3 一句话总结

10,832 行在线迁移在**秒级写锁窗口**内可完成，WAL 下读零影响；真正的翻车点是 **(a) 大小写归一撞 UNIQUE**、**(b) 迁移与增量采集并发**、**(c) 代码改动未随重启上线导致新行 `section_slug` 为 NULL**。把「备份 → 暂停采集 → 预检撞键 → ADD COLUMN+幂等 UPDATE → 重启 → 前后对账 → 恢复采集」走完，配下降级逻辑与维度表告警，即可稳上线。
