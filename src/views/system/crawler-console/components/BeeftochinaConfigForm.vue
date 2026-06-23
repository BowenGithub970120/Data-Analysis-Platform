<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between py-1">
      <span class="text-sm text-text-secondary">启用爬虫</span>
      <el-switch v-model="form.enabled" />
    </div>

    <div class="border-t border-white/8 pt-4">
      <div class="text-xs text-text-muted bg-bg-panel rounded-lg p-3 leading-relaxed">
        必孚账号密码已改为后端环境变量读取，当前面板不再支持填写登录凭据。请在项目运行环境中配置
        <code>BTC_USERNAME</code>
        与
        <code>BTC_PASSWORD</code>
        后再启动爬虫。
      </div>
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
      <label class="text-xs text-text-muted mb-2 block">日期范围限制</label>
      <div class="grid grid-cols-2 gap-2">
        <el-date-picker
          v-model="form.start_date"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          placeholder="开始日期"
          size="small"
          class="w-full"
          :teleported="false"
        />
        <el-date-picker
          v-model="form.end_date"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          placeholder="结束日期"
          size="small"
          class="w-full"
          :teleported="false"
        />
      </div>
      <div class="text-xs text-text-muted mt-2"
        >仅爬取指定日期范围内发布的价格，留空则不限制（格式：YYYY-MM-DD）</div
      >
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
      <div
        v-if="form.proxy.enabled"
        class="flex items-center justify-between mt-2"
      >
        <span class="text-xs text-text-muted">爬取时使用代理（登录不用）</span>
        <el-switch v-model="form.use_proxy_for_crawling" size="small" />
      </div>
    </div>

    <div class="border-t border-white/8 pt-4">
      <label class="text-xs text-text-muted mb-2 block">浏览器超时设置</label>
      <div class="grid grid-cols-2 gap-2">
        <div>
          <label class="text-xs text-text-muted mb-1 block">页面加载超时（秒）</label>
          <el-input-number
            v-model="form.page_timeout"
            :min="10"
            :max="120"
            class="w-full"
          />
        </div>
        <div>
          <label class="text-xs text-text-muted mb-1 block">隐式等待（秒）</label>
          <el-input-number
            v-model="form.implicit_wait"
            :min="0"
            :max="60"
            class="w-full"
          />
        </div>
      </div>
      <div class="text-xs text-text-muted mt-1"
        >页面加载超时控制网页最大加载时间；隐式等待控制元素查找的轮询间隔</div
      >
    </div>
  </div>
</template>

<script setup lang="ts">
// @ts-nocheck
  import { ref, watch } from 'vue'
  import type { BeeftochinaConfig } from '@/api/system/crawler-manage'

  const props = defineProps<{
    config: BeeftochinaConfig
  }>()

  const emit = defineEmits<{
    (e: 'update:config', value: BeeftochinaConfig): void
    (e: 'removeSchedule', time: string): void
    (e: 'addSchedule', time: string): void
  }>()

  const form = ref<BeeftochinaConfig>({ ...props.config })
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
