# Cattle Global 迁移至 ART 项目方案 v2

> 目标：将 `C:\Users\Scarcity\Desktop\cattle_global` 整体移入 ART 项目，消除外部路径依赖，使当前项目独立运行。

---

## 一、迁移总览

### 当前状态

| 项目 | 位置 | 说明 |
| --- | --- | --- |
| cattle_global | `C:\Users\Scarcity\Desktop\cattle_global\` | 85 个 Python 脚本 + 14 个 SQLite DB（~1.9 GB） |
| ART 平台 | `C:\Users\Scarcity\Desktop\Data-analysis\` | Vue 3 + FastAPI，已有爬虫控制台 |

### 目标状态

```
Data-analysis/
├── backend/
│   └── src/apps/crawler/
│       ├── cattle_global/              ← 【新增】cattle_global 代码根目录
│       │   ├── *.db                    ← 14 个 .db 扁平化放置
│       │   ├── src/                    ← 所有 Python 脚本
│       │   ├── data/                   ← magyp 子模块数据目录
│       │   └── .env                    ← API 密钥配置
│       └── infrastructure/
│           └── cattle_global_manager.py ← 修改 _CATTLE_GLOBAL_CWD 路径
└── database/data/                      ← 不动（ART 自身 DB）
```

### 关键决策

1. **代码放在 `backend/src/apps/crawler/cattle_global/`**
   - 属于爬虫基础设施，和 `CattleGlobalManager` 放在同一个模块下，语义一致
   - subprocess 调用路径更短，维护更方便
2. **DB 扁平化**：14 个 `.db` 直接放在 `cattle_global/` 根目录，与 `src/` 同级
   - 不嵌套 `db/` 子目录，减少层级
   - 所有脚本中的 `db/cattle_xxx.db` 引用统一去掉 `db/` 前缀
3. **备份目录不迁移**：`db/_backup_*` 和 `db/_archived/` 约 10 个备份文件，非必需

---

## 二、目录规划

### 源 → 目标 映射

```
C:\Users\Scarcity\Desktop\cattle_global\
├── db/*.db                          → backend/src/apps/crawler/cattle_global/*.db  (14 个主 DB，扁平化)
├── db/_backup_fix_20260705_2210/    → 不迁移
├── db/_backup_rename_20260705_2230/ → 不迁移
├── db/_archived/                    → 不迁移
├── src/                             → backend/src/apps/crawler/cattle_global/src/  (85 个 .py)
├── data/                            → backend/src/apps/crawler/cattle_global/data/  (magyp 子模块用)
└── .env                             → backend/src/apps/crawler/cattle_global/.env  (需新建)
```

### 最终目录结构

```
Data-analysis/
├── backend/
│   └── src/apps/crawler/
│       ├── cattle_global/               ← 新增根目录
│       │   ├── *.db                     ← 14 个 .db 扁平化 (≈1.9 GB)
│       │   │   cattle_mla.db
│       │   │   cattle_fao.db
│       │   │   cattle_usa.db
│       │   │   cattle_oecd.db
│       │   │   cattle_europe.db
│       │   │   cattle_canada.db
│       │   │   cattle_climate.db
│       │   │   cattle_brazil.db
│       │   │   cattle_australia.db
│       │   │   cattle_uruguay.db
│       │   │   cattle_owid.db
│       │   │   cattle_statsnz.db
│       │   │   cattle_comtrade.db
│       │   │   cattle_argentina.db
│       │   ├── src/                     ← 85 个 .py 脚本
│       │   │   ├── common/              (config.py, db.py, http.py, translate.py)
│       │   │   ├── argentina/           (9 个脚本)
│       │   │   ├── australia/           (8 个脚本 + mla/ 子目录)
│       │   │   ├── brazil/              (4 个脚本)
│       │   │   ├── canada/              (5 个脚本)
│       │   │   ├── climate/             (7 个脚本)
│       │   │   ├── comtrade/            (3 个脚本)
│       │   │   ├── europe/              (3 个脚本)
│       │   │   ├── eurostat/            (1 个脚本)
│       │   │   ├── import/              (14 个脚本)
│       │   │   ├── new_zealand/         (4 个脚本)
│       │   │   ├── scrape/              (2 个脚本)
│       │   │   ├── usa/                 (6 个脚本)
│       │   │   ├── utils/               (5 个脚本)
│       │   │   ├── run_all.py
│       │   │   ├── scheduler.ps1
│       │   │   └── requirements.txt
│       │   ├── data/                    ← magyp 子模块数据目录
│       │   ├── .env                     ← 新建 (STATS_NZ_API_KEY)
│       │   └── requirements.txt         ← 新建 (完整依赖清单)
│       ├── api/
│       │   └── controllers_process.py   ← 已有 API 端点，无需改
│       └── infrastructure/
│           └── cattle_global_manager.py ← 修改 _CATTLE_GLOBAL_CWD
```

---

## 三、需要修改的文件清单

### 改动分类

| 类别 | 数量 | 说明 |
| --- | --- | --- |
| A. DB 路径 `db/` → 去掉前缀 | ~30 处 | 所有 `os.path.join(..., 'db', 'cattle_xxx.db')` → `os.path.join(..., 'cattle_xxx.db')` |
| B. 硬编码绝对路径 → 动态路径 | 19 个文件 | 替换 `C:\Users\Scarcity\Desktop\cattle_global` |
| C. `_SCRIPT_MAP` 路径修正 | 9 个 key | 加上子目录前缀 |
| D. `_CATTLE_GLOBAL_CWD` 修改 | 1 个文件 | 指向新位置 |
| E. 特殊路径处理 | 3 处 | `acquire_all.py` ROOT 修正、`config.py` 提示文字、`climate/db_config.py` |

---

### 3.1 类别 A：DB 路径 `db/` → 去掉前缀（~30 处）

**原理**：DB 从 `cattle_global/db/*.db` 移到 `cattle_global/*.db`（扁平化），所有引用路径中的 `'db'` 子目录前缀要去掉。

#### A1. 使用相对路径的脚本（只需去掉 `'db'` 参数，~25 处）

| 文件 | 改动示例 |
| --- | --- |
| `argentina/import_senasa.py` L9 | `os.path.join(base, 'db', "cattle_argentina.db")` → `os.path.join(base, "cattle_argentina.db")` |
| `argentina/magyp/config.py` L15 | `BASE_DIR / "db" / "cattle_argentina.db"` → `BASE_DIR / "cattle_argentina.db"` |
| `argentina/download_series.py` L12 | `DB_PATH = "cattle_argentina.db"` + `os.path.join(base, 'db', DB_PATH)` → `os.path.join(base, DB_PATH)` |
| `argentina/fetch_series.py` L16 | 同上模式 |
| `argentina/download_extra.py` L13 | 同上模式 |
| `australia/fetch_abs.py` L61,144 | `os.path.join(base_dir, 'db', "cattle_australia.db")` → 去掉 `'db'` |
| `australia/fetch_cattle.py` L29,113 | 同上 |
| `australia/fetch_v2.py` L133,142 | 同上 |
| `australia/fetch_remaining.py` L103 | 同上 |
| `australia/mla/fetch_mla_api.py` L28 | `os.path.join(DB_DIR, "db", "cattle_mla.db")` → 去掉 `"db"` |
| `australia/mla/patch_indicator13.py` L11 | 同上 |
| `brazil/fetch_trade.py` L15 | 同上模式 |
| `brazil/fetch_trade_csv.py` L20 | 同上模式 |
| `canada/fetch_wds.py` L12 | 同上模式 |
| `canada/download_csv.py` L28 | `DB_PATH = "cattle_canada.db"` + `os.path.join(base, 'db', DB_PATH)` → 去掉 `'db'` |
| `canada/download_extra.py` L16 | 同上模式 |
| `comtrade/fetch_trade.py` L21 | 同上模式 |
| `comtrade/fetch_extended.py` L17 | 同上模式 |
| `europe/fetch_agri.py` L17 | 同上模式 |
| `europe/fetch_comext.py` L26 | 同上模式 |
| `eurostat/fetch_herds.py` L15 | 同上模式 |
| `new_zealand/fetch_nz.py` L20 | 同上模式 |
| `new_zealand/fetch_all_cattle.py` L50 | 同上模式 |
| `new_zealand/fetch_all_cattle_v2.py` L59 | 同上模式 |
| `usa/import_csv.py` L21,73 | 同上模式 |
| `usa/import_remaining.py` L82 | 同上模式 |
| `usa/import_dairy_nass.py` L76 | 同上模式 |
| `climate/fetch_climate.py` L68 | `os.path.join(ROOT, "..", "..", "db", "cattle_climate.db")` → 去掉 `"db"` |
| `climate/fetch_drought.py` L12 | 同上模式 |
| `climate/fetch_spei.py` L15 | 同上模式 |
| `climate/fetch_agro_climate.py` L15 | 同上模式 |
| `climate/fetch_state_climate.py` L13 | 同上模式 |
| `climate/db_config.py` L21 | `os.path.join(..., '..', '..', 'db')` → 去掉 `'db'` |
| `scrape/scrape_inac.py` L30 | `BASE_DIR / 'db' / 'cattle_uruguay.db'` → 去掉 `'db'` |

#### A2. 使用硬编码路径的脚本（`'db'` 前缀嵌入在硬编码字符串中）

这些文件的硬编码路径包含 `'db'` 部分，在类别 B 改造时一并去掉。

| 文件 | 当前 | 改造后 |
| --- | --- | --- |
| `import/import_and_clean.py` L77,102,313 | `os.path.join(ROOT, 'db', 'cattle_owid.db')` | `os.path.join(ROOT, 'cattle_owid.db')` |
| `import/import_fao_extra.py` L6 | `os.path.join(ROOT, 'db', 'cattle_fao.db')` | `os.path.join(ROOT, 'cattle_fao.db')` |
| `import/import_fao_small.py` L6 | `os.path.join(ROOT, 'db', 'cattle_fao_extra.db')` | `os.path.join(ROOT, 'cattle_fao_extra.db')` |
| `import/import_oecd.py` L6 | `os.path.join(ROOT, 'db', 'cattle_oecd.db')` | `os.path.join(ROOT, 'cattle_oecd.db')` |
| `import/import_nass_full.py` L47 | `os.path.join(ROOT, 'db', 'cattle_usa.db')` | `os.path.join(ROOT, 'cattle_usa.db')` |
| `import/import_new_sources.py` L14,180,300 | `os.path.join(ROOT, 'db', 'cattle_*.db')` | `os.path.join(ROOT, 'cattle_*.db')` |
| `import/import_cepea_local.py` L7 | `os.path.join(ROOT, 'db', 'cattle_brazil.db')` | `os.path.join(ROOT, 'cattle_brazil.db')` |
| `import/import_inac_uruguay.py` L17 | `os.path.join(ROOT, 'db', 'cattle_uruguay.db')` | `os.path.join(ROOT, 'cattle_uruguay.db')` |
| `import/import_b3_futures.py` L10 | `...\db\cattle_brazil.db` | `os.path.join(ROOT, 'cattle_brazil.db')` |
| `import/import_nass_fix.py` L7 | `os.path.join(ROOT, 'db', 'cattle_usa.db')` | `os.path.join(ROOT, 'cattle_usa.db')` |
| `import/import_nass_inv.py` L7 | 同上 | 同上 |
| `import/import_nass_state.py` L7 | 同上 | 同上 |
| `import/import_nass_supp.py` L7 | 同上 | 同上 |
| `import/import_nass_inv_fix.py` L7 | 同上 | 同上 |
| `utils/db_summary.py` L2 | `os.path.join(ROOT, 'db', 'cattle_usa.db')` | `os.path.join(ROOT, 'cattle_usa.db')` |
| `scrape/scrape_cepea_brazil.py` L23 | `os.path.join(ROOT, 'db', 'cattle_brazil.db')` | `os.path.join(ROOT, 'cattle_brazil.db')` |

---

### 3.2 类别 B：硬编码绝对路径 → 动态路径（19 个文件）

**统一替换模板**（放在文件顶部 `import os` 之后）：

```python
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
```

对于 `src/import/`、`src/utils/`、`src/scrape/` 下的脚本，`ROOT` = `cattle_global/`（即 `src/` 的父目录）。

| # | 文件 | 硬编码行 | 改造 |
| --- | --- | --- | --- |
| 1 | `src/import/import_and_clean.py` | L9 `ROOT = r'C:\...'` | 替换为动态 ROOT |
| 2 | `src/import/import_fao_extra.py` | L5 | 同上 |
| 3 | `src/import/import_fao_small.py` | L5 | 同上 |
| 4 | `src/import/import_oecd.py` | L5 | 同上 |
| 5 | `src/import/import_nass_full.py` | L7 | 同上 |
| 6 | `src/import/import_new_sources.py` | L7 | 同上 |
| 7 | `src/import/import_cepea_local.py` | L5,10,15 | L5 同上；L10,15 CEPEA 桌面路径 → `os.path.join(ROOT, "data", "CEPEA_*.xls")` |
| 8 | `src/import/import_inac_uruguay.py` | L15 | 替换为动态 ROOT |
| 9 | `src/import/import_b3_futures.py` | L10-11 | L10 DB路径 + L11 `b3_cache` 路径均改为动态 |
| 10 | `src/import/import_nass_fix.py` | L7,98 | 替换为动态 ROOT |
| 11 | `src/import/import_nass_inv.py` | L7 | 同上 |
| 12 | `src/import/import_nass_state.py` | L7 | 同上 |
| 13 | `src/import/import_nass_supp.py` | L7 | 同上 |
| 14 | `src/import/import_nass_inv_fix.py` | L7 | 同上 |
| 15 | `src/utils/db_summary.py` | L2 | 同上 |
| 16 | `src/utils/gap_report.py` | L5 | 同上 |
| 17 | `src/utils/_verify_final.py` | L3 | 同上 |
| 18 | `src/scrape/scrape_cepea_brazil.py` | L21 | 同上 |
| 19 | `src/argentina/download_senasa.py` | L5 | 同上（`dirname(dirname())` 仍指向 `src/` 父目录 = `cattle_global/`） |

---

### 3.3 类别 C：`_SCRIPT_MAP` 路径修正（9 个 key）

修改 `cattle_global_manager.py` 中的 `_SCRIPT_MAP`：

| 脚本 key        | 当前错误路径             | 修正为                           |
| --------------- | ------------------------ | -------------------------------- |
| `climate`       | `fetch_climate.py`       | `climate/fetch_climate.py`       |
| `drought`       | `fetch_drought.py`       | `climate/fetch_drought.py`       |
| `spei`          | `fetch_spei.py`          | `climate/fetch_spei.py`          |
| `agro_climate`  | `fetch_agro_climate.py`  | `climate/fetch_agro_climate.py`  |
| `state_climate` | `fetch_state_climate.py` | `climate/fetch_state_climate.py` |
| `fao`           | `import_fao_extra.py`    | `import/import_fao_extra.py`     |
| `oecd`          | `import_oecd.py`         | `import/import_oecd.py`          |
| `nass`          | `import_nass_full.py`    | `import/import_nass_full.py`     |
| `owid`          | `import_and_clean.py`    | `import/import_and_clean.py`     |

---

### 3.4 类别 D：`_CATTLE_GLOBAL_CWD` 修改（1 个文件）

**文件**：`backend/src/apps/crawler/infrastructure/cattle_global_manager.py` L40-42

**当前**：

```python
_CATTLE_GLOBAL_CWD = str(
    Path("C:/Users/Scarcity/Desktop/cattle_global/src").resolve()
)
```

**修改为**：

```python
_CATTLE_GLOBAL_CWD = str(
    Path(__file__).resolve().parent.parent / "cattle_global" / "src"
)
```

这样无论项目部署在哪里，都能自动定位到 `backend/src/apps/crawler/cattle_global/src/`。

---

### 3.5 类别 E：特殊路径处理（3 处）

| 文件 | 问题 | 处理 |
| --- | --- | --- |
| `src/utils/acquire_all.py` | `ROOT = os.path.dirname(os.path.abspath(__file__))` 指向 `src/utils/` 而非 `src/`，导致后续相对路径 `europe/fetch_agri.py` 解析失败 | 改为 `ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))` |
| `src/common/config.py` L30 | 错误消息含 `"cattle_global/.env"` 文字 | 更新为 `"cattle_global/.env"`（路径不变，只是提示文字） |
| `src/import/import_cepea_local.py` L10,15 | 引用桌面 CEPEA 文件 | 改为 `os.path.join(ROOT, "data", "CEPEA_*.xls")`，文件移入 `cattle_global/data/` |
| `src/import/import_b3_futures.py` L11 | 引用 `b3_cache` 目录 | 改为 `os.path.join(ROOT, "data", "b3_cache")` |

---

## 四、执行步骤

### Phase 1：文件迁移（文件系统操作）

| 步骤 | 操作 |
| --- | --- |
| 1.1 | 创建目标目录 `backend/src/apps/crawler/cattle_global/` |
| 1.2 | 复制 14 个主 DB：`cp Desktop/cattle_global/db/cattle_*.db → cattle_global/`（扁平化，去掉 db/ 前缀） |
| 1.3 | 复制 Python 源码：`cp -r Desktop/cattle_global/src/ → cattle_global/src/` |
| 1.4 | 复制 data 目录：`cp -r Desktop/cattle_global/data/ → cattle_global/data/` |
| 1.5 | 创建 .env：`echo "STATS_NZ_API_KEY=" > cattle_global/.env` |

### Phase 2：代码改造

| 步骤 | 类别 | 操作 |
| --- | --- | --- |
| 2.1 | A | 去掉所有 `os.path.join(..., 'db', 'cattle_xxx.db')` 中的 `'db'` 参数（~30 处） |
| 2.2 | B | 19 个脚本硬编码路径 → 动态 `ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))` |
| 2.3 | C | 修正 `_SCRIPT_MAP` 中 9 个脚本路径（加子目录前缀） |
| 2.4 | D | 修改 `_CATTLE_GLOBAL_CWD` 为项目内相对路径 |
| 2.5 | E | 特殊处理：`acquire_all.py` ROOT、`config.py` 提示文字、`import_cepea_local.py` CEPEA 路径、`import_b3_futures.py` b3_cache 路径 |

### Phase 3：依赖安装

| 步骤 | 操作                                                      |
| ---- | --------------------------------------------------------- |
| 3.1  | `pip install playwright python-dotenv netCDF4 numpy xlrd` |
| 3.2  | `playwright install`                                      |

### Phase 4：验证

| 步骤 | 操作 | 预期 |
| --- | --- | --- |
| 4.1 | `cd backend/src/apps/crawler/cattle_global/src && python run_all.py --help` | 正常运行 |
| 4.2 | 启动 ART 后端，测试爬虫控制台 → 全球牛肉数据面板 | 脚本可触发/停止/监控 |
| 4.3 | 运行现有 QA 回归测试 | 全部通过 |

---

## 五、改动量统计

| 类别                    | 文件数         | 改动处                     |
| ----------------------- | -------------- | -------------------------- |
| A. DB 路径去 `db/` 前缀 | ~30 个         | ~45 处                     |
| B. 硬编码路径 → 动态    | 19 个          | 19 处 ROOT 定义 + 关联引用 |
| C. `_SCRIPT_MAP` 修正   | 1 个           | 9 行                       |
| D. `_CATTLE_GLOBAL_CWD` | 1 个           | 1 行                       |
| E. 特殊处理             | 4 个           | 5 处                       |
| **合计**                | **~55 个文件** | **~79 处改动**             |

---

## 六、风险评估

| 风险 | 等级 | 缓解措施 |
| --- | --- | --- |
| DB 路径去 `db/` 前缀遗漏 | 中 | Grep 二次确认 `'db'` 残留引用 |
| `magyp/config.py` 的 `BASE_DIR` 计算层级变化 | 中 | 原代码 `parent × 4` 指向 `cattle_global/`，迁移后路径结构不变（`src/argentina/magyp/` → 上 4 层 = `cattle_global/`），但需验证 |
| `climate/db_config.py` 的 `DB` 变量含义变化 | 低 | 原指向 `db/` 目录，去掉 `'db'` 后指向 `cattle_global/` 根目录，需确认下游调用方 |
| `acquire_all.py` 引用不存在的 `summary_final.py` | 低 | 在 try/except 中，不影响主流程 |
| Playwright 浏览器驱动安装失败 | 低 | 仅 `scrape_inac.py` 需要 |
| `.gitignore` 排除 1.9 GB DB 文件 | 中 | 需确认 `backend/src/apps/crawler/cattle_global/*.db` 在 `.gitignore` 中 |

---

## 七、不做的事情

- ❌ 不修改 cattle_global 的业务逻辑
- ❌ 不迁移备份/归档 DB（`_backup_*`、`_archived/`）
- ❌ 不新增前端功能
- ❌ 不改变 ART 项目的 Python 环境配置
