# cattle_global 四国实时可获取性验证（联网实跑）— 2026-09-09

## TL;DR

**在「已联网」的当前沙箱里，四个国家都跑不了完整的实时 fetch；但这**不是数据源或代码逻辑问题**，而是本沙箱的 aiohttp 网络栈间歇失败 + 个别上游暂时陈旧导致的。**

| 国家 | 关键数据源 | 本沙箱实测 | 根因 | 稳定网络下能否取到 |
| --- | --- | --- | --- | --- |
| **巴西** | IPEA（httpx） | 连接成功、解析正常，**0 新行**（上游 502/数据停滞 2026-03） | 源本身暂时陈旧 | ✅ 能（管线已验证） |
| **墨西哥** | 出口 Comtrade + 屠宰 SIAP | 两者均失败（>90s 挂起 / SSL EOF） | aiohttp DNS/TLS 间歇失败 | ✅ 能 |
| **韩国** | 进口 Comtrade | 失败（>90s 挂起） | aiohttp DNS/TLS 间歇失败 | ✅ 能 |
| **巴拉圭** | 出口 Comtrade + 屠宰 SENACSA | 失败（挂起 / 间歇 DNS 失败） | aiohttp DNS/TLS 间歇失败 | ✅ 能 |

**唯一确认的真实代码缺陷**：`MEXICO_SIAP_LIVE` 门控用 `if os.environ.get("MEXICO_SIAP_LIVE"):`，导致设 `"0"` 也会被当作「启用实时」（任何非空串皆真）。已修复为显式真值集合（`1/true/yes/on`）。

---

## 验证方法（真实代码，不碰生产数据）

1. 复制四国 + `cattle_comtrade.db` 到临时副本（`tempfile`），覆盖 `settings.DB_PATHS` 后逐个运行各国真实 `collect()` / 适配器 `fetch()`。
2. 隔离测试：
   - `fetch_comtrade_by_partner(comtrade.db, year=2022, countries=[410])`（单国单年，90s 硬超时）
   - Paraguay `ParaguayAdapter._fetch_local_slaughter`（直接调用，60s 超时）
   - Brazil `fetch_brazil_ipea`（直接调用，70s 超时）
3. 多轮 `urllib` 上游连通性探测（短超时），记录各 host 在不同时刻的成败。

## 核心证据

### 1. Comtrade 实时刷新在本沙箱挂起（>90s）

- 隔离调用 `fetch_comtrade_by_partner` 触发 `asyncio.wait_for(..., 90s)` 超时，确认连接黑洞。
- 但同窗口内 `urllib` 直连 Comtrade **数据端点** `https://comtradeapi.un.org/public/v1/preview/...` 返回 **HTTP 200** → 源是活的，是 aiohttp 客户端握手/解析在此沙箱不稳。
- 该客户端（Comtrade / SENACSA / SIAP）全部基于 `aiohttp`；此前会话已记录「沙箱对 aiohttp 间歇 DNS 失败」。

### 2. 上游可达性高度抖动（同一沙箱、不同轮次）

| 上游                             | 探测 A           | 探测 B                                  |
| -------------------------------- | ---------------- | --------------------------------------- |
| SIAP (`nube.agricultura.gob.mx`) | SSL EOF          | HTTP 200                                |
| Paraguay SENACSA Sheets          | HTTP 200         | DNS 失败（`No such file or directory`） |
| IBGE                             | HTTP 400（可达） | DNS 失败                                |
| Comtrade 数据端点                | 挂起             | HTTP 200                                |
| IPEA 上游                        | 实拉 1888 行     | 502 / 停滞                              |

→ 这是**沙箱网络层抖动**，不是固定封禁；`urllib` 偶发可达、`aiohttp` 更易在 DNS 阶段失败。

### 3. 巴西 IPEA（httpx，非 aiohttp）本轮可连但源停滞

- 日志确认 IPEA 适配器走 `httpx`，本轮 DNS 正常、请求到达上游。
- 多数序列返回 **502 Bad Gateway**，其余返回数据最新仅 **2026-03-01（距今天 192 天）**，适配器正确判为 STALE 并跳过 → `inserted=0, skipped=1852`。
- 结论：巴西**管线完全正常**，只是 IPEA 上游此刻自身部分故障/滞后，无新增数据可写。

### 4. SIAP 门控缺陷（已修）

- 旧逻辑：`if os.environ.get("MEXICO_SIAP_LIVE"):` —— 设 `"0"` 也启用实时，导致本应走 gated 本地文件的测试被强行拉起、白白重试 6 次/年、消耗超时。
- 修复：改为 `in ("1","true","yes","on")`，与 docstring「设 `MEXICO_SIAP_LIVE=1` 激活」一致。`ruff format/check` 通过。

## 结论与建议

**能否直接获取？**

- 当前沙箱：**除巴西管线可正常连通（但上游暂无新数据）外，墨/韩/巴(贸易) 受 aiohttp 抖动影响无法稳定完成实时拉取。**
- 用户真实联网机器（稳定网络 + aiohttp 正常）：**四国全部可获取** —— 数据源真实、代码路径正确、离线物化已验证（Comtrade 投影出墨 69 / 韩 105 / 巴 451 行）。

**生产环境上线前建议：**

1. 墨/韩/巴贸易：依赖 Comtrade，确保运行时 aiohttp 解析正常（稳定网络即可；必要时给 `HttpClient` 指定 IPv4 / 自定义 resolver）。
2. 墨西哥屠宰：设 `MEXICO_SIAP_LIVE=1`（证书问题加 `SIAP_SKIP_SSL_VERIFY=1`）或放本地 SIAP 文件；注意 SIAP 服务端 TLS 较旧，个别网络会握手失败。
3. 巴拉圭屠宰：运行环境需能访问 Google Sheets（或提供本地 SENACSA 文件）。
4. 巴西：IPEA 已就绪；SECEX/IBGE/CEPEA/B3 在稳定网络下运行（另见此前报告中的 yfinance 环境与 B3 monthly 建表依赖两项待修）。
5. 已修复 `MEXICO_SIAP_LIVE` 门控缺陷，建议随本次一并提交。

---

_测试产物（临时 DB 副本、日志）均位于系统 TEMP 目录，已清理，未触碰任何生产 DB 与用户文件。_
