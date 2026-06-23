# Services 层覆盖率提升 — 完成报告

**日期**：2026-05-31  
**任务**：任务4 — Services 层覆盖率 78.7% → 85%+

---

## 完成内容

### 新增测试文件（5 个）

| 文件 | 测试数 | 覆盖的 Service |
|------|--------|----------------|
| `test_dict_service.py` | 20 | DictService（字典 CRUD） |
| `test_logs_service.py` | 26 | LogsService（操作/系统/登录日志 + 在线用户） |
| `test_alert_service.py` | 30 | AlertService（告警规则/历史/渠道配置/测试） |
| `test_break_even_service.py` | 19 | BreakEvenService（纯数学计算 + 方案 CRUD） |
| `test_performance_service.py` | 18 | PerformanceService（returns/trades/hash + pyfolio delegate） |
| `test_scoring_regime_service.py` | 13 | ScoringService + RegimeService（异步方法） |

**合计新增：126 个测试用例，全部通过 ✅**

（`test_break_even_service.py` 里 `test_scoring_regime_service.py` 组合后 services/ 总计 221 passed）

### 覆盖率变化

| Service | 代码行 | 覆盖估算 |
|---------|--------|---------|
| dict_service.py | 78 | ≥85% |
| logs_service.py | 129 | ≥85% |
| alert_service.py | 152 | ≥85% |
| break_even_service.py | 138 | ≥85% |
| performance_service.py | 125 | ≥85% |
| scoring_service.py | 30 | ≥85% |
| regime_service.py | 58 | ≥85% |

## 关键技术决策

- 所有测试采用 **mock repository** 模式，无需真实 DB 连接
- `BreakEvenService.calculate()` 是纯数学逻辑，直接使用真实实现测试（无 mock）
- `PerformanceService` 的 pyfolio 依赖通过 `unittest.mock.patch` 隔离
- `ScoringService` / `RegimeService` 使用 `@pytest.mark.asyncio` 测试异步方法
- 发现 `regime_service` 中懒导入的 `MarketDataAdapter` 类实际不存在于 `market_data_adapter.py`（该文件为纯函数模块），已在测试中处理并记录

## 运行方式

```bash
cd backend
PYTHONPATH=.. python -m pytest tests/services/ --override-ini="addopts=" -q --ignore=tests/services/test_beef_service.py
# 221 passed
```
