<template>
  <div class="quick-nav-card console-card">
    <div class="console-card__header">
      <span class="console-card__title">快捷导航</span>
      <span class="console-card__desc">一键跳转各分析模块</span>
    </div>
    <div class="quick-nav-grid">
      <div
        v-for="item in navItems"
        :key="item.path"
        class="quick-nav-item"
        @click="router.push(item.path)"
      >
        <i :class="item.icon" class="quick-nav-item__icon" />
        <span class="quick-nav-item__label">{{ item.label }}</span>
        <span class="quick-nav-item__desc">{{ item.desc }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'QuickNavGrid' })

  import { useRouter } from 'vue-router'

  const router = useRouter()

  const navItems = [
    {
      label: '全球肉牛分析',
      desc: '15 国产业链全景',
      icon: 'ri-global-line',
      path: '/market-analysis/cattle-global',
    },
    {
      label: '宏观分析',
      desc: 'CPI 预测 / 进口数据',
      icon: 'ri-bar-chart-box-line',
      path: '/market-analysis/macro-analysis',
    },
    {
      label: '市场洞察',
      desc: 'AI 预测模型 / 因子分析',
      icon: 'ri-search-eye-line',
      path: '/market-analysis/insight',
    },
    {
      label: '牛肉资讯',
      desc: '全球牛肉新闻 / 文章',
      icon: 'ri-file-list-3-line',
      path: '/market-analysis/beef-articles',
    },
  ]
</script>

<style lang="scss" scoped>
  .quick-nav-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    flex: 1;
  }

  .quick-nav-item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 12px;
    background: var(--art-gray-100, #f5f7fa);
    border: 1px solid var(--art-border-color, #e4e7ed);
    border-radius: 8px;
    cursor: pointer;
    transition: border-color 0.2s, transform 0.1s;

    &:hover {
      border-color: var(--el-color-primary, #409eff);
      transform: translateY(-1px);
    }

    &__icon {
      font-size: 20px;
      color: var(--el-color-primary, #409eff);
    }

    &__label {
      font-size: 14px;
      font-weight: 500;
      color: var(--art-text-primary, #303133);
    }

    &__desc {
      font-size: 11px;
      color: var(--art-text-secondary, #909399);
    }
  }

  .dark .quick-nav-item {
    background: var(--art-gray-800, #1d1e1f);
    border-color: var(--art-border-color-dark, #3a3a3c);
  }
</style>
