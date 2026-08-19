# 调试陷阱 (TROUBLESHOOTING)

本文档汇总 ART 数据分析平台开发与运维过程中**反复出现**的高频调试陷阱。每条陷阱包含 **现象 / 根因 / 修复 / 预防** 四段式说明。

> 文档源：原知识仅存于 `.workbuddy/memory/MEMORY.md`（团队级长期记忆），本次统一进入正式文档体系。维护原则：每个 Bug 修复后若**预判会复发**或**已复发 2+ 次**，必须追加到本文件。

---

## 目录

- [前端图表陷阱（ECharts / Vue）](#前端图表陷阱echarts--vue)
  - 1. [ECharts dataZoom 默认滚动到 null 区域](#1-echarts-datazoom-默认滚动到-null-区域)
  - 2. [v-if 切换后 useChart() isDestroyed 残留](#2-v-if-切换后-usechart-isdestroyed-残留)
  - 3. [Vue3 `<script setup>` ref 只能绑本地变量](#3-vue3-script-setup-ref-只能绑本地变量)
  - 4. [ECharts 初始化前 DOM 未挂载导致空白](#4-echarts-初始化前-dom-未挂载导致空白)
  - 5. [Set 没有 filter 方法](#5-set-没有-filter-方法)
  - 6. [数组 truthy 误判：空数组也算 true](#6-数组-truthy-误判空数组也算-true)
- [pandas / Python 数据处理陷阱](#pandas--python-数据处理陷阱)
  - 7. [pandas DatetimeIndex 重复导致前端 null](#7-pandas-datetimeindex-重复导致前端-null)
  - 8. [Invalid frequency ME 错误（pandas 1.x 兼容）](#8-invalid-frequency-me-错误pandas-1x-兼容)
  - 9. [`.dt accessor with datetimelike values` 报错](#9-dt-accessor-with-datetimelike-values-报错)
  - 10. [pandas 2.x `include_groups` 参数警告](#10-pandas-2x-include_groups-参数警告)
- [pytest / 测试陷阱](#pytest--测试陷阱)
  - 11. [Windows `patch.dict` 清除环境变量崩溃](#11-windows-patchdict-清除环境变量崩溃)
  - 12. [xtquant C 扩展 headless 段错误](#12-xtquant-c-扩展-headless-段错误)
  - 13. [FastAPI Middleware 不 re-raise HTTPException](#13-fastapi-middleware-不-re-raise-httpexception)
- [Python 工程陷阱](#python-工程陷阱)
  - 14. [Python 3.11+ StrEnum 重复继承 str](#14-python-311-strenum-重复继承-str)
  - 15. [Starlette 中间件签名必须接受 app 首参](#15-starlette-中间件签名必须接受-app-首参)
- [前端路径 / 导入陷阱](#前端路径--导入陷阱)
  - 16. [API 路径硬编码 `/api/python/` 旧前缀](#16-api-路径硬编码-api-python-旧前缀)
  - 17. [authService 间接导入 supabase 实例](#17-authservice-间接导入-supabase-实例)
  - 18. [Element Plus 动态 import 导致 SSR 闪烁](#18-element-plus-动态-import-导致-ssr-闪烁)

---

## 前端图表陷阱（ECharts / Vue）

### 1. ECharts dataZoom 默认滚动到 null 区域

**现象**：数据正确传到 ECharts，Network/控制台无报错，但图表区域空白，缩略图显示一条横线。

**根因**：`dataZoom` 配置了 `startValue` / `endValue` 硬编码窗口，但实际数据时间范围已经更新。ECharts 找不到指定 value 对应的数据点时，会把可视区滚动到"无数据"区域（全是 null），导致看起来"图是空的"。

**修复**：

1. 先**去掉** `dataZoom` 的 `startValue` / `endValue`，让 ECharts 自动定位，确认数据本身没问题；
2. 用 `dataZoom.inside.moveOnMouseMove` 配合 `xAxis.min` / `xAxis.max`（动态计算）替代硬编码窗口；
3. 通过 `historyWindow` 等业务参数动态计算 `startValue`：`startValue: data.length - historyWindow`。

**预防**：

- `dataZoom` 窗口用**计算属性**而非静态值；
- 时间序列图始终用 `xAxis.axisPointer` + `dataZoom.show=false` 默认隐藏，按需开启；
- 添加 e2e smoke test：加载页面后 `expect(chartOption.series[0].data.length).toBeGreaterThan(0)`。

**相关提交**：`6d2f21f`（修复 dataZoom 初始窗口硬编码导致 historyWindow 设置失效）

---

### 2. v-if 切换后 useChart() isDestroyed 残留

**现象**：组件从 `v-if=false` 切到 `true` 后，ECharts 实例**仍然显示旧图**或 `Cannot read property 'setOption' of null`。

**根因**：组件销毁时 `chart.isDisposed() = true`（`isDestroyed` 内部状态被置位），但**引用还活着**。`v-if` 重新挂载时新 `chart` 实例没有正确初始化，旧的 `chartRef` 仍然指向已销毁的实例。

**修复**：在 `initChart()` 开头添加：

```ts
if (chartRef.value && chartRef.value.isDestroyed) {
  chartRef.value.dispose() // 先 dispose 孤儿
  chartRef.value = null
}
chartRef.value = echarts.init(domEl)
// ... 业务逻辑
```

**预防**：

- 用 `<keep-alive>` 替代 `v-if` 控制图表显示/隐藏（缓存状态）；
- `onBeforeUnmount` 中**显式** `dispose()` + 置 `null`；
- 使用 `useChart()` composable 时**返回新的实例**，不缓存全局单例。

---

### 3. Vue3 `<script setup>` ref 只能绑本地变量

**现象**：`ref="someRef"` 绑定的值始终是 `undefined`，控制台报 `Cannot read property 'value' of undefined`。

**根因**：Vue 3 `<script setup>` 编译时把 `ref="x"` 编译为 `x.value` 访问。**`x` 必须是 `script setup` 顶层声明的 ref**，不能是 props 解构值或 import 的常量。

**修复**：

```vue
<script setup>
  // 错误：const { chartsModule } = defineProps<{...}>()
  //       ref="chartsModule.someRef"  // 无效
  //
  // 正确：
  const props = defineProps<{ chartsModule: ChartsModule }>();
  const localRef = ref<SomeType>();
  onMounted(() => {
    props.chartsModule.someRef.value = localRef.value;  // 同步
  });
</script>
<template>
  <div ref="localRef"></div>
</template>
```

**预防**：

- 模板 ref 只能绑 `ref()` 或 `useTemplateRef()` 变量；
- 需要把内部状态暴露给外部模块时，**不要**用模板 ref 绑定 props，统一走 `onMounted` 同步赋值。

---

### 4. ECharts 初始化前 DOM 未挂载导致空白

**现象**：首次进入页面图表空白，刷新一次后才显示。

**根因**：`echarts.init(domEl)` 在 `onMounted` 中调用，但某些场景（`v-show` / `display:none` 父容器 / `flex` 容器尺寸未分配）下 `domEl.clientWidth = 0`，ECharts 拿不到尺寸绘制失败。

**修复**：

```ts
onMounted(async () => {
  await nextTick()
  const dom = chartRef.value!
  // 等待 DOM 尺寸可用
  if (dom.clientWidth === 0) {
    await new Promise((r) => setTimeout(r, 50))
  }
  chart = echarts.init(dom)
  // 用 ResizeObserver 监听尺寸变化
  ro = new ResizeObserver(() => chart?.resize())
  ro.observe(dom)
})
```

**预防**：

- 所有 ECharts 容器外层必须设置明确高度（避免 `height: auto`）；
- 启用 `ResizeObserver` 监听容器尺寸变化；
- Phase 7 已落地此规范（见 `.workbuddy/memory/MEMORY.md`）。

---

### 5. Set 没有 filter 方法

**现象**：`TypeError: set.filter is not a function`。

**根因**：`new Set([...])` 创建的 `Set` 对象**没有** `filter()` 方法（`filter` 是 `Array.prototype` 的方法）。

**修复**：

```ts
// 错误
const uniqueCodes = new Set(arr.map((x) => x.code)).filter((x) => x !== '')

// 正确
const uniqueCodes = Array.from(new Set(arr.map((x) => x.code))).filter((x) => x !== '')
```

**预防**：

- 链式调用前先确认对象类型；Set/Map 都没有 `filter/map/reduce`，需先 `Array.from()`；
- 使用 ESLint 规则 `no-unsafe-optional-chaining` + 类型定义补全。

**相关提交**：`Set.filter is not a function` - `useInsightComputed.ts:305`（2026-06-07）

---

### 6. 数组 truthy 误判：空数组也算 true

**现象**：`forecastBandSeries ?` 始终为 `true`，即使 `forecastBandSeries` 是空数组也走错误分支。

**根因**：JavaScript 中**空数组是 truthy**（`Boolean([]) === true`），不是 falsy。

**修复**：

```ts
// 错误
if (forecastBandSeries) { /* ... */ }   // [] 也走这里

// 正确
if (forecastBandSeries && forecastBandSeries.length > 0) { /* ... */
// 或
if (forecastBandSeries?.length) { /* ... */ }
```

**预防**：

- ESLint 规则：`no-constant-condition` + 自定义规则禁止 `if (arr)` 写法；
- TypeScript：把数组字段类型定义为 `T[] | null`（而非 `T[]`），强制处理 null。

**相关提交**：`预测区间 series not exists` - `useInsightCharts.ts:560`（2026-06-07）

---

## pandas / Python 数据处理陷阱

### 7. pandas DatetimeIndex 重复导致前端 null

**现象**：后端返回数据，Python 侧 `seasonal_decompose` 正常完成，但前端 ECharts 数据线全空（所有点都是 null）。

**根因**：`pd.set_index("date")` 后，**源数据本身有重复日期**（同一日多行）。`seasonal_decompose` 对超量行分解后，前端用 `Map` 按日期去重时，**后面的 null 覆盖前面有效值**。

**修复**：

```python
s = df.set_index("date")["value"].sort_index()
s = s[~s.index.duplicated(keep="last")]   # 关键：先去重
result = seasonal_decompose(s, model="additive", period=12)
```

**预防**：

- 所有 `set_index` 后的 Series 处理前**先去重**（`~s.index.duplicated(keep="last")`）；
- 在 `data_api` 层加 `assert s.index.is_unique`，未通过则报警；
- ETL pipeline 增加 `drop_duplicates(subset="date", keep="last")` 兜底。

---

### 8. Invalid frequency ME 错误（pandas 1.x 兼容）

**现象**：`pd.date_range(..., freq="ME")` 报 `ValueError: Invalid frequency: ME`。

**根因**：pandas **2.2+** 才引入 `ME`（Month End），1.x 只能用 `M`。项目 `pyproject.toml` 允许 `pandas>=1.3`，但代码混用了两个版本。

**修复**：

```python
# 方案 1：保守写法，1.x/2.x 都支持
pd.date_range(start, periods, freq="M")

# 方案 2：运行时检测
try:
    pd.date_range(start, periods, freq="ME")
except ValueError:
    pd.date_range(start, periods, freq="M")
```

**预防**：

- 升级 `pyproject.toml` 强制 pandas >= 2.2，或在 `requirements.txt` 锁定版本；
- 全代码库搜 `freq="ME"` 替换为 `freq="M"`（pytest 已有专项检查）；
- 提交 `cc7c7c5` 已修复 1 处，但全库需 grep 排查。

**相关提交**：`0d0cbcd`（Invalid frequency ME error for pandas 2.0 compatibility）/ `cc7c7c5`（ME → M 兼容）

---

### 9. `.dt accessor with datetimelike values` 报错

**现象**：`AttributeError: Can only use .dt accessor with datetimelike values`，因子分析流水线中断。

**根因**：数据中混入了**非 datetime 类型**（如 `None`、`""`、`NaN`），`pd.to_datetime()` 后 dtype 不是 `datetime64[ns]`，访问 `.dt.year` 等属性失败。

**修复**：

```python
df["date"] = pd.to_datetime(df["date"], errors="coerce")   # 解析失败置 NaT
df = df.dropna(subset=["date"])                            # 剔除无效行
df["year"] = df["date"].dt.year                            # 安全
```

**预防**：

- 所有日期字段在 ETL 入口统一过 `pd.to_datetime(errors="coerce")` + `dropna()`；
- 在 `data_api` 入口加 `assert pd.api.types.is_datetime64_any_dtype(df["date"])`。

**相关提交**：`5df0b32`（resolve AttributeError Can only use .dt accessor with datetimelike values in factor analysis）

---

### 10. pandas 2.x `include_groups` 参数警告

**现象**：`FutureWarning: The default of observed=False is deprecated and will be changed to True in a future version of pandas. Pass observed=False to silence this warning.` 或 `include_groups` 警告。

**根因**：pandas 2.x 改了 `groupby().apply()` 的默认行为，1.x 代码触发警告。pytest `-W error::FutureWarning` 会让测试失败。

**修复**：

```python
# 显式传 include_groups=False（pandas 2.2+）
result = df.groupby("category").apply(func, include_groups=False)

# 旧版本兼容
result = df.groupby("category").apply(func, **_kwargs)
```

**预防**：

- 所有 `groupby().apply()` 调用**显式传 `include_groups`**；
- pytest conftest 加 `filterwarnings = ["ignore::FutureWarning"]` 仅在**已知**警告处使用。

---

## pytest / 测试陷阱

### 11. Windows `patch.dict` 清除环境变量崩溃

**现象**：在 Windows 上跑 pytest，`monkeypatch.delenv` 或 `@patch.dict(os.environ, {}, clear=True)` 时 `OSError: [WinError 87] 参数错误`。

**根因**：Windows 不允许 `os.environ` 完全清空后再访问，会导致后续 `os.getenv` 段错误。

**修复**：

```python
# 错误（Windows 崩溃）
with patch.dict(os.environ, {}, clear=True):
    do_something()

# 正确（跨平台）
def test_xxx(monkeypatch):
    monkeypatch.setenv("FOO", "")          # 设为空字符串而非删除
    do_something()
```

**预防**：

- Windows 测试统一用 `monkeypatch.setenv(k, "")` 而非 `delenv` 或 `clear=True`；
- conftest 中检测平台，Windows 跳过 `clear=True` 用例或加 `xfail` 标记。

---

### 12. xtquant C 扩展 headless 段错误

**现象**：pytest 加载 `xtquant` 相关模块时直接 segfault（退出码 139），整个 test session 中断。

**根因**：`xtquant` 是 C 扩展，依赖 Windows GUI 组件（DLL/ActiveX）。headless CI 环境（Linux/macOS 或 Windows Server Core）无 GUI 库导致 segfault。

**修复**：

```python
import pytest

@pytest.mark.skipif(
    sys.platform == "linux" or not is_windows_with_gui(),
    reason="xtquant C extension requires Windows GUI environment"
)
def test_xtquant_xxx():
    ...
```

**预防**：

- 所有 `xtquant` 相关测试统一加 `@pytest.mark.skipif(...)`；
- CI matrix 排除 `xtquant` 用例（仅在 Windows GUI runner 跑）；
- 长期方案：把 `xtquant` 封装成 service（独立进程），通过 IPC 调用避免 C 扩展污染主进程。

---

### 13. FastAPI Middleware 不 re-raise HTTPException

**现象**：测试期望返回 422（请求参数错误），实际返回 500（内部错误），断言失败。

**根因**：FastAPI Middleware 的 `dispatch` 方法**默认不 re-raise `HTTPException`**，会被中间件 `try/except Exception` 捕获后包装为 500。

**修复**：

```python
class MyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        try:
            return await call_next(request)
        except HTTPException:
            raise                           # 必须 re-raise
        except Exception as e:
            logger.exception("...")
            return JSONResponse(status_code=500, content={"error": str(e)})
```

**预防**：

- 自定义 Middleware 模板中**显式 re-raise `HTTPException` / `StarletteHTTPException`**；
- 写中间件集成测试：发请求触发已知 `HTTPException`（如 404），断言 status_code 不被改写。

---

## Python 工程陷阱

### 14. Python 3.11+ StrEnum 重复继承 str

**现象**：`class X(str, StrEnum):` 运行时 `TypeError: str() takes at most 1 argument`，或在 `__str__` 阶段无限递归。

**根因**：Python 3.11 起 `StrEnum` **已经继承 `str`**，重复继承 `str` 会导致 MRO 冲突或行为异常。

**修复**：

```python
# 错误
class Color(str, StrEnum):
    RED = "red"

# 正确
class Color(StrEnum):
    RED = "red"
```

**预防**：

- 升级到 3.11+ 后所有 `StrEnum` 子类去掉 `(str, ...)`；
- ruff 自定义规则（`RUF00X`）禁止 `class X(str, StrEnum)` 模式；
- 全代码库 grep `class.*str.*StrEnum` 排查。

---

### 15. Starlette 中间件签名必须接受 app 首参

**现象**：`TypeError: __init__() missing 1 required positional argument: 'app'`，FastAPI 启动失败。

**根因**：Starlette 的中间件协议要求 `__init__(self, app, **options)`，`app` 是首参（ASGI 应用）。漏写首参后 `add_middleware` 调用时类型不匹配。

**修复**：

```python
# 错误
class MyMiddleware:
    def __init__(self):
        self.options = {}
    async def __call__(self, scope, receive, send):
        ...

# 正确（ASGI 风格）
class MyMiddleware:
    def __init__(self, app):
        self.app = app
    async def __call__(self, scope, receive, send):
        await self.app(scope, receive, send)
        # ...

# 或继承 BaseHTTPMiddleware
class MyMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, **options):
        super().__init__(app)
        ...
```

**预防**：

- 中间件类统一继承 `BaseHTTPMiddleware`（自动获得正确签名）；
- 自写 ASGI 中间件时**模板**固化首参顺序；
- 加 unit test：实例化中间件验证 `app` 参数被正确接收。

---

## 前端路径 / 导入陷阱

### 16. API 路径硬编码 `/api/python/` 旧前缀

**现象**：前端调用 API 报 404，Network 面板显示请求 URL 为 `http://localhost:8002/api/python/...`。

**根因**：早期路由用 `/api/python/<domain>/...` 前缀，DDD 化后统一为 `/api/v1/<domain>/...`，但**部分文件漏改**。`app.config.ts` 的 `API_PREFIX` 是唯一真相源（`.workbuddy/memory/MEMORY.md` 工程铁律）。

**修复**：

```ts
// 错误
import request from '@/utils/http'
const data = await request({ url: '/api/python/beef/articles', method: 'get' })

// 正确
import { API_PREFIX } from '@/config/app.config'
const data = await request({ url: `${API_PREFIX.BEEF}/articles`, method: 'get' })
```

**预防**：

- ESLint 自定义规则禁止字符串字面量包含 `/api/python/`；
- `app.config.ts` 的 `API_PREFIX` 集中管理所有域前缀；
- CI 加 `grep -r "/api/python/" src/ --include="*.ts" --include="*.vue"` 检查；
- 提交 `44655fe` / `6ecd3c7` / `7fbba6c` 已修复部分路径，但全库需排查。

---

### 17. authService 间接导入 supabase 实例

**现象**：`authService.ts` 中 `import { supabase } from '@/plugins'` 拿到的 `supabase` 是 `undefined`（控制台无报错但调用静默失败）。

**根因**：barrel 导出（`@/plugins` → `@/plugins/supabase` → 实例）经过 Vite tree-shaking 后可能丢失实例，**必须直接 import 具体路径**。

**修复**：

```ts
// 错误
import { supabase } from '@/plugins'

// 正确
import { supabase } from '@/plugins/supabase'
```

**预防**：

- `.workbuddy/memory/MEMORY.md` 工程铁律已明确，但需在 ESLint 规则中强制（`no-restricted-imports`）；
- 所有 `authService*` 文件加单元测试：mock `supabase.from()` 验证调用链路。

---

### 18. Element Plus 动态 import 导致 SSR 闪烁

**现象**：首屏 `Element Plus` 组件样式闪烁（FOUC），或在 SSR 模式下 `window is not defined`。

**根因**：Vite 配置中将 `element-plus` 标记为 dynamic import，SSR 时拿不到 `window` 上下文；客户端 dynamic import 触发 CSS 异步加载导致首屏空白。

**修复**：

```ts
// vite.config.ts
export default defineConfig({
  ssr: {
    noExternal: ['element-plus']
  },
  optimizeDeps: {
    include: ['element-plus'] // 强制预构建
  }
})
```

**预防**：

- **禁止** `.ts` 动态 `import('element-plus')`，必须静态 import（`.workbuddy/memory/MEMORY.md` 工程铁律）；
- 全代码库 grep `import('element-plus')` 应为 0；
- 添加 visual regression test：截图首屏，断言无 FOUC。

---

## 附录：调试流程建议

1. **复现问题** → 写最小复现用例（避免在生产数据上反复试错）
2. **定位** → 用 `git blame` 找到引入该代码的提交，对照本文档查"陷阱库"
3. **修复** → 提交时**同步追加**到本文档（如果是高频陷阱）
4. **回归测试** → 加 e2e / 单元测试覆盖该 case，防止回退
5. **预防** → 在 CI 加 `grep` / `eslint` 规则，阻止同类型问题再次出现

## 相关文档

- [`.workbuddy/memory/MEMORY.md`](../.workbuddy/memory/MEMORY.md) — 团队长期记忆源
- [CHANGELOG.md](../CHANGELOG.md) — 版本变更与 bug 修复历史
- [docs/OPS_RUNBOOK.md](./OPS_RUNBOOK.md) — 运维事故响应
- [docs/ADR/](./ADR/) — 架构决策记录
