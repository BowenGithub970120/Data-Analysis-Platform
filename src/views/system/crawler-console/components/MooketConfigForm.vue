<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between py-1">
      <span class="text-sm text-text-secondary">启用价格爬虫</span>
      <el-switch v-model="form.enabled" />
    </div>

    <div>
      <label class="text-xs text-text-muted mb-2 block"
        >价格爬虫定时任务（每天执行时间）</label
      >
      <div class="flex flex-wrap gap-2 items-center">
        <el-tag
          v-for="t in form.schedule"
          :key="t"
          closable
          size="small"
          @close="emit('removeSchedule', t)"
          >{{ t }}</el-tag
        >
        <el-input
          v-model="newTime"
          placeholder="09:00"
          style="width: 80px"
          size="small"
          @keyup.enter="handleAddSchedule"
        />
        <el-button size="small" @click="handleAddSchedule">+</el-button>
      </div>
    </div>

    <div class="border-t border-white/8 pt-4">
      <label class="text-xs text-text-muted mb-2 block">代理设置</label>
      <div class="flex items-center justify-between mb-2">
        <span class="text-sm text-text-secondary">启用代理</span>
        <el-switch v-model="form.proxy.enabled" />
      </div>
      <el-input
        v-if="form.proxy.enabled"
        v-model="form.proxy.address"
        placeholder="http://user:pass@host:port"
        size="small"
      />
    </div>

    <div class="border-t border-white/8 pt-4">
      <label class="text-xs text-text-muted mb-2 block">并发与超时</label>
      <div class="grid grid-cols-2 gap-2">
        <div>
          <label class="text-xs text-text-muted mb-1 block">并发数（1-10）</label>
          <el-input-number
            v-model="form.currency"
            :min="1"
            :max="10"
            class="w-full"
          />
        </div>
        <div>
          <label class="text-xs text-text-muted mb-1 block">操作超时（秒）</label>
          <el-input-number
            v-model="form.timeout"
            :min="5"
            :max="120"
            class="w-full"
          />
        </div>
      </div>
      <div class="text-xs text-text-muted mt-1"
        >并发数当前仅预留（牧集为单浏览器操作）；超时控制 Playwright
        页面操作的最大等待时间</div
      >
    </div>

    <div class="border-t border-white/8 pt-4 space-y-4">
      <div class="flex items-center justify-between py-1">
        <span class="text-sm text-text-secondary">启用宏观数据定时同步</span>
        <el-switch v-model="form_macro.enabled" />
      </div>

      <div>
        <label class="text-xs text-text-muted mb-2 block"
          >宏观数据同步时间（每天执行时间）</label
        >
        <div class="flex flex-wrap gap-2 items-center">
          <el-tag
            v-for="t in form_macro.schedule"
            :key="t"
            closable
            size="small"
            type="warning"
            @close="emit('removeMacroSchedule', t)"
            >{{ t }}</el-tag
          >
          <el-input
            v-model="newMacroTime"
            placeholder="09:30"
            style="width: 80px"
            size="small"
            @keyup.enter="handleAddMacroSchedule"
          />
          <el-button size="small" @click="handleAddMacroSchedule">+</el-button>
        </div>
      </div>

      <div class="grid grid-cols-3 gap-2">
        <div>
          <label class="text-xs text-text-muted mb-1 block">关键词</label>
          <el-input
            v-model="form_macro.keyword"
            placeholder="留空=全部"
            size="small"
          />
        </div>
        <div>
          <label class="text-xs text-text-muted mb-1 block">指标数量（0=全部）</label>
          <el-input-number
            v-model="form_macro.limit"
            :min="0"
            :max="200"
            class="w-full"
          />
        </div>
        <div>
          <label class="text-xs text-text-muted mb-1 block">单指标记录数</label>
          <el-input-number
            v-model="form_macro.page_size"
            :min="1"
            class="w-full"
          />
        </div>
      </div>
    </div>

    <div class="border-t border-white/8 pt-4">
      <div class="text-xs text-text-muted bg-bg-panel rounded-lg p-3 leading-relaxed">
        牧集站点当前为当日行情，不提供"爬取页数上限"和"日期范围限制"。
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
// @ts-nocheck
  import { ref, watch } from 'vue'
  import type { MooketConfig, MooketMacroConfig } from '@/api/system/crawler-manage'

  const props = defineProps<{
    config: MooketConfig
    configMacro: MooketMacroConfig
  }>()

  const emit = defineEmits<{
    (e: 'update:config', value: MooketConfig): void
    (e: 'update:configMacro', value: MooketMacroConfig): void
    (e: 'removeSchedule', time: string): void
    (e: 'addSchedule', time: string): void
    (e: 'removeMacroSchedule', time: string): void
    (e: 'addMacroSchedule', time: string): void
  }>()

  const form = ref<MooketConfig>({ ...props.config })
  const form_macro = ref<MooketMacroConfig>({ ...props.configMacro })
  const newTime = ref('')
  const newMacroTime = ref('')

  function handleAddSchedule() {
    const v = newTime.value.trim()
    if (!v) return
    if (!v.match(/^\d{2}:\d{2}$/)) return
    if (form.value.schedule.includes(v)) return
    form.value.schedule.push(v)
    form.value.schedule.sort()
    newTime.value = ''
    emit('update:config', { ...form.value })
    emit('addSchedule', v)
  }

  function handleAddMacroSchedule() {
    const v = newMacroTime.value.trim()
    if (!v) return
    if (!v.match(/^\d{2}:\d{2}$/)) return
    if (form_macro.value.schedule.includes(v)) return
    form_macro.value.schedule.push(v)
    form_macro.value.schedule.sort()
    newMacroTime.value = ''
    emit('update:configMacro', { ...form_macro.value })
    emit('addMacroSchedule', v)
  }

  // 监听 props 变化
  watch(
    () => props.config,
    (v) => {
      form.value = { ...v }
    },
    { deep: true }
  )

  watch(
    () => props.configMacro,
    (v) => {
      form_macro.value = { ...v }
    },
    { deep: true }
  )

  // 监听表单变化，向外 emit
  watch(
    form,
    (v) => {
      emit('update:config', { ...v })
    },
    { deep: true }
  )

  watch(
    form_macro,
    (v) => {
      emit('update:configMacro', { ...v })
    },
    { deep: true }
  )
</script>
