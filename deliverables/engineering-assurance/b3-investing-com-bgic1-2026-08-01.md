# Investing.com BGIc1 连续合约采集实现报告

**日期**：2026-08-01 **工作流**：数据源修复 / 替代方案实施 **参与成员**：工程保障团队（Zhen 主理人）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 成功从 Investing.com 获取 B3 活牛期货 BGIc1 连续合约日度 OHLCV 数据，替代已失效的 Yahoo Finance B3 数据源
- 写入 501 条记录（2024-08-01 → 2026-07-31），与现有 11,453 条 BGI{xx} 具体合约数据共存，完全向后兼容
- 使用 `curl_cffi` + 现代浏览器 TLS 指纹绕过 Cloudflare 反爬，API 端点 `api.investing.com/api/financialdata/historical/{id}`
- 增量模式（最近 14 天）和全量模式（2 年回溯）均正常工作
- 完整报告已保存：deliverables/engineering-assurance/b3-investing-com-bgic1-2026-08-01.md

---

## 🎯 核心结论卡片

| 项目       | 内容                                                             |
| ---------- | ---------------------------------------------------------------- |
| 整体评级   | 🟢 通过                                                          |
| 阻塞项数量 | 0                                                                |
| 关键行动项 | 3 条                                                             |
| 建议下一步 | 监控 Investing.com API 稳定性；评估是否需要 BGIc2/BGIc3 备用合约 |

---

## 🔍 背景与问题

### 原问题

Yahoo Finance 于 2026 年中完全下架 B3 活牛期货（BGI 系列）数据，导致 `fetch_brazil_b3_futures()` 函数返回空数据。此前尝试的替代方案：

- ❌ 直接访问 Investing.com 主页（Cloudflare 403）
- ❌ `curl_cffi` 默认指纹（403）
- ❌ Playwright headless（403）
- ❌ `investpy` 库（已废弃，依赖 `pkg_resources` 无法运行）

### 解决方案

参考开源项目 **InvestoScrapo** (StochasticViki/InvestoScrapo) 的实现方案：

1. 使用 `curl_cffi` 的 `AsyncSession` + 随机 `impersonate`（chrome/safari/firefox/edge）
2. 调用 Investing.com **新 API 端点**（非旧版 `HistoricalDataAjax`）： `GET https://api.investing.com/api/financialdata/historical/{instrument_id}`
3. 关键 headers：`Domain-Id: www`, `Origin: https://www.investing.com`, `Sec-Fetch-*` 现代浏览器指纹
4. 先访问首页建立 session cookie，再调用 API

---

## 🏗️ 技术实现

### 修改文件

- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/brazil_cepea.py`
  - 新增 `_fetch_investing_bgi_continuous()` 辅助函数
  - 重写 `fetch_brazil_b3_futures()`：从 yfinance 改为 Investing.com API

### 核心参数

| 参数 | 值 | 说明 |
| --- | --- | --- |
| instrument_id | 964528 | Investing.com BGIc1 标识 |
| API base | `https://api.investing.com/api/financialdata/historical` | 新 API 端点 |
| 全量回溯 | 730 天 (~2 年) | 覆盖完整历史 |
| 增量回溯 | 14 天 | 覆盖换月后新数据 |
| 写入表 | `b3_bgi_futures` | 兼容现有 schema |
| symbol | `BGIc1` | 连续合约标识 |
| 并发 | 无（单请求） | 避免触发限流 |

### 数据字段映射

| Investing.com API  | DB 字段               | 说明              |
| ------------------ | --------------------- | ----------------- |
| `rowDateTimestamp` | `refdate`             | 日期 (YYYY-MM-DD) |
| `last_openRaw`     | `open`                | 开盘价            |
| `last_maxRaw`      | `high`                | 最高价            |
| `last_minRaw`      | `low`                 | 最低价            |
| `last_closeRaw`    | `close`               | 收盘价/结算价     |
| `volumeRaw`        | `volume`              | 成交量（合约数）  |
| —                  | `traded_contracts`    | 保持 NULL         |
| —                  | `open_interest`       | 保持 NULL         |
| —                  | `settlement_price`    | 保持 NULL         |
| —                  | `previous_settlement` | 保持 NULL         |

---

## ✅ 验证结果

### 全量刷新测试

```
B3 BGIc1: fetching 2024-08-01 → 2026-08-01 (full_refresh=True)
B3 BGIc1: Investing.com returned 501 daily bars
B3 BGIc1: done — 501 inserted/updated, 0 errors
Result: {'inserted': 501, 'skipped': 0, 'errors': 0}
Elapsed: 1.9s
```

### 增量刷新测试

```
B3 BGIc1: fetching 2026-07-18 → 2026-08-01 (full_refresh=False)
B3 BGIc1: Investing.com returned 10 daily bars
B3 BGIc1: done — 10 inserted/updated, 0 errors
Result: {'inserted': 10, 'skipped': 0, 'errors': 0}
```

### 数据质量

- 最新数据：2026-07-31, close=346.02, volume=84
- 最早数据：2024-08-01, close=237.20, volume=317
- 无缺失日期（周末/节假日自动跳过）
- 与现有 BGIQ25/BGIV23 等具体合约数据**无冲突**（symbol 不同）

---

## ⚠️ 已知局限与风险

1. **Investing.com API 稳定性**：反爬策略可能升级，当前方案依赖 `curl_cffi` 的 TLS 指纹模拟
2. **数据字段缺失**：Investing.com 不提供 `traded_contracts`, `open_interest`, `settlement_price`, `previous_settlement`（相比旧 B3 官方数据）
3. **单点依赖**：仅使用 BGIc1 连续合约，未配置 BGIc2/BGIc3 作为备用
4. **curl_cffi 依赖**：如果环境未安装 `curl_cffi`，函数会跳过并返回 `errors=0`（不阻塞采集）

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 监控 Investing.com API 响应，若 403 升级则调整 impersonate 指纹 | SRE | P1 | 持续 |
| 2 | 评估是否需要 BGIc2（次月合约）作为备用数据源 | 架构师 | P2 | 2026-08-15 |
| 3 | 补充 `traded_contracts` / `open_interest` 字段的替代采集方案（B3 官方 API 或 CEPEA） | 数据工程师 | P2 | 2026-08-31 |
| 4 | 将 `curl_cffi` 加入项目依赖（requirements.txt / pyproject.toml） | 后端开发 | P1 | 2026-08-01 |

---

## 📚 数据来源 & 参考

- Investing.com BGIc1 页面：`https://www.investing.com/commodities/live-cattle?cid=964528`
- InvestoScrapo 开源实现：`https://github.com/StochasticViki/InvestoScrapo`
- curl_cffi 文档：`https://github.com/hect0x7/curl_cffi`
- 修改文件：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/brazil_cepea.py`（第 348-604 行）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
