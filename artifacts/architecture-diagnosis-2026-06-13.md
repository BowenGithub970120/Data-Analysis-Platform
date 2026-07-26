# 架构诊断报告 — 2026-06-13

> **诊断范围**: 全项目（frontend + backend + infra）
> **诊断方法**: 目录树扫描 + 交叉对比 + 依赖分析
> **核心问题**: 技术不规范，结构混乱，文件位置不当

---

## 一、诊断总览

| 维度 | 评分 | 关键问题 |
|------|------|----------|
| 后端分层 | ⚠️ 6/10 | 双轨制 + 代码散落 + 超大文件 |
| 前端分层 | ✅ 7/10 | 跨层API调用 + Repository不一致 |
| 项目结构 | ❌ 4/10 | 目录边界模糊 + 多套配置 |
| 测试覆盖 | ⚠️ 6/10 | 8个DDD模块缺测试 |
| 安全 | ⚠️ 5/10 | 明文密钥 + env文件混乱 |

---

## 二、后端问题清单

### P0 - 阻塞级

| # | 问题 | 位置 | 影响 |
|---|------|------|------|
| 1 | **明文API密钥** | `backend/crawlers/config.json` | 安全漏洞：Baidu App ID + Secret 硬编码 |
| 2 | **嵌套重复目录** | `backend/backend/factors/` | 导入路径混乱，幽灵代码 |

### P1 - 架构级

| # | 问题 | 位置 | 影响 |
|---|------|------|------|
| 3 | **双轨制路由并存** | `routers/` vs `src/apps/` | BE与量化域仍在Legacy，DDD推进停滞 |
| 4 | **业务代码放在数据目录** | `database/computation/` (4文件, ~180KB) | 代码与数据混合，新人找不到 |
| 5 | **爬虫双目录** | `crawlers/` + `beef_crawler/` | 两个爬虫系统，无统一入口 |
| 6 | **超大文件** | `services/factor_service.py` (87KB), `crawlers/mooket_crawler.py` (93KB) | 不可维护 |
| 7 | **策略三目录** | `backtrader_engine/strategies/`, `easyxt_strategies/`, `src/apps/strategies/` | 职责不清 |

### P2 - 质量级

| # | 问题 | 位置 | 影响 |
|---|------|------|------|
| 8 | **缺失 __init__.py** | `backend/utils/`, `backend/src/apps/crawler/` | 潜在导入失败 |
| 9 | **异常文件** | `backend/test_cifer_aquatic.py`, `backend/*.png` | 垃圾文件 |
| 10 | **空壳目录** | `backend/crawlers/routes/` (25字节) | 死代码 |
| 11 | **Python依赖分散** | 3个requirements文件 + pyproject.toml无[project] | 版本冲突风险 |
| 12 | **两套 .env** | 根目录 + backend/ 各一套 | 配置混乱 |

---

## 三、前端问题清单

### P1 - 架构级

| # | 问题 | 位置 | 影响 |
|---|------|------|------|
| 1 | **Views直接调用API** | ~90+处 `import ... from '@/api/...'` | 绕过Store/Repository，数据流不可控 |
| 2 | **Repository使用不一致** | 仅CRM/量化部分使用Repository | 同一项目两种数据访问模式 |

### P2 - 质量级

| # | 问题 | 位置 | 影响 |
|---|------|------|------|
| 3 | **工具函数位置错误** | `views/quant-analysis/quant-common.ts` | 应放在 `utils/quant/` |
| 4 | **Store与Logic边界模糊** | 部分Store含有大量业务逻辑 | 违反thin-wrapper原则 |

---

## 四、项目级问题

| # | 问题 | 现状 | 建议 |
|---|------|------|------|
| 1 | `scripts/` vs `tools/` 边界模糊 | 迁移脚本两边都有 | 合并按功能分类 |
| 2 | Dockerfiles平铺根目录 | 4个Dockerfile | 移入 `docker/` |
| 3 | `config/realtime_config.json` | 空对象 `{}` | 删除或填充 |
| 4 | `database/` 命名误导 | 既有数据又有代码 | 重命名为 `datastore/` 或纯数据 |

---

## 五、技术债务量化

| 类别 | 数量 | 估算工时 |
|------|------|----------|
| P0 安全/阻塞 | 2项 | 4h |
| P1 架构 | 10项 | 80-120h |
| P2 质量 | 12项 | 40-60h |
| **合计** | **24项** | **~160h (4周)** |

---

## 六、与上一轮审计对比

上一轮审计(2026-05-21)主要用于质量门禁(pytest/ruff)，当前诊断聚焦**结构性问题**：
- 上一轮已修复: pytest 35失败, ruff 126错误 ✅
- 本轮新发现: 代码散落、目录混乱、安全漏洞 (上轮未覆盖)
