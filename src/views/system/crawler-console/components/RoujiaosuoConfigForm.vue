<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between py-1">
      <span class="text-sm text-text-secondary">启用爬虫</span>
      <el-switch v-model="form.enabled" />
    </div>

    <div>
      <label class="text-xs text-text-muted mb-1 block">爬取页数上限</label>
      <el-input-number
        v-model="form.max_pages"
        :min="1"
        :max="5000"
        class="w-full"
      />
    </div>

    <div>
      <label class="text-xs text-text-muted mb-2 block"
        >爬取分类（可多选/输入搜索，留空则爬全部）</label
      >
      <el-select
        v-model="form.catid"
        placeholder="全部分类"
        clearable
        multiple
        filterable
        collapse-tags
        :max-collapse-tags="3"
        collapse-tags-tooltip
        size="small"
        class="w-full"
        :teleported="false"
      >
        <el-option :value="1" label="猪产品" />
        <el-option :value="4" label="牛产品" />
        <el-option :value="5" label="羊产品" />
        <el-option :value="6" label="鸡产品" />
        <el-option :value="7" label="鸭产品" />
        <el-option :value="8" label="水产品" />
        <el-option :value="1805" label="其它肉类" />
        <el-option :value="2707" label="加工调理" />
        <el-option :value="2747" label="机械设备" />
      </el-select>
    </div>

    <div>
      <label class="text-xs text-text-muted mb-2 block">定时任务（每天执行时间）</label>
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
      <div class="flex items-center justify-between">
        <span class="text-sm text-text-secondary">多线程并发爬取</span>
        <el-switch v-model="form.concurrent" />
      </div>
      <div v-if="form.concurrent" class="mt-3">
        <label class="text-xs text-text-muted mb-1 block">并发线程数（1-20）</label>
        <el-input-number
          v-model="form.workers"
          :min="1"
          :max="20"
          class="w-full"
        />
      </div>
    </div>

    <div class="border-t border-white/8 pt-4">
      <label class="text-xs text-text-muted mb-1 block">请求超时（秒）</label>
      <el-input-number
        v-model="form.timeout"
        :min="5"
        :max="120"
        class="w-full"
      />
      <div class="text-xs text-text-muted mt-1">单次HTTP请求超时时间，超时后自动重试</div>
    </div>
  </div>
</template>

<script setup lang="ts">
// @ts-nocheck
  import { ref } from 'vue'
  import type { RoujiaosuoConfig } from '@/api/system/crawler-manage'

  const props = defineProps<{
    config: RoujiaosuoConfig
  }>()

  const emit = defineEmits<{
    (e: 'update:config', value: RoujiaosuoConfig): void
    (e: 'removeSchedule', time: string): void
    (e: 'addSchedule', time: string): void
  }>()

  const form = ref<RoujiaosuoConfig>({ ...props.config })
  const newTime = ref('')

  function handleAddSchedule() {
    const v = newTime.value.trim()
    if (!v) return
    emit('addSchedule', v)
    newTime.value = ''
  }

  // 监听 props 变化
  watch(
    () => props.config,
    (v) => {
      form.value = { ...v }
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
</script>
