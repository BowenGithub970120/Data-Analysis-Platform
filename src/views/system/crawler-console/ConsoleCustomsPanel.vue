<template>
  <div class="cc-customs cc-kit-ep">
    <div class="cc-customs__grid">
      <div
        v-for="col in columns"
        :key="col.key"
        class="cc-kit-card"
        :data-console-source-key="col.sourceKey"
      >
        <div class="cc-kit-card__head">
          <div>
            <div class="cc-kit-card__title">{{ col.name }}</div>
            <div class="cc-kit-card__sub">customs.gjzwfw.gov.cn</div>
          </div>
          <ConsoleStateMark :state="col.state.value" variant="block" />
        </div>
        <div class="cc-kit-card__body">
          <ConsoleLineProgress
            v-if="col.item.running"
            :percent="clampPercent(col.item.progress)"
            tone="running"
            :label="`${col.name} 爬取进度 ${pageLabel(col.item)}`"
          />
          <label class="cc-kit-row">
            <span>启用定时监听</span>
            <ElSwitch v-model="col.schedule.enabled" size="small" />
          </label>
          <label class="cc-kit-row">
            <span>监听间隔</span>
            <ElSelect v-model="col.schedule.interval_hours" size="small" class="cc-customs__select">
              <ElOption
                v-for="opt in CUSTOMS_INTERVAL_OPTIONS"
                :key="opt.value"
                :label="opt.label"
                :value="opt.value"
              />
            </ElSelect>
          </label>
          <div v-if="col.key === 'cifer'" class="cc-kit-row cc-kit-row--top">
            <span>爬取类别</span>
            <ElCheckboxGroup v-model="col.schedule.categories" class="cc-customs__cats">
              <ElCheckbox
                v-for="cat in CIFER_CATEGORY_OPTIONS"
                :key="cat.code"
                :value="cat.code"
                size="small"
              >
                {{ cat.label }}
              </ElCheckbox>
            </ElCheckboxGroup>
          </div>
          <div class="cc-kit-actions cc-customs__actions">
            <button
              v-if="col.item.running"
              v-auth="'system:crawler-console:control'"
              type="button"
              class="cc-kit-btn cc-kit-btn--stop"
              @click="handleStop(col.key)"
            >
              停止
            </button>
            <button
              v-else
              v-auth="'system:crawler-console:control'"
              type="button"
              class="cc-kit-btn cc-kit-btn--primary"
              @click="handleStart(col.key)"
            >
              立即爬取
            </button>
            <button
              v-auth="'system:crawler-console:config'"
              type="button"
              class="cc-kit-btn"
              :disabled="col.saving.value"
              @click="col.save()"
            >
              {{ col.saving.value ? '保存中...' : '保存配置' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleCustomsPanel — 海关域面板（源 CustomsCrawlerPanel.vue 626 行瘦身）
   * - 2 个 Teleport 弹窗删除，字段就地平铺（SPEC §3.13：「输华肉类爬虫配置」按钮删、能力留）
   * - 缺陷② 修复：cifer_enabled / meat_enabled 各自独立读写（customs-schedule.ts 纯函数 + 单测）
   * - C4 裁定：间隔沿用现网小时制 6 档下拉；类别保持多选 code（0101/0102/0103/18）
   * - 统计 3 格删除（与状态表列重复）；进度 6px 用 ConsoleLineProgress
   * - 运行态/启停切片在 useCustomsRuntime.ts（行数上限拆分，语义不改）
   */
  import { computed, onActivated, onMounted, reactive, ref, watch } from 'vue'
  import { ElMessage } from '@/utils/element'
  import api from '@/api/beef/beef-cattle'
  import { useConsoleBridge } from './composables/useConsoleBridge'
  import ConsoleStateMark from './ConsoleStateMark.vue'
  import ConsoleLineProgress from './ConsoleLineProgress.vue'
  import {
    CIFER_CATEGORY_OPTIONS,
    CUSTOMS_INTERVAL_OPTIONS,
    readCiferSchedule,
    readMeatSchedule,
    writeCiferPayload,
    writeMeatPayload,
    type CustomsScheduleInput
  } from './customs-schedule'
  import { useCustomsRuntime, pageLabel, clampPercent } from './useCustomsRuntime'

  defineOptions({ name: 'ConsoleCustomsPanel' })

  const ciferSaving = ref(false)
  const meatSaving = ref(false)
  const ciferSchedule = reactive({
    enabled: false,
    interval_hours: 24,
    categories: ['0101'] as string[]
  })
  const meatSchedule = reactive({ enabled: false, interval_hours: 24 })

  async function loadSchedules(): Promise<void> {
    try {
      const [ciferRes, meatRes] = await Promise.all([
        api.getMonitorScheduleConfig(),
        api.getMeatScheduleConfig()
      ])
      if (ciferRes.code === 200)
        Object.assign(ciferSchedule, readCiferSchedule(ciferRes.data as CustomsScheduleInput))
      if (meatRes.code === 200)
        Object.assign(meatSchedule, readMeatSchedule(meatRes.data as CustomsScheduleInput))
    } catch {
      // 静默失败，使用默认值
    }
  }

  async function saveCiferConfig(): Promise<void> {
    ciferSaving.value = true
    try {
      const res = await api.saveMonitorScheduleConfig(writeCiferPayload(ciferSchedule))
      if (res.code === 200) ElMessage.success('CIFER配置已保存')
      else ElMessage.warning(res.message || '保存失败')
    } catch {
      ElMessage.error('网络错误')
    } finally {
      ciferSaving.value = false
    }
  }

  async function saveMeatConfig(): Promise<void> {
    meatSaving.value = true
    try {
      const res = await api.saveMeatScheduleConfig(writeMeatPayload(meatSchedule))
      if (res.code === 200) ElMessage.success('输华肉类配置已保存')
      else ElMessage.warning(res.message || '保存失败')
    } catch {
      ElMessage.error('网络错误')
    } finally {
      meatSaving.value = false
    }
  }

  // B4：消费唯一调度器的 viewModel 进度数据，不自启 2s 轮询
  const bridge = useConsoleBridge()
  const {
    status,
    ciferState,
    meatState,
    refreshStatus,
    handleStart,
    handleStop,
    syncFromViewModel
  } = useCustomsRuntime(bridge)

  watch(() => bridge?.tickSeq.value ?? 0, syncFromViewModel)

  onMounted(async () => {
    await Promise.all([refreshStatus(), loadSchedules()])
    syncFromViewModel()
  })
  onActivated(async () => {
    await Promise.all([refreshStatus(), loadSchedules()])
    syncFromViewModel()
  })

  /** 双列配置驱动（CIFER 含类别行；输华肉类无），两源 schedule 互不覆盖 */
  const columns = computed(() => [
    {
      key: 'cifer' as const,
      sourceKey: 'customs_cifer',
      name: 'CIFER 准入工厂',
      item: status.cifer,
      state: ciferState,
      schedule: ciferSchedule,
      saving: ciferSaving,
      save: saveCiferConfig
    },
    {
      key: 'meat' as const,
      sourceKey: 'customs_meat',
      name: '输华肉类名单',
      item: status.meat,
      state: meatState,
      schedule: meatSchedule,
      saving: meatSaving,
      save: saveMeatConfig
    }
  ])
</script>

<style lang="scss" src="./styles/console-panel-kit.scss"></style>
<style scoped lang="scss" src="./styles/console-customs.scss"></style>
