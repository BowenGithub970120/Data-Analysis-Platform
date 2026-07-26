/**
 * 爬虫定时配置 composable
 *
 * 从 CrawlerPanel.vue（903 行）外提的 spider schedules 管理逻辑。
 */
import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import api from '@/api/beef/beef-cattle'
import { SPIDER_REGISTRY } from '@/utils/crawler-registry'

interface SpiderSchedule {
  spider_name: string
  spider_title: string
  enabled: boolean
  interval_hours: number
  last_run_time: string | null
}

export function useCrawlerSchedules() {
  const spiderSchedules = ref<SpiderSchedule[]>([])
  const spiderList = SPIDER_REGISTRY

  async function loadSpiderSchedules() {
    try {
      const res = await api.getSpiderSchedules()
      if (res.code === 200) {
        const articleSpiderKeys = new Set(spiderList.map((s) => s.key))
        spiderSchedules.value = ((res.data || []) as Record<string, unknown>[])
          .filter((s: Record<string, unknown>) =>
            articleSpiderKeys.has((s.spider_name as string) || '')
          )
          .map((s: Record<string, unknown>) => ({
            spider_name: (s.spider_name as string) || '',
            spider_title: (s.name as string) || (s.spider_name as string) || '',
            enabled: !!(s.enabled ?? false),
            interval_hours: (s.interval_hours as number) ?? (s.intervalHours as number) ?? 6,
            last_run_time: (s.last_run as string) || null
          }))
      }
    } catch (e) {
      console.error('加载爬虫定时配置失败:', e)
    }
  }

  async function updateSpiderSchedule(spider: {
    spider_name: string
    enabled: boolean
    interval_hours: number
  }) {
    try {
      const res = await api.updateSpiderSchedule(
        spider.spider_name,
        spider.enabled,
        spider.interval_hours
      )
      if (res.code !== 0) {
        ElMessage.warning((res as { msg?: string }).msg || '更新失败')
      }
    } catch (e) {
      console.error('更新爬虫定时配置失败:', e)
      ElMessage.error('更新失败')
    }
  }

  async function initSpiderSchedules() {
    try {
      const res = await api.initSpiderSchedules(6)
      if (res.code === 200) {
        ElMessage.success('已初始化信息源配置')
        await loadSpiderSchedules()
      } else {
        ElMessage.warning((res as { msg?: string }).msg || '初始化失败')
      }
    } catch (e) {
      console.error('初始化爬虫定时配置失败:', e)
      ElMessage.error('初始化失败')
    }
  }

  return {
    spiderSchedules,
    spiderList,
    loadSpiderSchedules,
    updateSpiderSchedule,
    initSpiderSchedules
  }
}
