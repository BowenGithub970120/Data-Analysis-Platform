<template>
  <div class="scan-login-page">
    <div class="scan-login-card">
      <div v-if="loading" class="status-icon loading">
        <el-icon class="is-loading" :size="48"><Loading /></el-icon>
      </div>
      <div v-else-if="success" class="status-icon success">
        <el-icon :size="64"><CircleCheckFilled /></el-icon>
      </div>
      <div v-else class="status-icon info">
        <el-icon :size="48"><Monitor /></el-icon>
      </div>

      <h2 class="title">
        {{ loading ? '扫码登录处理中...' : success ? '扫码登录成功' : '扫码登录' }}
      </h2>

      <p class="subtitle">
        {{
          loading
            ? '正在完成身份验证，请稍候...'
            : success
              ? '身份验证已完成，正在跳转...'
              : '请在牧集 APP 中确认登录'
        }}
      </p>

      <div v-if="uuid" class="uuid-info">
        <span class="label">会话ID:</span>
        <span class="value">{{ uuid }}</span>
      </div>

      <div v-if="token" class="token-info">
        <span class="label">Token:</span>
        <span class="value">{{ token.substring(0, 20) }}...</span>
      </div>

      <div v-if="error" class="error-msg">
        <el-icon><CircleCloseFilled /></el-icon>
        <span>{{ error }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ScanLogin' })
  import { ref, onMounted } from 'vue'
  import { useRoute, useRouter } from 'vue-router'
  import { Loading, CircleCheckFilled, Monitor, CircleCloseFilled } from '@element-plus/icons-vue'

  const route = useRoute()
  const router = useRouter()

  const loading = ref(true)
  const success = ref(false)
  const error = ref('')
  const uuid = ref('')
  const token = ref('')

  onMounted(() => {
    // 从 URL query 参数提取 uuid 和 token
    uuid.value = (route.query.uuid as string) || ''

    // ⭐ Mooket APP 通过 URL 参数传递 token，存入 sessionStorage（避免 XSS 持久化泄露）
    const urlToken = (route.query.token as string) || ''
    if (urlToken) {
      token.value = urlToken
      // 使用 sessionStorage 替代 localStorage：会话级别存储，页面关闭后自动清除
      sessionStorage.setItem('MUJI_access_token', urlToken)
    }

    // 模拟处理延迟，然后显示成功
    setTimeout(() => {
      loading.value = false
      success.value = true
      // 2秒后跳转到首页
      setTimeout(() => {
        router.push('/')
      }, 2000)
    }, 1000)
  })
</script>

<style scoped>
  .scan-login-page {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 100vh;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  }

  .scan-login-card {
    width: 90%;
    max-width: 420px;
    padding: 48px 40px;
    text-align: center;
    background: var(--el-bg-color);
    border-radius: 16px;
    box-shadow: var(--shadow-xl);
  }

  .status-icon {
    margin-bottom: 24px;
  }

  .status-icon.loading {
    color: var(--el-color-primary);
  }

  .status-icon.success {
    color: var(--art-success);
  }

  .status-icon.info {
    color: var(--el-text-color-secondary);
  }

  .title {
    margin: 0 0 12px;
    font-size: 24px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .subtitle {
    margin: 0 0 24px;
    font-size: 14px;
    color: var(--el-text-color-secondary);
  }

  .uuid-info,
  .token-info {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 10px 16px;
    margin-bottom: 12px;
    font-size: 13px;
    background: var(--art-gray-100);
    border-radius: 8px;

    html.dark & {
      background: var(--art-gray-300);
    }
  }

  .label {
    flex-shrink: 0;
    font-weight: 500;
    color: var(--el-text-color-secondary);
  }

  .value {
    overflow: hidden;
    font-family: var(--font-mono);
    color: var(--el-color-primary);
    text-overflow: ellipsis;
    word-break: break-all;
  }

  .error-msg {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: center;
    margin-top: 16px;
    font-size: 14px;
    color: var(--art-error);
  }
</style>
