# cattle_global 四国数据治理修复报告（墨/韩/巴拉圭/日）

**日期**：2026-09-09 **范围**：🇲🇽墨西哥 / 🇰🇷韩国 / 🇵🇾巴拉圭 / 🇯🇵日本 的牛相关目标数据源补齐与治理修复 **结论**：4 项治理问题中 **3 项已落地**（巴拉圭清占位、韩国 KOSIS 抓取器就位、catalog 注释修正）；**墨西哥真实屠宰仍被 SIAP 源不可达阻断**，未臆造、未删占位（避免空表）。

---

## 一、网络/VPN 实测（关键前提）

本次用户确认网络与 VPN 已通，实测各上游可达性（aiohttp + urllib，含 VPN 代理 `http://127.0.0.1:17891`）：

| 上游 | 可达性 | 说明 |
| --- | --- | --- |
| KOSIS OpenAPI（韩） | ✅ HTTP 200 | 鉴权失败返回 `{err:"11",errMsg:"유효하지 않은 인증KEY입니다."}`（格式已掌握） |
| UN Comtrade | ✅ 连接 | 可走规范路径 |
| 巴拉圭 SENACSA (Google Sheets) | ✅ 连接 | 真实源已活跃 |
| **墨西哥 SIAP (nube.agricultura.gob.mx)** | ❌ **TLS 握手持续超时** | HTTPS/明文/宽松TLS + 代理 全部超时；旧 PHP 站点，本环境无法直连 |

> **墨西哥是本次唯一未彻底打通的源**：SIAP 主机在本运行环境 TLS 握手超时，无法取得真实数据。已据治理红线**不臆造**。

---

## 二、已完成的修复

### ✅ 1. 巴拉圭：清除 FAOSTAT 占位行（治理缺口关闭）

- `DELETE FROM paraguay_slaughter WHERE source='FAOSTAT'`（**24 行**，2018–2019 占位）。
- 保留 **76 行真实 SENACSA**（2020‑01 ~ 2026‑04）。
- 删前已备份（见第四节）。
- 最终：`paraguay_slaughter` = `[('SENACSA', 76, '2020-01-01', '2026-04-01')]`。

### ✅ 2. 韩国：实现 KOSIS OpenAPI gated 抓取器

- 新增 `fetch_korea_hanwoo_kosis()`（`korea_krei.py`）：
  - gated on `KOSIS_API_KEY`（经 `get_api_key("korea")`）。
  - 直连 `https://kosis.kr/openapi/Param/statisticsParameterData.do`，解析 JSON 数组 → 写 `korea_hanwoo`（`source='KOSIS'`）。
  - 表 ID / 行过滤可配：`KOSIS_HANWOO_TBL_ID`（默认 `DT_1B41`）、`KOSIS_HANWOO_FILTER`（JSON，如 `{"C1_COL":"한우"}`）、`KOSIS_HANWOO_PRD_SE`（默认 `Y`）。
  - 无 key / 鉴权失败 / 网络错误 → 干净返回 `(0,0,0)`/非致命，不污染 fetch-all。
- 接入 `fetch_korea`：KOSIS 优先，本地 CSV（`KOREA_KREI_DATA_URL/DIR`）降级；单源保证清理非本源行（保留 `KREI/KOSIS` 与 `KOSIS`）。
- `config.py`：`KEY_ENV_NAMES` 增加 `"korea": "KOSIS_API_KEY"`；`get_api_key` 错误提示改为通用（不再硬编码 Stats NZ 链接）。
- **验证**：无 key 时 `fetch_korea_hanwoo_kosis` → `(0,0,0)`；`fetch_korea` → `success=True` 干净 GATED。**当前 korea_hanwoo 仍为空，待用户填 `KOSIS_API_KEY` 后自动填充。**

### ✅ 3. 墨西哥：SIAP 抓取器接 VPN 代理 + 治理说明（就绪，待源可达）

- `mexico_siap_scraper.py`：`fetch_mexico_siap_live` 现经 `get_yfinance_proxy()` 走 VPN 代理（`PROXY_HTTP/HTTPS`），在 SIAP 可达的网络下可真实抓取。
- 新增治理说明：明确本环境 SIAP TLS 不可达、不得臆造、真实数据二选一（可达网络跑 / 本地 `MEXICO_SIAP_DATA_URL` 文件）。
- **未删除 96 行 FAOSTAT 占位**：因 SIAP 不可达，删之会使表空、丢数据；占位已 `source='FAOSTAT'` 显式标注，catalog 注明"不得视为真实墨西哥屠宰"。

### ✅ 4. source_catalog.py：修正三处过时注释

- `paraguay`：原称"slaughter 为占位/种子数据"已过时 → 改为 SENACSA 已真实接入、FAOSTAT 占位已于今日删除。
- `mexico`：补充 SIAP 本环境不可达、占位行须显式区分的治理说明。
- `korea`：由"仅本地 CSV"更新为"KOSIS OpenAPI(需 key) + 本地 CSV 降级"双路径，注明 korea_hanwoo 待 key。

---

## 三、验证结果

- ruff `format` + `check`：4 个改动文件全部通过。
- 导入冒烟：`mexico_siap_scraper` / `korea_krei` / `source_catalog` 均正常导入。
- 门控校验：SIAP 无 `MEXICO_SIAP_LIVE` → `(0,0,0)`；KOSIS 无 key → `(0,0,0)`；`fetch_korea`（临时库、Comtrade 关） → `success=True` 干净跳过。
- 生产库最终态：见第一节表。

---

## 四、备份（铁律：删前备份）

- 路径：`C:\Users\Scarcity\Desktop\db_backups_cattle_global\`
- 内容：`mexico.db` / `paraguay.db` / `korea.db`（均含 `-wal`/`-shm`），删前已复制并校验表结构完整。
- 可随时从该目录还原巴拉圭被删的 24 行（如需回滚）。

---

## 五、剩余缺口与用户侧待办

| 项 | 状态 | 用户待办 |
| --- | --- | --- |
| 巴拉圭真实屠宰 | ✅ 完成 | 无（SENACSA 已活跃） |
| 韩国韩牛 | ⏳ 代码就绪 | 提供 `KOSIS_API_KEY`（kosis.kr/openapi 免费申请，자동승인）；确认 `KOSIS_HANWOO_TBL_ID`（默认 DT_1B41 可能需按 한우 子集调 `KOSIS_HANWOO_FILTER`） |
| 墨西哥真实屠宰 | ⛔ 源不可达 | SIAP 本环境 TLS 超时。**二选一**：(a) 在 SIAP 可直连的网络运行 `MEXICO_SIAP_LIVE=1`；(b) 下载官方 Excel/CSV 设 `MEXICO_SIAP_DATA_URL`。当前占位保留 |
| 日本 | ✅ 已完成（之前会话） | 无（仅上游发布滞后~1.5年） |

> 注：墨西哥若坚持"不留占位"，可在 SIAP 真实数据就位后执行 `DELETE FROM mexico_slaughter WHERE source='FAOSTAT'`（备已份）。当前保留是为避免空表与数据丢失。

---

## 六、改动文件清单

- `backend/.../adapters/korea_krei.py`（新增 KOSIS 抓取器 + 接入 fetch_korea）
- `backend/.../adapters/mexico_siap_scraper.py`（接 VPN 代理 + 治理注释）
- `backend/.../shared/config.py`（`KEY_ENV_NAMES` 增 korea；`get_api_key` 通用提示）
- `backend/.../source_catalog.py`（三处注释修正）
- 生产数据：`paraguay.db` 删 24 FAOSTAT 行（已备份）
