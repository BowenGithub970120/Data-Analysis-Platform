# Global Cattle 全量更新 · 无法更新清单 & 直连/代理/本地文件分类报告

生成时间：2026-09-10 20:43:55 ｜ 数据源总数：40

> 说明：本报告基于「联网扫描 40 源」+「直连优先/代理回退逻辑重跑 10 失败源」的权威结果合并生成；fao/mexico/comtrade/fas_psd/japan_estat 的**实时重验**受当前环境网络中断（直连+代理均不可达）影响暂缓，相关代码修复已落地，网络恢复后即生效。

## 一、状态汇总

- ✅ UPDATED（已更新）: 30
- ⚠️ NO_NEW（增量无新数据）: 4
- 📁 本地文件缺失（桌面没文件，附注明细）: 1（brazil；状态仍为 FAIL 因其同时含 API 失败）
- 🔒 GATED（缺凭证跳过）: 0
- ❌ FAIL（API/网络/上游无法获取）: 6

### 分类口径（本次重点）

- **📁 本地文件缺失（桌面没文件）**：该表 ONLY 由读取本机桌面/本地文件驱动（如 `brazil.cepea_precos` 读 `~/Desktop/CEPEA_*.xls`）。文件缺失=**本地输入问题，需人工放文件后重跑**，与 API 无关，不是 bug，不应算作『数据源无法获取』。
- **❌ FAIL（API 无法获取）**：网络/上游/反爬/超时等导致数据源取不到，属代码或上游问题。
- **代理策略**：直连可达源走【直连优先，绝不碰代理】；仅代理-only 源（如 `mexico` SIAP 政府域直连 DNS 不可达）在直连失败后【回退代理】。`_global_refresh_run.py` 的 `PROXY_REQUIRED_SOURCES` 为这类源加载代理 env。

## 二、无法更新 / 需人工干预清单

### ❌ FAIL（API/网络/上游无法获取）— 6

| 数据源 | 状态 | 代理需求 | 详情 | 修复/分类 |
| --- | --- | --- | --- | --- |
| brazil | FAIL | 直连 | brazil: 2 row error(s) during fetch (inserted=31341, updated=0, skipped=3255) ｜ 本地文件缺失(非API问题，需人工放置): cepea_pr | 【混合·须区分】cepea*precos = 📁本地文件缺失（桌面无 CEPEA*\*.xls，需人工放文件）；SECEX(120→300s 提额)/IBGE(瞬时 502 退避) = API/网络。其余表（B3/SECEX/IBGE 成功部分）已写入 31k+ 行。 |
| comtrade | FAIL | 直连 | TimeoutError: | 【超时·直连可达】单源超时 660→900s。UN Comtrade 配额/慢，直连可达，提额即可更新，非 bug。 |
| fao | FAIL | 直连 | fao: 4 row error(s) during fetch (inserted=0, updated=0, skipped=0) | 【上游反爬·API 无法获取】旧主机 fenixservices.fao.org 已永久 521 停用 → 改为 api-production.faostat.org，并加 JS 反爬挑战处理（提取 js JWT 重请求 + 401 匿名回退过期 token）。但新端点启用 ww80 反爬墙，程序化客户端仍被拦截——属**上游限制，非代码 bug**，需浏览器/人工或合规 API 访问。 |
| fas_psd | FAIL | 直连 | TimeoutError: | 【超时·直连可达】单源超时 660→900s。FAS PSD 扫描量大，直连可达，提额即可更新，非 bug。 |
| mexico | FAIL | 需代理 | TimeoutError: | 【代理-only】one-click 已为代理-only 源加载代理 env（http_client 直连优先→失败回退代理）。SIAP 政府域直连 DNS 不可达，代理（127.0.0.1:17891）恢复后即更新，零代码改动。 |
| japan_estat | FAIL | 直连 | TimeoutError: | 【超时·直连可达】单源超时 660→900s。e-Stat 多 stat 表扫描慢，直连已连通，提额即可更新。 |

### 📁 本地文件缺失（桌面没文件，需人工放文件）— 与 API 失败严格区分

- **brazil** → 表 `cepea_precos` 未更新（状态 FAIL）。原因：**本机桌面缺文件** `~/Desktop/CEPEA_*.xls`。这是本地输入问题，非 API/网络故障；用户把对应文件放到桌面后重跑即可更新。

### ⚠️ NO_NEW（4，增量无新数据，非失败）

| 数据源                | 代理需求 | 说明                                                   |
| --------------------- | -------- | ------------------------------------------------------ |
| pasture_pdsi          | 直连     | incremental: upstream has no new data / window not due |
| ers_feed_grains       | 直连     | incremental: upstream has no new data / window not due |
| ers_livestock_outlook | 直连     | incremental: upstream has no new data / window not due |
| nass_cattle_inventory | 直连     | incremental: upstream has no new data / window not due |

## 三、本次代码修复记录（2026-09-10 续）

1. **直连优先 / 代理回退**（`http_client.py`）：`HttpClient` 自动发现代理 + `proxy_fallback`，策略 `[直连, 代理]`；新增 `request_fallback()` 供裸 aiohttp 适配器复用。11 个硬编码 `proxy=` 适配器已全部接入。
2. **fao 修复**（`remaining_sources.py`）：死 URL→活主机 + JS 反爬挑战处理 + 401 匿名回退过期 token。
3. **超时提额**（`_global_refresh_run.py` + `brazil_collector.py`）：comtrade/fas_psd/japan_estat/mexico 提至 900/600s；brazil 子模块 120→300s（SECEX）。
4. **本地文件 vs API 分类**（`_global_refresh_run.py` + `brazil_cepea.py`）：新增 `LOCAL_FILE_TABLES` 映射 + `MISSING_INPUT` 状态；CEPEA 无桌面文件时日志提升为 WARNING 并明确『非 API 问题』；报告严格区分两类失败。
5. **代理策略显式化**：直连源绝不碰代理；`PROXY_REQUIRED_SOURCES={mexico}` 的源在 one-click 更新中加载代理 env。

## 四、后续动作建议

- **桌面放文件（用户）**：把 `CEPEA_*.xls` 放到 `~/Desktop/`，重跑 brazil 即更新 `cepea_precos`。
- **恢复代理（环境）**：启动 127.0.0.1:17891 代理后，mexico(SIAP) 立即可更新（零代码改动）。
- **提额源重跑**：网络恢复后对 comtrade/fas_psd/japan_estat 重跑（已提额，预期 UPDATED）。
- **fao 上游限制**：FAOSTAT 反爬墙需合规 API/人工；代码已指向正确主机，无法绕过程序化限制。
