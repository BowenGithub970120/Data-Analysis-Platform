# ADR-010: DataAPI 多数据源降级链

| 字段         | 值                                                               |
| ------------ | ---------------------------------------------------------------- |
| **Status**   | Accepted                                                         |
| **Date**     | 2026-06-15                                                       |
| **Deciders** | GStack Team                                                      |
| **Tags**     | architecture, data-api, fallback-chain, multi-source, resilience |

## Context

GStack 量化分析平台的 DataAPI 模块需要为上层（因子分析、策略回测、实时看盘）提供统一的行情数据接口。项目支持五种数据源，各有不同的可用性前提、延迟特征和运维成本：

| 数据源 | 类型 | 可用性前提 | 延迟 | 成本 | 数据质量 |
| --- | --- | --- | --- | --- | --- |
| **easy_xt** | 适配层（内走 xtquant） | 本地安装 QMT 客户端 + easy_xt 库 | 低（本地 SDK） | 免费（需 QMT 账号） | 高 — QMT 官方数据 |
| **xtquant** | QMT 原生 SDK | `import xtquant.xtdata` 成功 | 低（本地 SDK） | 免费（需 QMT 账号） | 高 — QMT 官方数据 |
| **xqshare** | QMT 远程订阅服务 | 设置 `XQSHARE_HOST` + `XQSHARE_TOKEN` | 中（网络往返） | 需自有服务端 | 高 — QMT 远程转发 |
| **akshare** | 免费开源（东方财富爬虫） | `pip install akshare` | 中-高（HTTP 爬取） | 免费 | 中 — 易受源站变更影响 |
| **tushare** | Token 制金融数据平台 | `TUSHARE_TOKEN` 环境变量 | 中（HTTP API） | 免费/积分制 | 中-高 — 依赖 token 等级 |

### 问题

1. **无数据源是普适可用的** — QMT 系列（easy_xt/xtquant/xqshare）依赖特定客户端或服务端，akshare 依赖网络和源站稳定性，tushare 依赖 token
2. **单点故障 = 功能不可用** — 若仅依赖一个数据源，环境未配置时所有接口（kline/realtime/stock_list）均失败
3. **用户环境差异大** — Windows 用户通常有 QMT，Mac/Linux 用户可能仅有 akshare 或 xqshare
4. **v1.0 经验教训** — 早期版本将 easy_xt 硬编码为第一优先级且无降级，导致"有 easy_xt 就用、没有就报错"的脆弱体验

### 决策驱动因素

1. 零配置可用——用户不安装任何额外依赖时，系统应优雅降级而非崩溃
2. 自动择优——优先使用本地高性能源（easy_xt/xtquant），不可用时平滑切换
3. 用户可控——允许用户通过 `prefer_source` 显式指定优先数据源
4. 新增数据源成本低——`_DEFAULT_CHAIN` 列表 + 可用性检测函数即可接入

### 考虑的方案

| 方案 | 优势 | 劣势 |
| --- | --- | --- |
| **单一数据源（固定）** | 简单、无数据不一致 | 环境要求严苛，不可用时直接失败 |
| **静态 fallback（if-else 硬编码）** | 明确、可读 | 新增源需改大量 if-else，逻辑分散 |
| **降级链 + 可用性检测** | 灵活、可扩展、各方法复用同一链 | 静默降级可能掩盖数据质量切换 |

## Decision

采用 **统一降级链（Fallback Chain）架构**：`_DEFAULT_CHAIN` 定义全局优先级，`_build_chain()` 动态过滤不可用源，`_execute_chain()` 为所有数据方法提供一致的降级执行语义。

### 1. 默认降级链排序依据

```python
_DEFAULT_CHAIN = ["easy_xt", "xtquant", "xqshare", "akshare", "tushare"]
```

排序遵循 **可用性 × 延迟 × 成本** 三角权衡：

```
优先级高 ←────────────────────────────────────→ 优先级低
 easy_xt    xtquant    xqshare    akshare    tushare
   │           │           │          │          │
   │ 适配层     │ 原生SDK    │ 远程QMT   │ 免费爬虫   │ Token API
   │ 最完整     │ 直接调用   │ Mac可用   │ 零配置    │ 需注册
   │ 本地延迟   │ 本地延迟   │ 网络延迟   │ HTTP延迟  │ HTTP延迟
   ▼           ▼           ▼          ▼          ▼
 高可用性要求 ────────────────────────────→ 低可用性要求
 低延迟      ────────────────────────────→ 较高延迟
```

排序依据：

| 维度 | easy_xt (1) | xtquant (2) | xqshare (3) | akshare (4) | tushare (5) |
| --- | :-: | :-: | :-: | :-: | :-: |
| **数据质量** | 最高（QMT 官方） | 最高（QMT 官方） | 最高（QMT 转发） | 中（东方财富） | 中-高（官方） |
| **延迟** | 本地 | 本地 | 网络 ~50-200ms | 网络 ~500-2000ms | 网络 ~200-1000ms |
| **配置门槛** | 中（QMT 客户端） | 中（QMT SDK） | 高（自建服务端） | 低（pip install） | 中（注册 token） |
| **稳定性** | 高 | 高 | 中 | 低（源站变更） | 中（限流） |
| **功能覆盖** | 全（A股/期货/期权） | 全 | 中（kline/realtime） | 中（A股为主） | 中（A股为主） |

- **easy_xt 优先于 xtquant**：easy_xt 是对 xtquant 的适配封装，提供更一致的错误处理和格式转换，但底层仍然依赖 xtquant。两者可用性前提相同（QMT 客户端），但 easy_xt 作为适配层质量更高
- **xqshare 排在 akshare 之前**：虽然需要服务端配置，但一旦可用，数据质量（QMT 级）远优于 akshare
- **akshare 排在 tushare 之前**：akshare 零配置即可用，tushare 需 token；两者均为 HTTP 源但 akshare 门槛更低
- **tushare 兜底**：需要主动注册和 token 配置，作为最后手段

### 2. `_build_chain(prefer_source)` — 动态链构建

```python
def _build_chain(prefer_source: str | None = None) -> list[str]:
    # 1. prefer_source 指定且合法 → 从该源开始，后面接默认链中排在其后的源
    # 2. 未指定 → 使用完整 _DEFAULT_CHAIN
    # 3. 过滤不可用源（_SOURCE_AVAILABLE 检测函数返回 False 的源跳过）
    # 4. 返回实际可用链
```

**`prefer_source` 语义**：

- 不是"只用这个源"，而是"从这个源开始尝试降级"
- 用户指定 `prefer_source="akshare"` → 链变为 `["akshare", "tushare"]`（akshare 之后的源仍然保留）
- 用户指定 `prefer_source="easy_xt"` → 链即 `_DEFAULT_CHAIN`（easy_xt 已在首位）
- 若 prefer_source 在当前环境不可用（如 Mac 上指定 xtquant），则该源被过滤，链退回到下一个可用源

### 3. 降级规则（`_execute_chain` 核心语义）

所有数据方法（`get_kline`、`get_realtime_quote`、`get_stock_list`）通过统一的 `_execute_chain()` 执行降级：

```
for src in chain:
    handler = source_handlers[src]
    try:
        result = handler()
        if result is None or result is empty:  → 下一源
        return result                           → 成功，立即返回
    except Exception:                          → 下一源

全部失败 → 返回 empty_fallback（默认 []/{}），记录 WARNING 日志
```

| 失败类型 | 降级行为 | 原因 |
| --- | --- | --- |
| **连接失败**（EasyXTConnectionError） | → 下一源 | 数据源不可达，无恢复可能 |
| **数据为空**（None / [] / {}） | → 下一源 | 可能该源不支持此标的/时段 |
| **鉴权失败**（ImportError / Token 缺失） | → 该源在 `_build_chain` 阶段已被过滤 | 不可用源不进入链，避免无效尝试 |
| **运行时错误**（EasyXTDataError） | → 下一源 | 网络超时、格式异常等临时故障 |
| **全部源耗尽** | → `raise_on_exhaust=True` 时抛 EasyXTDataError；否则返回空 | 调用方可选择严格/宽松模式 |

**鉴权失败的源类型处理**（在 `_build_chain` 阶段完成，不在 `_execute_chain` 中重试）：

- **easy_xt**：检查 `easy_xt_adapter.is_available()` → 需 easy_xt 库 + QMT
- **xtquant**：检查 `importlib.import_module("xtquant.xtdata")` → 需 QMT SDK
- **xqshare**：检查 `XQSHARE_HOST` 和 `XQSHARE_TOKEN` 环境变量
- **akshare**：检查 `import akshare` → 仅需 pip install
- **tushare**：检查 `import tushare` + `TUSHARE_TOKEN` 环境变量

### 4. 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                         DataAPI                                 │
│  get_kline()  get_realtime_quote()  get_stock_list()            │
│  fetch_ohlcv()                                                   │
├─────────────────────────────────────────────────────────────────┤
│                    _execute_chain(method, handlers)               │
│                                                                  │
│   for src in self._chain:                                       │
│     try handler() → success → return                             │
│     except / empty → continue                                    │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│                    _build_chain(prefer_source)                    │
│                                                                  │
│   prefer_source → reorder → filter _SOURCE_AVAILABLE             │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│  _SOURCE_AVAILABLE                                               │
│  ┌──────────┬──────────┬──────────┬──────────┬──────────┐      │
│  │ easy_xt  │ xtquant  │ xqshare  │ akshare  │ tushare  │      │
│  │ adapter  │ SDK      │ remote   │ free     │ token    │      │
│  └──────────┴──────────┴──────────┴──────────┴──────────┘      │
│       │           │          │          │          │             │
│       ▼           ▼          ▼          ▼          ▼             │
│  ┌──────────────────────────────────────────────────────┐      │
│  │              _compat.py 公共检测模块                    │      │
│  │  _AKSHARE_AVAILABLE  _TUSHARE_AVAILABLE  TS  AK      │      │
│  └──────────────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
```

### 5. 数据类型独立降级

虽共享统一的链机制，但各方法独立指定 `source_handlers`，不同数据类型可跳过不支持该类型的数据源：

| 方法                 | easy_xt | xtquant | xqshare | akshare | tushare |
| -------------------- | :-----: | :-----: | :-----: | :-----: | :-----: |
| `get_kline`          |    ✓    |    ✓    |    ✓    |    ✓    |    ✓    |
| `get_realtime_quote` |    ✓    |    ✓    |    ✓    |    ✓    |    —    |
| `get_stock_list`     |    ✓    |    ✓    |    —    |    ✓    |    ✓    |

tushare 不提供实时行情接口，因此 `get_realtime_quote` 的 `source_handlers` 不包含 tushare handler；xqshare 不提供股票列表接口。

## Consequences

### 正面

- **零配置可用** — 用户仅需 `pip install akshare` 即可获得完整的 kline/realtime/stock_list 功能
- **自动择优** — 从本地高性能源到远程免费源的平滑降级，用户无感
- **可扩展** — 新增数据源仅需：① `_DEFAULT_CHAIN` 追加名称 ② `_SOURCE_AVAILABLE` 注册检测函数 ③ 实现 handler 方法
- **用户可控** — `prefer_source` 允许用户显式控制链起点，同时保留后续降级
- **方法级灵活性** — 各方法独立指定 `source_handlers`，不支持某方法的数据源不出现在该方法的链中
- **统一日志** — 所有降级路径产生一致的 DEBUG/WARNING 日志，便于排查数据源问题

### 负面

- **静默降级风险** — 用户可能不知道实际使用了哪个数据源（如以为在用 QMT 实际已降级到 akshare）
- **数据口径差异** — 不同数据源的 OHLCV 值可能因复权方式、除权处理不同而产生差异
- **调试复杂度** — 当数据异常时，需要先确认实际命中了哪个数据源
- **akshare 脆弱性** — akshare 依赖东方财富网页结构，源站改版可能导致接口静默返回空数据

### 缓解措施

- **`api.source` 属性** — 调用方可读取 `DataAPI().source` 获知当前实际使用的主数据源（链中第一个可用源）
- **日志分级** — DEBUG 级记录每次降级跳转，WARNING 级仅记录全部失败，用户可通过日志级别控制可见性
- **`prefer_source` 显式声明** — 生产环境建议显式指定 `prefer_source`，避免意外降级
- **akshare 回退数据** — `_akshare_stock_list` 在接口失败时返回硬编码的常用标的列表，确保最坏情况下仍有可用数据
- **`_compat.py` 集中检测** — 所有数据源的可用性检测集中在 `_compat.py` 和数据 API 头部，避免散落各处的 try-except

## Risks

| 风险 | 概率 | 影响 | 缓解 |
| --- | --- | --- | --- |
| 静默降级导致数据口径不一致（如 easy_xt 与 akshare OHLCV 差异 >1%） | 中 | 高 — 因子计算/回测结果不可比 | `api.source` 属性暴露当前数据源；UI 标注数据来源；关键分析场景建议显式 `prefer_source` |
| akshare 源站改版导致接口返回空数据 | 中 | 中 — 全部降级到 tushare 或失败 | akshare 回退逻辑（stock_list 硬编码备份）；监控 akshare 版本更新 |
| tushare token 过期或积分不足 | 低 | 中 — 最末级兜底失效 | 不作为唯一依赖；tushare 排在链末位 |
| xqshare 服务端不可用 | 中 | 低 — 仅影响 Mac/Linux 无 QMT 场景 | 链中排在 xqshare 之后仍有 akshare/tushare |
| `prefer_source` 指定的源不可用时被静默跳过 | 中 | 低 — 用户意图未达成 | WARNING 日志记录 `prefer_source` 被跳过；`api.source` 对比 `api.prefer_source` 可检测不一致 |
| 新增数据源但忘记注册 `_SOURCE_AVAILABLE` | 低 | 低 — 该源永远不会被使用 | `_DEFAULT_CHAIN` 中的源若缺少检测函数会在首次调用时报 KeyError（fail-fast） |
