/**
 * chartTokens — 图表色令牌
 *
 * ECharts 配置里的颜色必须来自设计令牌（--chart-* / --art-*），
 * 这里统一做「令牌 → 运行时取值」，避免在图表配置中散落硬编码色值。
 * 使用 getter 延迟解析：只有真正绘制图表时才读 CSS 变量，能拿到当前主题值。
 */
import { getCssVar } from '@/utils/ui/colors'

/** 读取令牌色，未定义时回退到中性灰（同为令牌） */
export function chartToken(token: string, fallbackToken = '--art-gray-500'): string {
  return getCssVar(token) || getCssVar(fallbackToken)
}

/**
 * 把 { 语义名: '--token' } 映射成「访问即解析」的只读色表
 * 用法与原常量表一致：COLORS.brazil / COLORS[category]
 */
export function tokenMap(tokens: Record<string, string>): Record<string, string> {
  const resolved: Record<string, string> = {}
  for (const key of Object.keys(tokens)) {
    Object.defineProperty(resolved, key, {
      get: () => chartToken(tokens[key]),
      enumerable: true
    })
  }
  return resolved
}
