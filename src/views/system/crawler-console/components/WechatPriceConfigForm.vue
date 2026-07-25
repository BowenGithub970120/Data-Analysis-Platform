<template>
  <div class="space-y-4">
    <div>
      <label class="text-xs text-text-muted mb-2 block"
        >公众号来源（留空使用脚本内置 13 个公众号）</label
      >
      <div class="flex flex-wrap gap-2 items-center">
        <el-tag
          v-for="(a, i) in form.accounts"
          :key="i"
          closable
          size="small"
          @close="handleRemoveAccount(i)"
          >{{ a }}</el-tag
        >
        <el-input
          v-model="newAccount"
          placeholder="公众号名称"
          style="width: 130px"
          size="small"
          @keyup.enter="handleAddAccount"
        />
        <el-button size="small" @click="handleAddAccount">+</el-button>
      </div>
    </div>

    <div class="border-t border-white/8 pt-4">
      <label class="text-xs text-text-muted mb-2 block"
        >筛选关键词（留空使用默认 20 个关键词）</label
      >
      <div class="flex flex-wrap gap-2 items-center">
        <el-tag
          v-for="(k, i) in form.keywords"
          :key="i"
          closable
          size="small"
          @close="handleRemoveKeyword(i)"
          >{{ k }}</el-tag
        >
        <el-input
          v-model="newKeyword"
          placeholder="关键词"
          style="width: 100px"
          size="small"
          @keyup.enter="handleAddKeyword"
        />
        <el-button size="small" @click="handleAddKeyword">+</el-button>
      </div>
    </div>

    <div class="border-t border-white/8 pt-4">
      <label class="text-xs text-text-muted mb-2 block">抓取参数</label>
      <div>
        <label class="text-xs text-text-muted mb-1 block">每账号最大文章数</label>
        <el-input-number
          v-model="form.max_articles"
          :min="100"
          :max="10000"
          :step="500"
          class="w-full"
        />
      </div>
    </div>

    <div class="border-t border-white/8 pt-4">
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
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
  import { ref } from 'vue'
  import type { WechatPriceConfig } from '@/api/system/crawler-manage'

  const props = defineProps<{
    config: WechatPriceConfig
  }>()

  const emit = defineEmits<{
    (e: 'update:config', value: WechatPriceConfig): void
    (e: 'removeSchedule', time: string): void
    (e: 'addSchedule', time: string): void
  }>()

  const form = ref<WechatPriceConfig>({ ...props.config })
  const newAccount = ref('')
  const newKeyword = ref('')
  const newTime = ref('')

  function handleAddAccount() {
    const v = newAccount.value.trim()
    if (!v) return
    if (form.value.accounts.includes(v)) return
    form.value.accounts.push(v)
    newAccount.value = ''
    emit('update:config', { ...form.value })
  }

  function handleRemoveAccount(idx: number) {
    form.value.accounts.splice(idx, 1)
    emit('update:config', { ...form.value })
  }

  function handleAddKeyword() {
    const v = newKeyword.value.trim()
    if (!v) return
    if (form.value.keywords.includes(v)) return
    form.value.keywords.push(v)
    newKeyword.value = ''
    emit('update:config', { ...form.value })
  }

  function handleRemoveKeyword(idx: number) {
    form.value.keywords.splice(idx, 1)
    emit('update:config', { ...form.value })
  }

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
</script>
