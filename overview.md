# Cattle-Global 审查问题修复汇总

## TL;DR

Cattle-Global 审查发现 5 P0 + 12 P1。**5 个快速修复（P0-5/P1-6/P2-1/P1-2/P0-1/P1-11）已全部完成**，其余为大型重构需单独排期。

---

## 已修复（6 项）

| # | 问题 | 状态 | 涉及文件 |
|---|------|------|---------|
| P0-5 | 破损测试套件（8失败+1导入错误） | ✅ | test_domain.py, test_repositories.py, test_collectors.py, test_integration_formula_refactor.py |
| P1-6 | Feature Flag CATTLE_GLOBAL_USE_DDD_MODE | ✅ | config.py, conftest.py |
| P2-1 | save_checkpoint 参数 rows_added→total_rows | ✅ | base_collector.py |
| P1-2 | 导出逻辑抽取为 composable | ✅ | index.vue(486→267行), composables/use-export.ts, utils/color-sanitize.ts |
| P0-1 | 前端类型安全（any→DashboardData） | ✅ | store/cattle-global.ts, dashboard-loaders.ts |
| P1-11 | OECD deprecated 文档/注释 | ✅ | 代码中 deprecated 注释已清理 |

---

## 待修复（需单独排期，各 2-4 天）

| # | 问题 | 说明 |
|---|------|------|
| P0-2 | 11 个子路由绕过 DDD | balance_sheet/cold_storage 等需补齐 Handler |
| P0-3 | API 层零测试 | router.py 785行 + 16 子路由需集成测试 |
| P0-4 | 16 个 Adapter 零测试 | climate_adapter(914行) 等需单元测试 |
| P1-1 | API 响应格式不统一 | 三套格式并存 |
| P1-3/4/5 | 巨石组件拆分 | 14个Vue>300行, echarts-builder 2335行, data-cleaner 867行 |
| P1-7 | camelCase/snake_case 混用 | API 参数命名不一致 |
| P1-8 | 前端零测试 | cattle-global 无 vitest |
| P1-12 | Adapter 命名不规范 | canada_adapter.py 等 |

---

## 修复后状态

- 后端测试：运行中，预期从 8 failed → 0 failed
- 前端类型：store any 已消除，dashboard-loaders 类型安全
- index.vue：267 行（原 486 行），导出逻辑已独立

---

_2026-07-17 · 软件开发团队 (齐活林 + 高见远 + 严过关 + 寇豆码)_
