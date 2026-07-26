# 长期记忆

## 项目架构
- Vue 3 + Pinia + Element Plus + Supabase | FastAPI(8002) + Flask(5000,爬虫)
- 后端分层 routers → modules/services → engine；DDD 5模块: backtest/market_data/trading/monitor/strategies
- 模块化单体: 87路由通过 router_registry 自动发现；APScheduler 统一调度
- API Gateway 1.1.0: JWT+IP限流+IAM；统一DB `database/data/unified.db`；21业务DB
- `backend/models/` = Pydantic DTO（API层），`backend/db/models/` = SQLAlchemy ORM（DB层）
- Legacy→DDD 双轨制: 旧模块永久保留，新业务进 `backend/src/apps/<domain>/`
- **shipping_freight 模块**: 独立DB `database/data/shipping_freight.db`，路由 `/api/v1/shipping`，前端 `src/views/market-analysis/shipping/`，菜单: 行情分析>海运运价(order:9)。采集器: CICFI(周四)/XSI-C(每日)/FBX(每日)，3级降级策略。7国→中国运价看板(KPI卡片+趋势图+排行表)

## 用户偏好
- 中文沟通，简短直接；微创补丁，拒绝重复逻辑；先读代码再给方案；一次性多阶段执行
- 红涨绿跌，¥货币符号 | Python 路径: `.env.local` 设 `PYTHON_PATH=C:/ML/.venv/Scripts/python.exe`

## 设计系统
- **DESIGN.md**: 根目录设计规范（9章节），AI代理可直接消费
- **颜色令牌**: tailwind.css :root 唯一真相来源，SCSS `$art-*` 桥接，Tailwind `@theme` 引用
- 语义文字色5级 | 圆角 `--radius-xs/sm/md/lg/xl` | 阴影5级+暗色变体 | 涨跌色: `--art-error`(红涨)/`--art-success`(绿跌)
- 样式分工: Tailwind布局/间距/尺寸，SCSS动画/主题/EP覆盖 | 禁止硬编码色值

## 工程铁律
- ruff: py310, line-length 120, 排除 library/ + alembic/versions/ | API 响应 `res.data || []` | DDD 路由前缀 `/api/v1/<domain>`
- **API 路径铁律**: 所有前缀统一在 `app.config.ts` 的 `API_PREFIX` 管理，禁止硬编码 `/api/python/` 旧路径
- 禁止 .ts 动态 import element-plus | Sass @use 子文件须自引依赖 | authService 必须直接 import supabase
- **WebSocket 铁律**: 端点必须在独立 Router 中（无路由级带 request 的依赖），后端须回传匹配 subprotocol
- 菜单排序: 顶层路由必须有 `meta.order`(1-10) | ECharts: init 前检查 DOM 尺寸+ResizeObserver
- DB迁移: 新增 ORM 列须有 `server_default`/`default` | 布局 flex 链每层 flex-col+flex:1+min-height:0
- Windows: `@patch.dict(os.environ,{},clear=True)` 崩溃用 monkeypatch | Python 3.11+ `StrEnum` 直接用不再继承 str
- Starlette middleware `__init__` 必须接受 `app` 首参 | Cache API 需 super_admin

## RBAC 权限铁律（2026-07-09）
- 后端 148 写接口挂 `@require_perm_async`；`backend/core/permissions.py` 入口；super_admin 直接放行；未注册权限码默认放行
- perm_key: `<domain>:<resource>:<action>` | CI闸门: `scripts/perm_lint.py --strict`
- 前端: `AuthButton.vue`(无权限移除DOM) + `user.ts` store 拉取 buttonPermissions
- 文档: `docs/PERMISSIONS.md` + `docs/ROLE_MANAGEMENT_USER_GUIDE.md`

### 按钮权限自动发现（方案C，2026-07-22）
- **authMark 为页面级标识**：路由 `meta.authMark: 'iam:role'`（非按钮级）
- **默认按钮集**：add/edit/delete/export 自动生成
- **特殊按钮**：路由 `meta.authActions: ['assign_menu', ...]` 声明；排除默认用 `authExcludeActions`
- **AuthButton action 模式**：`<AuthButton action="add" />` 自动从 `useRoute().meta.authMark` 拼接完整权限码
- **向后兼容**：`perm="iam:role:add"` / `v-auth="'iam:role:add'"` 全路径写法继续有效
- **新增页面**：只需在路由加 `authMark`，按钮权限自动生成，无需手动改 button-permissions.ts

## 数据源与因子分析
- DataAPI 降级链: `_build_chain()`+`_execute_chain()`，`_DEFAULT_CHAIN=["easy_xt","xtquant","xqshare","akshare","tushare"]`
- 统一因子管理: `backend/factors/` (builtin/alpha101/alpha191/custom)，`UnifiedFactorRegistry` 自动发现+按需加载
- 因子目录↔Monaco互通: useFactorEditBridge + GET /registry-source/{name}
- 因子分析菜单 v2.1: RESEARCH_STAGES(4步)+RESEARCH_MODES(分层)；glass-card $fa-card-padding=16px 唯一基准

## Insight 模块
- 数据源双模式: preset(SQLite) / custom(Excel) | 特征列树共享: `useFeatureColumnTree.ts`
- 预测模型审计修复(07-12): 死字段删除、failed_models注入、registry.get_label_to_key_map()
- 层次调和(07-13): 比例/OLS/MinT三算法，`forecast_reconciliation`表落库
- 合成国精简(07-13): Bottom-Up 9→7国，智利/玻利维亚归入 other_countries
- WebSocket铁律(07-13): `market_insight_ws_router.py` 从主 router 拆出

## Cattle-Global 模块
- 前端: `src/views/market-analysis/cattle-global/` ~100+ Vue文件，多国Dashboard(Brazil/Argentina/Australia/USA/Global/Climate/Pasture)
- 后端: `backend/src/apps/crawler/cattle_global/` DDD结构 + 多DB
- API: `src/api/market/cattle-global.ts` | Store: `src/store/modules/cattle-global.ts` | Types: `src/types/cattle-global.ts`
- 既有审计报告: `cattle-global-端到端审计报告.md`、`cattle-global-图表审计报告.md`

### 数据资产盘点（2026-07-20 实测，已落库 `data/cattle_global/`）
- **SECEX 贸易(牛肉产业链-贸易环)**: `cattle_brazil.db.secex_trade` — 34个NCM8位×2flow，按hs6聚合。非全量SECEX，仅牛肉产业链(活牛/牛肉/杂碎/制品/生皮)
- **牛产业链上游/下游(远比SECEX丰富，已落库)**:
  - `cattle_brazil.db`: cepea_precos(CEPEA价格:活牛/牛肉/饲料), ibge_slaughter_*(IBGE屠宰月/州), ipea_abate12_*(IPEA屠宰细分), b3_bgi_futures(B3活牛期货)
  - `cattle_usa.db`(47表): usda_cattle_inventory/cows/heifers/steers/feeding(存栏/母牛/后备/阉牛/育肥), usda_cattle_slaughter/usda_slaughter_*(屠宰), nass_cold_storage(冷库), usda_livestock_prices/wholesale_prices(价格), usda_dairy_*(乳制品), mars_*(欧盟气象:boxbeef/feeder/feedlot), ers_feed_grains/ers_livestock_outlook(饲料谷物/畜牧展望), nass_cattle_inventory/cold_storage(NASS普查), grain_futures隐含于climate
  - `cattle_fao.db`(7表): fao_production_crops_livestock_*(FAO全球生产:作物+畜牧), fao_prices(FAO价格)
- **天气气候字段(用户重点关注，已落库 `cattle_climate.db` 39表)**:
  - 牧场天气: pasture_weather_daily/monthly/125(日/月/0.125°网格)
  - 植被指数: pasture_ndvi / gee_ndvi(牧场健康)
  - 干旱: pasture_spei(SPEI标准化降水蒸散), pasture_pdsi/us_pdsi_state(Palmer), pasture_drought_index, us_drought_monitor(美国干旱监测)
  - 水文: grace_tws(GRACE陆地水储量)
  - 牧场条件: nass_pasture_condition, nass_crop_progress(玉米/大豆进度=饲料)
  - 气候遥相关指数: nino34_bom/nino_sst/oni(ENSO), pdo, iod(印度洋偶极), amo, nao, soi, mei, mjo, qbo, ao_aao, ea_wr, tna_tsa, tni, roni, whwp, atl_sst, pac_warmpool, teleconn
  - 温度: nasa_gistemp | 对流: olr/omi_daily
- **采集器/适配器**: `infrastructure/adapters/` 含 40+ 数据源(py:气候climate/pasture_*/us_drought/grace/gee_ndvi/mars/usda_psd/wasde/nass_*/ers_*/cftc_cot/grain_futures/cepea/comtrade/eurostat_*/各国牛业)
- 注: SECEX仅是"贸易出口"一环；上下游(养殖/屠宰/存栏/价格/饲料/期货)+气候(NDVI/SPEI/PDSI/干旱/遥相关)数据已全部落库，规模远大于SECEX。前端Climate/Pasture Dashboard已存在，其余牛业表多在后端的DB层(待确认前端集成度)

## 阿根廷 MAG 数据（2026-07-25 补齐）
- **DB**: `data/cattle_global/cattle_argentina.db` | **总行数**: ~420K | **28表**
- **MAG 11表** (Mercado Agroganadero, `mag_%`): 6表完整(2022-2026), 5表部分
  - ✅ 完整: `mag_analitico_precios`(346K), `mag_precios_ruca`(24K), `mag_precios_categoria`(21K), `mag_entrada_provincia`(9.5K), `mag_movimientos`(4K)
  - ⚠️ 部分: `mag_arrendamientos`/`mag_igmag`/`mag_totales_cabezas`/`mag_entrada_consignatario` 含Totales汇总行(已保留); `mag_novillitos_401` 2023-12-18才上线
  - ❌ **已知限制: `mag_resumen_precios`(4.8K) 全是当天数据** — MAG端点 `haciinfo000225` 不支持按日期回溯，仅返回当日数据。历史数据无法获取，非脚本bug。
- **MAGYP 6表** (`magyp_%`): 从 `Data-analysis (1)` 备份恢复 1,002行
- **IPCVA 6表** (`ipcva_%`): 完好
- **采集脚本**: `scripts/collect_mag_full.py` v3 (断点续传+容错) | Adapter: `backend/.../adapters/argentina_mag.py`

## 巴西SECEX数据采集
- 2026-07-18: 修复API 403 (commit 35134f5, 8ee2b14) — 改用POST /general新版格式, 10s间隔
- 2026-07-19: 分批采集进行中 — 2018(14388)/2019(10989)/2020(4279)完成, 2021跑中(task rdGsCA), 剩余2022-2025

## 当前状态
- vue-tsc: 349 errors | pytest: 6327✅/516skipped | vitest: 1095✅ | 前端any: 744→129(↓83%)
- 分支: develop | 版本: 3.0.1 | Phase 0-8+因子分析+宏观重构 全部完成 ✅
- 巨石组件拆分: 129/313文件超300行，7个P0已排优先级
- 质量评级D+，2 Critical安全漏洞已识别

## 前端调试陷阱
- ECharts dataZoom 默认滚到 null 区域 → 先去掉默认定位确认数据
- pandas DatetimeIndex 重复 → 前端 Map 去重时 null 覆盖有效值 → `s[~s.index.duplicated(keep="last")]`
- Vue3 `<script setup>` ref 不能绑定 props 解构值 | `v-if` 切换后 useChart isDestroyed 残留需重置

## pytest 踩坑
- pandas 1.x `include_groups`→加 `**_kwargs` | pandas 2.x `freq="ME"`→1.x `"M"`
- Windows patch.dict env>32767字符崩溃 | xtquant C扩展 headless segfault 直接 skip
- FastAPI Middleware dispatch catch HTTPException 不 re-raise
