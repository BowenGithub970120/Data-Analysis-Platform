<template>
  <div class="cc-mini">
    <div class="cc-mini__actions">
      <!-- C5 裁定：两态同一 handler、同一 :control 权限键，不拆两个 handler -->
      <button
        v-if="running"
        v-auth="'system:crawler-console:control'"
        type="button"
        class="cc-mini__btn cc-mini__btn--stop"
        @click="handleToggle()"
      >
        停止全部
      </button>
      <button
        v-else
        v-auth="'system:crawler-console:control'"
        type="button"
        class="cc-mini__btn cc-mini__btn--start"
        @click="handleToggle()"
      >
        立即爬取全部
      </button>
      <button
        v-auth="'system:crawler-console:config'"
        type="button"
        class="cc-mini__btn"
        @click="openConfig()"
      >
        配置
      </button>
    </div>

    <div class="cc-mini__stats">
      <div v-for="stat in statCards" :key="stat.label" class="cc-mini__stat">
        <span class="cc-mini__stat-num" :class="stat.tone">{{ stat.value }}</span>
        <span class="cc-mini__stat-label">{{ stat.label }}</span>
      </div>
    </div>

    <div class="cc-mini__list">
      <div v-for="mp in miniPrograms" :key="mp.id" class="cc-mini__item">
        <div class="cc-mini__item-text">
          <span class="cc-mini__item-name">{{ mp.name }}</span>
          <span class="cc-mini__item-desc">{{ mp.description }}</span>
        </div>
        <div class="cc-mini__item-actions">
          <ConsoleStateMark :state="runningMpId === mp.id ? 'running' : 'idle'" variant="block" />
          <button
            v-if="runningMpId === mp.id"
            v-auth="'system:crawler-console:control'"
            type="button"
            class="cc-mini__btn cc-mini__btn--stop"
            @click="handleStopMp(mp)"
          >
            停止
          </button>
          <button
            v-else
            v-auth="'system:crawler-console:control'"
            type="button"
            class="cc-mini__btn cc-mini__btn--start"
            :disabled="!!runningMpId && runningMpId !== mp.id"
            @click="handleStartOne(mp)"
          >
            启动
          </button>
        </div>
      </div>
    </div>

    <div v-if="logLines.length > 0" class="cc-mini__logs">
      <div class="cc-mini__logs-head">
        <span>最近日志</span>
        <span>{{ logLines.length }} 条</span>
      </div>
      <div class="cc-mini__log-box">
        <div v-for="(line, i) in logLines.slice(-50)" :key="i">{{ line }}</div>
      </div>
    </div>

    <!-- 配置弹窗（EP 统一遮罩，SPEC §3.10） -->
    <ElDialog
      v-model="showConfigDialog"
      title="小程序爬虫配置"
      width="min(520px, calc(100vw - 32px))"
      :close-on-click-modal="false"
    >
      <MiniProgramConfigForm ref="miniappFormRef" v-model="configList" />
      <template #footer>
        <button type="button" class="cc-mini__btn" @click="showConfigDialog = false">取消</button>
        <button
          type="button"
          class="cc-mini__btn cc-mini__btn--start"
          :disabled="saving"
          @click="saveAllConfig()"
        >
          {{ saving ? '保存中...' : '保存配置' }}
        </button>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  /** ConsoleMiniPanel — 小程序域面板（源 MiniProgramCrawlerPanel.vue 541 行瘦身）；C5：:control 同 handler 双态 */
  import { computed, onActivated, onDeactivated, onMounted, onUnmounted, ref } from 'vue'
  import { ElMessage } from '@/utils/element'
  import MiniProgramConfigForm, {
    type MiniProgramConfigItem
  } from './components/MiniProgramConfigForm.vue'
  import ConsoleStateMark from './ConsoleStateMark.vue'
  import { useMiniRuntime } from './useMiniRuntime'

  const {
    miniPrograms,
    running,
    runningMpId,
    stats,
    logLines,
    totals,
    lastUpdate,
    refreshAll,
    handleToggle,
    handleStartAll,
    handleStartOne,
    handleStopMp,
    handleStop,
    release
  } = useMiniRuntime()

  const showConfigDialog = ref(false)
  const saving = ref(false)
  const configList = ref<MiniProgramConfigItem[]>([])
  const miniappFormRef = ref<InstanceType<typeof MiniProgramConfigForm> | null>(null)
  const statCards = computed(() => [
    { label: '总记录', value: totals.value.total.toLocaleString(), tone: '' },
    { label: '今日新增', value: `+${totals.value.today}`, tone: 'cc-mini__stat-num--primary' },
    { label: '最近更新', value: lastUpdate.value || '—', tone: 'cc-mini__stat-num--sm' }
  ])

  async function openConfig(): Promise<void> {
    showConfigDialog.value = true
    configList.value = (await miniappFormRef.value?.load()) ?? []
  }
  async function saveAllConfig(): Promise<void> {
    saving.value = true
    try {
      await miniappFormRef.value?.save(configList.value)
      ElMessage.success('配置已保存')
      showConfigDialog.value = false
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '保存失败')
    } finally {
      saving.value = false
    }
  }

  onMounted(() => void refreshAll())
  onActivated(() => void refreshAll())
  onDeactivated(() => release())
  onUnmounted(() => release())
</script>

<style scoped lang="scss" src="./styles/console-mini.scss"></style>
<style scoped lang="scss" src="./styles/console-mini-motion.scss"></style>
