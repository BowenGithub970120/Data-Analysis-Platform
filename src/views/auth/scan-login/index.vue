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

    // ⭐ Mooket APP 通过 URL 参数传递 token，存入 localStorage
    const urlToken = (route.query.token as string) || ''
    if (urlToken) {
      token.value = urlToken
      localStorage.setItem('MUJI_access_token', urlToken)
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
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  }

  .scan-login-card {
    background: white;
    border-radius: 16px;
    padding: 48px 40px;
    text-align: center;
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
    max-width: 420px;
    width: 90%;
  }

  .status-icon {
    margin-bottom: 24px;
  }

  .status-icon.loading {
    color: #409eff;
  }

  .status-icon.success {
    color: #67c23a;
  }

  .status-icon.info {
    color: #909399;
  }

  .title {
    font-size: 24px;
    font-weight: 600;
    color: #303133;
    margin: 0 0 12px;
  }

  .subtitle {
    font-size: 14px;
    color: #909399;
    margin: 0 0 24px;
  }

  .uuid-info,
  .token-info {
    background: #f5f7fa;
    border-radius: 8px;
    padding: 10px 16px;
    margin-bottom: 12px;
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
  }

  .label {
    color: #909399;
    font-weight: 500;
    flex-shrink: 0;
  }

  .value {
    color: #409eff;
    font-family: monospace;
    word-break: break-all;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .error-msg {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    color: #f56c6c;
    font-size: 14px;
    margin-top: 16px;
  }
</style>
