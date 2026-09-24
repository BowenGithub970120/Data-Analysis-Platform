# SQLite 联邦治理（ADR-034 执行手册）

> **唯一真相点**：`data/db_catalog.json` —— 由 `backend/scripts/scan_db_catalog.py` 生成，描述「有哪些库、多大、多少表多少行、属于哪个 `data_class`」。 **凡是手写的库清单都不是真相源**，包括本文中的任何表格。

**最近一次执行确认**：2026-09-24 · 49 库 / 3.3 GB / 510 表 / 8,760,062 行

| `data_class` | 库数 | 体积 | 落点 | 归属上下文 |
| --- | --- | --- | --- | --- |
| `app` | 18 | 1014.52 MB | `data/app/` | 应用主域（unified / logs / market_prices …） |
| `cattle_global` | 20 | 1662.55 MB | `data/cattle_global/` | 全球牛业数据源（含 `global_psd.db` 例外 → `data/app/`） |
| `crawler_raw` | 6 | 699.64 MB | `data/crawler/` | 爬虫原始落库 |
| `data_other` | 5 | 0.02 MB | `data/` 其余 | 未归类的边缘库 |
| **合计** | **49** | **3.3 GB** |  |  |

> `db_catalog.json` 是**本机环境快照**，`*.db` 与它被 gitignore，因此**不入仓**。CI 是瘦检出，盘上无 `.db`，所以 CI 不比对目录一致性——见下方「三条防线」。

---

## 三条防线（分工明确，别混淆）

| 防线 | 在哪跑 | 管什么 | 误伤风险 |
| --- | --- | --- | --- |
| **布局规则** `backend/scripts/db_layout_check.py` | CI(`db-federation` job) + husky pre-commit + pytest | `backend/` 下不得有 `.db`；所有 `.db` 必须在 `data/` 下；每个库有 `data_class` | 无 |
| **联邦目录** `backend/scripts/scan_db_catalog.py` | 本机按需 + CI（只验证脚本能跑） | 库清单、体积、表数、行数 | 本机才有效 |
| **契约测试** 14 条 | `pytest` / CI | 上面两者 + 真相源 + 数据源注册表一致性 | 无 |

规则**只实现一次**：`db_layout_check.py` 是唯一实现，`test_db_layout_contract.py` 从它 import。要改规则改前者，不要两边各改一遍。

---

## 新增一个 SQLite 库的登记流程（强制）

1. **选落点**，必须是 `data/` 下四个分支之一，顺带决定 `data_class`：
   - `data/app/` → `app`
   - `data/cattle_global/` → `cattle_global`
   - `data/crawler/` → `crawler_raw`
   - 其他 → `data_other`（若连 `data_class` 都判不出来，`unknown` 会被布局规则拦下，说明这个库的归属还没想清楚）
2. **登记路径**：在建库的代码里引用 `settings.DB_PATHS`（或等价的集中注册处）， **禁止**用 `__file__` + ≥2 层 `dirname`/`.parent` 推算路径 —— 顶层包迁入 `backend/src/apps/` 使推导深度 +2，曾静默生成 6 个「写入成功但数据没落到真库」的影子库（ADR-033 / ADR-034）。守护：`python backend/scripts/architecture_gate.py`。
3. **cattle_global 数据源**还要同步登记到四处并保持键集合一致（现存 40 项）： `settings.DB_PATHS` / `_SOURCE_META` / `COLLECTOR_REGISTRY` / `ALL_SOURCES` （`_ALLOWED_SOURCES` 是 `SqlDataQueryRepository` 的**类属性**，别在模块级找）。漏任意一处 → `test_cattle_global_registry_contract.py` 红。
4. **重跑目录**：`python backend/scripts/scan_db_catalog.py`（≈1.3s）。
5. **自验**：`npm run gate:db` 与三份契约测试必须绿。

**临时库**：一律写 `data/_tmp/`。该目录被排除出联邦目录，不会被布局规则拦。放在仓库根会被拦（`.ci-test-unified.db` 就踩过，CI 曾因此必红）。

---

## 明确不做的事

- ❌ **跨库 SQL JOIN**：会把路径耦合升级成 510 张表的 schema 耦合，复杂度远超收益。联邦 = 多库并存 + 单一目录，不是统一查询层。
- ❌ **迁 PostgreSQL**：`docker-compose.yml` 的 `timescaledb` 服务**从未接线**（backend 服务 environment 无 `POSTGRES_*` / `DATABASE_URL`），当前真相源恒为 `sqlite+aiosqlite:///.../data/app/unified.db`。详见 [ADR-034](../ADR/ADR-034-data-truth-source-and-federation.md)。
- ❌ **再手写一份数据库清单**：已有 `db-inventory.md` 的教训（路径与体积停留在2026-07-26，与实际相距一个数量级）。

---

## 常用命令

```bash
# 布局规则（秒级，pre-commit 同款）
python backend/scripts/db_layout_check.py

# 联邦目录（本机）
python backend/scripts/scan_db_catalog.py

# 三份契约：布局 4 + 真相源 5 + 注册表 5 = 14 条
PYTHONPATH=. python -m pytest \
  backend/tests/test_db_layout_contract.py \
  backend/tests/test_database_truth_source.py \
  backend/tests/test_cattle_global_registry_contract.py \
  -q -p no:cacheprovider --no-cov

# 全部门禁（后端架构 + 数据库布局 + 前端）
npm run gate
```

---

## 回滚

- **误判遏制**：`db_layout_check.py` 只做断言与打印，**不移动、不删除任何文件**。红线了先重跑目录脚本；确认是真影子库再手工处置。
- **影子库历史**：2026-09-23 曾把 6 个源码树内的空壳库移出 `backend/`（0 表或 0–68 行，真库不动）。2026-09-24 复核：桌面隔离区 `orphan_db_quarantine_20260923` **已不存在** （大概率随桌面整理被清理或在回收站）。**无数据风险**——被移的都是空壳，真库完好；但它们已不可恢复，因此本节的「回滚取回」路径作废，真正的防线是上面三条。
