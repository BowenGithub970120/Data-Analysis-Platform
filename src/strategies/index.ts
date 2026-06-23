import marketSentimentStability from './market-sentiment-stability'
import sijiaFourPrice from './sijia-four-price'
import turtleDonchian from './turtle-donchian'
import smaHold from './sma-hold'
import atrIntradayBreakout from './atr-intraday-breakout'
import rumiZeroCross from './rumi-zero-cross'
import signalSmaCross from './signal-sma-cross'
import maCrossover from './ma-crossover'
import bollRevert from './boll-revert'
import rsi from './rsi'
import momentum from './momentum'
import ifSpread from './if-spread'
import atr from './atr'
import { normalizeStrategyParamFields } from './param-consistency'

export * from './types'
export * from './param-consistency'

export const defaultResearchStrategies = [
  marketSentimentStability,
  sijiaFourPrice,
  turtleDonchian,
  smaHold,
  atrIntradayBreakout,
  rumiZeroCross,
  signalSmaCross,
  maCrossover,
  bollRevert,
  rsi,
  momentum,
  ifSpread,
  atr
].map((strategy) => ({
  ...strategy,
  params: normalizeStrategyParamFields(strategy.params || [])
}))
