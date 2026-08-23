/**
 * 因子分析 API 客户端（重构版）
 * =================================
 * 封装 /api/factor/* 端点，统一 Alphalens 因子分析接口。
 *
 * 核心设计：
 *   - DataAPI.get_kline() 作为统一数据入口（走 easy_xt_adapter）
 *   - 单标的分析：/single（自动构建截面）
 *   - 多标的分析：/tear-sheet（手动提供截面）
 *   - 多因子组合：/multi-factor（等权/IR/自定义）
 *   - 统一入口：/analyze（智能路由，可选使用）
 *
 * 端点变更：
 *   - /single-tear-sheet → /single（简化命名）
 *   - 已移除 /prepare, /ic, /returns, /turnover, /event-study（已被 /tear-sheet 包含）
 *   - /analyze 统一入口（可选使用）
 *
 * Vite 代理链路：
 *   /api/v1/factor/* → proxy → http://127.0.0.1:8002/api/v1/factor/*
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { post: apiPost, get: apiGet } = createApi(API_PREFIX.FACTOR)

// ── 类型定义 ─────────────────────────────────────────────────────

export interface FactorCatalogItem {
  value: string
  label: string
  description: string
  category: string
  implemented: boolean
}

export interface FactorCatalogResult {
  items: FactorCatalogItem[]
  total: number
  implemented: number
  target_total: number
}

export interface PriceItem {
  date: string
  asset: string
  close: number
}

export interface FactorItem {
  date: string
  asset: string
  factor: number
}

export interface SingleFactorRequest {
  symbol: string
  factor_name: string
  period?: string
  count?: number
  forward_days?: number
  quantiles?: number
  periods?: number[]
  source?: string
  n_peers?: number
}

export interface SingleFactorResult {
  symbol: string
  factor_name: string
  kline: Array<Record<string, unknown>>
  factor_values: (number | null)[]
  factor_stats: Record<string, unknown>
  n_peers: number
  peer_symbols: string[]
  all_factors: Array<Record<string, unknown>>
  tear_sheet: TearSheetResult | null
  cross_section_mode?: 'full' | 'degraded'
  quality_score?: number | null
  quality_grade?: string
}

export interface PrepareResult {
  status: string
  summary: {
    n_observations: number
    n_dates: number
    n_assets: number
    n_quantiles: number
    periods_days: number[]
    forward_columns: string[]
  }
}

export interface ICSummary {
  mean: number
  std: number
  ir: number
  positive_rate: number
  n_obs: number
}

export interface ICAnalysisResult {
  status: string
  ic_summary: Record<string, ICSummary>
  ic_timeseries: Record<string, Array<{ date: string; value: number }>>
  mean_ic_by_period: Record<string, unknown>
}

export interface ReturnsAnalysisResult {
  status: string
  quantile_returns: Record<string, Record<string, number | null>>
  std_error: Record<string, Record<string, number | null>>
  alpha_beta: Record<
    string,
    { alpha: number; beta: number; alpha_t_stat: number; r_squared: number }
  >
  cumulative_returns: Record<string, Array<{ date: string; value: number }>>
}

export interface TurnoverAnalysisResult {
  status: string
  quantile_turnover: Record<
    string,
    Array<{
      quantile: number
      values: Array<{ date: string; turnover: number }>
      mean: number
    }>
  >
  factor_autocorrelation: Record<
    string,
    {
      mean: number
      timeseries: Array<{ date: string; autocorr: number }>
    }
  >
}

export interface EventStudyResult {
  event_curves: Record<string, Record<string, Array<{ date: string; value: number }>>>
  quantiles: number
  periods: number[]
}

export interface TearSheetResult {
  engine_info: { quantiles: number; periods: number[]; alphalens_available: boolean }
  prepare: PrepareResult
  ic_analysis: ICAnalysisResult
  returns_analysis: ReturnsAnalysisResult
  turnover_analysis: TurnoverAnalysisResult
}

export interface DemoDataResult {
  prices: PriceItem[]
  factors: FactorItem[]
  n_prices: number
  n_factors: number
  assets: string[]
}

export interface CorrelationResult {
  factors: string[]
  factor_ids: string[]
  correlation_matrix: number[][]
  method: string
  sample_size: number
}

export interface ExportPDFResult {
  pdf_base64: string
  filename: string
}

export interface MultiFactorInput {
  name: string
  factorName?: string
  symbol?: string
  sourceType?: 'builtin' | 'library'
  factors: FactorItem[]
  weight?: number
}

export interface RealFactorSeriesRequest {
  symbols: string[]
  period?: string
  count?: number
  factor_name: string
  source?: string
}

export interface RealFactorSeriesResult {
  prices: PriceItem[]
  factors: FactorItem[]
  symbols: string[]
  factor_name: string
  period: string
  count: number
}

export interface UnifiedAnalysisRequest {
  mode: 'single' | 'multi' | 'correlation' | 'orthogonal'
  // 单因子分析参数
  symbol?: string
  factor_name?: string
  period?: string
  count?: number
  n_peers?: number
  // 多因子分析参数
  prices?: PriceItem[]
  factors?: MultiFactorInput[]
  method?: 'equal' | 'ir' | 'custom'
  // 正交化参数
  target_factor?: string
  control_factors?: string[]
  symbols?: string[]
  orthogonal_method?: 'ols' | 'gruca'
  // 通用参数
  quantiles?: number
  periods?: number[]
  source?: string
  demeaned?: boolean
  group_adjust?: boolean
  zero_aware?: boolean
}

export interface MultiFactorResult {
  method: string
  weights: Record<string, number>
  factor_names: string[]
  individual_ic_stats: Record<
    string,
    Record<
      string,
      {
        mean: number
        std: number
        ir: number
        positive_rate: number
        n_obs: number
      }
    >
  >
  composite_ic: ICAnalysisResult
  composite_returns: ReturnsAnalysisResult
  factor_count: number
}

export interface OrthogonalRequest {
  target_factor: string
  control_factors: string[]
  symbols: string[]
  period?: string
  count?: number
  source?: string
  method?: 'ols' | 'gruca'
  quantiles?: number
}

export interface OrthogonalResult {
  target_factor: string
  control_factors: string[]
  method: string
  residual_stats: {
    ic_mean: number
    icir: number
    ic_win_rate: number
    data_points: number
  }
  residual_chart: {
    type: string
    dates: string[]
    values: number[]
    title: string
  }
  incremental_info: {
    incremental_ic: number
    incremental_icir: number
    explained_ratio: number
  }
  redundancy_test: {
    vif: number
    tolerance: number
    is_redundant: boolean
  }
}

export interface FactorDefinitionItem {
  id: string
  name: string
  description: string
  category: string
  code_type: string
  code: string
  direction: string
  asset_class: string
  tags: string[]
  builtin_name?: string
  latest_ic_mean?: number
  latest_icir?: number
  latest_grade?: string
  created_at: string
  updated_at: string
}

// ── API 方法 ─────────────────────────────────────────────────────

export interface RegistryStats {
  total: number
  implemented: number
  by_source: Record<string, number>
}

export interface RegistryFileItem {
  value: string
  label: string
  description: string
  category: string
  source: string
  implemented: boolean
  formula: string
  code_type: string
}

export interface RegistrySourceResult {
  name: string
  label: string
  description: string
  category: string
  formula: string
  source: string
  code_type: string
  source_code: string
  implemented: boolean
}

export const factorApi = {
  /** 获取后端因子目录 */
  getCatalog() {
    return apiGet<FactorCatalogResult>('/catalog')
  },

  /** 统一因子注册表统计 */
  getRegistryStats() {
    return apiGet<RegistryStats>('/registry-stats')
  },

  /** 因子文件列表（按来源筛选） */
  getRegistryFiles(source?: string) {
    return apiGet<{ items: RegistryFileItem[]; total: number }>(
      '/registry-files',
      source ? { source } : undefined
    )
  },

  /** 获取因子源码（供 Monaco 编辑器加载） */
  getRegistrySource(factorName: string) {
    return apiGet<RegistrySourceResult>(`/registry-source/${factorName}`)
  },

  /** 引擎状态检查 */
  checkStatus() {
    return apiGet<{ available: boolean; alphalens_loaded: boolean }>('/status')
  },

  /** 获取演示截面数据 */
  getDemoData(nAssets = 20, nDates = 250) {
    return apiGet<DemoDataResult>('/demo', {
      n_assets: nAssets,
      n_dates: nDates
    })
  },

  /** 单因子分析（单标的，自动构建截面）*/
  analyzeSingle(data: SingleFactorRequest) {
    return apiPost<SingleFactorResult>('/single', data)
  },

  /** 统一分析入口（智能路由）*/
  analyze(data: UnifiedAnalysisRequest) {
    return apiPost<SingleFactorResult | MultiFactorResult | CorrelationResult>('/analyze', data)
  },

  /** 完整 Tear Sheet（多标的截面分析）*/
  runTearSheet(data: {
    prices: PriceItem[]
    factors: FactorItem[]
    quantiles?: number
    periods?: number[]
    demeaned?: boolean
    group_adjust?: boolean
    zero_aware?: boolean
  }) {
    return apiPost<TearSheetResult>('/tear-sheet', data)
  },

  /** 真实多资产因子序列生成（按 symbols + factor_name）*/
  getRealFactorSeries(data: RealFactorSeriesRequest) {
    return apiPost<RealFactorSeriesResult>('/real-factor-series', data)
  },

  /** 多因子相关性矩阵 */
  getCorrelation(data: { factors: MultiFactorInput[]; method?: 'spearman' | 'pearson' }) {
    return apiPost<CorrelationResult>('/correlation', data)
  },

  /** 导出 PDF 报告 */
  exportPDF(data: {
    factor_name: string
    symbol: string
    period: string
    ic_stats?: Record<string, number>
    factor_stats?: Array<{ name: string; value: string | number }>
    ic_series?: number[]
  }) {
    return apiPost<ExportPDFResult>('/export/pdf', data)
  },

  /** 多因子组合分析（等权 / IR加权 / 自定义）*/
  analyzeMultiFactor(data: {
    prices: PriceItem[]
    factors: MultiFactorInput[]
    method?: 'equal' | 'ir' | 'custom'
    quantiles?: number
    periods?: number[]
    demeaned?: boolean
    group_adjust?: boolean
    zero_aware?: boolean
  }) {
    return apiPost<MultiFactorResult>('/multi-factor', data)
  },

  /** 因子正交化分析 */
  analyzeOrthogonal(data: OrthogonalRequest) {
    return apiPost<OrthogonalResult>('/orthogonal', data)
  },

  /** 批量因子扫描（C5：一次请求计算所有因子 IC + 评分）*/
  batchScan(data: {
    symbol: string
    period?: string
    count?: number
    forward_days?: number
    quantiles?: number
    periods?: number[]
    source?: string
    factor_names?: string[]
  }) {
    return apiPost<{
      results: Array<{
        factorName: string
        label: string
        category: string
        icMean: number
        icir: number
        icWinRate: number
        qualityScore: number
        qualityGrade: string
        error: string | null
      }>
      total: number
      successCount: number
      failCount: number
    }>('/batch-scan', data)
  },

  /** 获取行业分类映射（C6：用于行业中性化）*/
  getIndustryClassification() {
    return apiGet<{
      mapping: Record<string, string>
      industries: string[]
      total_stocks: number
      total_industries: number
    }>('/industry-classification')
  },

  /** 导出因子定义为 Python 文件（C2）*/
  exportPython(data: {
    factor_name: string
    code?: string
    code_type?: string
    description?: string
    category?: string
  }) {
    return apiPost<{ filename: string; content: string }>('/export/python', data)
  },

  // ── 已废弃的端点（保留兼容性，内部调用新端点）────────────────────

  /** @deprecated 使用 analyzeSingle 替代 */
  runSingleTearSheet(data: SingleFactorRequest) {
    return this.analyzeSingle(data)
  },

  // ── 因子编辑器端点 ─────────────────────────────────────────────────────────

  /** 保存因子定义（创建或更新） */
  saveDefinition(data: {
    name: string
    description?: string
    category?: string
    code_type: string
    code: string
    direction?: string
    asset_class?: string
    tags?: string[]
    builtin_name?: string
  }) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
    return apiPost<any>('/definitions', data)
  },

  /** 列出用户因子定义 */
  listDefinitions(category?: string) {
    return apiGet<{ items: unknown[]; total: number }>(
      '/definitions',
      category ? { category } : undefined
    )
  },

  /** 获取单个因子定义 */
  getDefinition(id: string) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
    return apiGet<any>(`/definitions/${id}`)
  },

  /** 删除因子定义 */
  deleteDefinition(id: string) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
    return apiPost<any>(`/definitions/${id}/delete`, {})
  },

  /** 获取因子编辑规则 */
  getEditingRules() {
    return apiGet<{
      formula: {
        allowed_operators: Array<{
          name: string
          syntax: string
          parameters: Array<{
            name: string
            type: string
            required: boolean
            default?: string
            description: string
          }>
          return_type: string
          category: string
          level: number
          description: string
          example: string
        }>
        allowed_columns: Array<{ name: string; type: string; description: string }>
        allowed_constants: Array<{ name: string; type: string; value: string }>
        forbidden_patterns: Array<{
          name: string
          severity: string
          message: string
          suggestion?: string
        }>
        type_rules: Array<{ rule: string; message: string; check_method: string }>
      }
      python: {
        allowed_imports: string[]
        forbidden_imports: Array<{
          name: string
          severity: string
          message: string
          suggestion?: string
        }>
        required_class_structure: {
          base_class: string
          required_methods: string[]
          compute_signature: string
        }
        allowed_base_methods: string[]
        forbidden_builtins: Array<{
          name: string
          severity: string
          message: string
          suggestion?: string
        }>
        output_type_rule: { rule: string; message: string; check_method: string }
      }
    }>('/editing-rules')
  },

  /** 测试因子公式 */
  testFormula(data: { formula: string; asset_class?: string; code_type?: string }) {
    return apiPost<{
      valid: boolean
      error?: string
      validation_errors?: Array<{
        rule_id: string
        severity: string
        node_type?: string
        node_repr?: string
        line: number
        column: number
        message: string
        suggestion?: string
      }>
      ic_mean?: number
      icir?: number
      ic_win_rate?: number
      sample_size?: number
      factor_stats?: Record<string, number>
    }>('/test-formula', data)
  },

  /** 获取算子列表 */
  getOperators(level?: number) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
    return apiGet<any>('/operators', level ? { level } : undefined)
  },

  // ── Phase 0 新增：因子组合模型三端点 + 实盘评估 ────────────────────────────

  /** 因子适合性检验（Bartlett + KMO） */
  checkSuitability(data: {
    symbols: string[]
    factor_name: string
    period?: string
    count?: number
    source?: string
  }) {
    return apiPost<{
      bartlett_p: number | null
      kmo: number | null
      n_assets: number
      n_observations: number
      suitable: boolean
    }>('/suitability', data)
  },

  /** 因子载荷矩阵（PCA / EFA） */
  getLoadings(data: {
    symbols: string[]
    factor_name: string
    period?: string
    count?: number
    extract_method?: 'pca' | 'efa'
    rotation?: 'varimax' | 'promax' | 'none'
    source?: string
  }) {
    return apiPost<{
      symbols: string[]
      loadings: number[][]
      explained_variance: number[]
      cumulative_variance: number
      n_components: number
      extract_method: string
      rotation: string
    }>('/loadings', data)
  },

  /** 因子综合评分排名 */
  calcScore(data: {
    symbols: string[]
    factor_name: string
    period?: string
    count?: number
    score_method?: 'variance_weighted' | 'equal' | 'ic_weighted'
    loadings?: number[][]
    explained_variance?: number[]
    source?: string
  }) {
    return apiPost<{
      score_rank: Array<{ rank: number; symbol: string; score: number }>
      weights: number[]
      method: string
      n_assets: number
    }>('/score', data)
  },

  /** 实盘可行性评估（交易成本 + 容量 + 调仓优化） */
  costAnalysis(data: {
    symbol: string
    factor_name: string
    period?: string
    count?: number
    forward_days?: number
    n_peers?: number
    commission?: number
    slippage?: number
    capital?: number
    rebalance_freq?: 'daily' | 'weekly' | 'monthly'
    source?: string
  }) {
    return apiPost<{
      avg_turnover: number
      annualized_turnover: number
      turnover_series: number[]
      rebalance_freq: string
      gross_return_annualized: number
      net_return_annualized: number
      capacity_rmb: number
      cost_ratio: number
      commission: number
      slippage: number
      capital: number
      rebalance_optimization: {
        frequencies: Array<{
          freq: string
          label: string
          gross: number
          turnover: number
          cost: number
          net: number
          optimal: boolean
        }>
        optimal: string
      }
      cost_sensitivity: {
        commissions: string[]
        slippages: string[]
        net_returns: number[][]
      }
    }>('/cost-analysis', data)
  },

  /** 因子稳定性分析（Phase 1） */
  robustnessAnalysis(data: {
    symbol: string
    factor_name: string
    period?: string
    count?: number
    forward_days?: number
    source?: string
  }) {
    return apiPost<{
      rolling_ic: {
        ic_series: (number | null)[]
        windows: Record<
          string,
          {
            ic_mean: number | null
            icir: number | null
            win_rate: number | null
            n: number
          }
        >
      }
      regime_split: {
        regimes: Record<
          string,
          {
            ic_mean: number
            icir: number
            win_rate: number
            n: number
          }
        >
      }
      subgroup_ic: {
        subgroups: Array<{
          label: string
          ic_mean: number
          icir: number
          win_rate: number
          n: number
        }>
      }
      sensitivity: {
        windows: string[]
        forward_days: string[]
        heatmap: (number | null)[][]
      }
    }>('/robustness', data)
  },

  /** 因子聚类分析（Phase 1） */
  clustering(data: {
    loadings: number[][]
    labels?: string[]
    method?: string
    n_clusters?: number | null
  }) {
    return apiPost<{
      labels: string[]
      cluster_ids: number[]
      n_clusters: number
      linkage: number[][]
      dendro_order: number[]
      method: string
    }>('/clustering', data)
  },

  /** 因子归因分析（Phase 1） */
  attribution(data: {
    loadings: number[][]
    explained_variance: number[]
    score_rank: Array<{ symbol: string; score: number; components?: number[] }>
    factor_names?: string[] | null
  }) {
    return apiPost<{
      factor_names: string[]
      contributions: number[]
      contribution_pct: number[]
      top_factor: string | null
      top_contribution_pct: number
      score_variance: number
    }>('/attribution', data)
  },

  // ── Phase 2 新增：生命周期 + Bootstrap + 事件驱动 ──────────────────────────

  /** 因子生命周期分析（PELT 变点检测 + 滚动IC） */
  lifecycleAnalysis(data: {
    symbol: string
    factor_name: string
    period?: string
    count?: number
    forward_days?: number
    source?: string
  }) {
    return apiPost<{
      rolling_ic: {
        ic_series: (number | null)[]
        window: number
      }
      changepoints: {
        changepoints: number[]
        segments: Array<{
          start: number
          end: number
          ic_mean: number | null
          icir: number | null
          n: number
        }>
      }
      lifecycle: {
        total_periods: number
        stable_periods: number
        declining: boolean
        current_phase: 'stable' | 'declining' | 'recovering' | 'unknown'
      }
    }>('/lifecycle', data)
  },

  /** Bootstrap IC 检验 */
  bootstrapAnalysis(data: {
    symbol: string
    factor_name: string
    period?: string
    count?: number
    forward_days?: number
    n_bootstrap?: number
    source?: string
  }) {
    return apiPost<{
      bootstrap: {
        observed_mean: number | null
        bootstrap_mean: number | null
        bootstrap_std: number | null
        p_value: number | null
        ci_lower: number | null
        ci_upper: number | null
        significant: boolean
        distribution: Array<[number, number]>
      }
      confidence: {
        ic_mean: number | null
        ic_std: number | null
        icir: number | null
        ci_lower: number | null
        ci_upper: number | null
        n: number
      }
    }>('/bootstrap', data)
  },

  /** 事件驱动分析 */
  eventStudy(data: {
    symbol: string
    factor_name: string
    period?: string
    count?: number
    n_std?: number
    forward_days?: number
    source?: string
  }) {
    return apiPost<{
      impact: {
        n_events: number
        positive_events: number
        negative_events: number
        avg_fwd_return: number | null
        avg_bwd_return: number | null
        events: Array<{
          index: number
          factor_value: number
          fwd_return: number | null
          bwd_return: number | null
          direction: string
        }>
      }
      curve: {
        dates: string[]
        positive: Array<number | null>
        negative: Array<number | null>
        all: Array<number | null>
      }
    }>('/event-study', data)
  }
}
