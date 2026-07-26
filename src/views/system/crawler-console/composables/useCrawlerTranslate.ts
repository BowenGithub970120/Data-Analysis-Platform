/**
 * 爬虫翻译配置 composable
 *
 * 从 CrawlerPanel.vue（903 行）外提的翻译配置相关逻辑。
 */
import { ref } from 'vue'
import api from '@/api/beef/beef-cattle'

export interface TranslateConfigData {
  engine: string
  baidu_app_id: string
  baidu_secret: string
  tencent_secret_id: string
  tencent_secret_key: string
}

export function useCrawlerTranslate() {
  const translateStatus = ref<'loading' | 'configured' | 'not_configured'>('loading')
  const translateConfig = ref<TranslateConfigData>({
    engine: 'baidu',
    baidu_app_id: '',
    baidu_secret: '',
    tencent_secret_id: '',
    tencent_secret_key: ''
  })

  async function checkTranslateStatus() {
    try {
      const res = await api.getTranslateStatus()
      translateStatus.value = res.data?.configured ? 'configured' : 'not_configured'
    } catch (error: unknown) {
      console.error('[useCrawlerTranslate] error:', error)
      translateStatus.value = 'loading'
    }
  }

  async function fetchTranslateConfig() {
    try {
      const res = await api.getTranslateConfig()
      if (res.code === 200 && res.data) {
        translateConfig.value = {
          engine: res.data.engine || 'baidu',
          baidu_app_id: res.data.baidu_app_id || '',
          baidu_secret: res.data.baidu_secret || '',
          tencent_secret_id: res.data.tencent_secret_id || '',
          tencent_secret_key: res.data.tencent_secret_key || ''
        }
      }
    } catch (error: unknown) {
      console.error('[useCrawlerTranslate] error:', error)
    }
  }

  async function saveTranslateConfig(config: TranslateConfigData) {
    const res = await api.saveTranslateConfig(config as unknown as Record<string, unknown>)
    const success = res.code === 200
    if (success) {
      translateConfig.value = { ...config }
      await checkTranslateStatus()
    }
    return { success, message: success ? '翻译密钥已保存，即时生效' : (res.msg || '保存失败') }
  }

  return {
    translateStatus,
    translateConfig,
    checkTranslateStatus,
    fetchTranslateConfig,
    saveTranslateConfig
  }
}
