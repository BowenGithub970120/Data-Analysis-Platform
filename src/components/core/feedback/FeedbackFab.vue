<template>
  <div
    class="feedback-fab"
    :class="{ expanded: isExpanded }"
    role="button"
    :aria-label="isExpanded ? '关闭反馈面板' : '打开反馈面板'"
    :aria-expanded="isExpanded"
    tabindex="0"
    @click="toggleExpand"
    @keydown.enter.space.prevent="toggleExpand"
  >
    <transition name="fab-slide">
      <div v-if="isExpanded" class="feedback-panel" @click.stop>
        <div class="feedback-header">
          <span>问题反馈</span>
          <el-icon class="feedback-close" @click="toggleExpand"><Close /></el-icon>
        </div>
        <div class="feedback-body">
          <p class="feedback-desc">遇到问题或有建议？选择一种方式反馈：</p>
          <div class="feedback-options">
            <a :href="githubIssueUrl" target="_blank" rel="noopener" class="feedback-option">
              <el-icon :size="20"><Link /></el-icon>
              <span>GitHub Issue</span>
            </a>
            <button class="feedback-option" @click="copyPageInfo">
              <el-icon :size="20"><CopyDocument /></el-icon>
              <span>复制页面信息</span>
            </button>
          </div>
          <div v-if="copied" class="feedback-copied">已复制到剪贴板</div>
        </div>
      </div>
    </transition>
    <el-icon :size="22" color="var(--text-inverse)"><ChatDotRound /></el-icon>
  </div>
</template>

<script setup lang="ts">
  /**
   * FeedbackFab — 页面内反馈入口
   *
   * 右下角浮动按钮，点击展开反馈面板：
   * - 打开 GitHub Issue（预填页面 URL 和环境信息）
   * - 复制当前页面信息到剪贴板（便于在其他渠道反馈）
   *
   * 使用：在 App.vue 或 Layout 中全局挂载一次即可
   */
  import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
  import { ChatDotRound, Close, Link, CopyDocument } from '@element-plus/icons-vue'
  import { ElMessage } from '@/utils/element'

  const isExpanded = ref(false)
  const copied = ref(false)

  const GITHUB_REPO = 'your-org/data-analysis-platform' // 替换为实际仓库

  const githubIssueUrl = computed(() => {
    const title = encodeURIComponent('[反馈] 页面问题')
    const body = encodeURIComponent(
      [
        '**页面路径**：' + window.location.href,
        '**浏览器**：' + navigator.userAgent,
        '**时间**：' + new Date().toLocaleString(),
        '',
        '**问题描述**：',
        '',
        '**复现步骤**：',
        '1. ',
        '',
        '**期望行为**：',
        ''
      ].join('\n')
    )
    return `https://github.com/${GITHUB_REPO}/issues/new?title=${title}&body=${body}`
  })

  function toggleExpand() {
    isExpanded.value = !isExpanded.value
    if (!isExpanded.value) {
      copied.value = false
    }
  }

  function handleKeydown(e: KeyboardEvent) {
    if (e.key === 'Escape' && isExpanded.value) {
      isExpanded.value = false
      copied.value = false
    }
  }

  onMounted(() => document.addEventListener('keydown', handleKeydown))
  onBeforeUnmount(() => document.removeEventListener('keydown', handleKeydown))

  async function copyPageInfo() {
    const info = [
      `页面: ${window.location.href}`,
      `浏览器: ${navigator.userAgent}`,
      `时间: ${new Date().toLocaleString()}`
    ].join('\n')

    try {
      await navigator.clipboard.writeText(info)
      copied.value = true
      setTimeout(() => {
        copied.value = false
      }, 2000)
    } catch (error: unknown) {
      console.error('[FeedbackFab->info] error:', error)
      ElMessage.warning('复制失败，请手动复制页面信息')
    }
  }
</script>

<style scoped>
  .feedback-fab {
    position: fixed;
    right: 24px;
    bottom: 24px;
    z-index: 9999;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 48px;
    height: 48px;
    cursor: pointer;
    background: var(--el-color-primary);
    border-radius: 50%;
    box-shadow: 0 4px 12px rgb(0 0 0 / 15%);
    transition: transform 0.2s ease;
  }

  .feedback-fab:hover {
    transform: scale(1.1);
  }

  .feedback-fab.expanded {
    background: var(--el-color-info);
  }

  .feedback-panel {
    position: absolute;
    right: 0;
    bottom: 60px;
    width: 260px;
    max-width: calc(100vw - 48px);
    overflow: hidden;
    background: var(--el-bg-color);
    border-radius: 8px;
    box-shadow: 0 8px 24px rgb(0 0 0 / 12%);
  }

  @media (width <= 360px) {
    .feedback-panel {
      right: -16px;
      width: calc(100vw - 56px);
    }
  }

  .feedback-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    font-size: 14px;
    font-weight: 500;
    background: var(--el-color-primary-light-9);
  }

  .feedback-close {
    color: var(--el-text-color-secondary);
    cursor: pointer;
  }

  .feedback-body {
    padding: 16px;
  }

  .feedback-desc {
    margin: 0 0 12px;
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }

  .feedback-options {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .feedback-option {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 10px 12px;
    font-size: 13px;
    color: var(--el-text-color-primary);
    text-decoration: none;
    cursor: pointer;
    background: var(--el-fill-color-blank);
    border: 1px solid var(--el-border-color);
    border-radius: 6px;
    transition: border-color 0.2s;
  }

  .feedback-option:hover {
    border-color: var(--el-color-primary);
  }

  .feedback-copied {
    margin-top: 8px;
    font-size: 12px;
    color: var(--el-color-success);
    text-align: center;
  }

  /* 过渡动画 */
  .fab-slide-enter-active,
  .fab-slide-leave-active {
    transition: all 0.25s ease;
  }

  .fab-slide-enter-from,
  .fab-slide-leave-to {
    opacity: 0;
    transform: translateY(10px);
  }
</style>
