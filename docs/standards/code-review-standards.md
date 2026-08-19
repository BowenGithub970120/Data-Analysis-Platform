# 代码审查标准与流程

> **版本**: 4.1.0 | **日期**: 2026-06-15 **适用范围**: 前端（Vue 3 / TypeScript）+ 后端（Python 3.10+ / FastAPI） **更新**: 基于 security-audit-report.md 实际漏洞 + 历史 bug pattern 全面重构

---

## 目录

- [1. 审查原则](#1-审查原则)
- [2. 安全优先检查（Security-First）](#2-安全优先检查security-first)
- [3. 质量门禁（CI 自动检查）](#3-质量门禁ci-自动检查)
- [4. 审查清单（人工 Review）](#4-审查清单人工-review)
- [5. 按文件类型专项检查](#5-按文件类型专项检查)
- [6. 审查评论格式](#6-审查评论格式)
- [7. 审查流程](#7-审查流程)
- [8. 如何做好审查者](#8-如何做好审查者)
- [9. 项目高频反模式](#9-项目高频反模式)
- [10. PR 描述规范](#10-pr-描述规范)
- [11. 代码风格速查](#11-代码风格速查)
- [12. 度量与持续改进](#12-度量与持续改进)
- [附录](#附录)

---

## 1. 审查原则

| 原则 | 解释 | 反例 |
| --- | --- | --- |
| **安全无妥协** | SQL 注入、XSS、路径穿越、认证绕过 — 不留任何侥幸 | "这个参数是内部调用的，不需要校验" |
| **正确性优先** | 功能不对，其他都是空谈。边界条件、空值、异常路径必须覆盖 | 只测 happy path，不处理 `None`/`[]`/`""` |
| **可维护性即生产力** | 6 个月后别人（或你自己）还能看懂吗？ | 单字母变量 + 200 行函数 + 零注释 |
| **一次给全** | 审查评论一次性完整反馈，不 drip-feed | 第一轮提 2 条，第二轮提 3 条，第三轮又发现 2 条 |
| **解释 Why，不只 What** | "因为 X，所以建议 Y"，不说 "改成 Y" | "把 if 改成 switch"（不说为什么） |
| **赞美好代码** | 优雅解法、干净 pattern、好的测试 — 指出来 | 审查 = 只找茬 |
| **怀疑善意，信任能力** | 先假设作者有合理意图，不理解时提问而非指责 | "你怎么能这么写？" vs "这里为什么用 Map？" |

---

## 2. 安全优先检查（Security-First）

> 本项目曾发现 3 个 CRITICAL、4 个 HIGH 安全问题（见 `security-audit-report.md`），安全审查不得跳过。

### 2.1 🔴 强制检查项（每一项都必须过）

#### 注入攻击 — 最高优先级

| 检查点 | 前端 | 后端 | 常见错误 |
| --- | --- | --- | --- |
| **SQL 注入** | N/A | ✅ 所有 DB 查询必须参数化 | f-string 拼接 SQL、`cursor.execute(f"SELECT * FROM users WHERE id={uid}")` |
| **XSS - v-html** | ✅ 使用前必须经 DOMPurify 净化 | N/A | `<div v-html="userInput" />` 无净化 |
| **XSS - innerHTML** | ✅ 禁止原生 DOM innerHTML 赋值 | N/A | `el.innerHTML = data` |
| **命令注入** | N/A | ✅ `subprocess` 必须传 list，不用 `shell=True` | `os.system(f"convert {user_file}")` |
| **URL 注入** | ✅ `window.open` / `router.push` 的目标 URL 需校验 | N/A | 从 query string 取 `redirectTo` 直接跳转 |

#### 认证与授权

| 检查点 | 要求 |
| --- | --- |
| **认证绕过** | 任何新增 GET/POST/PUT/DELETE 端点，确认是否加入了认证链。白名单制下，漏配置 = 公开访问 |
| **越权访问** | 用户 A 能否访问用户 B 的数据？`get_current_user()` 后是否校验资源归属？ |
| **中间件白名单** | `DEFAULT_PUBLIC_PATH_PREFIXES` / `AUTH_PUBLIC_PATHS` 新增路径必须 review。2026-06-08 审计发现白名单路径绕过了路由层 `Depends(get_current_user)` |
| **JWT Token** | 无硬编码密钥，环境变量注入。到期时间合理（≤24h）。refresh token rotation |

#### 路径与文件安全

| 检查点 | 要求 |
| --- | --- |
| **路径遍历** | 文件上传/下载接口：`Path(user_input).name` 不足够，必须加 `assert save_path.resolve().parent == data_dir.resolve()` 和正则清理 |
| **文件类型** | 上传接口是否校验 MIME type + 魔数（magic bytes）？不能只信扩展名 |
| **文件大小** | 是否有文件大小上限？无上限可导致磁盘 DoS |
| **敏感文件** | `.env` / `*.key` / `*.pem` / `config/` 等是否在 `.gitignore` + 路由保护中 |

#### 数据泄露

| 检查点 | 要求 |
| --- | --- |
| **日志脱敏** | `logging.info(f"User token: {token}")` — 禁止。密码/Token/身份证等敏感字段不得进入日志 |
| **错误信息** | 生产环境错误响应不暴露堆栈、SQL、文件路径。用通用错误码 |
| **响应字段** | API 响应是否返回了不该返回的字段（密码 hash、内部 ID、用户手机号） |
| **前端 storage** | Token/密码不得存 localStorage（XSS 可读）。用 httpOnly cookie + Secure + SameSite=Strict |

#### 速率限制与 DoS

| 检查点 | 要求 |
| --- | --- |
| **速率限制** | 计算密集型端点（回测、因子分析、报告生成）是否有限流？2026-06-08 审计发现所有端点无速率限制 |
| **请求体大小** | FastAPI 是否有 `request.body()` 大小限制？大 JSON 可 OOM |
| **分页** | 列表类接口必须有 `limit` + `offset`，禁止无分页全量返回 |

### 2.2 快速安全检查脚本

审查接手后，先跑一遍：

```bash
# 查找可疑的 SQL 拼接（f-string / % 格式化 near execute/query）
grep -rnP "(execute|executemany|raw)\s*\(\s*f['\"]" backend/ --include="*.py"

# 查找 shell=True
grep -rn "shell=True" backend/ --include="*.py"

# 查找无净化的 v-html（需人工确认 DOMPurify）
grep -rn "v-html" src/ --include="*.vue" --include="*.ts"

# 查找硬编码密钥
grep -rnP "(secret|password|token|api_key)\s*=\s*['\"]" backend/ src/ --include="*.py" --include="*.ts" --include="*.vue"
```

---

## 3. 质量门禁（CI 自动检查）

所有 PR **必须**通过以下检查，否则阻止合并。

### 3.1 后端（Python）

| 检查        | 命令                              | 门禁                 | 不通过后果 |
| ----------- | --------------------------------- | -------------------- | ---------- |
| Ruff lint   | `ruff check backend/`             | 0 errors             | 阻止合并   |
| Ruff format | `ruff format --check backend/`    | 0 diff               | 阻止合并   |
| Bandit 安全 | `bandit -r backend/ -ll`          | HIGH = 0, MEDIUM = 0 | 阻止合并   |
| pytest      | `pytest backend/tests -v`         | 全部 passed          | 阻止合并   |
| 覆盖率下降  | `coverage report`                 | ≤ 基线 -5%           | 阻止合并   |
| 覆盖率绝对  | `coverage report --fail-under=55` | ≥ 55%                | warn       |

### 3.2 前端（Vue / TypeScript）

| 检查     | 命令                                        | 门禁                 | 不通过后果 |
| -------- | ------------------------------------------- | -------------------- | ---------- |
| vue-tsc  | `pnpm type-check`                           | 0 errors             | 阻止合并   |
| ESLint   | `pnpm lint`                                 | 0 errors, 0 warnings | 阻止合并   |
| Prettier | `prettier --check "src/**/*.{ts,vue,scss}"` | 0 diff               | 阻止合并   |
| vitest   | `pnpm test`                                 | 全部 passed          | 阻止合并   |
| Build    | `pnpm build`                                | 成功                 | 阻止合并   |

### 3.3 当前基线（2026-06-13）

| 指标          | 值                                       | 趋势                       |
| ------------- | ---------------------------------------- | -------------------------- |
| pytest        | 4492 passed / 3 failed(pre) / 17 skipped | 稳定                       |
| vitest        | 640 passed (43 files)                    | 稳定                       |
| vue-tsc       | 0 errors                                 | 保持                       |
| ruff          | 0 errors                                 | 保持                       |
| 后端覆盖率    | 56%（Services 78.7%）                    | 目标 80%                   |
| 前端 any 类型 | 175 个                                   | 从 744 降至 175，目标 < 50 |

### 3.4 CI 工作流

| 工作流 | 触发条件 | 内容 |
| --- | --- | --- |
| `ci.yml` | push / PR to main/develop | 前后端 lint+test+build+security |
| `pr-review.yml` | PR opened/synced | PR 描述检查、自动分配审查者、标签管理、覆盖率对比、大型 PR 告警 |

---

## 4. 审查清单（人工 Review）

### 4.1 🔴 Blocker — 必须修复才能合并

**正确性**

- [ ] 逻辑是否符合需求描述？边界条件（`null`/`undefined`/`[]`/`""`/`0`/负数/超长字符串）是否处理？
- [ ] 异步操作是否有正确的 `await`？Promise 是否被遗忘？（floating promise）
- [ ] `request.json()` / `request.body()` 空 body 是否有 try/except？（项目 P2 高频问题）
- [ ] 前后端 API 字段名是否一致？（项目 P1 高频问题：后端 `valid` vs 前端 `success`）
- [ ] 数据库操作是否有事务保护？多表写操作会部分失败吗？
- [ ] `v-model` 绑定数据流是否正确？修改 props 是否用 emit 而非直接赋值？
- [ ] 计算密集型操作（回测、因子计算）是否有超时控制？是否有取消机制？

**安全性**（详见第 2 节）

- [ ] 无 SQL 注入：全部参数化查询
- [ ] 无 XSS：v-html 已 DOMPurify 净化，无原生 innerHTML
- [ ] 无认证绕过：新端点已加入认证链
- [ ] 无路径遍历：文件操作路径已校验
- [ ] 无硬编码密钥/Token
- [ ] 无 shell 注入：`subprocess.run([...])` 不用 `shell=True`

**数据完整性**

- [ ] DELETE / UPDATE 操作不可逆？是否有二次确认或软删除？
- [ ] 数据迁移（alembic）是否可回滚？`downgrade()` 是否实现？
- [ ] Store 持久化链路完整（刷新不丢数据）

### 4.2 🟡 Suggestion — 应该修复，除非有合理说明

**API 契约一致性**（本项目高频问题区）

- [ ] 前端 API 路径精确匹配后端路由前缀，不依赖 Vite proxy 兜底 rewrite（P3）
- [ ] 后端响应格式统一 `{"code": 0, "data": ..., "message": "..."}`
- [ ] 前端使用 `res.data || []` / `res.data ?? defaultValue` 做空值兜底
- [ ] 错误响应有明确的错误码和可读的 message（不直接透传 Python 异常信息）
- [ ] API 版本化：breaking change 需升 `/v2/`，保持 `/v1/` 兼容至少一个版本

**可维护性**

- [ ] 单文件是否 ≤ 500 行？超标需在 PR 中说明拆分方案
- [ ] 单函数是否 ≤ 50 行？超标需说明（工具函数可豁免）
- [ ] 命名是否 3 秒内可理解？`handleTest` → `validateWechatCredentials`
- [ ] 重复代码是否 ≥ 3 处？提取为公共函数 / composable / service
- [ ] Magic number / string 是否定义为常量？
- [ ] 循环嵌套是否超过 3 层？（考虑 flatMap / 提取函数）
- [ ] 条件分支是否超过 5 层？（考虑策略模式 / 查表 / guard clause）

**性能**

- [ ] 是否有 N+1 查询？（循环内调 DB/API。后端：用 `selectinload` 预加载；前端：Promise.all）
- [ ] FastAPI 路由是否优先 async？同步阻塞操作是否放到线程池？
- [ ] 大列表是否有分页/虚拟滚动？后端 `LIMIT + OFFSET`，前端 `v-infinite-scroll`
- [ ] 大文件上传是否有分片？大响应是否用 StreamingResponse？
- [ ] `watch` / `computed` 是否有不必要的深度监听？（`{ deep: true }` 带大数据集 = 性能杀手）
- [ ] 图片是否经过压缩/懒加载？

**可靠性**

- [ ] 外部 API 调用是否有超时 + 重试 + 熔断？（requests timeout=30, httpx 同理）
- [ ] 定时任务/爬虫是否有异常捕获？单次失败不应阻断整体
- [ ] 环境变量缺失是否有友好报错？不依赖隐式默认值

**测试**

- [ ] 新增业务逻辑是否有对应测试？（后端 service 层 + 前端 composable）
- [ ] 边界条件是否有覆盖？（空输入、异常路径、并发）
- [ ] 关键用户路径是否有集成测试？（登录→操作→验证结果）
- [ ] API 测试是否覆盖了认证失败 / 权限不足的情况？

### 4.3 💭 Nit — 可选优化，不阻塞合并

- [ ] 注释是否只解释 Why 而非 What？（What 代码已经说了）
- [ ] 是否有更简洁的写法？（Python: 列表推导代替 for+append；TS: 可选链代替多层 if）
- [ ] 导入是否按规范分组？（标准库 → 第三方 → 本地，空行分隔）
- [ ] CSS/SCSS 是否复用设计令牌变量而非硬编码色值？
- [ ] 是否有废弃的 TODO/FIXME 可以清理？
- [ ] 类型是否可以更精确？（`Record<string, unknown>` 优于 `any`，`string literal union` 优于 `string`）

### 4.4 ❓ Question — 需要讨论

当不理解意图时，用提问替代预判：

- "这里用 Map 而不是 Object 是为了保证插入顺序吗？"
- "这个 setTimeout 0 是为了等待 DOM 更新吗？考虑 `nextTick` 是否更好？"
- "这里为什么要绕过统一错误处理？是否有特殊场景需要？"

---

## 5. 按文件类型专项检查

不同文件类型有不同的常见陷阱，按类型聚焦。

### 5.1 后端路由文件 (`backend/routers/**/*.py`)

```
🔍 检查重点：
□ 路由 prefix 是否唯一、语义清晰？
□ POST/PUT/DELETE 是否有 Depends(get_current_user)？
□ request body 是否有 Pydantic model 校验？
□ 错误响应是否返回正确的 HTTP 状态码（非全 200）？
□ 大查询是否有分页参数？
□ 查询参数是否做了类型转换和范围校验？
□ 文件上传接口是否有大小/类型限制？
```

### 5.2 后端服务层 (`backend/services/**/*.py` / `backend/modules/**/*.py`)

```
🔍 检查重点：
□ 数据库操作是否参数化？
□ 事务是否覆盖多表写操作？
□ 外部 API 调用是否有超时/重试？
□ 异常是否被正确分类和包装（不丢失上下文）？
□ 业务逻辑是否可单元测试（无硬编码依赖）？
```

### 5.3 数据库模型 / 迁移 (`backend/models/**/*.py` / `alembic/versions/*.py`)

```
🔍 检查重点：
□ 新字段是否有合理的默认值？NOT NULL 字段必须有 default
□ 索引是否覆盖高频查询条件？
□ ForeignKey 是否正确设置？（SQLite 需 PRAGMA foreign_keys = ON）
□ alembic upgrade/downgrade 是否对称可逆？
□ 迁移是否避免了锁表操作（大型表）？
```

### 5.4 前端页面组件 (`src/views/**/*.vue`)

```
🔍 检查重点：
□ 是否使用 <script setup lang="ts">？
□ 数据加载是否有 loading/error/empty 三态？
□ 大表单是否有提交防抖？
□ 是否避免在 template 中调用方法（每次渲染都执行）？
□ 列表是否有 key（且 key 是唯一 ID 而非 index）？
□ 是否有不必要的深层 watch？
```

### 5.5 前端 Composables (`src/composables/**/*.ts`)

```
🔍 检查重点：
□ 返回值是否正确解构？composable 返回的 ref 不需要 .value
□ 是否有内存泄漏？（addEventListener 未在 onUnmounted 清理、定时器未清除）
□ 副作用（API 调用、DOM 操作）是否在 onMounted 中执行？
□ 是否支持 abort/取消？（AbortController + onUnmounted）
```

### 5.6 前端 Store (`src/store/**/*.ts`)

```
🔍 检查重点：
□ 是否使用了 @/store 的 storeToRefs 而非 pinia 原生？（防止 Pinia 3 null 崩溃）
□ action 是否返回 Promise？（支持调用方 await + try/catch）
□ state 结构是否扁平化？深层嵌套难追踪
□ 持久化字段是否正确配置？（pinia-plugin-persistedstate）
□ 是否有循环依赖？（Store A 用 Store B，Store B 用 Store A）
```

### 5.7 前端 API 层 (`src/api/**/*.ts`)

```
🔍 检查重点：
□ 请求路径是否精确匹配后端路由前缀？（P3 问题）
□ 响应类型是否明确定义？（禁止隐式 any）
□ 错误处理是否统一？（拦截器 + 各调用方 try/catch）
□ 是否有请求去重/缓存？（相同参数短时间内不重复请求）
```

### 5.8 TypeScript 类型定义 (`src/types/**/*.d.ts`)

```
🔍 检查重点：
□ 是否禁止新增 any？（至少用 unknown）
□ 接口是否和后端 Pydantic model 字段对齐？
□ 枚举/联合类型是否优先于 string？
□ 可选字段是否标记 ? 并有默认值逻辑？
```

### 5.9 配置文件（`vite.config.ts` / `pyproject.toml` / 环境变量）

```
🔍 检查重点：
□ 敏感值是否在环境变量中，不在配置文件里？
□ .env.example 是否同步更新？
□ 新增依赖是否必要？是否有更轻量的替代？
□ 构建/打包配置变更是否影响生产环境？
```

---

## 6. 审查评论格式

每条评论必须包含：**级别 + 类别 + 具体位置 + 原因 + 建议**

### 6.1 格式规范

```markdown
[级别] **类别: 一句话概述** 文件:行号 — 具体代码片段

**Why (原因):** 解释为什么这是个问题，什么场景下会出错。 **Fix (建议):** 给出具体修复方案（代码示例），而非抽象建议。
```

### 6.2 示例

````
🔴 **安全: 路径穿越漏洞**
backend/routers/market/market_insight_router.py:170

`save_path = data_dir / f"custom_upload_{Path(file.filename).name}"`

**Why:** `Path.name` 在不同操作系统下行为不一致。攻击者可构造
`../../etc/crontab.xlsx`，在 Linux 上可能绕过。即使 `Path.name`
返回安全值，文件名拼接也没有正则清理特殊字符。

**Fix:**
```python
import re, uuid

def safe_upload_name(original: str) -> str:
    name = Path(original).name
    name = re.sub(r'[^\w\.\-]', '_', name)
    if not name or name.startswith('.'):
        name = f"upload_{uuid.uuid4().hex[:8]}.xlsx"
    return f"custom_upload_{name}"

save_path = data_dir / safe_upload_name(file.filename or "data.xlsx")
assert save_path.resolve().parent == data_dir.resolve()
````

```

```

🟡 **API 契约: 前后端字段名不匹配** src/views/system/beef-console/WechatPanel.vue:85

`if (res.data.success) { ... }` 但后端 `/test` 返回 `{ "valid": true }`

**Why:** `res.data.success` 永远为 `undefined`（falsy），验证结果无法正确显示。

**Fix:** 统一为 `res.data.valid`，同时检查后端 `TestResponse` 模型字段名。

```

```

💭 **TypeScript: 比 any 更好的选择** src/composables/useChartData.ts:23

`const rawData: any = await fetchChartData()`

**Why:** `any` 会传染——后续 `.map()`, `.filter()` 等操作全部失去类型检查。这里的 `rawData` 只在当前函数内使用，定义接口成本很低。

**Fix:** 定义 `interface ChartRawData { date: string; value: number; label?: string }`

```

### 6.3 评论禁忌

| 禁忌 | 正确做法 |
|------|----------|
| "这里写错了" | "Line 42: 这段逻辑在 `items` 为空时返回 `undefined`，调用方期望得到 `[]`" |
| "改成 X" | "考虑用 X，因为当前写法在并发场景下可能产生竞态条件" |
| "你为什么这么写" | "这里用 Map 存储用户数据，是为了 O(1) 查找吗？如果是的话有个点要注意..." |
| 一次只给一条 | 完整审查完后一次性提交所有评论 |

---

## 7. 审查流程

### 7.1 完整流程

```

开发者本地自检 → PR → CI 自动检查 → 人工审查 → 迭代修复 → Approve → 合并

````

### 7.2 开发者自检（提交前）

```bash
# 后端
ruff check backend/ && ruff format --check backend/
pytest backend/tests -v
bandit -r backend/ -ll

# 前端
pnpm type-check && pnpm lint && pnpm test && pnpm build
````

**提交前自查清单：**

- [ ] 本地所有检查通过
- [ ] 新增业务逻辑有测试（后端 service 层 / 前端 composable / Store action）
- [ ] 前后端 API 字段名一致（手动过一遍）
- [ ] 单文件 ≤ 500 行（超标需说明）
- [ ] 无硬编码密钥、Token、密码
- [ ] 安全检查脚本通过（见 2.2 节）
- [ ] 环境变量变更同步到 `.env.example`（不暴露真实值）

### 7.3 人工审查步骤

```
第 1 步: 读 PR 描述 → 理解变更目的和范围
第 2 步: 跑安全检查脚本 → 排除高危问题
第 3 步: 看 diff 全貌 → 宏观理解（改了哪些模块、有没有改公共组件）
第 4 步: 按类型专项检查 → 根据第 5 节的文件类型清单逐类检查
第 5 步: 运行代码（如有条件）→ 功能验证
第 6 步: 一次性提交所有评论 → 标注每条评论的优先级
第 7 步: 等待修复 → 作者修完后 re-review
第 8 步: 明确表态 → Approve / Request Changes / Comment
```

### 7.4 合并条件

- [ ] CI 全绿（lint + type-check + test + build + security）
- [ ] 至少 1 人 Approve（关键模块需 2 人）
- [ ] 无未解决的 🔴 Blocker 评论
- [ ] 覆盖率下降 ≤ 5%
- [ ] PR 描述完整（变更说明 + 测试情况 + 自查清单）

### 7.5 审查 SLA

| PR Size | 行数     | 响应时限          | 说明               |
| ------- | -------- | ----------------- | ------------------ |
| **S**   | ≤ 100    | 12h               | bug fix、小改进    |
| **M**   | 100~500  | 24h               | 功能迭代           |
| **L**   | 500~1000 | 48h               | 大功能、重构       |
| **XL**  | > 1000   | 72h（需提前沟通） | 必须拆分或说明原因 |

超时未响应：作者可 @mention 审查者或升级给其他成员。

### 7.6 争议解决

| 情况                           | 处理方式                                    |
| ------------------------------ | ------------------------------------------- |
| 审查意见分歧                   | 引入第 3 方评审                             |
| 架构决策（模块划分、技术选型） | 参考 `docs/architecture-rules.md`，或写 ADR |
| 安全 vs 其他权衡               | **安全永远优先**                            |
| 性能 vs 可读性                 | 先写可读，profile 确认瓶颈后再优化          |
| 审查者未响应超 SLA             | @mention + 可找替代审查者                   |

### 7.7 紧急修复流程

安全漏洞 / 生产事故修复可走快速通道：

1. PR 标题加 `[HOTFIX]` 前缀
2. CI 必须全绿（安全规则不豁免）
3. 至少 1 人 Approve（无需 waiting period）
4. 事后 24h 内补 post-mortem（根因 + 预防措施）

---

## 8. 如何做好审查者

### 8.1 心理安全

> 审查的目的是提高代码质量，不是展示审查者的水平。

- **对事不对人**：评论针对代码，不针对人。用 "这段代码..." 而非 "你这里..."
- **提问而非断言**：不确定时用 "这里是否考虑过 X 情况？" 而非 "你没处理 X"
- **认可努力**：好的实现、困难的 bug fix、复杂的 edge case 处理 — 指出来
- **区分偏好与标准**："我更喜欢这种写法" ≠ "这种写法是错的"

### 8.2 效率技巧

- **小 PR 优先**：≤ 200 行的 PR 优先审查，快速流转
- **先看测试**：测试是变更意图的最佳文档
- **关注 diff 而非文件**：不要纠结 PR 范围外的代码质量（可另开 issue）
- **批量小建议**：同类型的 Nit 合并为一条评论（"3 处命名建议：1. ... 2. ... 3. ..."）
- **善用 Suggestion block**：GitHub 的 suggestion 功能可直接 commit 简单修改

### 8.3 常见审查陷阱

| 陷阱             | 正确做法                                                              |
| ---------------- | --------------------------------------------------------------------- |
| 只提问题不提建议 | 每条 Blocker/Suggestion 都应给出修复方向                              |
| 过度追求完美     | Nit 不要阻塞合并。用 "💭 Nit:" 标注，允许作者忽略                     |
| "重写吧"         | 永远不要要求重写整个 PR。如果架构有问题，先讨论再改                   |
| 忽视测试         | 测试也是代码，也要审查。假 green test（只 assert true）比没测试更危险 |
| 审查疲劳         | 一次最多审 500 行，超量容易漏。大型 PR 分批审查                       |

---

## 9. 项目高频反模式

> 以下是从实际 bug 和 review 中提炼的常见问题。审查时作为专项检查条目。

### P1: 前后端字段名不一致

**案例**: 后端返回 `valid`，前端读 `success`；后端 `created_at`，前端 `createTime`

**检查方法**: 前后端字段 diff 对照；可以写脚本自动校验 Pydantic model → TS interface

```python
# 后端
class TestResponse(BaseModel):
    valid: bool  # ←
```

```typescript
// 前端 — 错误
if (res.data.success) { ... }  // 永远为 undefined
// 正确
if (res.data.valid) { ... }
```

### P2: `request.json()` 空 body → 500

**案例**: 前端发空 body POST，`await request.json()` 抛 `JSONDecodeError`

**风险**: 所有 POST 路由都可能触发

**修复**:

```python
try:
    body = await request.json() or {}
except Exception:
    body = {}
```

### P3: API 路径依赖 Vite proxy 兜底 rewrite

**案例**: Store 调用 `/api/stats`，proxy 兜底 rewrite 为 `/api/v1/stats`，但未来 proxy 规则修改后会 404

**修复**: 前端路径必须精确匹配后端路由前缀，如 `backend/routers/stats.py` 中 `@router.get("/stats")` → 前端调用 `/api/v1/stats`

### P4: 隐式 `any` 类型扩散

**案例**: `const data = await fetchData()` — `data` 类型为 `any`，后续所有操作失去类型检查

**修复**: 新增代码零容忍 `any`。至少用 `unknown` + type guard

### P5: 认证中间件白名单绕过

**案例**: 最严重的安全问题之一。`DEFAULT_PUBLIC_PATH_PREFIXES` 新增路径后，路由层的 `Depends(get_current_user)` 被中间件跳过

**修复**: 新增公开路径时必须在 PR 描述中明确标注 "此路径为公开访问 — 已安全评估"

### P6: Windows 异步事件循环崩溃

**案例**: `asyncio.get_event_loop()` 在 Windows 上默认 `SelectorEventLoop`，Playwright 需要 `ProactorEventLoop`

**修复**: 使用 `_PlaywrightManager` 统一管理生命周期，不用裸 `async_playwright().start()`

### P7: Element Plus 错误引入方式

**案例**: `await import('element-plus')` 导致 `SyntaxError`

**修复**: 通过 `AutoImport` 全局注入，组件通过 `unplugin-vue-components` 自动注册

### P8: Vue 响应性丢失

**案例**: `const { items } = store` — 解构丢失 ref 包装，`items` 不再响应式

**修复**:

```typescript
// 错误
const { items, loading } = store
// 正确 — 使用项目自定义的 storeToRefs（防止 Pinia 3 null 崩溃）
import { storeToRefs } from '@/store'
const { items, loading } = storeToRefs(store)
// 或单个引用
const items = toRef(store, 'items')
```

### P9: 缺少 loading / error / empty 三态

**案例**: 页面只渲染数据列表，无加载状态、错误提示、空状态

**修复**: 所有数据驱动的视图必须处理三种状态：

```vue
<div v-if="loading"><el-skeleton /></div>
<div v-else-if="error"><el-result icon="error" :sub-title="error" /></div>
<div v-else-if="!data.length"><el-empty description="暂无数据" /></div>
<div v-else><!-- 正常渲染 --></div>
```

### P10: 无超时控制的计算密集型端点

**案例**: 回测 / 因子分析端点无超时，客户端断开后服务端继续跑，资源泄漏

**修复**:

```python
import asyncio

@app.post("/backtest/run")
async def run_backtest(params: BacktestParams):
    try:
        result = await asyncio.wait_for(
            run_backtest_async(params),
            timeout=300  # 5 分钟
        )
        return result
    except asyncio.TimeoutError:
        raise HTTPException(408, "Backtest timeout")
```

---

## 10. PR 描述规范

### 10.1 标题格式

```
type(scope): description

type: feat | fix | refactor | perf | test | docs | chore | style | ci | revert | security
scope: 可选，模块名（如 beef, quant, auth, market, system）
```

### 10.2 描述模板

```markdown
## 变更说明

（2~5 句话：做了什么、为什么做、解决什么问题）

## 变更类型

- [ ] feat / fix / refactor / perf / test / docs / chore / security

## 影响范围

<!-- 列出变更的关键文件 -->

## 🔴 安全影响评估（必填）

- [ ] 此 PR 不涉及安全相关变更
- [ ] 此 PR 涉及安全相关变更（请在下方说明）

涉及安全的变更：

- 新增公开端点：是/否。如是，列出路径和公开原因
- 修改认证/授权逻辑：是/否
- 修改文件上传/下载：是/否
- 新增依赖包：是/否。如是，列出并在 PR 中附安全评估

## 自查清单

- [ ] 本地 lint + type-check 通过
- [ ] 新增代码有测试
- [ ] 前后端 API 字段名一致
- [ ] API 路径精确匹配后端路由
- [ ] 无硬编码密钥/Token
- [ ] 安全检查脚本通过（见 code-review-standards.md 2.2）
- [ ] 单文件 ≤ 500 行
- [ ] 环境变量变更同步到 .env.example

## 测试

- [ ] `pnpm dev` 启动验证通过
- [ ] 新增/修改了哪些测试用例

## 关联 Issue

Closes #xxx
```

### 10.3 大型 PR 额外要求

变更 > 500 行或 > 10 文件：

- 必须说明**为什么不能拆分**（耦合度高 / 一次性重构 / DB schema 变更）
- breaking change 必须包含**迁移指南**
- 审查者可要求分批提交（合理时）

---

## 11. 代码风格速查

### 11.1 后端 Python

| 规则 | 值 | 配置位置 |
| --- | --- | --- |
| 版本 | Python 3.10+ | `pyproject.toml` |
| Lint/Format | ruff | `backend/pyproject.toml` |
| 行长 | 120 | `tool.ruff.line-length` |
| 排除目录 | `library/`, `alembic/versions/`, `code_generator/templates/` | `tool.ruff.exclude` |
| 异步 | FastAPI 路由优先 `async def` | — |
| 类型 | Pydantic models 定义所有 API 数据结构 | — |
| 字符串 | f-string，禁止 `%` 或 `.format()` | — |
| 导入顺序 | 标准库 → 第三方 → 本地，空行分隔 | ruff I rules |

### 11.2 前端 TypeScript

| 规则         | 值                                               | 配置位置            |
| ------------ | ------------------------------------------------ | ------------------- |
| 格式化       | Prettier (printWidth 100, no semi, single quote) | `.prettierrc`       |
| 类型         | `noImplicitAny: true`, `strictNullChecks: true`  | `tsconfig.json`     |
| Lint         | ESLint + typescript-eslint + eslint-plugin-vue   | `eslint.config.mjs` |
| Store        | `storeToRefs()` from `@/store`（非 pinia 原生）  | —                   |
| API 响应     | `res.data ?? defaultValue` 空值兜底              | —                   |
| 组件         | `<script setup lang="ts">`                       | —                   |
| 组件自动注册 | unplugin-vue-components                          | `vite.config.ts`    |
| 禁止         | `await import('element-plus')`, 隐式 `any`       | —                   |

---

## 12. 度量与持续改进

### 12.1 跟踪指标

| 指标                       | 当前值 | Q3 目标    | Q4 目标 |
| -------------------------- | ------ | ---------- | ------- |
| 后端测试覆盖率             | 56%    | 70%        | 80%     |
| 前端 any 类型数量          | 175    | < 100      | < 30    |
| PR 平均审查时长            | —      | < 24h      | < 12h   |
| Blocker 检出率（审查阶段） | —      | > 80%      | > 95%   |
| 安全漏洞（该季度新增）     | —      | 0 CRITICAL | 0 HIGH+ |
| 代码重复率                 | —      | < 5%       | < 3%    |

### 12.2 审查回顾（每月）

每月底进行审查回顾，分析：

- 哪些类型的 Blocker 最频繁？（针对性增强 CI 检查）
- 审查时长是否健康？（审查者过载 → 增加审查者）
- 哪些规则被频繁豁免？（规则可能不合理，需要调整）

### 12.3 规则演进

本标准的修改流程：

1. 提出修改建议（PR 或 Issue）
2. 团队讨论（至少 2 个工作日）
3. 达成共识后更新本标准
4. 更新版本号和日期

---

## 附录

### A. 相关文档

| 文档                               | 用途                                    |
| ---------------------------------- | --------------------------------------- |
| `security-audit-report.md`         | 最近一次安全审计报告（2026-06-08）      |
| `docs/api-conventions.md`          | API 设计约定（双轨制路由、响应格式）    |
| `docs/frontend-conventions.md`     | 前端架构约定（Store、Composable、权限） |
| `docs/architecture-rules.md`       | 架构规则（DDD 模块、分层约束）          |
| `docs/development-rules.md`        | 开发规范                                |
| `CODE_WIKI.md`                     | 项目代码 Wiki（技术栈、架构概览）       |
| `DESIGN.md`                        | 设计系统规范                            |
| `CONTRIBUTING.md`                  | 贡献指南                                |
| `.github/PULL_REQUEST_TEMPLATE.md` | PR 模板                                 |

### B. 工具链配置索引

| 工具        | 配置位置                                               | 作用                 |
| ----------- | ------------------------------------------------------ | -------------------- |
| ruff        | `backend/pyproject.toml` → `[tool.ruff]`               | Python lint + format |
| bandit      | CI 内联（`bandit -r backend/ -ll`）                    | Python 安全扫描      |
| eslint      | `eslint.config.mjs`                                    | JS/TS/Vue lint       |
| prettier    | `.prettierrc`                                          | 代码格式化           |
| stylelint   | `.stylelintrc` 或 `package.json`                       | CSS/SCSS lint        |
| vitest      | `vitest.config.ts`                                     | 前端测试             |
| pytest      | `backend/pyproject.toml` → `[tool.pytest.ini_options]` | 后端测试             |
| coverage    | `backend/pyproject.toml` → `[tool.coverage.*]`         | 后端覆盖率           |
| vue-tsc     | `tsconfig.json`                                        | 前端类型检查         |
| husky       | `.husky/pre-commit`, `.husky/commit-msg`               | Git hooks            |
| commitlint  | `commitlint.config.cjs`                                | commit message 规范  |
| lint-staged | `package.json` → `lint-staged`                         | 暂存区检查           |

### C. 审查速查卡（可打印）

```
┌─────────────────────────────────────────────────────────────────┐
│  🔍 CODE REVIEW CHEATSHEET — art-supabase-pro v4.0.0           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  🔴 BLOCKER — 零容忍                                            │
│  □ SQL 注入（参数化查询）                                        │
│  □ XSS（v-html + DOMPurify）                                    │
│  □ 认证绕过（新端点加入白名单检查）                              │
│  □ 路径穿越（文件操作路径校验）                                  │
│  □ 硬编码密钥/Token                                              │
│  □ 命令注入（subprocess shell=True）                            │
│  □ 数据丢失风险（DELETE 无确认、UPDATE 无 WHERE）               │
│                                                                 │
│  🟡 SUGGESTION — 重点关注                                       │
│  □ 前后端字段名一致（P1）                                        │
│  □ request.json() try/except（P2）                              │
│  □ API 路径精确匹配，不依赖 proxy 兜底（P3）                    │
│  □ 禁止新增 any 类型（P4）                                       │
│  □ N+1 查询（循环内调 DB/API）                                   │
│  □ 计算密集端点无超时控制（P10）                                 │
│  □ 外部 API 调用无重试/熔断                                      │
│  □ 数据视图缺 loading/error/empty 三态（P9）                    │
│                                                                 │
│  🛠 快速安全检查:                                                │
│  grep -rn "execute.*f['\"]" backend/                            │
│  grep -rn "shell=True" backend/                                 │
│  grep -rn "v-html" src/                                         │
│  grep -rnP "(secret|password|token)=['\"]" backend/ src/        │
│                                                                 │
│  ⏱ SLA: S≤12h M≤24h L≤48h XL≤72h                              │
└─────────────────────────────────────────────────────────────────┘
```

---

---

---

## 13. 本地审查自动化脚本

### 13.1 一键检查 (`scripts/pr_review.py`)

每次提交 PR 前，开发者运行本地审查脚本，在 push 前拦截常见问题：

```bash
# 基本用法 — 检查当前分支 vs main 的变更
python scripts/pr_review.py

# 对比 develop 分支
python scripts/pr_review.py --base develop

# 仅安全检查（最快）
python scripts/pr_review.py --security-only

# 检查指定目录
python scripts/pr_review.py --files backend/routers/market/ src/views/quant-analysis/

# CI 模式（JSON 输出 + 非零退出码）
python scripts/pr_review.py --ci
```

### 13.2 脚本检查项对照

| 检查维度       | 覆盖问题                      | CODE_REVIEW_STANDARDS 对应 |
| -------------- | ----------------------------- | -------------------------- |
| SQL 注入检测   | f-string 拼接 SQL             | §2.1 注入攻击              |
| 命令注入检测   | `shell=True`                  | §2.1 注入攻击              |
| XSS 检测       | `v-html` + `innerHTML`        | §2.1 XSS                   |
| 硬编码密钥     | secret/password/token 明文    | §2.1 数据泄露              |
| 路径穿越       | 文件上传路径拼接              | §2.1 路径安全              |
| URL 注入       | `window.open` / `router.push` | §2.1 URL 注入              |
| request.json() | 空 body try/except            | §9 P2                      |
| any 类型       | 新增 any 声明                 | §9 P4                      |
| Store 解构     | 响应性丢失                    | §9 P8                      |

### 13.3 集成到 Git Hook

建议将审查脚本加入 pre-push hook（仅检查变更文件，速度快）：

```bash
# .husky/pre-push
python scripts/pr_review.py --security-only --ci
if [ $? -ne 0 ]; then
  echo "❌ 安全检查未通过，push 被阻止。修复后再试。"
  exit 1
fi
```

---

---

## 14. 审查者 SOP（标准操作流程）

### 14.1 审查前准备（5 分钟）

```
□ 读 PR 标题 + 描述 → 理解变更目的
□ 检查 CI 状态 → 全绿才能进入人工审查
□ 运行本地检查 → python scripts/pr_review.py --base main
□ 确认 PR 大小 → S/M/L/XL（超过 500 行建议分批审）
```

### 14.2 审查执行（15-60 分钟）

**第 1 遍：安全扫描（5 分钟）**

```
□ 认证：新端点是否加入认证链？
□ 注入：SQL / 命令 / URL 注入检查
□ 数据：敏感信息是否脱敏？错误信息不暴露堆栈
□ 文件：上传接口有路径校验 + 类型检查 + 大小限制
```

**第 2 遍：正确性与架构（10-30 分钟）**

```
□ 逻辑：边界条件、空值、并发、事务
□ 架构：DDD 分层合规、CQRS 模式、双轨制路由
□ API：契约一致性、前后端字段对齐、响应格式
□ 数据：迁移可回滚、索引合理、N+1 查询
```

**第 3 遍：可维护性（5-15 分钟）**

```
□ 命名：3 秒内理解、语义清晰
□ 结构：单文件 ≤ 500 行、单函数 ≤ 50 行
□ 重复：≥ 3 处相同逻辑 → 提取
□ 测试：关键路径有覆盖、边界条件有断言
```

### 14.3 审查后提交（一次性完成）

```
□ 写完所有评论 → 一次性提交（不 drip-feed）
□ 每条评论：级别 + 类别 + 位置 + 原因 + 建议
□ 明确表态：Approve / Request Changes / Comment
□ 超时未响应 → @mention 或升级
```

### 14.4 审查决策矩阵

| 场景                            | 决策                           |
| ------------------------------- | ------------------------------ |
| 只有 Nit，无 Blocker/Suggestion | ✅ Approve                     |
| 有 Suggestion，作者给了合理解释 | ✅ Approve（接受理由）         |
| 有 Blocker                      | ❌ Request Changes             |
| 不理解代码意图                  | 💬 Comment（先提问）           |
| PR 过大无法审查                 | ❌ Request Changes（要求拆分） |
| 安全问题                        | ❌ Request Changes（不得豁免） |

---

---

## 15. 审查者轮值与责任

### 15.1 日常审查职责

| 角色           | 职责                                          | 频次    |
| -------------- | --------------------------------------------- | ------- |
| **PR 作者**    | 本地自查通过、PR 描述完整、及时响应评论       | 每次 PR |
| **主审查者**   | 按 SOP 完成审查、SLA 内响应、最终的 Approve   | 每次 PR |
| **安全审查者** | 安全相关 PR 的专项审查（认证/权限/文件/依赖） | 安全 PR |
| **架构审查者** | 架构变更 PR 的合规审查（DDD/CQRS/路由/迁移）  | 架构 PR |

### 15.2 审查优先级

```
1. [HOTFIX] PR → 立即审查（≤ 2h）
2. 安全相关 PR → 优先审查（≤ 12h）
3. 小 PR (S) → 优先审查（快速流转）
4. 阻塞性 PR（其他 PR 依赖）→ 尽快审查
5. 日常功能 PR → 正常 SLA
6. 重构 PR → 可适当延迟（≤ 48h）
```

### 15.3 审查负荷建议

- 每人每天不超过 **3 个 PR** 审查
- 单次审查不超过 **500 行**（超过则分批）
- 每周至少参与 **1 次审查**
- 审查意见被采纳率 < 50% → 可能是吹毛求疵或沟通问题

---

---

## 16. 度量仪表盘

### 16.1 每周跟踪指标

审查完成后，每周记录以下数据（可在 PR Review 工作流评论中自动汇总）：

| 指标               | 计算方法                            | 健康值 |
| ------------------ | ----------------------------------- | ------ |
| **平均审查时长**   | PR open → first review 时间         | < 24h  |
| **平均修复轮次**   | PR open → merge 的 review 轮数      | ≤ 2 轮 |
| **Blocker 拦截率** | 审查阶段发现的 Blocker / 总 Blocker | > 90%  |
| **审查覆盖率**     | 有人审的 PR / 总 PR                 | 100%   |
| **SLA 达标率**     | SLA 内完成审查的 PR / 总 PR         | > 90%  |
| **安全漏洞数**     | 该月新增 CRITICAL / HIGH            | 0      |

### 16.2 月度审查回顾

每月底进行 30 分钟审查回顾：

```
□ 高频 Blocker 类型分析 → 是否需要增强 CI 自动检查？
□ 审查时长趋势 → 审查者是否过载？需要增加人手？
□ 规则豁免统计 → 哪些规则被频繁跳过？规则是否合理？
□ 误报统计 → pr_review.py 的检查是否需要调整？
□ 文档时效性 → CODE_REVIEW_STANDARDS 是否需要更新？
```

### 16.3 Q3 2026 目标

| 指标                 | 当前         | Q3 目标       |
| -------------------- | ------------ | ------------- |
| 后端测试覆盖率       | 56%          | 70%           |
| 前端 any 类型        | 175          | < 80          |
| PR 平均审查时长      | —            | < 18h         |
| Blocker 检出率       | —            | > 90%         |
| 安全漏洞（季度新增） | 3 CRITICAL   | 0             |
| 审查自动化覆盖率     | 0%（新脚本） | > 60% PR 使用 |

---

---

## 17. 数据源隔离审查清单（Blocker 级）

数据写入相关改动必须对照以下 4 项，任一不通过即阻断合入（详见 `docs/architecture/architecture-rules.md` §19 与 `docs/ADR/ADR-021-source-isolation.md`）。

| # | 检查点 | 为什么 | 阻断级别 |
| --- | --- | --- | --- |
| 1 | 数据表是否含不可变 `source` 列 | 缺 `source` 无法溯源、混源无法隔离 | 阻断 |
| 2 | `DELETE`/`TRUNCATE` 是否限定 `source`（多源表） | 整表删写会清掉他源数据 | 阻断 |
| 3 | `UNIQUE` 是否含 `source` | 防跨源主键冲突、保证单源唯一 | 阻断 |
| 4 | 新写入是否污染他源表 | 跨源并入破坏隔离铁律 | 阻断 |

> **本标准是所有代码审查的基础参考。审查者应根据实际情况灵活运用，但安全规则（第 2 节）不得豁免。**
