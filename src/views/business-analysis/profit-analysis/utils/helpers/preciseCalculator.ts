/**
 * 精确金额计算工具
 *
 * 使用 decimal.js 处理金额计算，避免 JavaScript 浮点数精度问题
 *
 * @module helpers/preciseCalculator
 */

import Decimal from 'decimal.js'

/**
 * 配置 Decimal.js
 * - 精度：20位小数
 * - 舍入模式：四舍五入
 */
Decimal.set({
  precision: 20,
  rounding: Decimal.ROUND_HALF_UP
})

/**
 * 数字输入类型
 */
export type NumberInput = number | string | Decimal

/**
 * 精确金额计算器
 *
 * 提供高精度的金额计算方法，避免浮点数误差
 */
export class PreciseCalculator {
  /**
   * 转换为 Decimal
   */
  static toDecimal(value: NumberInput): Decimal {
    if (value instanceof Decimal) {
      return value
    }
    return new Decimal(value || 0)
  }

  /**
   * 加法
   *
   * @param a - 加数
   * @param b - 加数
   * @returns 和
   *
   * @example
   * ```typescript
   * PreciseCalculator.add(0.1, 0.2) // 0.3（精确）
   * // 而不是 0.30000000000000004
   * ```
   */
  static add(a: NumberInput, b: NumberInput): Decimal {
    return this.toDecimal(a).plus(this.toDecimal(b))
  }

  /**
   * 减法
   *
   * @param a - 被减数
   * @param b - 减数
   * @returns 差
   */
  static subtract(a: NumberInput, b: NumberInput): Decimal {
    return this.toDecimal(a).minus(this.toDecimal(b))
  }

  /**
   * 乘法
   *
   * @param a - 乘数
   * @param b - 乘数
   * @returns 积
   *
   * @example
   * ```typescript
   * PreciseCalculator.multiply(0.1, 0.2) // 0.02（精确）
   * // 而不是 0.020000000000000004
   * ```
   */
  static multiply(a: NumberInput, b: NumberInput): Decimal {
    return this.toDecimal(a).times(this.toDecimal(b))
  }

  /**
   * 除法
   *
   * @param a - 被除数
   * @param b - 除数
   * @returns 商
   *
   * @example
   * ```typescript
   * PreciseCalculator.divide(1, 3) // 0.33333333333333333333（20位精度）
   * ```
   */
  static divide(a: NumberInput, b: NumberInput): Decimal {
    const divisor = this.toDecimal(b)
    if (divisor.isZero()) {
      return new Decimal(0)
    }
    return this.toDecimal(a).dividedBy(divisor)
  }

  /**
   * 转换为数字（保留指定小数位）
   *
   * @param value - Decimal 值
   * @param decimalPlaces - 小数位数（默认 2）
   * @returns 数字
   */
  static toNumber(value: Decimal, decimalPlaces: number = 2): number {
    return value.toDecimalPlaces(decimalPlaces).toNumber()
  }

  /**
   * 转换为字符串（保留指定小数位）
   *
   * @param value - Decimal 值
   * @param decimalPlaces - 小数位数（默认 2）
   * @returns 字符串
   */
  static toString(value: Decimal, decimalPlaces: number = 2): string {
    return value.toDecimalPlaces(decimalPlaces).toString()
  }

  /**
   * 批量求和
   *
   * @param values - 数值数组
   * @returns 总和
   *
   * @example
   * ```typescript
   * PreciseCalculator.sum([0.1, 0.2, 0.3]) // 0.6（精确）
   * ```
   */
  static sum(values: NumberInput[]): Decimal {
    return values.reduce<Decimal>((acc, val) => acc.plus(this.toDecimal(val)), new Decimal(0))
  }

  /**
   * 比较大小
   *
   * @param a - 数值 a
   * @param b - 数值 b
   * @returns -1: a < b, 0: a = b, 1: a > b
   */
  static compare(a: NumberInput, b: NumberInput): number {
    return this.toDecimal(a).comparedTo(this.toDecimal(b))
  }

  /**
   * 判断是否相等
   *
   * @param a - 数值 a
   * @param b - 数值 b
   * @returns 是否相等
   */
  static equals(a: NumberInput, b: NumberInput): boolean {
    return this.toDecimal(a).equals(this.toDecimal(b))
  }

  /**
   * 判断是否大于
   */
  static greaterThan(a: NumberInput, b: NumberInput): boolean {
    return this.toDecimal(a).greaterThan(this.toDecimal(b))
  }

  /**
   * 判断是否小于
   */
  static lessThan(a: NumberInput, b: NumberInput): boolean {
    return this.toDecimal(a).lessThan(this.toDecimal(b))
  }

  /**
   * 取最大值
   */
  static max(...values: NumberInput[]): Decimal {
    if (values.length === 0) return new Decimal(0)
    return Decimal.max(...values.map((v) => this.toDecimal(v)))
  }

  /**
   * 取最小值
   */
  static min(...values: NumberInput[]): Decimal {
    if (values.length === 0) return new Decimal(0)
    return Decimal.min(...values.map((v) => this.toDecimal(v)))
  }

  /**
   * 取绝对值
   */
  static abs(value: NumberInput): Decimal {
    return this.toDecimal(value).abs()
  }

  /**
   * 幂运算
   *
   * @param base - 底数
   * @param exponent - 指数
   * @returns 幂
   */
  static pow(base: NumberInput, exponent: NumberInput): Decimal {
    return this.toDecimal(base).pow(this.toDecimal(exponent))
  }

  /**
   * 开方
   *
   * @param value - 被开方数
   * @returns 平方根
   */
  static sqrt(value: NumberInput): Decimal {
    return this.toDecimal(value).sqrt()
  }
}

/**
 * 金额计算专用工具
 *
 * 基于 PreciseCalculator，提供业务相关的金额计算方法
 */
export class AmountCalculator {
  /**
   * 计算合同金额
   *
   * 合同金额 = 单价 × 重量
   *
   * @param unitPrice - 单价（元/吨）
   * @param weight - 重量（吨）
   * @returns 合同金额（元）
   */
  static calculateContractAmount(unitPrice: NumberInput, weight: NumberInput): number {
    const result = PreciseCalculator.multiply(unitPrice, weight)
    return PreciseCalculator.toNumber(result, 2)
  }

  /**
   * 计算付款金额
   *
   * 付款金额 = 合同金额 × 比例 × 汇率
   *
   * @param contractAmount - 合同金额
   * @param ratio - 付款比例（%）
   * @param exchangeRate - 汇率
   * @returns 付款金额（元）
   */
  static calculatePaymentAmount(
    contractAmount: NumberInput,
    ratio: NumberInput,
    exchangeRate: NumberInput
  ): number {
    const ratioDecimal = PreciseCalculator.divide(ratio, 100)
    const amountForeign = PreciseCalculator.multiply(contractAmount, ratioDecimal)
    const result = PreciseCalculator.multiply(amountForeign, exchangeRate)
    return PreciseCalculator.toNumber(result, 2)
  }

  /**
   * 计算资金成本
   *
   * 资金成本 = 金额 × (天数 / 365) × 费率
   *
   * @param amount - 金额（元）
   * @param days - 天数
   * @param rate - 费率（小数形式，如 0.05 表示 5%）
   * @returns 资金成本（元）
   */
  static calculateFundCost(amount: NumberInput, days: NumberInput, rate: NumberInput): number {
    const daysRatio = PreciseCalculator.divide(days, 365)
    const temp = PreciseCalculator.multiply(amount, daysRatio)
    const result = PreciseCalculator.multiply(temp, rate)
    return PreciseCalculator.toNumber(result, 2)
  }

  /**
   * 计算税费
   *
   * 税费 = 金额 × 税率
   *
   * @param amount - 金额（元）
   * @param taxRate - 税率（小数形式）
   * @returns 税费（元）
   */
  static calculateTax(amount: NumberInput, taxRate: NumberInput): number {
    const result = PreciseCalculator.multiply(amount, taxRate)
    return PreciseCalculator.toNumber(result, 2)
  }

  /**
   * 计算百分比
   *
   * 百分比 = (部分 / 总数) × 100
   *
   * @param part - 部分
   * @param total - 总数
   * @returns 百分比（%）
   */
  static calculatePercentage(part: NumberInput, total: NumberInput): number {
    if (PreciseCalculator.equals(total, 0)) {
      return 0
    }
    const ratio = PreciseCalculator.divide(part, total)
    const result = PreciseCalculator.multiply(ratio, 100)
    return PreciseCalculator.toNumber(result, 2)
  }

  /**
   * 计算年化收益率
   *
   * 年化收益率 = (1 + 收益率)^(365/天数) - 1
   *
   * @param returnRate - 收益率（小数形式）
   * @param days - 天数
   * @returns 年化收益率（小数形式）
   */
  static calculateAnnualizedReturn(returnRate: NumberInput, days: NumberInput): number {
    const onePlusReturn = PreciseCalculator.add(1, returnRate)
    const annualizationFactor = PreciseCalculator.divide(365, days)
    const result = PreciseCalculator.pow(onePlusReturn, annualizationFactor)
    const annualizedReturn = PreciseCalculator.subtract(result, 1)
    return PreciseCalculator.toNumber(annualizedReturn, 6)
  }
}

/**
 * 便捷导出
 */
export const Precise = PreciseCalculator
export const Amount = AmountCalculator
