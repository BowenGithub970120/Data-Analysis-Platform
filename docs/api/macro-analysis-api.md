# Macro Analysis API 文档

> 最后更新: 2026-07-25路由前缀: `/api/v1/macro-analysis` 认证: JWT (Bearer Token)

## 概述

宏观分析模块提供 CPI 预测功能，基于 SARIMAX 模型进行食品/非食品分类环比预测。支持数据源上传、运行时配置、训练预测、报告生成。

## 端点列表

| 方法 | 路径 | 说明 | 认证 | 权限 |
| --- | --- | --- | --- | --- |
| POST | /api/v1/macro-analysis/upload-source | 上传 Excel 数据源 | JWT | macro_analysis:api:upload |
| GET | /api/v1/macro-analysis/data-status | 检查数据加载状态 | JWT | - |
| GET | /api/v1/macro-analysis/cached-result | 获取缓存预测结果 | JWT | - |
| GET | /api/v1/macro-analysis/source-config | 获取数据源配置 | JWT | - |
| GET | /api/v1/macro-analysis/available-columns | 获取可用数据列 | JWT | - |
| GET | /api/v1/macro-analysis/runtime-config | 获取运行时配置 | JWT | - |
| POST | /api/v1/macro-analysis/runtime-config | 保存配置并执行预测 | JWT | macro_analysis:api:save |
| GET | /api/v1/macro-analysis/report | 生成预测报告 | JWT | - |
| GET | /api/v1/macro-analysis/download-template | 下载 Excel 数据模板 | JWT | - |

## 请求/响应示例

### POST /api/v1/macro-analysis/upload-source

上传 CPI 宏观数据 Excel 文件，持久化到磁盘和数据库。

**请求**: `multipart/form-data`

| 参数 | 类型 | 必填 | 说明                               |
| ---- | ---- | ---- | ---------------------------------- |
| file | file | 是   | Excel 文件 (.xlsx)，需符合模板格式 |

**响应**:

```json
{
  "data": {
    "uploaded_filename": "cpi_data_2026.xlsx",
    "status": "ok"
  },
  "error": null
}
```

**错误响应**:

```json
{
  "data": null,
  "error": "上传失败: 请确认Excel格式符合模板（第一行列名+数据，无额外注释行）"
}
```

---

### GET /api/v1/macro-analysis/data-status

检查数据是否已加载（前端刷新恢复状态）。优先从数据库读取，其次磁盘。

**响应**:

```json
{
  "data": {
    "has_data": true,
    "filename": "cpi_data_2026.xlsx",
    "has_cached_result": true
  },
  "error": null
}
```

---

### GET /api/v1/macro-analysis/cached-result

获取上一次缓存的预测结果（无需重新训练）。

**响应**:

```json
{
  "data": {
    "forecast": [
      {
        "date": "2026-01-31",
        "actual": 0.3,
        "fitted": 0.28,
        "forecast": 0.25,
        "lower": 0.2,
        "upper": 0.3,
        "food_ring": 0.1,
        "nonfood_ring": 0.05,
        "actual_direction": "up",
        "pred_direction": "up",
        "direction_correct": true
      }
    ],
    "cpi_yoy": [{"date": "2026-01-31", "yoy": 2.5}],
    "metrics": {
      "rmse": 0.15,
      "mae": 0.12,
      "mape": 8.5,
      "direction_accuracy": 0.85
    },
    "food_model_coefficients": [...],
    "nonfood_model_coefficients": [...],
    "direction_accuracy": 0.85,
    "valid_count": 12
  },
  "error": null
}
```

---

### GET /api/v1/macro-analysis/source-config

获取数据源配置信息。

**响应**:

```json
{
  "data": {
    "columns": [...],
    "data_shape": [120, 18]
  },
  "error": null
}
```

---

### GET /api/v1/macro-analysis/available-columns

获取可用数据列名列表。

**响应**:

```json
{
  "data": ["cpi_ring", "food_ring", "non_food_ring", "veg", "pork", "sow", "crb", "crude", "pmi"],
  "error": null
}
```

---

### GET /api/v1/macro-analysis/runtime-config

获取当前运行时配置（SARIMAX 参数、外生变量、预测步长等）。

**响应**:

```json
{
  "data": {
    "mode": "auto",
    "forecast_type": "monthly",
    "data_source_mode": "upload",
    "long_food_order": { "p": 1, "d": 1, "q": 1, "P": 0, "D": 0, "Q": 0, "s": 12 },
    "forecast_steps": 12,
    "adf_alpha": 0.05
  },
  "error": null
}
```

---

### POST /api/v1/macro-analysis/runtime-config

保存运行时配置并执行 SARIMAX 预测。

**请求体**:

```json
{
  "mode": "auto",
  "forecast_type": "monthly",
  "data_source_mode": "upload",
  "database_table": null,
  "long_food_order": { "p": 1, "d": 1, "q": 1, "P": 0, "D": 0, "Q": 0, "s": 12 },
  "long_food_seasonal": { "p": 0, "d": 0, "q": 0, "P": 1, "D": 0, "Q": 0, "s": 12 },
  "long_nonfood_order": { "p": 1, "d": 1, "q": 1, "P": 0, "D": 0, "Q": 0, "s": 12 },
  "long_nonfood_seasonal": { "p": 0, "d": 0, "q": 0, "P": 1, "D": 0, "Q": 0, "s": 12 },
  "short_food_order": { "p": 1, "d": 0, "q": 1, "P": 0, "D": 0, "Q": 0, "s": 0 },
  "short_food_seasonal": { "p": 0, "d": 0, "q": 0, "P": 0, "D": 0, "Q": 0, "s": 0 },
  "short_nonfood_order": { "p": 1, "d": 0, "q": 1, "P": 0, "D": 0, "Q": 0, "s": 0 },
  "short_nonfood_seasonal": { "p": 0, "d": 0, "q": 0, "P": 0, "D": 0, "Q": 0, "s": 0 },
  "long_food_exog": ["crb", "crude", "pmi"],
  "long_nonfood_exog": ["crb", "crude"],
  "short_food_exog": ["pork"],
  "short_nonfood_exog": [],
  "forecast_steps": 12,
  "adf_alpha": 0.05,
  "granger_maxlag": 6,
  "granger_alpha": 0.1,
  "food_weight": 30,
  "train_window_months": 60,
  "food_sub_mode": "standard"
}
```

**响应**: 返回完整预测报告，结构同 `GET /cached-result`。

---

### GET /api/v1/macro-analysis/report

使用默认配置执行预测并返回报告（快捷方式，无需配置）。

**响应**: 结构同 `POST /runtime-config`。

---

### GET /api/v1/macro-analysis/download-template

下载标准 Excel 数据模板。

**响应**: `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` 文件流。

**模板列说明**:

| 列名          | 必选 | 说明                  |
| ------------- | ---- | --------------------- |
| date          | 是   | 日期索引 (YYYY-MM-31) |
| cpi_ring      | 是   | CPI 环比              |
| food_ring     | 是   | 食品环比              |
| non_food_ring | 是   | 非食品环比            |
| veg           | 是   | 蔬菜价格              |
| pork          | 是   | 猪肉价格              |
| sow           | 是   | 能繁母猪              |
| crb           | 是   | CRB 商品指数          |
| crude         | 是   | 原油价格              |
| pmi           | 是   | PMI                   |
| food_weight   | 否   | 食品权重(%)           |
| pork_weight   | 否   | 猪肉权重              |
| ppi_consumer  | 否   | PPI 生活资料          |
| agri_input    | 否   | 农业生产资料          |
| m1            | 否   | M1 货币供应           |
| soi           | 否   | 豆粕价格              |
| coal          | 否   | 煤炭价格              |
| pig_grain     | 否   | 猪粮比                |
| bond10y       | 否   | 10年期国债            |

> 注: 春节因子 (spring_pre/dur/post) 由后端自动计算，无需在模板中提供。

## 错误处理

所有端点遵循统一错误格式：

```json
{
  "data": null,
  "error": "错误描述信息"
}
```

常见错误:

- `请先上传数据源` — 未上传 Excel 文件时调用预测接口
- `暂无缓存结果，请先执行预测` — 未执行过预测时调用缓存结果接口
- `上传失败` — Excel 格式不符合模板要求

## 架构说明

- **DDD 四层**: api → application → domain → infrastructure
- **单例引擎**: CPICpiForecast 引擎为进程级单例，避免多实例状态不一致
- **数据持久化**: 上传数据同时持久化到 SQLite 数据库和磁盘备份
- **缓存**: 预测结果缓存于 service 实例，可通过 `/cached-result` 获取
