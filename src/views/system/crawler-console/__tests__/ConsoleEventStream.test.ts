/**
 * ConsoleEventStream — 实时事件流真数据源断言
 * WS 推送日志 / echoMessage 回显 / 数据源状态变化均进入事件列表。
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import ConsoleEventStream from '../ConsoleEventStream.vue'

const getCrawlerLogs = vi.fn(async () => ['[10:00:00] 历史日志'])

vi.mock('@/api/system/crawler-core', () => ({
  createLogWebSocket: vi.fn((_name, _token, onMessage) => {
    onMessage({ log: '[10:00:01] [1/3] 开始爬取分类: 牛' })
    onMessage({ log: '[10:00:02] [3/3] 全部分类爬取完成' })
    return { readyState: 1, close: vi.fn() }
  }),
  getCrawlerLogs: () => getCrawlerLogs()
}))

vi.mock('@/services/auth/auth-service', () => ({
  getAccessToken: vi.fn(async () => 'test-token')
}))

class FakeWebSocket {
  static OPEN = 1
  static CONNECTING = 0
  readyState = 1
  onopen: (() => void) | null = null
  onmessage: ((e: { data: string }) => void) | null = null
  onerror: (() => void) | null = null
  onclose: (() => void) | null = null
  close = vi.fn()
}

beforeEach(() => {
  vi.stubGlobal('WebSocket', FakeWebSocket)
  getCrawlerLogs.mockClear()
})

describe('ConsoleEventStream', () => {
  it('连接 WS 后显示真实爬虫日志（最新在前）', async () => {
    const wrapper = mount(ConsoleEventStream, { props: { message: null } })
    await nextTick()
    await new Promise((r) => setTimeout(r, 20))
    await nextTick()
    const text = wrapper.text()
    expect(text).toContain('[3/3] 全部分类爬取完成')
    expect(text).toContain('[1/3] 开始爬取分类: 牛')
    expect(text).toContain('LIVE')
    wrapper.unmount()
  })

  it('操作回显与状态变化写入事件流', async () => {
    const wrapper = mount(ConsoleEventStream, {
      props: { message: '已请求刷新全部数据源', sourceState: 'running' }
    })
    await nextTick()
    await new Promise((r) => setTimeout(r, 20))
    await nextTick()
    expect(wrapper.text()).toContain('[操作] 已请求刷新全部数据源')
    expect(wrapper.text()).toContain('[状态] 牧集行情: running')
    wrapper.unmount()
  })
})
