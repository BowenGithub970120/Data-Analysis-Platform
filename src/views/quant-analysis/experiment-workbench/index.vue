<template>
  <div class="experiment-workbench-page">
    <!--
      薄壳页只渲染 Tab 条（embedded + showHero=false），不叠加自己的 Hero：
      两个原页面各自带 PageHeader，作为切换后的主标题，避免出现双层大标题。
    -->
    <PageHeader
      v-bind="header"
      v-model="activeTab"
      embedded
      :show-hero="false"
      :show-updated-at="false"
    />

    <div class="experiment-workbench-page__body">
      <KeepAlive>
        <component :is="activePane" />
      </KeepAlive>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * 实验工作台（薄壳）
   * ---------------------------------------------------------------------------
   * 把原本被硬切成两个平级菜单的「可视化编排 → 批量实验」任务链收回同一页：
   * - 两个 Tab 直接懒加载现有 workflow/index.vue 与 experiment/index.vue，
   *   原页面组件一行未删、功能与状态模型保持不变；
   * - 原 /workflow、/experiment URL 仍在路由表中注册（meta.isHide=true），
   *   仅从侧栏隐藏，用于兼容历史书签与外部深链；
   * - Tab 状态写入 query.tab，支持深链直接定位到具体 Tab。
   *
   * 约定：本页不含业务逻辑，不复制原页面的 store / composable / 事件订阅。
   */
  import { computed, defineAsyncComponent, ref, watch } from 'vue'
  import { useRoute, useRouter } from 'vue-router'
  import PageHeader from '../components/PageHeader.vue'
  import { quantPageHeaderProps } from '../page-config'

  defineOptions({ name: 'QuantExperimentWorkbench' })

  const route = useRoute()
  const router = useRouter()
  const header = quantPageHeaderProps('experimentWorkbench')

  const panes = {
    workflow: defineAsyncComponent(() => import('../workflow/index.vue')),
    experiment: defineAsyncComponent(() => import('../experiment/index.vue'))
  }

  const VALID_TABS = ['workflow', 'experiment'] as const
  type TabKey = (typeof VALID_TABS)[number]

  function resolveTab(value: unknown): TabKey {
    return VALID_TABS.includes(value as TabKey) ? (value as TabKey) : 'workflow'
  }

  const activeTab = ref<TabKey>(resolveTab(route.query.tab))
  const activePane = computed(() => panes[activeTab.value])

  // Tab 切换写回 query；不改变路由 path，避免影响后端菜单装配
  watch(activeTab, (tab) => {
    if (route.query.tab === tab) return
    void router.replace({ query: { ...route.query, tab } })
  })

  // 浏览器前进/后退或外部深链带 tab 时同步选中态
  watch(
    () => route.query.tab,
    (value) => {
      activeTab.value = resolveTab(value)
    }
  )
</script>

<style lang="scss" scoped>
  .experiment-workbench-page {
    display: flex;
    flex-direction: column;
    min-height: 100%;

    &__body {
      flex: 1;
      min-height: 0;
    }
  }
</style>
