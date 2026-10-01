# Q3 · R2 读侧行为切换 — 逐源执行清单

**日期**：2026-09-28（排窗口前准备，纯分析，未改任何代码） **用途**：你排连续窗口亲做 R2 时，照此逐源勾。每个 adapter 改完必须过 `Q3-V2-EXECUTION.md` §5 七步对拍，**不可批量提交**。 **回滚**：每 adapter 一个独立 commit；回滚 = 删掉本次加的读调用，即退回"只写 v2 书签"状态（v1 表未动，零风险）。

---

## 0. 总原则（先读，避免踩坑）

R2 不是"给 17 个 adapter 全加上 `is_completed→continue`"。那样会让 14 个"故意全量重抓+幂等"的 adapter **停止更新**（回退成永不刷新）。

按当前增量机制分三类：

| 类别 | 现机制 | R2 正确做法 | 数量 |
| --- | --- | --- | --- |
| **A. v1 状态门控** | 读 v1 `fetch_state._slice_done` 决定跳过 | 直接换成 `is_completed` | 3 |
| **B. 数据表续拉** | `SELECT MAX(date)` 取续跑起点 | 把探针换成 `get_last_window`/`read_last_data_date` 推导起点（**不 skip**） | 3 |
| **C. 全量重抓+幂等** | 每次全量重抓，靠 row_hash/upsert 幂等 | **禁用 skip**；要么改用 v2 收窄窗口，要么保持现状不动 | 14（其中 3 个有单 key 覆盖多循环的危险变体） |

**通用铁律**

- 读函数收 `conn`（adapter 内已有）；写函数收 `db_path`。插入点两者都在作用域，无需改签名。
- **必须传与写入侧相同的 `source` 字面量**——`brazil_secex` 写用 `"secex_brazil"`（非 SOURCE 常量），`eurostat_comext_beef` 用 `SOURCE_BEEF`。传错查不到。
- **绝不改 `state_store.py` 语义**（已稳定）。只在 adapter 调用侧改。

---

## Wave 1 · A 类（3 个，直接换 `is_completed`，低风险、即时收益）

> 这 3 个现读 v1 `fetch_state`，换成 v2 `is_completed` 即完成 R2。是验证模式的信心 builders，建议窗口开头先做。

### 1. `comtrade_adapter.py`

- source：`"comtrade"`｜report*id：`sid`（`f"{code}*{year}"`/`f"{code}_{yr}\_p{chunk_idx}_{flow}"`）
- 写入点：`_mark_slice` @L1025；读取点现：`if _slice_done(conn, SOURCE, sid, "v2"):` @L720 与 @L885
- **动作**：两处 `_slice_done(...)` → `if is_completed(conn, "comtrade", sid): continue`
- 陷阱：每 run 多 sid（含年/分块/flow），须逐 sid 调用；v1 的 `"v2"` 第四参丢弃。

### 2. `eurostat_agri.py`

- source：`"europe_agri"`｜report_id：`ds`
- 读取点现：`_slice_done(conn, SOURCE, ds, ds)` @L194（写 `_mark_slice` @L476）
- **动作**：替换为 `is_completed(conn, "europe_agri", ds)`
- ⚠️ **TTL 陷阱**：v1 `_slice_done` 带 **TTL=30 天**（超期视为过期重抓）。v2 `is_completed` **无 TTL**。若仅替换会丢失过期重抓语义 → 须用 `read_last_data_date` 取回日期，自行比较 `now - last_date > 30d` 才视为需重抓。

### 3. `fas_gats.py`

- source：`"fas_gats"`｜report_id：**v1 靠 `slice_key=sid` 才有逐 sid 粒度**
- 读取点现：`_slice_done(conn, SOURCE, sid)` @L319 循环顶部
- **动作**：v2 模型**无 slice_key**，所有 sid 会共用单一 `report_id="fas_gats"` → `is_completed` 命中会跳过全部 sid。
  - 必须先把 sid **编码进 report_id**：写入侧与读取侧统一改为 `f"fas_gats#{sid}"`（确认 `_mark_slice` @L708 写入时也用同值）。
  - 再 `if is_completed(conn, "fas_gats", f"fas_gats#{sid}"): continue`

---

## Wave 2 · B 类（3 个，替换续拉探针，不 skip）

> 这 3 个已用业务表 `SELECT MAX(date)` 续拉。R2 = 把该探针换成 v2 读，推导起点。**不要**加 `is_completed→continue`（会切断增量追加）。

### 4. `b3_beef_stocks_adapter.py`

- source：`"brazil_b3_stocks"`｜report*id：`f"b3_beef_stocks*{symbol}"`
- 现机制：`SELECT MAX(date) FROM b3_beef_stocks WHERE symbol=?` @L262 取续跑起点；full_refresh→2020-01-01
- 插入点：`for symbol, name in BEEF_STOCK_SYMBOLS.items():` @L254 顶部
- **动作**：用 `read_last_data_date(conn, "brazil_b3_stocks", f"b3_beef_stocks_{symbol}")` 推导 `start_date`，替代 MAX(date) 探针。命中已有数据则续拉新日期，不跳过。

### 5. `grain_futures_adapter.py`

- source：`"grain_futures"`｜report_id：`symbol`
- 现机制：`SELECT MAX(date) FROM grain_futures WHERE symbol=?` @L121
- 插入点：`for symbol, name in FUTURES_SYMBOLS.items():` @L113 顶部
- **动作**：同 #4，用 `read_last_data_date` 推导 `start_date`。

### 6. `canada_slaughter_adapter.py`

- source：`"canada"`｜report_id：`"slaughter"`
- 现机制：`_get_last_end_dt(conn)` @L75 读业务表取续跑点
- 插入点：`fetch_slaughter_csv` @L51 开头、`_get_last_end_dt` 之前
- **动作**：用 `get_last_window(conn, "canada", "slaughter")` 返回上次窗口推导 resume，替代 `_get_last_end_dt` 探针。

---

## Wave 3 · C 类危险变体（最后做，需复合键或先修写入侧）

> 这组的共同危险：**单一 `report_id` 覆盖多维循环**。`is_completed` 命中会误伤整轮。要么编码复合键，要么保持全量刷新不动。

### 7. `brazil_secex.py` ⚠

- source：`"secex_brazil"`（**字面量，非 SOURCE 常量**）｜report_id：`"general"`（单一 key 覆盖所有 yr/mo/ncm/flow）
- **风险**：`is_completed("secex_brazil","general")` 命中会跳过整轮；且 v2 写入每 period 同 key 互相覆盖 → completed 状态失真。
- **动作**：**不接入 skip**。若要做 R2 收窄，须把 period 编码进 report_id（如 `f"general#{yr}{mo}"`）并在写入侧同步。否则保持现状。

### 8. `argentina_mag.py` ⚠

- source：`"argentina_mag"`｜report_id：`key`（循环 `for src in DATA_SOURCES:` @L165）
- **风险**：外层还有 `for today_str in date_list:` @L417 按日期回填。若用 `is_completed(key)` 跳过，会跳过该 src 剩余所有回填日期。
- **动作**：**不接入 skip**。若要做，须把日期编码进 report_id（`f"{key}#{today_str}"`）并在写入侧同步。否则保持现状。

### 9. `uruguay_adapter.py` ⚠🔒

- source：`"uruguay"`｜复合 report_id：`"x#y"`（如 `INE_IPC#latest`、`f"{table_name}#{sheet}"`、`f"{panel_key}#latest"`、`f"annual_faena#{table}"`）
- 5 个子抓取器循环： `_fetch_ine_ipc` / `_fetch_weekly_xlsx`(@L714) / `_fetch_panel_http`(@L1591) / `_fetch_powerbi`(@L2918) / `_fetch_annual_faena_xlsx`(@L3388)
- **🔒 阻塞**：写入侧**恒写 `completed=0` 且 `last_data_date=None`** → `is_completed` 永远 False、`read_last_data_date` 永远 None，读侧基本无效。
- **动作**：**R2 对 uruguay 须先修写入侧**（补 `completed`/`last_data_date`），否则读了也没用。建议排到窗口末尾，且与写入侧改动一并提交。

### 10. `australia_mla.py` ✅（已读 v2，R2 实质完成）

- 已内联读 `fetch_state_v2`：`_resolve_date_window(conn, report_id, ...)` @L262 计算增量窗口；另有直接 SQL 读 v2 @L311/401。
- report_id：`report["id"]`（int，循环 `for report in REPORTS_V2:` @L253）
- **动作**：无需改。仅建议核对是否改用公共 `get_last_window` 以保持一致（非必须）。

---

## C 类其余（14 个里除上述危险变体外的"纯全量重抓"——保持现状，不接 skip）

这些 adapter 当前**故意每次全量重抓**（ADR「数据应始终可重新抓取」），靠 row_hash/upsert 幂等。**R2 对它们 = 不接 skip**；除非你明确要省带宽，否则保持现状即可（v2 仍作书签，功能不坏）。

| adapter | source | report_id | 现重抓点 |
| --- | --- | --- | --- |
| `australia_abs.py` | `australia_abs` | `df_id` / 固定 `"ITPI_EXP"` | `_slice_done` 恒 False @L355，靠 row_hash 幂等 |
| `argentina_magyp.py` | `argentina_magyp` | `key` | L169 移除 completed 门，row_hash 幂等 |
| `argentina_ipcva.py` | `argentina_ipcva` | `table_name` | L132 移除 completed 门，row_hash 幂等 |
| `canada_adapter.py` | `canada` | `str(pid)` | L213 统一全量刷新 |
| `eurostat_herds.py` | `europe_herds` | `code` | L85/96 统一全量刷新 |
| `eurostat_comext.py`（主） | `europe_comext` | `DATASET_HS6` | L125 注释统一全量刷新 |
| `brazil_cepea.py` ⚠ | `brazil_cepea` | B3 子源 `b3_bgi_futures_continuous` / `_monthly` | ⚠ 主 `fetch_brazil_cepea` @L134 **未发现 `write_fetch_state_v2`** → 先核实是否要补写入侧，再谈读侧 |

> `eurostat_comext_beef` 子源用独立 `SOURCE_BEEF="europe_comext_beef"`，已用 `existing_years` @L699 去重，report_id=`DATASET_BEEF`——保持现状即可。

---

## 建议执行顺序（窗口内）

1. **Wave 1**（#1–3）：换 `is_completed`，即时验证 v2 闸门生效。注意 #2 TTL、#3 slice_key 编码。
2. **Wave 2**（#4–6）：替换续拉探针为 `get_last_window`/`read_last_data_date`。
3. **Wave 3**（#7–9）：危险单 key 变体最后做；#9 uruguay 须先修写入侧。
4. **C 类其余**：默认不动；仅当你要省带宽时，逐个评估收窄窗口（不在本窗口强制项）。
5. 每完成一个 adapter，过 `Q3-V2-EXECUTION.md` §5 七步对拍 + 独立 commit，再下一个。

---

> 本清单由软件架构师 agent 生成（基于 17 adapter 代码勘察）。关键裁决（是否对 C 类做窗口收窄、uruguay 写入侧修法）请工程负责人在窗口内复核。
