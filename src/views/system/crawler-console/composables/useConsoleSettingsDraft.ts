/** 设置外壳与 5 域 body 共享的按域草稿容器（外壳持有，切域零丢失） */

import { inject, provide, type InjectionKey } from 'vue'

export type ConsoleSettingsDrafts = Record<string, Record<string, unknown>>

export const CONSOLE_SETTINGS_DRAFTS_KEY: InjectionKey<ConsoleSettingsDrafts> =
  Symbol('console-settings-drafts')

export function provideConsoleSettingsDrafts(drafts: ConsoleSettingsDrafts): void {
  provide(CONSOLE_SETTINGS_DRAFTS_KEY, drafts)
}

export function useConsoleSettingsDrafts(): ConsoleSettingsDrafts {
  const drafts = inject(CONSOLE_SETTINGS_DRAFTS_KEY)
  if (!drafts) {
    throw new Error(
      '[crawler-console] useConsoleSettingsDrafts 必须在 ConsoleSettingsDialog 内使用'
    )
  }
  return drafts
}
