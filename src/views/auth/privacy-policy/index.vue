<template>
  <div class="privacy-policy-page">
    <div class="policy-card">
      <h1 class="policy-title">隐私政策</h1>
      <p class="policy-date">最后更新日期：2025年1月1日</p>

      <section class="policy-section">
        <h2>1. 信息收集</h2>
        <p>
          我们仅在提供服务所必需的情况下收集您的个人信息，包括但不限于：注册账号时提供的用户名、邮箱地址、手机号码等基本信息。
        </p>
      </section>

      <section class="policy-section">
        <h2>2. 信息使用</h2>
        <p>
          收集的个人信息将用于以下目的：
        </p>
        <ul>
          <li>创建和管理您的账号</li>
          <li>提供、维护和改进我们的服务</li>
          <li>向您发送与服务相关的通知</li>
          <li>响应您的客服请求</li>
        </ul>
      </section>

      <section class="policy-section">
        <h2>3. 信息存储与保护</h2>
        <p>
          我们采用业界通行的安全措施保护您的个人信息，防止未经授权的访问、披露、使用、修改或损坏。您的数据存储在安全服务器上，访问受严格的身份验证机制控制。
        </p>
      </section>

      <section class="policy-section">
        <h2>4. 信息共享</h2>
        <p>
          我们不会将您的个人信息出售、交易或转让给第三方，除非：
        </p>
        <ul>
          <li>获得您的明确同意</li>
          <li>法律法规要求</li>
          <li>保护我们的合法权益</li>
        </ul>
      </section>

      <section class="policy-section">
        <h2>5. Cookie 使用</h2>
        <p>
          我们使用 Cookie 和类似技术来提升用户体验、分析使用趋势以及管理网站。您可以通过浏览器设置控制 Cookie 的使用。
        </p>
      </section>

      <section class="policy-section">
        <h2>6. 用户权利</h2>
        <p>您有权：</p>
        <ul>
          <li>访问和查看您的个人信息</li>
          <li>更正不准确的信息</li>
          <li>删除您的账号和相关数据</li>
          <li>撤回已给予的同意</li>
        </ul>
      </section>

      <section class="policy-section">
        <h2>7. 政策更新</h2>
        <p>
          我们可能会不时更新本隐私政策。更新后的政策将在本页面发布，重大变更会通过邮件或站内通知告知。
        </p>
      </section>

      <section class="policy-section">
        <h2>8. 联系我们</h2>
        <p>
          如果您对本隐私政策有任何疑问，请通过以下方式联系我们：support@example.com
        </p>
      </section>

      <div class="policy-footer">
        <ElButton type="primary" @click="$router.back()">返回</ElButton>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'PrivacyPolicy' })
</script>

<style scoped>
  .privacy-policy-page {
    display: flex;
    align-items: flex-start;
    justify-content: center;
    min-height: 100vh;
    padding: 40px 20px;
    background: var(--art-gray-100);
  }

  .policy-card {
    width: 100%;
    max-width: 800px;
    padding: 40px 48px;
    background: var(--el-bg-color);
    border-radius: 12px;
    box-shadow: var(--shadow-lg);
  }

  .policy-title {
    margin: 0 0 8px;
    font-size: 28px;
    font-weight: 600;
    color: var(--el-text-color-primary);
    text-align: center;
  }

  .policy-date {
    margin: 0 0 32px;
    font-size: 13px;
    color: var(--el-text-color-secondary);
    text-align: center;
  }

  .policy-section {
    margin-bottom: 24px;
  }

  .policy-section h2 {
    margin: 0 0 12px;
    font-size: 18px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .policy-section p {
    margin: 0 0 8px;
    font-size: 14px;
    line-height: 1.8;
    color: var(--el-text-color-regular);
  }

  .policy-section ul {
    margin: 8px 0;
    padding-left: 20px;
  }

  .policy-section li {
    font-size: 14px;
    line-height: 1.8;
    color: var(--el-text-color-regular);
  }

  .policy-footer {
    margin-top: 32px;
    text-align: center;
  }
</style>
