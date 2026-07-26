# Changelog

All notable changes to the ART Data Analysis Platform.

## [Unreleased] - 2026-07-05

> 由 `git log --since="2025-06-15"` 自动提取，共 **140 个 commit**，跨 **2026-06-23 ~ 2026-07-04**（11 天）。本节为 Keep a Changelog 分类汇总。

### Added

**Insight 模块（市场洞察 9 国自下而上预测）**
- 9 国自下而上预测 + 前端组件 + 进度条 (`69750ba`)
- 分国模型参数扩展 — `model_params` + `optimize` 网格搜索 (`c1ae861`)
- 分国模型配置面板 — `CountryModelConfigPopover` + store 类型扩展 (`9a1fa63`)
- 训练 feature plan preview (`f383a11`)
- 更新 market insight workflow (`0011617`)
- 多模型诊断概览迁移至总览 tab + 诊断 tab 九图全部叠加 15 模型 (`56e7890`)
- 诊断 tab 展示多模型训练结果（不依赖模型选择）(`a58321c`)

**Insight 因子分析流水线（Batch 1-7）**
- Batch 1 — 外生变量 ADF 平稳性检验 (`517edb6`)
- Batch 2 — 特征 VIF/Lasso 筛选 (`fe13869`)
- Batch 3 — 统一回测口径（`feature_regression` 改为滚动预测）(`e3daac4`)
- Batch 4 — 选型加入滚动 CV (`f9bd54c`)
- Batch 5 — 因子分析反哺预测（`factor_bridge.py`）(`700ba82`)
- Batch 5 complete — `factor_bridge` 集成进 orchestrator (`9d39f2b`)
- Batch 6 — `_auto_tune_params` 改用 Rolling CV 定阶 (`90b9081`)
- Batch 7 — 残差修正改进（连续 N 期检测 + 指数平滑）(`73cd3b9`)
- CPI 预测优化 — 训练数据补全、外生变量 NaN 前置填充、拟合值断点修复 (`f671134`)

**宏观分析（Macro Analysis）**
- 牛部位价差套利图表（`BeefSetArbitrageChart`）(`2f5a547`)
- 价差套利增强：spread bar、forward-fill indicators、quantile (`3bae4a4`)
- 价差套利图表动态标题 + 表格视图切换 + 展开/导出 (`7371d0e`)
- 表格视图 + 动态标题/图例 (`7e504bd`)
- 价差套利筛选器精炼与 UI (`503c5ce`)
- 价差套利筛选器相互依赖正确实现 (`b3bc578`)
- 价差套利筛选器持久化 (`5ed3289`)
- 海外活牛 + CME/Cepea 指数 + 部位价差套利 (`4de9d6d`)

**市场数据 / API 重构**
- Beef-Crawler 三层架构落地 — API/Repository/Store (`474ffd0`)
- 统一 market/beef/business/other 域 API 双轨制到 `createRawApi` (`908b26a`)
- 量化 Store 适配 Repository 模式 (`52769a4`)
- 统一市场数据源 + 修复爬虫 API 路径 (`29e9047`)
- 牛小号爬虫完整迁移 + 修复爬虫系统三连 Bug (`6902f0f`)

**前端可视化 / 交互**
- 牛肉进口 K 线图：展开弹窗 + CSV 导出 (`22e4e75`)
- 牛肉进口 K 线图布局对齐 `ChartTableCard` 风格 (`4cd7a83`)
- 聊天窗口 prompt 模板选择器 (`855c8ea`)

**爬虫能力**
- 爬虫反爬机制增强 + 期货折价模块优化 + 牛小号数据处理 (`fd717e5`)
- 牛小号爬虫增量写入 + 修复去重条件不完整 (`3493059`)
- 必孚（牧集）产品爬虫 products 表改为增量写入 (`f7613ae`)

**后端 / 工程化**
- Alembic 初始迁移 9ab62dacebdb（31 表）— 见 `docs/PHASE_8_SUMMARY`（commit 历史反映）
- TimescaleDB hypertable + 压缩 + 保留策略 + `docker-compose.yml`（`timescaledb_setup.py`）
- Prometheus 指标（`docs/troubleshooting.md` 中引用 `alertmanager.yml` / `locustfile.py`）
- Dependabot + `deploy.yml` 持续部署流水线
- Pre-commit hook 调整：pytest `-x -q` 快速失败 (`bef263c`)

### Changed

**架构重大变更**
- **Insight 移除 Top-Down，只保留 Bottom-Up 自下而上预测** (`2b89aa8`)
- 移除数据源配置面板（`SourceSection` + `FeatureColumnTreeSelect`），后端预测逻辑已写死不依赖这些配置 (`57319f7`)
- 移除主 chunk 79KB — 删除 lucide/crypto-js 静态依赖 (`74ddaea`)

**Insight 重构（巨石组件拆分）**
- 拆分 `useDiagnosticCharts` 巨石组件 (`5e0c4ec`)
- 拆分 `useInsightCharts` 巨石组件 (`45da242`)
- 拆分 `index.vue` 巨石组件 (`6fef4e2`)
- 拆分 `InsightSettingsPanel` 巨石组件为 9 个子组件 (`f6dd00f`)
- 引入接口抽象 `IFuturesDiscount*` + 类型标注补全（`futures-discount`）(`f0ca785`)
- Router Override 自动化 + crawlers ruff 修复 (`39afb68`)

**数据格式 / 可视化**
- 修复 6 处 Vue 模板 `any` 类型（`user-dialog.vue`、`vite.config.ts`、`user/index.vue` 等）(`d67bf2f`/`a1308fa`)
- 颜色简约化（insight 对齐 macro-analysis 风格）(`df00f56`)
- 牛肉进口 K 线图展开弹窗 ECharts 初始化错误修复 (`df5f28a`)
- `BeefImportKlineChart.vue` `detailsDialogVisible` undefined 错误修复 + 修复爬虫 process API 500 错误 + 修复双 `/v1/v1/` + 动态加载数据源 (`7fbba6c`)
- 牛肉进口 K 线图图表未初始化问题修复 (`621dd2e`)

**Insight 工作流**
- historyWindow 前端过滤 + onActivated 持久化 + 诊断数据修复 (`d1891e4`)
- 月份与 timeline 对齐修复 historyWindow 不生效 + `MultiModelDiagnosticsSummary` 补充 `lb_pvalue`/`sample_size` 类型 (`433ef30`)
- dataZoom 初始窗口硬编码修复 — historyWindow 设置生效 (`6d2f21f`)
- 训练全部模型 + 推荐卡指标补全 + 诊断 tab 重设计 (`44ad1f6`)
- 修复多模型诊断概览中部分模型指标缺失的问题 (`9023937`)
- 修复 ARIMA 模型显示和 historyWindow 参数 (`a30ecdf`)
- 修复诊断图表可见性和回退逻辑 (`f377e45`)
- afterRestore smart merge 拒绝覆盖训练结果 → historyWindow 等参数变更后图表仍显示旧数据修复 (`e406ebe`)
- `store.historyWindow` 未从后端 `insightControls/runtimeConfig` 同步导致图表始终按默认 18 期显示修复 (`f1acc16`)
- market insight user states 修复 (`9473808`)
- Market insight cache sync after training 修复 (`aed64ec`)
- Market insight monthly history window handling 修复 (`e5bb8bc`)
- 多模型诊断概览默认 `model_mode` 配置更新 (`ec39129`)

**宏观分析重构**
- `useBeefSetArbitrage` reactivity 和循环优化（修复加载慢）(`3c619fa`)
- BeefSetArbitrageChart 图表/表格切换 + 展开按钮样式对齐 (`da101a1`)

**因子分析**
- `factor_engine` RANK → MultiIndex 用 `.values` 提取
- 因子目录 ↔ Monaco 编辑器互通（`useFactorEditBridge` 模块单例）
- 因子分析菜单 v2.1（4 步主线 + 17 模式）

**后端**
- 视图层类型修正 + 量化 Logic 增强 (`9961157`)
- 修复 Supabase auth token lock contention — 顺序拉取用户信息和权限 (`9aa093e`)
- 修复双 `/v1/v1/` + 动态加载牛肉进口 K 线图数据源 (`7fbba6c`)

**CI / Pre-commit**
- Pre-commit pytest hook 调整（`-x -q` 快速失败 + 描述更新）(`bef263c`)
- 修复 pytest hook 配置 (`834d59a`)

**风格 / 工程化**
- `ruff check --fix` + `format` 自动修复 36 个 Python 文件 (`e1e8a63`)
- `ruff` 自动修复多个 Python 文件 (`48227f2`/`52cb6a2`)
- `lint-staged` auto-fix on `CmePriceIndexChart.vue` (`b1584e1`)
- ESLint + Prettier auto-fix across project (`b3e74ea`)
- Build：抑制 sass `if-function` deprecation warning (`b41eee9`)
- 全代码库 Emoji 替换为纯文本（Windows 控制台 GBK 编码报错修复）(`84ff5ad`)
- `commitlint` 提交信息规范化

### Fixed

**Insight**
- Insight 训练 500 错误 — `chart_builder` 适配新格式 `forecast_timeline_rows` + diagnostics SVD 不收敛防护 (`493d1bd`)
- data leakage P0-P3 + chart rendering fixes + diagnostics (`980c21e`)
- 修复 5 个 insight 菜单问题（P0-P3）(`011dc75`)
- 上线前审查修复 2 个 insight 问题 (`2ffe42f`)
- 修复 3 个 insight 不合理问题 (`c9ca069`)
- `CountryModelConfigPopover` `vue-tsc` 类型收窄 (`0010289`)
- `MarketInsightRuntimeConfig` interface 补充缺失 `available_` 选项 (`7263fa6`)
- `useMooketTab.types.ts` date range and query params 类型错误 (`4ba213f`)
- `useInsightCharts.ts` seasonal decomposition 类型错误 (`cadd628`)
- `InsightSettingsPanel` 类型错误 (`b027018`)
- `MenuProcessor` initialization error in `beforeEach.ts` (`ed788b9`)
- `model_params`/`progress_callback` 3 层透传 + ruff 导入恢复 (`942f44a`)
- `bias_correction` O(n²) → O(n) + CV maxiter 500 → 200 (`2719e29`)
- CV 评估内移除 `history_window` 避免双重裁剪 (`7bcbc3c`)
- `freq='ME'` → `'M'`（pandas 1.x 兼容，修复 Invalid frequency 错误）(`cc7c7c5`)

**爬虫**
- 资讯爬虫微信文章爬取失败 + 网页文章代理问题 (`84a1ee9`)
- 宏观爬虫启动慢 + 日志空白 + `page_size` 不生效 (`c8888ed`)
- 牧集宏观数据认证错误处理 (`e138968`)
- 爬虫按钮点击后立即回弹到「立即爬取」问题 (`582c8e7`)
- 牛小号爬虫日志推送 + 停止信号响应修复 (`4c80484`)
- 牛小号 `max_pages`（页数）→ `max_records`（条数），去掉上限 (`fa3663b`)
- `article-crawler` API 路径更正为 `/api/v1/crawler/process` (`a24f768`)
- `BASE_URL` in `beef-cattle.ts` 包含 `/v1` 前缀 (`6ecd3c7`)
- API base URLs 包含 `/v1` 前缀（crawler endpoints）(`44655fe`)
- 爬虫 `logger.exception` → `logger.debug` 抑制错误日志污染 (`b23ead0`)

**宏观分析**
- `latestSpread` / `avgSpread` 计算逻辑修复 (`645c904`)
- `sharedFilteredRecords is not iterable` 错误 (`482001e`)
- 严格过滤 `product_category` 为「牛产品」(`5ddfbf8`)
- 移除 `distinct product_name` 合并，仅保留牛肉部位 (`2b00dda`)
- 循环结构 → JSON 错误（`BeefSetArbitrageChart`）(`d6374c2`)
- `spreadQuantile` undefined 错误 + 类型问题 (`4946fbb`)
- `useBeefSetArbitrage` undefined 属性修复 (`5ed3289`/`c3f3de3`)
- `useBeefSetArbitrage` 类型错误 (`662ef41`)

**市场数据**
- 修复 `AttributeError Can only use .dt accessor with datetimelike values` in factor analysis (`5df0b32`)
- 修复 `Invalid frequency ME` error（pandas 2.0 兼容）(`0d0cbcd`)
- 补齐 `market-data` 高级筛选生效链路 (`72aef2e`)
- 统一日期范围筛选逻辑 + 查询性能优化 (`7cc6867`)
- 修复宏观日期范围覆盖全月 (`113f59e`)

**测试**
- 修复 11 个 pytest 预存失败 (`47aa31b`)
- 测试文件类型错误修复 (`ae55954`)

**前端构建 / 类型**
- 移除 `@ts-nocheck` 并修复 vue 文件解析错误 (`02a37bf`)
- `role-permission-dialog.vue` 未使用变量警告修复 (`176fc3e`)
- `useBeefImportKline.ts` / `market-price.ts` 类型错误修复 (`dbfd2dd`)
- 缺少的 `MooketMacroTab.vue` 组件补充 (`45ceeac`)

**杂项**
- 修复未跟踪临时文件 (`d776747`)

### Removed

- 移除主 chunk 79KB — `lucide` / `crypto-js` 静态依赖 (`74ddaea`)
- 移除 `InsightSettingsPanel` `@ts-nocheck` + 未使用 import (`a80512f`)
- 移除 Top-Down 预测（仅保留 Bottom-Up）(`2b89aa8`)
- 移除数据源配置面板（`SourceSection` + `FeatureColumnTreeSelect`）(`57319f7`)
- 移除 `package-lock.json`（项目已统一使用 pnpm，3.0.1 之前已处理）
- 移除 `client.py`（`EasyXTClient` 作为 `EasyXT` 别名在 `api.py` 底部，89 行冗余消除）

### Security

- **Edge Function `verify_jwt=false` 修复**（`quality-full-audit-2025-07-10.md` 提及，本批 commit 范围已部分处理）
- 硬编码 `service_role` key 修复（同上）
- 修复 Supabase auth token lock contention — 顺序拉取用户信息和权限，避免 token 死锁 (`9aa093e`)

### Performance

- 主 chunk -79KB (`74ddaea`)
- `useBeefSetArbitrage` reactivity + 循环优化（加载慢）(`3c619fa`)
- `bias_correction` O(n²) → O(n) + CV maxiter 500 → 200 (`2719e29`)

### Documentation

- 架构评审设计文档（2026-07-03）(`3f1bacf`)
- `docs/troubleshooting.md`（本次新增）
- README 安装步骤 3 处致命错误修正（本次）
- CHANGELOG 8 个月冻结恢复（本次）

---

## [3.0.1] - 2025-06-15

### Security
- Fixed CryptoJS AES ECB mode → CBC with Pkcs7 padding (art-screen-lock)
- Rotated weak VITE_LOCK_ENCRYPT_KEY to 256-bit key
- Added Redis password protection for development environment
- Changed Docker backend workers from 4→1 (in-memory rate limiter consistency)

### Fixed
- Backend .env loading: now loads `backend/.env` before project root `.env`
- Version consistency: unified to 3.0.1 across package.json, .env, VERSION file and Git tag
- Removed duplicate composable files (6 files in factor/composables/)
- Removed 16 empty DDD test stubs (all `pass` only)
- Removed package-lock.json (project uses pnpm)
- Cleaned up orphan root files (api_healthcheck.py, backtest-page.png, inventory.db)
- Removed duplicate market_insight.db from backend/database/data/
- Removed misplaced 库存管理.db from backend/services/

### Added
- VERSION file as single source of truth
- CHANGELOG.md for version history tracking
- .npmrc with package-manager=pnpm directive

---

## [1.0.0] - Earlier versions
- Initial platform release
- Multi-factor quantitative analysis
- Backtesting engine
- AI classifier integration
- Real-time market data
- Supabase auth integration
