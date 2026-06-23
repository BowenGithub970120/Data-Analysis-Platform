// ── constants/factor-language.ts ──────────────────────────────────────────
// 因子 DSL 语言元数据常量，供 Monaco tokenizer / autocomplete / hover 使用
// =============================================================================

/**
 * 算子元数据接口
 */
export interface OperatorMeta {
  /** 算子名称，如 MA */
  name: string
  /** 函数签名，如 'MA(S, N)' */
  signature: string
  /** 中文描述 */
  description: string
  /** 分类：core / apply / indicator */
  category: string
  /** 层级：0 核心 / 1 应用 / 2 技术指标 */
  level: 0 | 1 | 2
  /** Monaco snippet 格式，如 'MA(${1:S}, ${2:N})' */
  insertText: string
}

// ── Level 0 核心工具 (27个) ────────────────────────────────────────────────

const LEVEL0_OPERATORS: OperatorMeta[] = [
  {
    name: 'RD',
    signature: 'RD(S, D=3)',
    description: '向下取整到 D 位小数',
    category: 'core',
    level: 0,
    insertText: 'RD(${1:S}, ${2:3})'
  },
  {
    name: 'RET',
    signature: 'RET(S, N=1)',
    description: '收益率，(S - REF(S, N)) / REF(S, N)',
    category: 'core',
    level: 0,
    insertText: 'RET(${1:S}, ${2:1})'
  },
  {
    name: 'REF',
    signature: 'REF(S, N=1)',
    description: '整体向后平移 N 期，即 S.shift(N)',
    category: 'core',
    level: 0,
    insertText: 'REF(${1:S}, ${2:1})'
  },
  {
    name: 'DIFF',
    signature: 'DIFF(S, N=1)',
    description: '差分，S - REF(S, N)',
    category: 'core',
    level: 0,
    insertText: 'DIFF(${1:S}, ${2:1})'
  },
  {
    name: 'STD',
    signature: 'STD(S, N)',
    description: 'N 日标准差',
    category: 'core',
    level: 0,
    insertText: 'STD(${1:S}, ${2:N})'
  },
  {
    name: 'SUM',
    signature: 'SUM(S, N)',
    description: 'N 日求和，rolling(N).sum()',
    category: 'core',
    level: 0,
    insertText: 'SUM(${1:S}, ${2:N})'
  },
  {
    name: 'CONST',
    signature: 'CONST(S)',
    description: '将序列 S 转为常量（截面排名等场景使用）',
    category: 'core',
    level: 0,
    insertText: 'CONST(${1:S})'
  },
  {
    name: 'HHV',
    signature: 'HHV(S, N)',
    description: 'N 日最高值，rolling(N).max()',
    category: 'core',
    level: 0,
    insertText: 'HHV(${1:S}, ${2:N})'
  },
  {
    name: 'LLV',
    signature: 'LLV(S, N)',
    description: 'N 日最低值，rolling(N).min()',
    category: 'core',
    level: 0,
    insertText: 'LLV(${1:S}, ${2:N})'
  },
  {
    name: 'HHVBARS',
    signature: 'HHVBARS(S, N)',
    description: 'N 日内最高值距今天数',
    category: 'core',
    level: 0,
    insertText: 'HHVBARS(${1:S}, ${2:N})'
  },
  {
    name: 'LLVBARS',
    signature: 'LLVBARS(S, N)',
    description: 'N 日内最低值距今天数',
    category: 'core',
    level: 0,
    insertText: 'LLVBARS(${1:S}, ${2:N})'
  },
  {
    name: 'MA',
    signature: 'MA(S, N)',
    description: '简单移动平均，N 日均值',
    category: 'core',
    level: 0,
    insertText: 'MA(${1:S}, ${2:N})'
  },
  {
    name: 'EMA',
    signature: 'EMA(S, N)',
    description: '指数移动平均，alpha=2/(span+1)',
    category: 'core',
    level: 0,
    insertText: 'EMA(${1:S}, ${2:N})'
  },
  {
    name: 'SMA',
    signature: 'SMA(S, N, M=1)',
    description: '简单移动平均变体，SMA = (M*S + (N-M)*SMA[1]) / N',
    category: 'core',
    level: 0,
    insertText: 'SMA(${1:S}, ${2:N}, ${3:1})'
  },
  {
    name: 'DMA',
    signature: 'DMA(S, A)',
    description: '动态移动平均，DMA = A*S + (1-A)*DMA[1]，A 为 0~1 之间平滑因子',
    category: 'core',
    level: 0,
    insertText: 'DMA(${1:S}, ${2:A})'
  },
  {
    name: 'WMA',
    signature: 'WMA(S, N)',
    description: '加权移动平均，权重为 1,2,...,N',
    category: 'core',
    level: 0,
    insertText: 'WMA(${1:S}, ${2:N})'
  },
  {
    name: 'AVEDEV',
    signature: 'AVEDEV(S, N)',
    description: 'N 日平均绝对偏差',
    category: 'core',
    level: 0,
    insertText: 'AVEDEV(${1:S}, ${2:N})'
  },
  {
    name: 'SLOPE',
    signature: 'SLOPE(S, N)',
    description: 'N 日线性回归斜率',
    category: 'core',
    level: 0,
    insertText: 'SLOPE(${1:S}, ${2:N})'
  },
  {
    name: 'FORCAST',
    signature: 'FORCAST(S, N)',
    description: 'N 日线性回归预测值',
    category: 'core',
    level: 0,
    insertText: 'FORCAST(${1:S}, ${2:N})'
  },
  {
    name: 'LAST',
    signature: 'LAST(S, A, B)',
    description: '从第 A 日到第 B 日是否一直满足条件 S',
    category: 'core',
    level: 0,
    insertText: 'LAST(${1:S}, ${2:A}, ${3:B})'
  },
  {
    name: 'DECAYLINEAR',
    signature: 'DECAYLINEAR(S, d)',
    description: '线性衰减加权，权重从 d 到 1 线性递减',
    category: 'core',
    level: 0,
    insertText: 'DECAYLINEAR(${1:S}, ${2:d})'
  },
  {
    name: 'SIGN',
    signature: 'SIGN(S)',
    description: '符号函数，S>0 返回 1，S<0 返回 -1，S=0 返回 0',
    category: 'core',
    level: 0,
    insertText: 'SIGN(${1:S})'
  },
  {
    name: 'SIGNEDPOWER',
    signature: 'SIGNEDPOWER(S, n)',
    description: '保留符号的幂运算，sign(S) * abs(S)^n',
    category: 'core',
    level: 0,
    insertText: 'SIGNEDPOWER(${1:S}, ${2:n})'
  },
  {
    name: 'ABS',
    signature: 'ABS(S)',
    description: '绝对值',
    category: 'core',
    level: 0,
    insertText: 'ABS(${1:S})'
  },
  {
    name: 'LOG',
    signature: 'LOG(S)',
    description: '自然对数',
    category: 'core',
    level: 0,
    insertText: 'LOG(${1:S})'
  },
  {
    name: 'POWER',
    signature: 'POWER(S, n)',
    description: '幂运算，S^n',
    category: 'core',
    level: 0,
    insertText: 'POWER(${1:S}, ${2:n})'
  },
  {
    name: 'DELAY',
    signature: 'DELAY(S, period=1)',
    description: '延迟 period 期，等同于 REF',
    category: 'core',
    level: 0,
    insertText: 'DELAY(${1:S}, ${2:1})'
  },
  {
    name: 'SCALE',
    signature: 'SCALE(S)',
    description: '缩放序列，使总和为 1',
    category: 'core',
    level: 0,
    insertText: 'SCALE(${1:S})'
  },
  {
    name: 'AS_FLOAT',
    signature: 'AS_FLOAT(condition)',
    description: '将布尔条件转为浮点数，True→1.0，False→0.0',
    category: 'core',
    level: 0,
    insertText: 'AS_FLOAT(${1:condition})'
  }
]

// ── Level 1 应用算子 (30个) ────────────────────────────────────────────────

const LEVEL1_OPERATORS: OperatorMeta[] = [
  {
    name: 'RANK',
    signature: 'RANK(series)',
    description: '截面排名，归一化到 [-0.5, 0.5]',
    category: 'apply',
    level: 1,
    insertText: 'RANK(${1:series})'
  },
  {
    name: 'RETURNS',
    signature: 'RETURNS(close, period=1)',
    description: '历史收益率，(close - REF(close, period)) / REF(close, period)',
    category: 'apply',
    level: 1,
    insertText: 'RETURNS(${1:close}, ${2:1})'
  },
  {
    name: 'FUTURE_RETURNS',
    signature: 'FUTURE_RETURNS(close, period=1)',
    description: '未来收益率（前向收益），用于 IC 计算的目标变量',
    category: 'apply',
    level: 1,
    insertText: 'FUTURE_RETURNS(${1:close}, ${2:1})'
  },
  {
    name: 'STDDEV',
    signature: 'STDDEV(series, window=20)',
    description: '滚动窗口标准差',
    category: 'apply',
    level: 1,
    insertText: 'STDDEV(${1:series}, ${2:20})'
  },
  {
    name: 'CORRELATION',
    signature: 'CORRELATION(s1, s2, window=20)',
    description: '两个序列的滚动相关系数',
    category: 'apply',
    level: 1,
    insertText: 'CORRELATION(${1:s1}, ${2:s2}, ${3:20})'
  },
  {
    name: 'MIN',
    signature: 'MIN(s1, s2)',
    description: '逐元素取较小值',
    category: 'apply',
    level: 1,
    insertText: 'MIN(${1:s1}, ${2:s2})'
  },
  {
    name: 'MAX',
    signature: 'MAX(s1, s2)',
    description: '逐元素取较大值',
    category: 'apply',
    level: 1,
    insertText: 'MAX(${1:s1}, ${2:s2})'
  },
  {
    name: 'TS_RANK',
    signature: 'TS_RANK(series, window=20)',
    description: '时序排名，当前值在窗口内的百分位排名',
    category: 'apply',
    level: 1,
    insertText: 'TS_RANK(${1:series}, ${2:20})'
  },
  {
    name: 'DELTA',
    signature: 'DELTA(series, period=1)',
    description: '差值，series - REF(series, period)',
    category: 'apply',
    level: 1,
    insertText: 'DELTA(${1:series}, ${2:1})'
  },
  {
    name: 'ADV',
    signature: 'ADV(volume, window=20)',
    description: '平均日成交量，rolling(window).mean()',
    category: 'apply',
    level: 1,
    insertText: 'ADV(${1:volume}, ${2:20})'
  },
  {
    name: 'TS_MIN',
    signature: 'TS_MIN(series, window=20)',
    description: '滚动窗口最小值',
    category: 'apply',
    level: 1,
    insertText: 'TS_MIN(${1:series}, ${2:20})'
  },
  {
    name: 'TS_MAX',
    signature: 'TS_MAX(series, window=20)',
    description: '滚动窗口最大值',
    category: 'apply',
    level: 1,
    insertText: 'TS_MAX(${1:series}, ${2:20})'
  },
  {
    name: 'TS_ARGMAX',
    signature: 'TS_ARGMAX(series, window)',
    description: '滚动窗口内最大值的位置（距今天数）',
    category: 'apply',
    level: 1,
    insertText: 'TS_ARGMAX(${1:series}, ${2:window})'
  },
  {
    name: 'TS_ARGMIN',
    signature: 'TS_ARGMIN(series, window=20)',
    description: '滚动窗口内最小值的位置（距今天数）',
    category: 'apply',
    level: 1,
    insertText: 'TS_ARGMIN(${1:series}, ${2:20})'
  },
  {
    name: 'TS_MEAN',
    signature: 'TS_MEAN(series, window=20)',
    description: '滚动窗口均值，等同于 MA',
    category: 'apply',
    level: 1,
    insertText: 'TS_MEAN(${1:series}, ${2:20})'
  },
  {
    name: 'DECAY_LINEAR',
    signature: 'DECAY_LINEAR(series, window=20)',
    description: '线性衰减加权均值，权重从 window 到 1 线性递减',
    category: 'apply',
    level: 1,
    insertText: 'DECAY_LINEAR(${1:series}, ${2:20})'
  },
  {
    name: 'PRODUCT',
    signature: 'PRODUCT(series, window=20)',
    description: '滚动窗口内连乘',
    category: 'apply',
    level: 1,
    insertText: 'PRODUCT(${1:series}, ${2:20})'
  },
  {
    name: 'COVARIANCE',
    signature: 'COVARIANCE(s1, s2, window=20)',
    description: '两个序列的滚动协方差',
    category: 'apply',
    level: 1,
    insertText: 'COVARIANCE(${1:s1}, ${2:s2}, ${3:20})'
  },
  {
    name: 'VWAP',
    signature: 'VWAP(close, volume)',
    description: '成交量加权平均价，sum(close*volume)/sum(volume)',
    category: 'apply',
    level: 1,
    insertText: 'VWAP(${1:close}, ${2:volume})'
  },
  {
    name: 'CAP',
    signature: 'CAP(close, shares)',
    description: '市值，close * shares',
    category: 'apply',
    level: 1,
    insertText: 'CAP(${1:close}, ${2:shares})'
  },
  {
    name: 'COUNT',
    signature: 'COUNT(S, N)',
    description: 'N 日内满足条件 S 的天数',
    category: 'apply',
    level: 1,
    insertText: 'COUNT(${1:S}, ${2:N})'
  },
  {
    name: 'EVERY',
    signature: 'EVERY(S, N)',
    description: 'N 日内是否全部满足条件 S',
    category: 'apply',
    level: 1,
    insertText: 'EVERY(${1:S}, ${2:N})'
  },
  {
    name: 'EXIST',
    signature: 'EXIST(S, N)',
    description: 'N 日内是否存在至少一天满足条件 S',
    category: 'apply',
    level: 1,
    insertText: 'EXIST(${1:S}, ${2:N})'
  },
  {
    name: 'FILTER',
    signature: 'FILTER(S, N)',
    description: '信号过滤，S 满足后 N 日内不再发出信号',
    category: 'apply',
    level: 1,
    insertText: 'FILTER(${1:S}, ${2:N})'
  },
  {
    name: 'SUMIF',
    signature: 'SUMIF(S1, S2, N)',
    description: '条件求和，N 日内 S2 满足时对 S1 求和',
    category: 'apply',
    level: 1,
    insertText: 'SUMIF(${1:S1}, ${2:S2}, ${3:N})'
  },
  {
    name: 'BARSLAST',
    signature: 'BARSLAST(S)',
    description: '距上次满足条件 S 的天数',
    category: 'apply',
    level: 1,
    insertText: 'BARSLAST(${1:S})'
  },
  {
    name: 'BARSLASTCOUNT',
    signature: 'BARSLASTCOUNT(S)',
    description: '连续满足条件 S 的天数',
    category: 'apply',
    level: 1,
    insertText: 'BARSLASTCOUNT(${1:S})'
  },
  {
    name: 'CROSS',
    signature: 'CROSS(S1, S2)',
    description: '交叉判断，S1 上穿 S2（前一日 S1<S2 且当日 S1>=S2）',
    category: 'apply',
    level: 1,
    insertText: 'CROSS(${1:S1}, ${2:S2})'
  },
  {
    name: 'LONGCROSS',
    signature: 'LONGCROSS(S1, S2, N)',
    description: 'S1 在 N 日内持续低于 S2 后上穿 S2',
    category: 'apply',
    level: 1,
    insertText: 'LONGCROSS(${1:S1}, ${2:S2}, ${3:N})'
  },
  {
    name: 'VALUEWHEN',
    signature: 'VALUEWHEN(S, X)',
    description: '当条件 S 满足时取 X 的值，否则保持上一次满足时的值',
    category: 'apply',
    level: 1,
    insertText: 'VALUEWHEN(${1:S}, ${2:X})'
  },
  {
    name: 'INDUSTRY_NEUTRALIZE',
    signature: 'INDUSTRY_NEUTRALIZE(series)',
    description: '行业中性化，减去行业内均值',
    category: 'apply',
    level: 1,
    insertText: 'INDUSTRY_NEUTRALIZE(${1:series})'
  },
  {
    name: 'IF',
    signature: 'IF(cond, true_val, false_val)',
    description: '条件函数，cond 为真返回 true_val，否则返回 false_val',
    category: 'apply',
    level: 1,
    insertText: 'IF(${1:cond}, ${2:true_val}, ${3:false_val})'
  }
]

// ── Level 2 技术指标 (25个) ────────────────────────────────────────────────

const LEVEL2_OPERATORS: OperatorMeta[] = [
  {
    name: 'MACD',
    signature: 'MACD(CLOSE, SHORT=12, LONG=26, M=9)',
    description: 'MACD 指标，返回 (DIF, DEA, MACD柱)',
    category: 'indicator',
    level: 2,
    insertText: 'MACD(${1:CLOSE}, ${2:12}, ${3:26}, ${4:9})'
  },
  {
    name: 'KDJ',
    signature: 'KDJ(CLOSE, HIGH, LOW, N=9, M1=3, M2=3)',
    description: 'KDJ 随机指标，返回 (K, D, J)',
    category: 'indicator',
    level: 2,
    insertText: 'KDJ(${1:CLOSE}, ${2:HIGH}, ${3:LOW}, ${4:9}, ${5:3}, ${6:3})'
  },
  {
    name: 'RSI',
    signature: 'RSI(CLOSE, N=24)',
    description: '相对强弱指标，RSI = 100 - 100/(1+平均上涨/平均下跌)',
    category: 'indicator',
    level: 2,
    insertText: 'RSI(${1:CLOSE}, ${2:24})'
  },
  {
    name: 'WR',
    signature: 'WR(CLOSE, HIGH, LOW, N=10, N1=6)',
    description: '威廉指标，(HHV-N - CLOSE) / (HHV-N - LLV-N) * 100',
    category: 'indicator',
    level: 2,
    insertText: 'WR(${1:CLOSE}, ${2:HIGH}, ${3:LOW}, ${4:10}, ${5:6})'
  },
  {
    name: 'CCI',
    signature: 'CCI(CLOSE, HIGH, LOW, N=14)',
    description: '商品通道指标，(TP - MA) / (0.015 * AVEDEV)',
    category: 'indicator',
    level: 2,
    insertText: 'CCI(${1:CLOSE}, ${2:HIGH}, ${3:LOW}, ${4:14})'
  },
  {
    name: 'BIAS',
    signature: 'BIAS(CLOSE, L1=6, L2=12, L3=24)',
    description: '乖离率，(CLOSE - MA) / MA * 100',
    category: 'indicator',
    level: 2,
    insertText: 'BIAS(${1:CLOSE}, ${2:6}, ${3:12}, ${4:24})'
  },
  {
    name: 'PSY',
    signature: 'PSY(CLOSE, N=12, M=6)',
    description: '心理线，N 日内上涨天数占比',
    category: 'indicator',
    level: 2,
    insertText: 'PSY(${1:CLOSE}, ${2:12}, ${3:6})'
  },
  {
    name: 'BOLL',
    signature: 'BOLL(CLOSE, N=20, P=2)',
    description: '布林带，中轨=MA(N)，上/下轨=中轨±P*STD',
    category: 'indicator',
    level: 2,
    insertText: 'BOLL(${1:CLOSE}, ${2:20}, ${3:2})'
  },
  {
    name: 'ATR',
    signature: 'ATR(CLOSE, HIGH, LOW, N=20)',
    description: '真实波幅均值，TR = max(H-L, |H-昨C|, |L-昨C|) 的 EMA',
    category: 'indicator',
    level: 2,
    insertText: 'ATR(${1:CLOSE}, ${2:HIGH}, ${3:LOW}, ${4:20})'
  },
  {
    name: 'KTN',
    signature: 'KTN(CLOSE, HIGH, LOW, N=20, M=10)',
    description: '肯特纳通道，中轨=EMA(N)，上/下轨=中轨±M*ATR',
    category: 'indicator',
    level: 2,
    insertText: 'KTN(${1:CLOSE}, ${2:HIGH}, ${3:LOW}, ${4:20}, ${5:10})'
  },
  {
    name: 'TAQ',
    signature: 'TAQ(HIGH, LOW, N)',
    description: '真实波幅序列',
    category: 'indicator',
    level: 2,
    insertText: 'TAQ(${1:HIGH}, ${2:LOW}, ${3:N})'
  },
  {
    name: 'BBI',
    signature: 'BBI(CLOSE, M1=3, M2=6, M3=12, M4=20)',
    description: '多空指标，多个均线平均值',
    category: 'indicator',
    level: 2,
    insertText: 'BBI(${1:CLOSE}, ${2:3}, ${3:6}, ${4:12}, ${5:20})'
  },
  {
    name: 'OBV',
    signature: 'OBV(CLOSE, VOL)',
    description: '能量潮指标，上涨日累加成交量，下跌日减去成交量',
    category: 'indicator',
    level: 2,
    insertText: 'OBV(${1:CLOSE}, ${2:VOL})'
  },
  {
    name: 'MFI',
    signature: 'MFI(CLOSE, HIGH, LOW, VOL, N=14)',
    description: '资金流量指标，14 日 MF 比率',
    category: 'indicator',
    level: 2,
    insertText: 'MFI(${1:CLOSE}, ${2:HIGH}, ${3:LOW}, ${4:VOL}, ${5:14})'
  },
  {
    name: 'EMV',
    signature: 'EMV(HIGH, LOW, VOL, N=14, M=9)',
    description: '简易波动指标，基于价格变化和成交量关系',
    category: 'indicator',
    level: 2,
    insertText: 'EMV(${1:HIGH}, ${2:LOW}, ${3:VOL}, ${4:14}, ${5:9})'
  },
  {
    name: 'MTM',
    signature: 'MTM(CLOSE, N=12, M=6)',
    description: '动量指标，CLOSE - REF(CLOSE, N)',
    category: 'indicator',
    level: 2,
    insertText: 'MTM(${1:CLOSE}, ${2:12}, ${3:6})'
  },
  {
    name: 'ROC',
    signature: 'ROC(CLOSE, N=12)',
    description: '变动速率，(CLOSE - REF(CLOSE, N)) / REF(CLOSE, N) * 100',
    category: 'indicator',
    level: 2,
    insertText: 'ROC(${1:CLOSE}, ${2:12})'
  },
  {
    name: 'DPO',
    signature: 'DPO(CLOSE, M1=20, M2=10, M3=6)',
    description: '去趋势价格振荡器，CLOSE - REF(MA, M2/2+1)',
    category: 'indicator',
    level: 2,
    insertText: 'DPO(${1:CLOSE}, ${2:20}, ${3:10}, ${4:6})'
  },
  {
    name: 'BRAR',
    signature: 'BRAR(OPEN, CLOSE, HIGH, LOW, M1=26)',
    description: 'BRAR 人气意愿指标，反映市场情绪',
    category: 'indicator',
    level: 2,
    insertText: 'BRAR(${1:OPEN}, ${2:CLOSE}, ${3:HIGH}, ${4:LOW}, ${5:26})'
  },
  {
    name: 'MASS',
    signature: 'MASS(HIGH, LOW, N1=9, N2=25, M=6)',
    description: '梅斯线指标，MAHL 的比值累计',
    category: 'indicator',
    level: 2,
    insertText: 'MASS(${1:HIGH}, ${2:LOW}, ${3:9}, ${4:25}, ${5:6})'
  },
  {
    name: 'ASI',
    signature: 'ASI(OPEN, CLOSE, HIGH, LOW, M1=26, M2=10)',
    description: '累积振动指标，基于真实波动幅度',
    category: 'indicator',
    level: 2,
    insertText: 'ASI(${1:OPEN}, ${2:CLOSE}, ${3:HIGH}, ${4:LOW}, ${5:26}, ${6:10})'
  },
  {
    name: 'DMI',
    signature: 'DMI(CLOSE, HIGH, LOW, M1=14, M2=6)',
    description: '趋向指标，返回 (+DI, -DI, ADX, ADXR)',
    category: 'indicator',
    level: 2,
    insertText: 'DMI(${1:CLOSE}, ${2:HIGH}, ${3:LOW}, ${4:14}, ${5:6})'
  },
  {
    name: 'TRIX',
    signature: 'TRIX(CLOSE, M1=12, M2=20)',
    description: '三重指数平滑移动平均变化率',
    category: 'indicator',
    level: 2,
    insertText: 'TRIX(${1:CLOSE}, ${2:12}, ${3:20})'
  },
  {
    name: 'EXPMA',
    signature: 'EXPMA(CLOSE, N1=12, N2=50)',
    description: '指数平均线指标，返回 (EMA_N1, EMA_N2)',
    category: 'indicator',
    level: 2,
    insertText: 'EXPMA(${1:CLOSE}, ${2:12}, ${3:50})'
  },
  {
    name: 'DFMA',
    signature: 'DFMA(CLOSE, N1=10, N2=50, M=10)',
    description: '平行线差指标，DIF=EMA_N1-EMA_N2，DEA=EMA(DIF,M)',
    category: 'indicator',
    level: 2,
    insertText: 'DFMA(${1:CLOSE}, ${2:10}, ${3:50}, ${4:10})'
  }
]

/**
 * 完整算子元数据列表（86 个算子）
 */
export const OPERATORS: OperatorMeta[] = [
  ...LEVEL0_OPERATORS,
  ...LEVEL1_OPERATORS,
  ...LEVEL2_OPERATORS
]

/**
 * DataFrame 列名常量
 */
export const DATA_COLUMNS: string[] = [
  'CLOSE',
  'OPEN',
  'HIGH',
  'LOW',
  'VOL',
  'VOLUME',
  'AMOUNT',
  'DATE',
  'CODE',
  'CAP',
  'TURNOVER',
  'close',
  'open',
  'high',
  'low',
  'vol',
  'volume',
  'amount',
  'date',
  'code',
  'cap',
  'turnover'
]

/**
 * 因子公式常量
 */
export const FACTOR_CONSTANTS: string[] = [
  'True',
  'False',
  'None',
  'nan',
  'inf',
  'pd',
  'np',
  'math',
  'abs',
  'round',
  'min',
  'max',
  'sum',
  'len',
  'range',
  'zip',
  'enumerate',
  'print',
  'int',
  'float',
  'str',
  'bool',
  'list',
  'tuple',
  'dict',
  'Series',
  'DataFrame'
]
