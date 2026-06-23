import { createClient } from '@supabase/supabase-js'
import type { Database } from '@/types/database.generated'
import { SUPABASE_CONFIG } from '@/config/supabase.config'

const supabaseUrl = SUPABASE_CONFIG.url
const supabaseKey = SUPABASE_CONFIG.anonKey

/**
 * 带超时的 fetch 封装
 * - 保留调用方传入的 signal
 * - 15s 超时，避免网络不通时请求永久挂起
 */
function fetchWithTimeout(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const timeout = 15_000
  const timeoutController = new AbortController()
  const externalSignal = init?.signal

  const timer = setTimeout(() => {
    timeoutController.abort(new DOMException('Request timeout', 'TimeoutError'))
  }, timeout)

  const mergedController = new AbortController()

  const abortFromExternal = () => {
    mergedController.abort(
      externalSignal?.reason ?? new DOMException('Request aborted', 'AbortError')
    )
  }
  const abortFromTimeout = () => {
    mergedController.abort(
      timeoutController.signal.reason ?? new DOMException('Request timeout', 'TimeoutError')
    )
  }

  if (externalSignal?.aborted) abortFromExternal()
  externalSignal?.addEventListener('abort', abortFromExternal)

  if (timeoutController.signal.aborted) abortFromTimeout()
  timeoutController.signal.addEventListener('abort', abortFromTimeout)

  return fetch(input, { ...init, signal: mergedController.signal }).finally(() => {
    clearTimeout(timer)
    externalSignal?.removeEventListener('abort', abortFromExternal)
    timeoutController.signal.removeEventListener('abort', abortFromTimeout)
  })
}

export const supabase = createClient<Database>(supabaseUrl, supabaseKey, {
  auth: {
    autoRefreshToken: true,
    persistSession: true,
    detectSessionInUrl: true
  },
  global: {
    fetch: fetchWithTimeout
  }
})
