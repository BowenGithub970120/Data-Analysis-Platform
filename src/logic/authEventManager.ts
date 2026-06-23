/**
 * Auth 事件管理器
 *
 * 基于 mitt 的事件总线，专门用于 Auth 模块的事件通信。
 * 主要用于登出时的解耦：authCoordinator 发布事件，各 Store/模块自行监听清理。
 *
 * @module logic/authEventManager
 */

import mitt, { type Emitter } from 'mitt'

/** Auth 事件类型映射 */
export type AuthEvents = {
  /** 登出事件，各模块监听此事件自行清理状态 */
  'auth:logout': void
}

/** Auth 事件总线实例（单例） */
export const authEventBus: Emitter<AuthEvents> = mitt<AuthEvents>()
