/**
 * useConsoleLocate — 控制台「定位」联动信号
 *
 * 状态表 / 运行态摘要条发出定位请求，index.vue 切换 activeTab 并滚动高亮，
 * 各面板（如 CattleGlobalPanel）按需订阅以展开对应分组。
 */

import { shallowRef, type ShallowRef } from 'vue'

export interface ConsoleLocateRequest {
  key: string
  domainKey: string
  group: string
  token: number
}

const locateRequest = shallowRef<ConsoleLocateRequest | null>(null)

export function requestConsoleLocate(
  request: Omit<ConsoleLocateRequest, 'token'>
): ConsoleLocateRequest {
  const next: ConsoleLocateRequest = { ...request, token: Date.now() + Math.random() }
  locateRequest.value = next
  return next
}

export function useConsoleLocateRequest(): ShallowRef<ConsoleLocateRequest | null> {
  return locateRequest
}
