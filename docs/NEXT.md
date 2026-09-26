# NEXT — 下次开工先看这个文件（不要先看代码）

> 单人项目最大的风险不是技术债，是"回来时不知道自己上次在想什么"。每次开工第一行：更新本文件。每次停手最后一行：更新本文件。

---

## 📍 当前状态

**最后更新**：2026-09-26 17:45

- **HEAD**：见 `git log -1`（本会话累计 25 次提交；本轮新落：**G04 全量三批 → 契约测试分诊 → I01+I02 → J01**）
- **当前处于**：**G 线（DDL 收口）批量阶段完成 + 装配线/三进程的壳全部就位**：
  - **G04 ✅ 全量**：36 库 schema 全部收归 `migrations/`（含 FTS 虚拟表/索引），空库 apply 与实库**逐项一致**（35/35 验证），实库全部基线记账，G03 哨兵 **36/36 in_sync**。`cf5afeeb`
  - **契约测试分诊 ✅**：7 条全红改绿 —— 全部是测试落后于生产契约（SILENT-ZERO-GUARD 反转 + 白名单键被有意删除），不是产品 bug。`b510c8a8`
  - **I01+I02 ✅**：26/26 个 `app.yaml` 反向生成（`generate_app_manifest.py --check` 可当门禁）+ 真扫描三方校验器（`verify_manifest.py`，零 import）。**I03 工作清单已产出：42 个未注册路由模块**。`7f89f6cf`
  - **J01 ✅**：`PROCESS_ROLE` 开关（all/api/scheduler/worker）+ 三个 `python -m` 入口（`backend.api_main` / `backend.scheduler_main` / `backend.worker_main`）；默认 all = 现状逐行等价；api 角色实测门控生效。`33ab2379`
- **全量回归**：**7788 passed / 0 failed**（8:55，含本批全部改动）；六道门禁全绿；基线存量 45/19/267/315 不变。
- **工作区**：干净（仅 `src/types/import/*.d.ts` 两项自动生成文件属预期）
- **🔴 远端**：**不做** —— 用户明确要求不推远端，`git remote` 保持为空。代价：代码与数据均只有本机一份，**备份是唯一兜底**。
- **备份**：✅ **`ART-DBBackup` 计划任务已注册**（每日 03:30，`scripts/backup_sqlite.py --all`；撤销：`schtasks /delete /tn ART-DBBackup /f`）。
- **本批报告**：`deliverables/gstack/feature-dev-shell-d01-g01-g02-2026-09-26.md`（附录 B/C）

### ⏭️ 剩余队列（下次开工从上往下）

| # | 任务 | 量级 | 说明 |
| --- | --- | --- | --- |
| 1 | **J02+J02b** worker job 表 + 生产者 + **幂等键**（P0 前置） | 2.0 | 建表**必须走 migrations/**（G04 已就位，scheduler.db 是候选宿主）；J03 硬前置 J02b |
| 2 | **I03** 消装配 diff（42 条裁决） | 1.5 | `verify_manifest.py` 输出即清单；聚合器子模块（transitively 注册）逐个判"注册 or 加 skip" |
| 3 | **J03/J04** worker 消费者（对拍）+ compose | 3.5 | J03 是 🟡（开关切换、与进程内并存）；硬前置 = J02b |
| 4 | **E01** 执行器拆分 + 采集独立入口 | 1.8 | ⚠️ E02b/E02c 之间的中间态 = 丢数据（有时间窗口） |
| 5 | **H01** UoW 最小实现 + 试点 | 2.0 |  |
| 6 | **K01** SQLAlchemyJobStore 替换 MemoryJobStore | 1.5 |  |
| 7 | **Q3** fetch_state v1→v2 全量改造（40 文件） | 🔴 | 用户已定：**G04 之后独立做**，需连续投入 + 对拍验收 + 键映射文档 |
| 8 | 其余 4 个机器环境耦合的失败测试改为不变量断言 | 0.5 | 22 个里的剩余部分（6 个契约类已修） |

**红线提醒**：J03/E01 的中间态会**重复采集/丢数据** —— 这两项开工前重读 roadmap §⑤ 的危害分析。

### ✅ A 组（安全官 §8 裁定后产生的、无需用户决策的三项）—— 已于 2026-09-26 完成（`eea6430a`）

1. ~~**D01 取值口径收紧**（§8.1：大小写敏感、不 trim）~~ ✅ **已完成**：仅精确小写 `static`/`threaded` 合法；`STATIC`/`Static`/`Threaded`/`" threaded "`/`1`/`true`/`on` 一律非法（ERROR + 计数 + 回落 static）。 **未设 ≠ 设空**：`raw is None`（未设）→ 合法默认、静默；`""`/`"  "`（显式设空）→ **非法 + ERROR**。实测 7 档（真起进程）全符合；`test_db_conn_mode.py` 46 条。附带修掉一个被该改动**暴露出来的真 bug**：冻结标志原用 `_frozen_raw is None` 判断，而 `None` 是"未设置"的合法值 → 撞车会让冻结语义失效（describe 会去读运行时 env）。改用独立 `_resolved` 标志。
2. ~~**runner 版本权威护栏**（MUST-14 增补）~~ ✅ **已完成**： `_foreign_version_authority()` 检测 `alembic_version` / 非零 `PRAGMA user_version` → `plan_db` 报 issue 阻断、`apply_db` 写前再查一次（纵深防御）。`TestVersionAuthorityGuard` 4 条。

### 🧭 G04 入口门 · 四问已拍板（2026-09-26，依据 `docs/migrations/g04-decision-package-2026-09-26.md`）

| 问 | 裁决 | 影响 |
| --- | --- | --- |
| **Q1 同名表** | **按库建表** | 真冲突只有 `products`(4 库 4 形)/`prices`(2)/`articles`(3)，分属主数据/站点价格/资讯/CMS 四种语义；零数据风险、删迁移目录即回滚 |
| **Q2 动态表** | **白名单冻结 + 漂移探测** | "241 张无建表点"是**静态扫描假象**（参数化 f-string DDL 建的：`brazil_ipea.py:62`、`australia_mla.py:955` 等 14+ 处，表名可从常量字典枚举）；冻结后**第 3 批危险度由「高」降「中」** |
| **Q3 `fetch_state`** | 全量 v1→v2 改造，但**排到 G04 之后独立做** | v1/v2 是**两张键结构不同的表**（v1: source,dataset,slice_key｜v2: source,report_id,from_date,to_date），v2 仅 `australia_mla`、**v1 昨夜仍在写**；`fetch_state*` 出现在 **40 个文件**，属 🔴 类改动 → 隔离成独立任务，含对拍验收 + 备份 + 键映射文档 |
| **Q4 8 个 0 字节库** | **移出 `data/` 归档**（只移 7 个 orphan；`data/app/data_sources.db` 保留原位） | 执行 5 步安全流程；⚠️ 两个硬约束见下 |

**Q4 执行要点（两个必须先知道的坑）**

1. **归档目录名必须含 `backups`/`_backups`**：`db_layout_check` 规则 2 会扫**全仓** `.db`，只跳过目录名在 `BACKUP_DIRS={backups,_backups}` 里的 → 目标定为 `database/backups/_orphans-2026-09-26/`。
2. **移完必须重跑 `backend/scripts/scan_db_catalog.py`**：规则 3 比对 `data/db_catalog.json` 与磁盘，不移目录就会报"目录含已不存在"而**门禁红**。
3. 备份清单：`deliverables/gstack/_backups/orphans-2026-09-26/MANIFEST.md`（8 个文件 sha256 + 哪个移哪个留）。

### 🚧 G04 执行状态（第 1 批进行中）

| 项 | 状态 |
| --- | --- |
| **试点库 `app/base_data`** | ✅ 完成：`migrations/app/base_data/0001_init.sql` 从实库逐字捕获（6 表；该库在代码里**没有建表点**，schema 此前只存在于库内）；空库 apply 后与实库**逐项一致**；实库已 `--baseline` 记账（`applied_by=baseline`，数据零改动，products 仍 539 行） |
| runner 新能力 | `--baseline --db <路径>`：存量库"记账不执行"（必须配 `--db`、与 `--apply` 互斥、同受版本权威护栏拦截、默认 dry-run） |
| G03 哨兵 | `assert_schema_version(db_key)` 已可用：双写期只 warn，strict=True 才抛（终态用） |
| **第 1 批剩余** | 其余 app 库逐个「实库捕获 → 空库比对 → 基线记账」；**带代码建表点的库**（如 `iam`/`crm`/`monitor`/`market_prices` 等）要多一步"删业务 DDL + 测试改走 runner"，成本更高，逐库提交 |
| **第 2 批** | `data/crawler/*` + scheduler + `cattle_global_jobs.db`（`mooket_macro_data` 只需修过时代码 DDL） |
| **第 3 批** | `data/cattle_global/*`：只迁**有静态建表字面量**的表（`fetch_state`/`crawl_checkpoint`/`ams_lmr_*` 等）；200+ 动态表整批白名单冻结 |
| **明确不进 G04** | `data/app/unified.db`（ORM create_all 管理 + 遗留 alembic_version，runner 护栏会拒绝）；8 个 0 字节库已归档 |
| 观察项 | 几天后确认 `data/` 下**没有新生**的 0 字节库（若有 ⇒ 存在未发现的建库路径） |

### ✅ G02.5 —— 已完成（G03 的硬性入口门，安全官 §8.3 裁定）

3. **`alembic_version` 清单化**（SHOULD-07）：加一个**只读**盘点脚本，遍历 `data/**/*.db` 报告每个库的版本权威（`alembic_version` / `schema_migrations` / `user_version`）。护栏已就位，但**这份清单还没有**。
4. **G02.5 完成判据**（安全官给的可验证口径）：① 判定 `data/app/unified.db::alembic_version` 是否死表（给出 file:line 证据 —— 已初查：无 `alembic.ini`、无 `alembic/` 目录、全仓仅 docstring 提及）；② 决定"写进 `schema_migrations` 当基线"还是"确认无读后 DROP"；③ 处置后把该库纳入 G03；④ 产出全库版本权威清单。

### 本次造壳批次（2026-09-26）

| ID | 任务 | 状态 | 验证 |
| --- | --- | --- | --- |
| D01 | `DB_CONN_MODE` 连接模型开关（**造壳**） | ✅ `72a2983d` + `5d03ad3d` + `eea6430a` | 实测 7 档：未设→合法默认静默；`static`→现状；`threaded`→ERROR 且**进程照起**；`Static`/`STATIC`/`" threaded "`/空串→**非法**+ERROR+回落 static；46 条测试 |
| G01a/b | 全仓 DDL 建表点盘点 + 漂移裁决 | ✅ `88a8920a` | 249 建表点 / 148 表 / 41 非空库；同名表 40 张、**代码内部漂移 14 张**；**有条件 go，建议 3 批**。产物 `docs/migrations/schema-diff.md`（996 行） |
| G02 | `migrations/` 骨架 + `schema_migrations` + 极简 runner | ✅ `99882cc4` + `c38b082d` + `eea6430a` | 61 条测试；失败迁移**整体回滚**；锁内复检；**并存版本权威护栏**；**49 个库扫描确认 `schema_migrations` 一个都不存在**（真没碰库） |
| — | `backend_gate.py` 违规身份去掉行号（门禁自身假阳性缺陷） | ✅ `3baf7e86` | 基线重写后存量**逐规则不变**（45/19/267/315）；11 条回归测试 |
| — | 采纳 QA 的 F-01 / F-02 | ✅ `dcb6bea5` | 降级文案与 `PRAGMA busy_timeout` 事实对齐；CLI 逐库容错 + 汇总报告 |
| G02.5 | 版本权威盘点脚本 + unified.db 处置裁决 | ✅ `c8dcf9cc` | 42 库只读盘点：仅 unified.db 带遗留 alembic_version（无读写者，权威在 ORM）→ **暂不纳入 G04**；入口门关闭 |
| G03 | `assert_schema_version` 双写哨兵 | ✅ `c8dcf9cc` | 默认只 warn（双写期不阻断）；strict 终态才抛；状态机含 ahead（迁移文件被删）；12 条测试 |
| G04 | 第 1 批试点：`app/base_data` | ✅ 见「G04 执行状态」 | 0001 从实库逐字捕获（该库代码里**零建表点**）；空库 apply 与实库**逐项一致**；实库已基线记账（数据零改动） |

**全量后端测试（含 app 层）**：**7769 passed / 0 failed**（8:08，`eea6430a`）。四道门禁全绿。

**⚡ D01 的意义（下次别忘了它为什么值 1 人日）**：D03/D04（per-thread 读连接 + 全局单写者，4 人日 🔴）出问题时的回滚，从「跨多文件 revert（天级）」变成「改一个环境变量重启（分钟级）」。**本机没有远端，这条尤其值钱。**

**⚡ G02 怎么用**

```bash
python backend/scripts/migrate.py --status    # 只读状态
python backend/scripts/migrate.py             # 空跑（默认，不写任何库）
python backend/scripts/migrate.py --apply --db app/unified   # 真正执行（唯一写入口）
```

约定见 `backend/src/db/migrations/README.md`。**当前迁移树是空的** —— 这是 G02 的正常状态，G03/G04 才往里放迁移。业务代码里的 267 处 DDL 一行未动。

### 已完成（上一会话 Wave A/B/C）

| ID | 任务 | 验证方式 |
| --- | --- | --- |
| A02 | 删 addopts 的 `--cov*` | ✅ 78 用例 58.18s → **0.63s**（92×） |
| A03 | 三 gate 修复 GBK 崩溃 | ✅ `PYTHONIOENCODING=gbk` 下全部 exit 0 |
| A04 | 删两个 PG/TimescaleDB 僵尸脚本 + 修 `engine.py` docstring | ✅ 全仓 0 引用；-769 行 |
| A05 | **全库自动备份**（48 库 / 3.17 GB） | ✅ 48 成功 0 失败，17 秒 → `database/backups/` |
| A06 | **首次恢复演练**（此前从未做过） | ✅ **48/48 通过**，`docs/runbook/restore-drill-2026-09-25.md` |
| A07 | 定时任务补跑参数 | ✅ `misfire_grace_time=3600, coalesce=True` |
| B05/B06/B07/H02 | **后端架构门禁** `backend_gate.py` | ✅ 四规则基线已冻结；**已验证真实拦截** |
| B08a/b/c | **跨 app 引用规则修复 + 接入 husky** | ✅ 覆盖 0 → **64 条**；六道门禁全部在 pre-commit 真实执行 |
| B10 | **统一 testpaths** | ✅ 暴露 **95 个从未执行的测试文件**（+2348 用例），见 `docs/testing/` |
| W01 | **一键巡检** `weekly_check.py` | ✅ 4.6 秒出全部健康信号 |
| C01/C03/C04 | **三强制指标** | ✅ 三个指标全部出现在 `/metrics` |
| C02b | **全局锁等待插桩**（覆盖率 15% → **100%**） | ✅ 全量 7651 passed / 0 failed；真实锁竞争被计数 |
| C05/C06 | 启动期指标断言 + ADR-034 退出条件接告警 | ✅ `sqlite_health` 告警组 6 条规则，YAML 校验通过 |
| F01/F02/F03 | 静默降级可见 + `/ready` 路由统计 + `STRICT_BOOT` | ✅ 已验证开关行为（默认不阻断、开启即中止） |
| L05 | **API 契约冒烟**（14 个 app 存根 → 真实冒烟） | ✅ 覆盖 **736 条路由**；26 passed |
| L06 | 注册表**不变量断言** + 读真实前端映射 | ✅ 35 passed；四张表 40 项零差集 |
| B01–B04 | **测试 0 红** | ✅ 10 failed → **0 failed** |
| — | **默认套件提速** | ✅ 20:51 → **5:22**（全量含 app 层）/ 3:49（仅 backend/tests） |
| — | 清 `docker-compose.yml` 僵尸 timescaledb service | ✅ 服务与卷已移除 |

**⚡ 现在每周维持成本：一条命令 3 分钟**

```bash
python backend/scripts/weekly_check.py        # 或 npm run check:weekly
```

**⚡ 现在改一行代码的反馈周期**

```bash
pytest -q --no-cov                   # 5:22（全量含 app 层，默认排除 slow）
pytest backend/tests -q --no-cov     # 3:49（只跑 backend/tests，最快的循环）
python backend/scripts/weekly_check.py --tests   # 含 slow，约 25 min，周末跑
```

**改动前备份**：`deliverables/gstack/_backups/shell-2026-09-26/`（本批 5 个文件的 `.bak`）；上一会话 `C:\Users\Scarcity\Desktop\Data-analysis_waveA_backup_2026-09-25\`

**回滚本批（D01+G01+G02+门禁修复）**：`git reset --hard 52c5f4e5`（本批 8 次提交全部撤销；⚠️ 回滚后记得把 `backend/scripts/gate_baseline.json` 也一起回退，否则基线格式不匹配旧门禁）

---

## ▶️ 下一步第一件事

**按你下次有多少时间，直接跳到对应队首：**

### ⚡ 只有 2 小时 → 只巡检，不要写代码

```bash
python backend/scripts/weekly_check.py        # 一条命令：4 门禁 + 备份新鲜度 + 容量，约 5 秒
```

结果会自动追加进 `docs/health-log.md`。若某个门禁红了，照它的提示改；若备份过期，跑 `python scripts/backup_sqlite.py --all`，再跑 `python scripts/restore_drill.py --db <库名>` 确认。

### 🟡 约半天（3-4h）→ 队首，按顺序取

> 计划内的 🟢 已**全部完成**：A01（用户决定不做）、A02–A07、B05–B10、H02、W01、C01/C02b/C03/C04/C05/C06、F01/F02/F03、L05、L06。下面只剩两天以上的活，以及需要你决策的项。

1. **app 层 22 个失败测试的分诊**（见 `docs/testing/known-failing-integration-tests-2026-09-26.md`）—— **优先修"契约类" 6 个**（`test_wasde_async_contract` 3 个 + `test_whitelist_auto_expire` 3 个），它们最可能指向真实的接口漂移而不是测试本身的问题。另外 4 个是"与机器环境耦合"的断言（数据新鲜度、加速比性能），应改成不变量或降级为人工巡检。
2. **手工补 `supabase` 测试替身**，让 L05 的契约冒烟能真正打进 handler（现在只能证明"路由装配正确 + 鉴权层没打崩"，见 `backend/src/shared/testing/api_contract.py` 的局限说明）。
3. **`docker-compose.yml` 残留具名卷清理**（若历史上跑过 PG 容器）： `docker volume rm art-timescaledb-data`

### 🟢 1-2 天 → **继续造壳，不要开 🔴**

> 判据：**任何"看起来没解决问题、但实际改变了后续任务中断安全性"的任务，优先做。** 造壳是解锁后面 🔴 的唯一手段，本身纯加法、随时停。

1. ~~**D01** `DB_CONN_MODE` 开关~~ ✅ 已完成（`72a2983d` + `5d03ad3d`）
2. ~~**G02** `migrations/` 骨架~~ ✅ 已完成（`99882cc4` + `c38b082d`）
3. ~~**G01a+G01b** schema diff 盘点~~ ✅ 已完成（`88a8920a`，产物 `docs/migrations/schema-diff.md`）
4. **I01+I02** 反向生成 `app.yaml` + 真扫描校验器（3.5 人日，6 人日 🔴 的壳）← **下次队首**
5. **J01** 三个可独立启动的 entrypoint（1.5 人日，8 人日 🔴 的壳）
6. **E01a/E01b/E02a** 执行器拆分 + 采集独立入口（1.8 人日）
7. **H01** UoW 最小实现 + 试点（2.0 人日）
8. **K01** SQLAlchemyJobStore 替换 MemoryJobStore（1.5 人日）
9. **G03** 双写开关期（1.0 人日）—— ⚠️ **前置**：先裁掉上面"⏳ 等你一句话的两件事"里的 `alembic_version`。

### ⛔ G04（按库分批迁 DDL）之前必须先裁决这 3 项（G01 结论）

1. **同名表跨库多形态**（`products`/`prices`/`articles`/`mooket_macro_data`）—— 定"按库建表"还是"统一形状"；
2. **241 张运行时动态建表** —— 迁移框架管不到，需白名单冻结或逐个改造；
3. **`fetch_state_v2` 等"同表演进形态"** —— 确认 v1→v2 迁移是否已在实库完成。

> 另：`data/` 下有 **8 个 0 字节库**（`app/cattle_korea`、`app/cattle_paraguay`、`app/data_sources`、`cattle_fao`、`cattle_global/cattle_japan_estat`、`cattle_global/unified`、`cattle_mexico`、`cattle_paraguay`）——先判定"死文件 or 待初始化"，否则迁移可能打到空库上。

**待你手动执行一次（OS 级定时备份，约 1 分钟）**：

```bash
schtasks /create /tn "ART-DBBackup" /sc daily /st 03:30 /tr "cmd /c cd /d C:\Users\Scarcity\Desktop\Data-analysis && python scripts\backup_sqlite.py --all"
```

⚠️ 桌面原备份目录 `db_backups_argentina` 实测已不存在 —— A05 已重建备份链路，现在 48 个库全量备份到 `database/backups/`（与生产同盘，真正的异地副本仍需外置盘）。

### 🔵 3 天以上（罕见）

开工前先回答：**"这一档之后，下一次投入是什么时候？"** 答不上来 → **不要启动 🔴**，改做 2 个 🟡 造壳任务。

---

## 🅿️ 安全停放（连续 ≥4 周无法投入时执行）

> 因为**没有远端**，这一步现在是唯一的兜底，比有远端时更关键。

| # | 动作 | 防止什么 |
| --- | --- | --- |
| 1 | **停进程后**全量 copy `data/` → **异地**（外置盘/另一台机器，非同盘），留校验和 | 数据全损（唯一不可逆风险） |
| 2 | `git bundle create` 整个仓库 → 拷到异地（bundle 在本机生成，别直接写桌面） | 代码全损 |
| 3 | **停掉常驻服务 / 关进程** | 无人看管跑 3 个月：APScheduler 丢任务、日志写满盘、WAL 膨胀 |
| 4 | `pip freeze > requirements.lock`，确认 `package-lock.json` 已提交 | "回来时什么都没改但跑不起来" |
| 5 | **更新本文件**：每条未完工作写清「停在哪个文件哪一行 / 下一步第一件事 / 怎么验证」 | 回来时不知道上次在想什么 |
| 6 | 暂停所有外部触发的定时任务 | 无人监控的自动写入 |
| 7 | 清 logs | 磁盘 |

**回来时第一件事：读本文件，不是读代码。**

---

## ⚠️ 开工前必读的三条约束

1. **串行链不可跳**：埋指标(C03) → 连接模型(D01-D04) → 执行器/子进程隔离(E) → DDL 收口(G) → UoW(H) → 三进程(J)。 **没有锁等待指标之前，任何性能优化都是盲改。**
2. **改 busy_timeout=30000 后，5-30 秒的等待会被静默吸收不再抛异常** ⇒ 锁等待指标会**假性下降**。所以 **C03 必须早于 D02**，且 D02 后测量口径要改成"进入写队列的等待时长"。
3. **DDL 分批必须按"库"分，不能按"文件"分** —— 同一库的所有建表点必须在同一批内迁完。

---

## 📚 本次的完整规划文档

| 文件 | 内容 |
| --- | --- |
| `deliverables/gstack/architecture-blueprint-2026-09-25.md` | 架构蓝图（不拆微服务 / SQLite 继续用 / ADR-035~046） |
| `deliverables/gstack/roadmap-reschedule-variable-effort-2026-09-25.md` | 按"每周不定时间"重排的执行计划（Wave A–L 原子任务表） |
| `docs/architecture/health-audit-2026-09-25.md` | 现状六维度体检（每条结论附 file:line） |
| `C:\Users\Scarcity\Desktop\Data-analysis_waveA_backup_2026-09-25\` | 本批改动前的备份 + HEAD sha（已从项目内移到桌面） |
