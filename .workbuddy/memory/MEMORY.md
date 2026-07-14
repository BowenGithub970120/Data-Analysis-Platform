# 长期记忆

## 项目架构
- Vue 3 + Pinia + Element Plus + Supabase | FastAPI(8002) + Flask(5000,爬虫)
- 后端分层 routers → modules/services → engine；DDD 5模块: backtest/market_data/trading/monitor/strategies
- 模块化单体: 87路由通过 router_registry 自动发现；APScheduler 统一调度
- API Gateway 1.1.0: JWT+IP限流+IAM；统一DB `database/data/unified.db`；21业务DB
- `backend/models/` = Pydantic DTO（API层），`backend/db/models/` = SQLAlchemy ORM（DB层）

## 用户偏好
- 中文沟通，简短直接；微创补丁，拒绝重复逻辑
- 先读代码再给方案；一次性多阶段执行
- 红涨绿跌，¥货币符号

## 设计系统
- **DESIGN.md**: 项目根目录的设计规范文档（awesome-design-md 9章节标准），AI编程代理可直接消费
- **颜色令牌**: tailwind.css :root 是唯一真相来源（CSS变量），SCSS变量 `$art-*` 桥接，Tailwind `@theme` 引用
- **语义文字色**: `--text-primary/secondary/muted/faint/inverse` 5级（自动亮/暗切换）
- **圆角系统**: `--radius-xs(4)/sm(6)/md(8)/lg(12)/xl(16)` 固定阶梯，禁止 calc() 公式
- **阴影系统**: `--shadow-xs/sm/md/lg/xl` 5级 + 暗色变体 + 亮色静态 fallback
- **样式分工**: Tailwind做布局/间距/尺寸，SCSS做动画/主题/Element Plus覆盖
- **涨跌色**: `--art-error`（红涨）& `--art-success`（绿跌），A股习惯
- **禁止硬编码色值**: 所有颜色必须通过设计令牌引用

## 工程铁律
- ruff: py310, line-length 120, 排除 library/ + alembic/versions/
- API 响应 `res.data || []` | DDD 路由前缀 `/api/v1/<domain>`
- article-sqlite.ts: `BASE='/api/v1'`，路径必须 `/beef/articles/...`（原 `/api/python` 已统一迁移）
- **API 路径铁律**: 所有 API 前缀统一在 `app.config.ts` 的 `API_PREFIX` 常量管理，禁止任何文件硬编码 `/api/python/` 旧路径
- 禁止 .ts 动态 import element-plus，一律静态 | Sass @use 子文件须自引依赖
- WebSocket: 后端必须回传匹配 subprotocol，`extract_ws_bearer_token` 在 `backend/core/auth.py`
- **FastAPI WebSocket 依赖铁律**: WebSocket 端点必须在独立 Router 中，禁止放在有 `dependencies=[Depends(get_current_user)]` 的 Router 里。`dependencies=[]` 无法覆盖路由级依赖中带 `request: Request` 参数的注入（FastAPI 已知行为），会导致 `HTTPBearer.__call__() missing request`
- 菜单排序: 顶层路由必须有 `meta.order`(1-10) | ECharts: init 前检查 DOM 尺寸+ResizeObserver
- 数据库迁移: 新增 ORM 列须有 `server_default`/`default` | Cache API 需 super_admin
- 布局 flex 链: `.layout-content`→`.page-content`→`.art-full-height`→`.art-table-card`→`.art-table`→`.art-table__body-wrapper`，每层 flex-col + flex:1 + min-height:0
- 禁止 `height:var(--art-full-height)` 替代 flex:1；禁止 grid 做容器高度分配
- Windows: `@patch.dict(os.environ,{},clear=True)` 会崩溃，用 monkeypatch | FTS5 contentless_delete 需 SQLite 3.43+
- Python 3.11+: `StrEnum` 已继承 `str`，禁止写 `class X(str, StrEnum)`，直接 `X = StrEnum` 即可
- Starlette `add_middleware`: 中间件 `__init__` 必须接受 `app` 首参，纯 ASGI `(scope, receive, send)` 签名
- authService: 必须直接 `import { supabase } from '@/plugins/supabase'`，禁止 barrel 间接导入
- Python 路径: `.env.local` 设 `PYTHON_PATH=C:/ML/.venv/Scripts/python.exe`

## 当前状态
- vue-tsc: 349 errors（strict:true后+43，原始306）| pytest: 6327✅ / 516 skipped | vitest: 1095✅
- 前端 any 类型: 744→129（↓83%）| 分支: develop | 版本: 3.0.1
- Phase 0-8 全部完成 ✅ | 量化分析菜单优化 Phase 1-3 全部完成 ✅ | 因子分析进阶 Phase A-C 全部完成 ✅
- 技术债全量修复完成: SQL注入参数化、硬编码凭证→env、Router→Service、异常细化、依赖清理 | vue-tsc 111→0 回归修复
- **因子分析平台重构完成** ✅: 5Tab→3Tab，删除EasyXT因子分析，双引擎(factor_engine+Alphalens)，新增正交化
- **因子分析进阶 Phase A(P0)+B(P1)+C(P2) 全部完成** ✅: 18项优化落地，RESEARCH_MODES 17个模式(含因子目录)

- **巨石组件拆分评审完成** ✅: 129/313文件超300行，7个P0(≥1000行+耦合5)已排优先级，3阶段路线图(22人天)，详见 deliverables/gstack/
- **质量全检完成** ✅: 综合评级D+，2 Critical安全漏洞(Edge Function verify_jwt=false + 硬编码service_role key)，pytest 49失败(EventBus MRO+因子路由)，ESLint 26k错误(99.6%可自动修)，前端覆盖率10.25%，详见 deliverables/gstack/quality-full-audit-2025-07-10.md
- **宏观重构 Phase 1+3 部分完成** ✅: SingleFactorPanel 723→531行, AdvancedPanel 913→251+3子组件, FactorEmptyState 6处替换, useErrorHandler+factor-utils.scss 创建

## Phase 7 前端深化 ✅
- 定时任务 UI: `src/views/monitor/job/` | 监控大屏: 暗色主题+CSS变量化
- Monaco: `fallbackMode` + textarea fallback | Lighthouse CI: `.lighthouserc.json` + workflow
- 响应式: 内联 @media → respond-below mixin | ECharts: DOM检测+ResizeObserver

## Phase 8 数据整合 ✅
- 异步引擎: `async_engine.py` PG/SQLite 双轨 | Alembic: 初始迁移 9ab62dacebdb(31表)
- 连接池: `db_init.py` + DatabaseRegistry(14库) | PG迁移: `migrate_to_pg.py`(ETL+验证+dry-run)
- TimescaleDB: `timescaledb_setup.py`(3 hypertable+压缩+保留策略) + docker-compose.yml
- 备份: `scripts/backup_sqlite.py`(SQLite .backup API+7天保留) | DB_SCHEMA.md 31表文档

## 架构决策
- Legacy→DDD 双轨制: 旧模块永久保留，新业务进 `backend/src/apps/<domain>/`
- Supabase Auth: `authService.ts` 唯一调用点 | 安全: 全量路由认证+P2加固+生产禁API文档
- 量化分析菜单: 3分组(研究/验证/交易) via `RouteMeta.group` + 侧边栏分隔线，不拆一级菜单
- EasyXT API: 前端统一用 `API_PREFIX.EASYXT`（`/api/v1/easyxt`），不再走 `/api/python/` 旧路径
- 数据源统一: 量化分析全菜单走 `DataAPI.fetch_ohlcv()`，支持 stock/futures/options
- DataAPI 降级链: `_build_chain()`+`_execute_chain()` 统一框架，`_DEFAULT_CHAIN=["easy_xt","xtquant","xqshare","akshare","tushare"]`，`prefer_source` 决定链起点
- 数据源导入统一: `easyxt_core/_compat.py` 公共模块，`AK`/`TS` 快捷引用，sector_data/money_flow/dragon_tiger/data_api 共享
- `_factor_utils.py` 走 DataAPI 降级链，不再直调 adapter 私有模块
- `client.py` 已删除：`EasyXTClient` = `EasyXT` 别名（在 api.py 底部），消除 89 行冗余子集代码
- **因子分析菜单 v2.1**: RESEARCH_STAGES(4步主线)+RESEARCH_MODES(stage/isExtension/isToolbar分层)；glass-card 统一 $fa-card-padding=16px；导出回测用 localStorage preset
- **glass-card 间距铁律**: 所有面板 padding 16px、容器 gap 16px、卡片间距 16px；factor-common.scss 的 $fa-card-padding 为唯一基准
- **统一因子管理**: `backend/factors/` 目录统一管理所有因子(builtin/alpha101/alpha191/custom)，`UnifiedFactorRegistry` 自动发现+按需加载+回退旧架构；Monaco 创建的因子写入 `custom/` + 注册到统一注册表
- **Alpha001-010 已迁入 alpha101/**: 10个独立.py文件(含元数据头+FactorBase子类)，统一注册表直接加载不再走alphalens_engine回退
- **因子目录 ↔ Monaco 编辑器互通** ✅: useFactorEditBridge(模块单例)桥接; GET /registry-source/{name}端点返回源码; 目录"编辑"按钮→打开抽屉→自动加载到Monaco+填充属性面板
- **DB迁移工具**: `backend/factors/migrate_db_factors.py` 支持 `--dry-run`，将 DB factor_definitions 导出到 custom/ 文件
- **因子目录浏览 UI**: RESEARCH_MODES 新增 `directory` 模式，FactorDirectoryPanel.vue 展示统一注册表统计+表格+筛选+分页
- **RBAC 权限铁律**（2026-07-09）: 后端 148 个写接口已挂 `@require_perm_async` 装饰器；`backend/core/permissions.py` 是入口；super_admin (r_super/super_admin/service_role) 直接放行；未注册权限码默认放行；perm_lint + CI 闸门强制新接口
- **RBAC 文件位置**:
  - 装饰器：`backend/core/permissions.py`
  - 同步脚本：`scripts/sync_perm_registry.py`
  - 批量接入：`scripts/batch_apply_perm.py`（AST 扫描 + 自动插入）
  - Lint 闸门：`scripts/perm_lint.py`（CI 用 `--strict`）
  - 前端组件：`src/components/AuthButton.vue`（无权限完全移除 DOM）
  - 用户 store：`src/stores/modules/user.ts`（登录后拉 buttonPermissions）
  - 角色 UI 3 个 dialog：`src/views/system/role/modules/`
  - SQL 迁移：`deliverables/perm_migration.sql`
  - CI：`.github/workflows/perm_lint.yml`
  - 文档：`docs/PERMISSIONS.md` + `docs/ROLE_MANAGEMENT_USER_GUIDE.md`
- **RBAC perm_key 命名**: `<domain>:<resource>:<action>`；method 默认 add/edit/delete；action 由路径关键词推导（publish/activate/run/...）
- **Insight 数据源双模式**: preset(SQLite 9 指标) / custom(Excel 上传)，FeatureColumnTreeSelect.vue 子组件(272行) 树形选择特征列；预置 3 组(进口/到港/装船) 选父自动全选子；selected_feature_columns 后端持久化到 config.json
- **FeatureColumnTreeSelect 动态树** ✅: 按 `ordered_fields_map` 递归构建，删除 3 个硬编码构建函数 ~120 行
- **特征列树共享构建器** ✅: `useFeatureColumnTree.ts` 统一导出 `buildInsightFeatureColumnTree()`，FactorAnalysisPanel(ElTreeSelect)/FeatureColumnTreeSelect(ElTree)/季节分解(ElTreeSelect) 三处共用；季节性下拉由 `ElSelect` 改为 `ElTreeSelect` 按 `source_name` 分组
- **Insight 预测模型审计修复 (2026-07-12)**: P3 router unreachable return删除；P1 models.py注释修正；P2 label_to_key改用注册器；P2 orchestrator 死字段(backtestRows/archiveRows/featurePool)删除；P2 failed_models注入get_last_failed_models()(此前始终为空) ；新增 registry.get_label_to_key_map()；未处理: market_sktime重叠(P0)、switchDisplayedModel残留(P1)、散落测试文件(P2)
- **Insight 层次调和 (2026-07-13)**: 三种算法(比例/OLS/MinT)，前端radio切换+校准后预测列+绿色校准线，诊断卡片调和统计；`forecast_reconciliation` 表落库；`ReconciliationResult` dataclass 用 `asdict()` JSON序列化；`bu_total is None` 跳过调和
- **Insight 合成国精简 (2026-07-13)**: Bottom-Up 9→7国，智利/玻利维亚归入 other_countries；`other_countries` 列由 `total_import - sum(6国)` 计算，天然包含小国数据
- **FastAPI WebSocket 依赖铁律 (2026-07-13)**: `dependencies=[]` 无法覆盖路由级带 `request: Request` 的依赖 → WebSocket 端点必须放在独立 Router 中；`market_insight_ws_router.py` 从主 router 拆出

## 核心模块
- factor_engine: 5子模块(86+8=94算子/AST沙箱)，RANK→MultiIndex 用.values提取
- 工作流 UX: async+Semaphore+SSE+日志+校验+模板 | 市场数据: 宽表→长表，6字典字段
- QuantDinger: 7路由/9表/35节点/AI Pipeline，Fernet加密密钥

## 监控运维
- 告警: alert_rules.yml + alertmanager.yml(飞书/企微) | 性能: locustfile.py(8类任务)
- 文档: DEPLOYMENT.md + OPS_RUNBOOK.md + PROJECT_BOARD.md | CD: deploy.yml + Dependabot

## 前端图表调试陷阱
- **ECharts dataZoom 默认滚动到 null 区域**: 数据正确传到 ECharts 但图表空白→检查 dataZoom `startValue`/`endValue`，可能默认滚到了全是 null 的区域；先去掉默认定位让图显示全量数据确认数据没问题，再恢复缩放
- **pandas DatetimeIndex 重复导致前端 null**: `set_index("date")` 产生重复索引→`seasonal_decompose` 对超量行分解→前端 Map 按日期去重时后面的 null 覆盖前面有效值→图表数据线全空；修复：`s = s[~s.index.duplicated(keep="last")]`
- **Vue3 `<script setup>` ref 绑定**: 模板 ref 只能绑定到组件内 `ref()` 变量，不能绑定 props 解构值。如果 ref 必须传递给外部模块，用 `onMounted` 中同步: `props.chartsModule.someRef.value = localRef.value`
- **`v-if` 切换后 `useChart()` isDestroyed 残留**: 组件销毁时 isDestroyed=true，重新挂载时可能不重置；在 `initChart` 开头检测 `chartRef.value && isDestroyed` → 重置为 false + dispose 孤儿实例

## pytest 踩坑
- pandas 1.x `include_groups` → 加 `**_kwargs` | pandas 2.x `freq="ME"` → 1.x `"M"`
- Windows patch.dict env>32767字符崩溃 | xtquant C扩展 headless segfault 直接 skip
- FastAPI Middleware dispatch catch HTTPException 不 re-raise，测试检查 status_code
