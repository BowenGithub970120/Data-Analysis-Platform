/**
 * 静态部署运行时 API origin 解析
 * 覆盖：localStorage 应急覆写 > <meta name="art-api-origin"> > 构建期 VITE_API_URL
 */
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { getApiOrigin, resolveApiUrl } from '@/utils/http/api-origin'

const STORAGE_KEY = 'art_api_origin'

function setMeta(content: string | null) {
  document.querySelector('meta[name="art-api-origin"]')?.remove()
  if (content === null) return
  const meta = document.createElement('meta')
  meta.setAttribute('name', 'art-api-origin')
  meta.setAttribute('content', content)
  document.head.appendChild(meta)
}

describe('runtime api origin', () => {
  beforeEach(() => {
    localStorage.removeItem(STORAGE_KEY)
    setMeta(null)
  })

  afterEach(() => {
    localStorage.removeItem(STORAGE_KEY)
    setMeta(null)
  })

  it('没有运行时配置时返回空 origin（同源 /api）', () => {
    expect(getApiOrigin()).toBe('')
    expect(resolveApiUrl('/api/dict/all')).toBe('/api/dict/all')
  })

  it('从 meta 标签读取部署时注入的域名并重写 /api/*', () => {
    setMeta('https://api.example.com/')
    expect(getApiOrigin()).toBe('https://api.example.com')
    expect(resolveApiUrl('/api/dict/all')).toBe('https://api.example.com/api/dict/all')
    expect(resolveApiUrl('https://other.example.com/x')).toBe('https://other.example.com/x')
  })

  it('localStorage 覆写优先于 meta，可应急切换隧道', () => {
    setMeta('https://old.example.com')
    localStorage.setItem(STORAGE_KEY, 'https://new.example.com')
    expect(getApiOrigin()).toBe('https://new.example.com')
    expect(resolveApiUrl('/api/logs/health')).toBe('https://new.example.com/api/logs/health')
  })

  it('忽略未替换的 Vite 占位符和非法值', () => {
    setMeta('%VITE_API_URL%')
    expect(getApiOrigin()).toBe('')
    localStorage.setItem(STORAGE_KEY, 'not-a-url')
    expect(getApiOrigin()).toBe('')
  })
})
