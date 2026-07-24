# QA Test Report — C1/D2/D4 修复验证

**测试工程师**: 严过关 (Edward)
**日期**: 2026-07-23
**轮次**: Round 1
**路由决策**: **Send To: Engineer (Alex)**

---

## 汇总

| 类别 | 状态 |
|------|------|
| 后端语法检查 | ✅ 全部通过 |
| 后端模块导入 | ✅ agridata_extra, trade_router, 主router全部导入成功 |
| D2 Agridata API | ✅ 端点返回200 + 正确格式 |
| D4 Trade API | ❌ Bug #1 — 500内部错误 |
| C1 CFTC COT | ❌ Bug #2 — 数据库缺少C1新增字段 |
| 前端类型检查 (vue-tsc) | ✅ C1/D2/D4相关文件零类型错误 |
| 组件集成 (chain-sections.ts) | ✅ D2/D4组件正确注册 |
| Import路径 | ✅ 全部正确 |
| API函数签名匹配 | ✅ 前端参数与后端端点参数一致 |

---

## Bug #1: trade_router.py 日期列名不匹配（严重）

- **文件**: `backend/src/apps/crawler/cattle_global/api/trade_router.py`
- **行号**: 第125、128、144行
- **问题**: 使用 `report_date` 但实际数据库列名是 `date`
- **影响**: `GET /api/v1/cattle-global/trade/data?table=*` 全部返回500

### 修复
将3处 `report_date` 替换为 `date`:
```python
# 第125行
where.append("date >= ?")    # 原: "report_date >= ?"
# 第128行  
where.append("date <= ?")    # 原: "report_date <= ?"
# 第144行
ORDER BY date ASC            # 原: ORDER BY report_date ASC
```

---

## Bug #2: climate_extra.py CFTC COT C1新增字段缺失（严重）

- **文件**: `backend/src/apps/crawler/cattle_global/api/climate_extra.py`
- **行号**: 第212-225行（SELECT查询）+ 第63-74行（DDL定义）
- **问题**: SELECT引用了7个C1新增字段，但 `cattle_usa.db` 中 `cftc_cot` 表没有这些列，DDL也没有定义
- **影响**: `GET /api/v1/cattle-global/climate/cftc-cot` 返回500
- **实际错误**: `sqlite3.OperationalError: no such column: managed_money_spread`

### 缺失字段
`managed_money_spread`, `open_interest`, `change_oi`, `conc_gross_le4_long`, `conc_gross_se4_short`, `report_type`, `source_report`

### 修复
1. 更新 `_TABLE_DEFS["cftc_cot"]` DDL，添加7个新列
2. 编写数据库迁移脚本，用 `ALTER TABLE cftc_cot ADD COLUMN ...` 给已有表添加列

---

## 通过的检查

| 检查项 | 结果 |
|--------|------|
| `agridata_extra.py` 语法/导入 | ✅ |
| `trade_router.py` 语法/导入 | ✅ |
| `router.py` 主路由导入（含新子路由） | ✅ |
| `GET /api/v1/cattle-global/agridata/dairy-prices` | ✅ `{success:true, data:{data:[], total:0}}` |
| `GET /api/v1/cattle-global/agridata/raw-milk-prices` | ✅ `{success:true, data:{data:[], total:0}}` |
| `vue-tsc --noEmit` C1/D2/D4相关 | ✅ 零错误 |
| `AgridataDairySection.vue` | ✅ 正确导入、正确API调用 |
| `GlobalTradeSection.vue` | ✅ 正确导入、正确API调用 |
| `CftcCotSection.vue` | ✅ 正确导入、正确props |
| `chain-sections.ts` 集成 | ✅ D2/D4组件正确注册 |
| `agridata-eu.ts` API封装 | ✅ 端点路径匹配 |
| `cattle-global.ts` API封装 | ✅ D2/D4端点路径匹配 |
| `agridata-eu.ts` 类型定义 | ✅ |
| `country.ts` 类型定义 | ✅ CountryTradeRecord/CftcCotPoint |
