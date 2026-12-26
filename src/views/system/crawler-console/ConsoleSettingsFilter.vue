<template>
  <div class="cc-filter">
    <div class="cc-filter__layout">
      <!-- 左栏：关键词组 + AI 过滤 -->
      <div class="cc-filter__left">
        <KeywordGroupList
          :groups="rules.groups.value"
          :expanded-group-id="rules.expandedGroupId.value"
          @create-group="onCreated()"
          @edit-group="onCreated"
          @delete-group="onDeleted"
          @toggle-expand="
            (id: number) =>
              (rules.expandedGroupId.value = rules.expandedGroupId.value === id ? null : id)
          "
        />
        <AIFilterSettings />
      </div>

      <!-- 右栏：数据源过滤配置 -->
      <SourceFilterConfig
        :configs="rules.configs.value"
        :all-groups="rules.allGroups.value"
        @toggle-enabled="onToggled"
        @update-min-score="onScored"
        @toggle-group="onGrouped"
        @open-test="rules.showPreview.value = true"
      />
    </div>

    <KeywordGroupModal
      v-model="rules.showGroupModal.value"
      :initial-data="rules.groupModalInitialData.value"
      :saving="rules.saving.value"
      @save="onSaved"
    />

    <TitleTestModal
      v-model="rules.showPreview.value"
      :spider-configs="rules.configs.value"
      :testing="rules.previewing.value"
      :result="rules.preview.value.result"
      @test="onTested"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleSettingsFilter — filter-rules 域（语义自 FilterConfig.vue 迁移）
   *
   * 关键词组增删改 → 标脏（§1.9）；每个落盘动作成功后 emit('saved') → 60s 生效 banner。
   * 数据逻辑在 useFilterRules.ts（逐字迁移，API 契约不动）。
   */
  import type { FilterKeywordGroup, FilterSpiderConfig } from './useFilterRules'
  import { useFilterRules } from './useFilterRules'
  import KeywordGroupList from './components/KeywordGroupList.vue'
  import AIFilterSettings from './components/AIFilterSettings.vue'
  import SourceFilterConfig from './components/SourceFilterConfig.vue'
  import KeywordGroupModal from './components/KeywordGroupModal.vue'
  import TitleTestModal from './components/TitleTestModal.vue'

  const emit = defineEmits<{
    (e: 'dirty'): void
    (e: 'saved'): void
  }>()

  const rules = useFilterRules()

  function onCreated(group?: FilterKeywordGroup): void {
    rules.openGroupModal(group)
  }

  async function onDeleted(group: FilterKeywordGroup): Promise<void> {
    await rules.confirmDeleteGroup(group)
    emit('dirty')
    emit('saved')
  }

  async function onSaved(payload: Parameters<typeof rules.handleSaveGroup>[0]): Promise<void> {
    await rules.handleSaveGroup(payload)
    emit('dirty')
    emit('saved')
  }

  async function onToggled(cfg: FilterSpiderConfig): Promise<void> {
    await rules.toggleSpiderEnabled(cfg)
    emit('saved')
  }

  async function onScored(cfg: FilterSpiderConfig, val: number): Promise<void> {
    await rules.updateMinScore(cfg, val)
    emit('saved')
  }

  async function onGrouped(cfg: FilterSpiderConfig, groupId: number): Promise<void> {
    await rules.toggleGroupForSpider(cfg, groupId)
    emit('saved')
  }

  function onTested(payload: { title: string; spiderName: string }): void {
    void rules.handleRunPreview(payload)
  }

  async function loadDomain(): Promise<void> {
    await rules.loadData()
  }

  /** filter-rules 的落盘动作均即时生效；保存配置按钮重置脏标记 */
  async function saveDomain(): Promise<void> {
    emit('saved')
  }

  defineExpose({ loadDomain, saveDomain })
</script>

<style scoped lang="scss">
  .cc-filter__layout {
    display: grid;
    grid-template-columns: minmax(380px, 0.9fr) minmax(0, 1.6fr);
    gap: 16px;
    align-items: start;
  }

  .cc-filter__left {
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-width: 0;
  }

  @media (width <= 1024px) {
    .cc-filter__layout {
      grid-template-columns: 1fr;
    }
  }

  :focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .cc-filter__layout * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
