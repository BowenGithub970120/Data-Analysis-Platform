# ADR-004: Repository 层引入

| 字段         | 值                                                    |
| ------------ | ----------------------------------------------------- |
| **Status**   | Accepted                                              |
| **Date**     | 2026-05-18                                            |
| **Deciders** | GStack Team                                           |
| **Tags**     | architecture, repository-pattern, testing, decoupling |

## Context

GStack v1.0 早期开发中，Pinia Store 直接调用 Supabase Client 执行数据操作：

```typescript
// 反模式：Store 直接调用 API
export const useBacktestStore = defineStore('backtest', () => {
  const supabase = useSupabaseClient()

  async function fetchJobs() {
    const { data, error } = await supabase
      .from('backtest_jobs')
      .select('*')
      .order('created_at', { ascending: false })
    if (error) throw error
    jobs.value = data
  }
})
```

问题：

1. **紧耦合** — Store 与 Supabase Client 绑定，切换数据源需要改所有 Store
2. **不可 mock** — 单元测试无法 mock `supabase.from()` 链式调用，导致测试依赖真实数据库
3. **职责过重** — Store 既管理状态、又组装查询、又处理错误，违反单一职责
4. **查询散落** — 相同查询在不同 Store 中重复编写（如多个 Store 都查 `backtest_jobs`）
5. **错误处理不一致** — 每个 Store 各自处理 Supabase error，没有统一策略

### 考虑的方案

| 方案                     | 优势                       | 劣势                              |
| ------------------------ | -------------------------- | --------------------------------- |
| **维持现状**             | 无改动成本                 | 紧耦合持续恶化、测试覆盖无法提升  |
| **Service 层**           | 业务逻辑集中               | 与 Pinia Store 的 action 职责重叠 |
| **Repository 层**        | 数据访问抽象、可 mock、DRY | 增加一层抽象、文件数量增加        |
| **Repository + Service** | 完整分层                   | 过度设计，当前规模不需要两层      |

## Decision

引入 **Repository 层**（`src/repositories/`），作为 Store 与数据源之间的抽象层。

### 架构层次

```
┌─────────────────────────────────┐
│  Vue Components                 │  视图层
├─────────────────────────────────┤
│  Pinia Stores                   │  状态管理 + 业务编排
├─────────────────────────────────┤
│  Repositories  ← NEW           │  数据访问抽象
├─────────────────────────────────┤
│  Supabase Client / API Client   │  数据源
└─────────────────────────────────┘
```

### Repository 设计

```typescript
// src/repositories/backtest.repository.ts
export class BacktestRepository {
  constructor(private client: SupabaseClient) {}

  async getJobs(filters?: JobFilters): Promise<BacktestJob[]> {
    let query = this.client
      .from('backtest_jobs')
      .select('*')

    if (filters?.status) query = query.eq('status', filters.status)
    if (filters?.strategyId) query = query.eq('strategy_id', filters.strategyId)

    const { data, error } = await query.order('created_at', { ascending: false })
    if (error) throw new RepositoryError('Failed to fetch jobs', error)
    return data
  }

  async createJob(params: CreateJobParams): Promise<BacktestJob> { ... }
  async updateJobStatus(id: string, status: JobStatus): Promise<void> { ... }
}
```

### 核心规则

1. **Store 只调用 Repository** — 禁止 Store 直接 import Supabase Client
2. **Repository 不管理状态** — Repository 只负责数据 CRUD，不持有响应式状态
3. **统一错误类型** — 所有 Repository 抛出 `RepositoryError`，包含原始 error 和操作上下文
4. **接口 + 实现** — Repository 定义接口，Supabase 实现可替换为其他数据源实现
5. **按域拆分** — 每个业务域一个 Repository 文件，对应其核心实体

### 当前 Repository 清单

| Repository                       | 职责              | 对应域           |
| -------------------------------- | ----------------- | ---------------- |
| `backtest.repository.ts`         | 回测任务 CRUD     | backtest         |
| `market-data.repository.ts`      | 行情数据查询      | market_data      |
| `trading.repository.ts`          | 交易信号/订单     | trading          |
| `strategy.repository.ts`         | 策略/因子管理     | strategies       |
| `monitor.repository.ts`          | 告警/指标查询     | monitor          |
| `auth.repository.ts`             | 用户认证操作      | shared           |
| `article.repository.ts`          | 文章/附件管理     | article          |
| `business.repository.ts`         | 盈亏/保本分析     | business         |
| `crm.repository.ts`              | 客户关系管理      | crm              |
| `inventory.repository.ts`        | 库存管理          | inventory        |
| `crawler.repository.ts`          | 爬虫调度管理      | crawler          |
| `iam.repository.ts`              | 身份认证与权限    | iam              |
| `datacenter.repository.ts`       | 数据中心/基础数据 | datacenter       |
| `futures-discount.repository.ts` | 期货贴水分析      | futures_discount |
| `macro-analysis.repository.ts`   | 宏观分析          | macro_analysis   |
| `dashboard.repository.ts`        | 仪表盘数据        | dashboard        |
| `code-generator.repository.ts`   | 代码生成器        | code_generator   |
| `llm-settings.repository.ts`     | LLM 配置管理      | llm_settings     |
| `ollama.repository.ts`           | 本地大模型集成    | ollama           |
| `scheduler.repository.ts`        | 定时任务管理      | scheduler        |

## Consequences

### 正面

- **Store→API 解耦** — Store 不再直接依赖 Supabase，数据源可替换
- **可 mock 测试** — Repository 接口可轻松 mock，Store 单元测试无需真实数据库
- **查询 DRY** — 相同查询逻辑集中在 Repository，消除 Store 间重复
- **统一错误处理** — `RepositoryError` 统一格式，Store 层可一致处理
- **Services 层覆盖率提升** — Repository 隔离数据访问后，Services 层测试可聚焦业务逻辑

### 负面

- **增加抽象层** — 文件数量增加，简单 CRUD 需要多写一层
- **学习成本** — 新成员需理解 Repository 模式和调用链路
- **过度封装风险** — 如果 Repository 只是薄 wrapper（1:1 透传 Supabase 调用），价值有限

### 缓解措施

- Repository 必须包含 **至少一个增值操作**（查询组装、错误处理、数据转换），不允许纯透传
- 提供 `BaseRepository` 抽象类，封装通用 CRUD 操作，减少子类重复代码
- 通过代码生成器（scaffold 脚本）快速创建 Repository 模板，降低编写成本
- Code review 检查 Store 是否绕过 Repository 直接调用 API

---

**状态更新 (2026-07-26)**: 本 ADR 决策已全面实施。前端 Repository 层已扩展至覆盖全部 19 个 DDD 模块，与后端 DDD 域一一对应。Phase 7 前端深化进一步标准化了数据访问模式：View → Composable → Store → Repository → API 的五层数据流铁律已确立。
