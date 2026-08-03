/**
 * 利润分析模块常量定义
 *
 * 本文件集中管理所有业务常量，便于统一调整和维护
 * 所有硬编码的数字都应该定义为常量，避免魔法数字
 */

// ==================== 时间相关常量 ====================

/**
 * 默认账期天数
 *
 * 用于自动计算结算日期：结算日期 = 最后一次付款日期 + 180天
 * 这是标准的贸易账期，可根据实际业务调整
 */
export const DEFAULT_SETTLEMENT_DAYS = 180

/**
 * 自动保存草稿延迟（毫秒）
 *
 * 用户停止输入后，等待30秒自动保存草稿
 * 避免频繁保存影响性能，同时确保数据不丢失
 */
export const AUTO_SAVE_DELAY = 30000

/**
 * 平年天数
 *
 * 用于资金成本计算中的年化处理
 * 平年有365天
 */
export const DAYS_IN_COMMON_YEAR = 365

/**
 * 闰年天数
 *
 * 用于资金成本计算中的年化处理
 * 闰年有366天（2月有29天）
 */
export const DAYS_IN_LEAP_YEAR = 366

// ==================== 税率相关常量 ====================

/**
 * 印花税率（万分之三）
 *
 * 根据《中华人民共和国印花税法》规定
 * 购销合同的印花税率为万分之三（0.03%）
 *
 * 计算公式：
 * - 采购印花税 = 采购合同金额 × 0.0003
 * - 销售印花税 = 销售合同金额 × 0.0003
 */
export const STAMP_TAX_RATE = 0.0003

/**
 * 城建税及教育费附加率（12%）
 *
 * 组成：
 * - 城市维护建设税：7%
 * - 教育费附加：3%
 * - 地方教育附加：2%
 * - 合计：12%
 *
 * 计算基数：应缴增值税额
 * 公式：城建税及附加 = 应缴增值税 × 12%
 */
export const CONSTRUCTION_TAX_RATE = 0.12

/**
 * 默认关税率（12%）
 *
 * 当数据库中查询不到具体税率时使用的默认值
 * 实际税率应根据商品类别和来源国从数据库获取
 */
export const DEFAULT_TARIFF_RATE = 0.12

/**
 * 默认增值税率（9%）
 *
 * 当数据库中查询不到具体税率时使用的默认值
 * 实际税率应根据商品类别从数据库获取
 *
 * 常见增值税率：
 * - 13%：一般货物
 * - 9%：农产品、图书等
 * - 6%：现代服务业
 */
export const DEFAULT_VAT_RATE = 0.09

// ==================== 银行费用相关常量 ====================

/**
 * 默认银行费率（0.1%）
 *
 * 当数据库中查询不到具体银行费率时使用的默认值
 * 实际费率应根据银行名称从数据库获取
 *
 * 计算公式：手续费 = 付款金额 × 0.001
 */
export const DEFAULT_BANK_FEE_RATE = 0.001

// ==================== 百分比相关常量 ====================

/**
 * 完整百分比（100%）
 *
 * 用于比例计算，确保付款比例或收款比例总和为100%
 *
 * 使用场景：
 * - 计算剩余比例：剩余 = 100 - 已分配比例
 * - 比例转换：小数 = 百分比 / 100
 * - 百分比转小数：小数 = 百分比 / 100
 * - 小数转百分比：百分比 = 小数 × 100
 */
export const FULL_PERCENTAGE = 100

// ==================== 资金相关常量 ====================

/**
 * 最小资金占用额（0.01元）
 *
 * 用于判断资金占用额是否接近0
 * 当净资金占用额 ≤ 0.01元时，认为收款大于付款
 *
 * 这种情况下资金利润率的计算需要特殊处理：
 * - 如果盈利：资金利润率设为极高值
 * - 如果亏损：资金利润率为负
 */
export const MIN_FUND_OCCUPATION = 0.01

/**
 * 最大利润率（9999.99%）
 *
 * 用于标记异常高的资金利润率
 * 当计算出的利润率超过此值时，显示为此上限值
 *
 * 出现极高利润率的情况：
 * - 收款远大于付款（净资金占用接近0）
 * - 持有期很短但利润很高
 */
export const MAX_PROFIT_RATE = 9999.99

/**
 * 最小利润率（-100%）
 *
 * 用于标记亏损超过本金的情况
 * 当计算出的利润率低于此值时，显示为此下限值
 *
 * 出现极低利润率的情况：
 * - 亏损金额超过投入本金
 * - 净资金占用为负但仍然亏损
 */
export const MIN_PROFIT_RATE = -100

/**
 * 最大年化因子（1000）
 *
 * 用于防止持有期过短导致年化计算溢出
 *
 * 年化因子 = 365或366 / 持有期天数
 * 当持有期 < 0.4天时，年化因子 > 1000，此时无法准确年化
 *
 * 例如：
 * - 持有1天：年化因子 = 365
 * - 持有0.5天：年化因子 = 730
 * - 持有0.3天：年化因子 = 1217（超过限制）
 */
export const MAX_ANNUALIZATION_FACTOR = 1000

/**
 * 最大利润率上限（10000%）
 *
 * 用于防止计算异常值
 * 当计算出的利润率超过10000%时，认为是异常值
 *
 * 正常业务的利润率通常在 -50% 到 100% 之间
 * 超过10000%的利润率通常是计算错误或数据异常
 */
export const MAX_PROFIT_RATE_LIMIT = 10000

/**
 * 短周期阈值（30天）
 *
 * 当持有期 < 30天时，使用简单年化而非复利年化
 * 复利年化会显著放大短周期的收益/亏损
 */
export const SHORT_PERIOD_THRESHOLD = 30

/**
 * 年化计算方法
 *
 * - 'compound': 复利年化（默认）- 适用于长周期（> 90天）
 * - 'simple': 简单年化 - 适用于短周期（< 30天）
 *
 * 复利公式：(1 + r)^n - 1
 * 简单公式：r × n
 *
 * 其中 r = 持有期收益率，n = 年化因子
 */
export type AnnualizationMethod = 'compound' | 'simple'

/**
 * 默认年化方法
 */
export const DEFAULT_ANNUALIZATION_METHOD: AnnualizationMethod = 'compound'

// ==================== 列显示控制常量 ====================

/** 列检查项类型 */
export interface ColumnCheckItem {
  prop: string
  label: string
  checked: boolean
  visible: boolean
}

/**
 * 生成利润分析表格列显示控制初始列表
 *
 * 每次调用返回全新数组，避免多个实例共享同一引用
 */
export function createDefaultColumnChecks(): ColumnCheckItem[] {
  return [
    { prop: 'userName', label: '创建人', checked: false, visible: false },
    { prop: 'createTime', label: '创建时间', checked: false, visible: false },
    { prop: 'goodsFactoryNumber', label: '厂号', checked: true, visible: true },
    { prop: 'goodsCategory', label: '品类', checked: true, visible: true },
    { prop: 'businessMode', label: '业务模式', checked: true, visible: true },
    { prop: 'purchaseWeight', label: '重量(吨)', checked: true, visible: true },
    { prop: 'purchaseCost', label: '采购成本', checked: true, visible: true },
    { prop: 'otherTaxCost', label: '其他税费成本', checked: true, visible: true },
    { prop: 'stampTaxCost', label: '印花税成本', checked: true, visible: true },
    { prop: 'warehouseCost', label: '仓储成本', checked: true, visible: true },
    { prop: 'fundCost', label: '资金成本', checked: true, visible: true },
    { prop: 'bankFeesCost', label: '银行费用', checked: true, visible: true },
    { prop: 'totalCost', label: '总成本', checked: true, visible: true },
    { prop: 'revenueBase', label: '营业收入', checked: true, visible: true },
    { prop: 'minSalesPrice', label: '最低销售单价', checked: true, visible: true },
    { prop: 'fundRevenue', label: '资金收益', checked: true, visible: true },
    { prop: 'netProfit', label: '净利润', checked: true, visible: true },
    { prop: 'profitRate', label: '净利率(%)', checked: true, visible: true },
    { prop: 'fundProfitRate', label: '资金利润率(%)', checked: true, visible: true }
  ]
}

// ==================== 图表相关常量 ====================

/**
 * 默认图表显示天数（90天）
 *
 * 成本分析图表默认显示前3个月（约90天）的数据
 * 用户可以通过缩放查看更多数据
 *
 * 如果总天数 ≤ 90天，则显示全部数据
 * 如果总天数 > 90天，则默认显示前90天
 */
export const DEFAULT_CHART_DISPLAY_DAYS = 90

// ==================== 数值精度常量 ====================

/**
 * 金额精度（2位小数）
 *
 * 所有金额相关的数值统一保留2位小数
 *
 * 使用场景：
 * - 采购成本、销售收入
 * - 税费、手续费
 * - 利润、资金成本
 */
export const AMOUNT_PRECISION = 2

/**
 * 汇率精度（4位小数）
 *
 * 汇率需要更高精度，因为小数点后的微小差异会影响大额交易
 *
 * 例如：
 * - 7.2000 vs 7.2001
 * - 对于100万美元的交易，差异为100元人民币
 */
export const EXCHANGE_RATE_PRECISION = 4

/**
 * 重量精度（3位小数）
 *
 * 货物重量统一保留3位小数（精确到公斤）
 *
 * 例如：
 * - 100.123 吨
 * - 0.001 吨 = 1 公斤
 */
export const WEIGHT_PRECISION = 3

/**
 * 百分比精度（2位小数）
 *
 * 所有百分比相关的数值统一保留2位小数
 *
 * 使用场景：
 * - 付款比例、收款比例
 * - 利润率、资金利润率
 * - 税率、费率
 */
export const PERCENTAGE_PRECISION = 2

// ==================== 销售单价自动取数相关常量 ====================

/**
 * 销售单价取数限定数据源（逗号分隔）
 *
 * 综合价格数据中，销售单价自动取数仅依据以下三个数据源：
 * 阿巴圭、必孚数据、牧集数据（排除 酷快 / 牛小号 / niuxiaohao 等）
 * 与 /market-analysis/data 综合价格数据 tab 的筛选语义一致
 */
export const SALES_PRICE_SOURCES = '阿巴圭,必孚数据,牧集数据'
