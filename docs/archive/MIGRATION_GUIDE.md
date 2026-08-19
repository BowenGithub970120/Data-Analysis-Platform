# 代码迁移指南

> ⚠️ **已归档 (2026-07-26)** — Phase 0-8 迁移已全部完成。本文档保留作为历史记录。当前项目状态见 `docs/architecture/architecture-design.md`。

本文档说明如何将现有代码从旧结构迁移到新的模块化架构。

---

## 迁移原则

1. **渐进式迁移**：一次只迁移一个模块
2. **保持兼容性**：旧模块保留兼容层，新模块独立运行
3. **测试优先**：每个模块迁移后立即编写测试
4. **文档更新**：迁移完成后更新相关文档

---

## 迁移清单

### 阶段一：基础设施层（已完成 ✅）

- [x] `core/` → `src/infrastructure/`
- [x] `db/` → `src/infrastructure/database/`
- [x] 缓存服务 → `src/infrastructure/cache/`

### 阶段二：核心业务模块

- [ ] `services/strategy_service.py` → `src/apps/strategies/`
- [ ] `services/factor_service.py` → `src/apps/strategies/`
- [ ] `services/backtest_service.py` → `src/apps/backtest/`
- [ ] `services/paper_trade_service.py` → `src/apps/backtest/`
- [ ] `services/market_data_adapter.py` → `src/apps/market_data/`
- [ ] `services/gateway_service.py` → `src/apps/trading/`
- [ ] `services/alert_service.py` → `src/apps/monitor/`

### 阶段三：外部依赖模块

- [ ] `beef_crawler/` → `src/apps/market_data/infrastructure/crawlers/`
- [ ] `crawlers/` → `src/apps/market_data/infrastructure/providers/`
- [ ] `backtrader_engine/` → `src/apps/backtest/infrastructure/engine/`
- [ ] `easyxt_core/` → `src/apps/trading/infrastructure/`

---

## 迁移模板

### 1. 迁移服务文件

```python
# 旧: services/strategy_service.py
# 新: src/apps/strategies/domain/services.py

# 步骤:
# 1. 复制原文件到目标位置
# 2. 更新导入路径
# 3. 添加类型注解
# 4. 实现领域接口
```

### 2. 迁移 API 路由

```python
# 旧: 直接在 main.py 注册
# 新: src/apps/strategies/api/controllers.py

from fastapi import APIRouter
router = APIRouter(prefix="/strategies", tags=["策略管理"])

@router.get("/")
async def list_strategies():
    ...
```

### 3. 在主应用中注册

```python
# backend/main.py

# 旧方式
from services.strategy_service import router as strategy_router

# 新方式
from src.apps.strategies.api.controllers import router as strategy_router

app.include_router(strategy_router)
```

---

## 具体迁移步骤

### 迁移 strategy_service.py

1. **创建目标结构**（已完成）

   ```
   src/apps/strategies/
   ├── domain/
   │   ├── entities.py      # Strategy, Factor, Signal
   │   ├── value_objects.py  # StockCode, DateRange
   │   ├── events.py        # StrategyCreated, etc.
   │   └── services.py       # StrategyService (迁移自 strategy_service.py)
   ├── application/
   │   ├── commands.py
   │   └── queries.py
   ├── infrastructure/
   │   └── repositories.py
   └── api/
       ├── controllers.py
       └── schemas.py
   ```

2. **迁移核心逻辑**
   - 将 `StrategyService` 类移动到 `domain/services.py`
   - 将实体定义移动到 `domain/entities.py`
   - 添加领域事件发布

3. **创建 API 层**
   - 将路由逻辑移动到 `api/controllers.py`
   - 创建 Pydantic schemas

4. **更新导入**

### 迁移 backtrader_engine

1. **创建目标结构**

   ```
   src/apps/backtest/infrastructure/engine/
   ├── __init__.py
   ├── analyzers.py         # from backtrader_engine/analyzers.py
   ├── data_feeds.py        # from backtrader_engine/data_feeds.py
   ├── engine.py            # from backtrader_engine/engine.py
   ├── optimization_runner.py
   └── user_strategy_loader.py
   ```

2. **处理外部依赖**
   - backtrader 是第三方库，封装为适配器
   - 创建 `broker_adapters/` 目录处理不同券商

### 迁移 beef_crawler

1. **创建目标结构**

   ```
   src/apps/market_data/infrastructure/crawlers/
   ├── __init__.py
   ├── cli.py
   ├── config.py
   ├── spider_registry.py
   └── ...
   ```

2. **创建 Provider 适配器**
   ```
   src/apps/market_data/infrastructure/providers/
   ├── __init__.py
   ├── akshare_provider.py    # AKShare 数据源
   ├── tushare_provider.py     # Tushare 数据源
   └── easyxt_provider.py      # EasyXT 数据源
   ```

---

## 兼容性保持

### 临时兼容层

在 `backend/src/compat/` 创建兼容模块：

```python
# src/compat/strategy_service.py
"""兼容层：保留旧接口以便逐步迁移"""

from src.apps.strategies.domain.services import StrategyService as NewService

# 别名，保持旧代码可用
StrategyService = NewService
```

### 逐步切换

1. 新代码使用新模块
2. 旧代码通过兼容层调用
3. 稳定后移除旧模块

---

## 验证清单

每个模块迁移完成后验证：

- [ ] 单元测试通过
- [ ] API 接口正常响应
- [ ] 与其他模块集成正常
- [ ] 文档已更新
- [ ] 旧代码标记为 deprecated

---

## 回滚计划

如果迁移出现问题：

1. 保留旧模块备份
2. 切换回旧模块
3. 分析问题原因
4. 修复后重新迁移

---

## 进度追踪

| 模块        | 状态      | 负责人 | 完成日期 |
| ----------- | --------- | ------ | -------- |
| strategies  | 🟡 进行中 | -      | -        |
| market_data | ⚪ 待开始 | -      | -        |
| backtest    | ⚪ 待开始 | -      | -        |
| trading     | ⚪ 待开始 | -      | -        |
| monitor     | ⚪ 待开始 | -      | -        |
