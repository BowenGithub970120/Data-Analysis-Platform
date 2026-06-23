/**
 * Business 事件管理器
 *
 * 基于 mitt 的事件总线，专门用于 Business 模块的事件通信。
 * 替代原有的 window.dispatchEvent / CustomEvent 模式，与 Vue 响应式体系一致。
 *
 * @module logic/businessEventManager
 */

import mitt, { type Emitter } from 'mitt'

/** Business 事件类型映射 */
export type BusinessEvents = {
  /** 自动刷新事件，各组件监听此事件刷新数据 */
  'business:auto-refresh': void
}

/** Business 事件总线实例（单例） */
export const businessEventBus: Emitter<BusinessEvents> = mitt<BusinessEvents>()
