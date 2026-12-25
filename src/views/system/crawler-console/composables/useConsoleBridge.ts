/**
 * useConsoleBridge — 页面唯一调度器向各面板下发的只读上下文
 *
 * 面板不再自启业务轮询定时器，改为消费 viewModel 与 tickSeq（每次成功刷新递增）。
 */

import { inject, provide, type InjectionKey, type Ref, type ShallowRef } from 'vue'
import type { ConsoleRegistryViewModel } from './console-source-registry'

export interface ConsoleBridge {
  viewModel: ShallowRef<ConsoleRegistryViewModel>
  refresh: (manual?: boolean) => Promise<void>
  tickSeq: Ref<number>
}

const CONSOLE_BRIDGE_KEY: InjectionKey<ConsoleBridge> = Symbol('crawler-console-bridge')

export function provideConsoleBridge(bridge: ConsoleBridge): void {
  provide(CONSOLE_BRIDGE_KEY, bridge)
}

export function useConsoleBridge(): ConsoleBridge | null {
  return inject(CONSOLE_BRIDGE_KEY, null)
}
