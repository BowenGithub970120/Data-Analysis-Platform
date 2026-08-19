# ADR-017: 统一后端目录结构

**日期**: 2026-06-13 **状态**: 已接受（Accepted） **决定者**: 软件架构师

---

## 上下文

后端代码分散在多个不恰当的目录中，造成以下问题：

1. **`database/computation/`** — 业务计算逻辑（`inventory_data_computation.py` 95KB, `customer_data_computation.py` 29KB 等）放在 SQLite 数据文件旁，新开发者找不到
2. **`backend/backend/factors/`** — 嵌套重复目录，幽灵代码
3. **`scripts/` vs `tools/`** — 两个工具脚本目录边界模糊，迁移脚本两边都有
4. **两套 `.env` + 两套 `pyproject.toml`** — 根目录和 backend/ 各一套
5. **测试文件、PNG图片放在 backend/ 根目录** — 污染顶层空间
6. **4 个 Dockerfile 平铺根目录** — 根级噪音
7. **`crawlers/routes/`** — 25字节空壳目录

## 决策

采用以下标准化目录结构，分阶段执行：

### 目标结构

```
art-supabase-pro/
├── backend/
│   ├── main.py                    # 应用入口
│   ├── core/                      # 核心基础设施 (不变)
│   ├── db/                        # 数据库引擎 + ORM (不变)
│   ├── src/
│   │   ├── apps/                  # DDD 域应用 (不变，持续迁移入)
│   │   ├── infrastructure/       # 基础设施 (不变)
│   │   └── shared/               # 共享内核 (不变)
│   ├── services/                  # 业务服务层 (现状保留)
│   │   └── computation/          # [NEW] 从 database/computation/ 迁入
│   ├── crawlers/                  # [合并] crawlers/ + beef_crawler/
│   ├── quant/                     # [NEW] 量化引擎统一入口
│   │   ├── backtrader_engine/    # 从 backend/backtrader_engine/ 迁入
│   │   ├── easyxt_core/          # 从 backend/easyxt_core/ 迁入
│   │   └── strategies/           # 留空，逐步收敛策略
│   └── tests/                     # 单元测试
├── src/                           # 前端 (不变)
├── docker/                        # [集中] 所有 Dockerfile + compose
├── scripts/                       # [重构] 按功能分类
│   ├── dev/                      # 开发辅助
│   ├── migration/                # 数据迁移
│   ├── validation/               # 架构检查
│   └── deploy/                   # 部署
├── config/                        # 配置文件 (合并两套)
├── database/                      # [纯数据] 仅 SQLite .db 文件
├── tools/                         # [删除] 合并到 scripts/
├── .env                           # 唯一环境变量文件
└── pyproject.toml                 # 唯一 Python 项目定义
```

### 迁移策略

| 阶段    | 动作                                                      | 风险 | 工时 |
| ------- | --------------------------------------------------------- | ---- | ---- |
| Phase 1 | 清理垃圾 + 安全修复                                       | 极低 | 4h   |
| Phase 2 | `database/computation/` → `backend/services/computation/` | 低   | 4h   |
| Phase 3 | `tools/` → `scripts/` 合并                                | 低   | 2h   |
| Phase 4 | 量化引擎集中到 `backend/quant/`                           | 中   | 8h   |
| Phase 5 | Dockerfile 归类                                           | 极低 | 1h   |
| Phase 6 | env 文件统一                                              | 中   | 2h   |

## 后果

### 正面

- ✅ **单一真相源**：每种类型文件只有一个合法位置
- ✅ **新人友好**：按功能找代码，不需要了解历史包袱
- ✅ **量化域内聚**：backtrader/easyxt/strategies 统一入口
- ✅ **配置安全**：一套 env，一套 pyproject.toml

### 负面

- ⚠️ **import 路径变更**：迁移后需全局更新 import
- ⚠️ **重构风险**：quant/ 目录重组可能影响量化引擎
- ⚠️ **env 合并**：需确保生产/开发环境兼容

## 考虑的替代方案

1. **保持现状 + 仅修 P0**：
   - 优点：零风险
   - 缺点：技术债务持续累积，新人上手时间越来越长

2. **全量 DDD 化**（废弃 services/ 和 routers/）：
   - 优点：最终一致性
   - 缺点：风险极高，BE/Sktime 域迁移成本大

---

**状态更新 (2026-07-26)**: 本 ADR 已接受并大部分实施。当前实际目录结构与 ADR 提议的差异：

- ✅ `backend/src/apps/` — 19 个 DDD 模块已全部运行
- ✅ `backend/core/` — 核心基础设施（router_registry, config, auth 等）
- ✅ `backend/db/` — 数据库引擎 + ORM（SQLAlchemy 2.0 + Alembic）
- ✅ `docker/` — Dockerfile 已归类集中
- ✅ 单套 `.env` + `pyproject.toml` — 环境配置已统一
- ⚠️ `backend/services/` — Legacy 业务服务层仍保留（beef/sktime/shipping_freight 等永久保留域）
- ⚠️ `backend/routers/` — Legacy 路由层仍保留（双轨制共存）
- ⚠️ `backend/quant/` — 量化引擎目录与 ADR 提议的集中路径有偏差（实际分布在 backend/ 根级）
- ⚠️ `tools/` 和 `scripts/` — 尚未完全合并，部分工具脚本仍分散
- 总体评估：核心结构已按 ADR 实施，Legacy 域保留是设计决策（非偏差），量化引擎路径和 tools/ 合并为已知技术债
