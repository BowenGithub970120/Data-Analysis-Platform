<template>
  <Teleport to="body">
    <div v-if="modelValue" class="modal-backdrop" @click.self="close">
      <div class="modal-dialog modal-dialog--sm">
        <h3 class="modal-title">测试标题过滤</h3>
        <div class="modal-body">
          <div class="form-group">
            <label class="form-label">标题</label>
            <input
              v-model="form.title"
              class="input-field w-full"
              placeholder="输入要测试的文章标题"
              @keyup.enter="runTest"
            />
          </div>
          <div class="form-group">
            <label class="form-label">数据源（可选）</label>
            <select v-model="form.spiderName" class="input-field w-full">
              <option value="">全局规则</option>
              <option v-for="cfg in spiderConfigs" :key="cfg.spider_name" :value="cfg.spider_name">
                {{ cfg.spider_title }}
              </option>
            </select>
          </div>
          <button
            :disabled="!form.title || testing"
            class="btn-primary btn-sm w-full"
            @click="runTest"
          >
            {{ testing ? '测试中...' : '测试' }}
          </button>

          <div
            v-if="result"
            class="ai-test-result mt-3"
            :class="result.keep ? 'ai-test-result--pass' : 'ai-test-result--reject'"
          >
            <div class="flex items-center gap-2 mb-1">
              <span class="font-medium">{{ result.keep ? '通过过滤' : '被过滤' }}</span>
              <span class="ttm-muted text-xs ml-auto">得分: {{ result.score }}</span>
            </div>
            <div class="ttm-muted text-xs">{{ result.reason }}</div>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn-ghost btn-sm" @click="close">关闭</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
  import { ref, watch } from 'vue'

  interface SpiderConfig {
    spider_name: string
    spider_title: string
  }

  interface TestResult {
    keep: boolean
    score: number
    reason: string
  }

  interface Props {
    modelValue: boolean
    spiderConfigs: SpiderConfig[]
    testing: boolean
    result: TestResult | null
  }

  const props = defineProps<Props>()
  const emit = defineEmits<{
    (e: 'update:modelValue', value: boolean): void
    (e: 'test', payload: { title: string; spiderName: string }): void
  }>()

  const form = ref({
    title: '',
    spiderName: ''
  })

  // 监听 modelValue 变化，打开时重置表单
  watch(
    () => props.modelValue,
    (visible) => {
      if (visible) {
        form.value = { title: '', spiderName: '' }
      }
    }
  )

  function runTest() {
    if (!form.value.title) return
    emit('test', {
      title: form.value.title,
      spiderName: form.value.spiderName
    })
  }

  function close() {
    emit('update:modelValue', false)
  }
</script>

<style scoped lang="scss">
  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 3000;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--el-overlay-color-lighter, var(--el-mask-color));
  }

  .ttm-muted {
    color: var(--art-gray-600);
  }

  /* Teleport 至 body 后作用域属性仍在，scoped 规则可命中 */
  :focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .modal-backdrop * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
