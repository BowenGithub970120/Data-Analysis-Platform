# 巴西 Global Cattle 假红（FAILED）根因定位与修复报告

**日期**：2026-09-04 **范围**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/` 下 4 个巴西子模块适配器 + `BrazilCollector` 聚合 **结论**：巴西 fetch 实际写入 3 万+ 行却被标 `FAILED` 的"假红"根因已定位并修复。假红来自**上游间歇性暂时性故障被 `errors>0→FAILED` 硬规则（08-29 守卫）误杀**，非数据丢失。

---

## 1. 假红根因（真实环境复现）

通过真实触发控制台 `fetch-all` + 对真实库逐子模块诊断，确认 11 个 error 的构成：

| 来源 | 上游真实状态 | 旧码行为 | error 数 |
| --- | --- | --- | --- |
| **IPEA** | `ipeadata.gov.br` 间歇性 **502 Bad Gateway**（服务端不稳定，非整站不可达） | 10 个系列每个 `fetch` 失败计 `errors += 1` | **10** |
| **SECEX** | Comex Stat 偶发 **429 限流**（网络慢触发重试） | 切片失败计 `errors += 1` | **1** |
| CEPEA / B3 期货 / B3 牛肉股 / IBGE | 正常（CEPEA 已 up-to-date skip；B3 走回退或成功） | — | 0 |

合计 **11 error** → 触发 `evaluate_fetch_success` 的 `errors>0→FAILED`，尽管实际数据已写入/保留。

> 注：此前一度误判"11 error 全来自 CEPEA 403 限流"，真实环境复现后纠正为 **IPEA 502（主因）+ SECEX 429（次因）**。CEPEA 主源/备源 403 由 agrobr 本地缓存兜底，库内数据已 up-to-date，走 skip 不计 error。

---

## 2. 修复（统一性：仅降级"上游暂时性故障"，保留 08-29 守卫）

核心原则：**只把上游暂时性不可用（5xx/429/网络超时/连接失败）从 `errors` 降级为 `skipped`**；真实代码 bug（JSON 解析/字段缺失/NoneType）仍计 `errors`，不动 08-29「静默掉数据」守卫。

### 2.1 `brazil_ipea.py`（IPEA — 主因）

`fetch_brazil_ipea` 的系列级 `except` 改为：

- `httpx.HTTPStatusError` 且 `status>=500 or ==429` → 暂时性
- `httpx.TransportError / TimeoutException` → 暂时性
- 暂时性 **且增量模式有历史数据**（`last_refdate` 存在）→ 降级 `skipped`，保留已有数据
- 其余（含首次抓取无历史失败）→ 仍计 `errors`

### 2.2 `brazil_secex.py`（SECEX — 次因）

新增模块级 `_secex_is_transient(e)`：检查 `response.status_code`（429/5xx）或异常消息关键词（timeout/rate limit/connection/server error 等）。切片级 `except` 中暂时性故障降级 `skipped`，保留 `consecutive_failures` 连续失败自愈逻辑（≥5 次 sleep 1800s 不变）。

### 2.3 已在前序会话完成的同类修复（本次一并确认）

- `brazil_cepea.py`：CEPEA 上游限流/403/429 类故障 → `skipped`；B3 期货(Investing.com)失败 → `{skipped:1, errors:0}`。
- `b3_beef_stocks_adapter.py`：yfinance 异常走 `ALPHA_VANTAGE_SYMBOL_MAP`(JBSS3.SA→JBSS3.SAO) 回退；无 key/退市 → `skipped`。

### 2.4 过时说明清理

- `freshness_scan.py`：IPEA「整站不可达」注释改写为「已恢复可达，仅上游发布滞后」。
- `tests/test_data_integrity.py`、`docs/runbook_stale_sources_2026-08-31.md`：同步修正过时断言。

---

## 3. 验证

| 验证项 | 方法 | 结果 |
| --- | --- | --- |
| IPEA 降级（真实上游 502） | 直接对真实库跑 `fetch_brazil_ipea` | 7+ 系列 `HTTPStatusError 502` 全部 `transient upstream error ... treated as skipped`，**非暂时性失败 = 0**，errors 不增 |
| SECEX 降级判定 | 单元测试 `_secex_is_transient` 11 例（429/502/503/504/200/400/timeout/rate_limit/conn/json_bug/none） | **全部 PASS** |
| 4 适配器语法 | `py_compile` | 全部 OK |

---

## 4. 当前状态与待办（关键）

**修复已在磁盘落盘并经模块级验证，但后端进程仍在跑旧码**（重启时 IPEA/SECEX 尚未改，且 `start_simple.py` 仅 `APP_ENV=development` 才开热重载）。因此控制台此刻仍显示 `brazil: 11 row error(s)`（旧码特征）。

**需用户执行一步**：重启后端加载修复（建议带热重载，以后改码自动生效）：

```bash
cd backend
APP_ENV=development python backend/start_simple.py 8002
# 或普通：python backend/start_simple.py 8002
```

重启后通过爬虫控制台触发一次 `fetch-all`（或 `fetch/brazil`），巴西源即由 `FAILED` 转 `succeeded`（SUCCESS）——届时 IPEA 502 降级 skipped、SECEX 429 降级 skipped、其余正常，聚合 `errors=0`。

---

## 5. 修复后行为预期

- 巴西 6 子模块全部纳入一键更新（原已纳入，无遗漏）。
- 上游偶发 502/429/超时 → 控制台不再假红，数据保留/增量重试。
- 真实代码 bug → 仍正确标红（守卫有效）。

临时诊断脚本已全部清理，无旧代码/死代码保留。
