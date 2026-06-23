<!-- 字段设计器 - 三栏布局 -->
<template>
  <div class="field-designer">
    <ElRow :gutter="16" class="field-designer__row">
      <!-- 左栏：字段库 -->
      <ElCol :xs="24" :sm="5" :md="5">
        <div class="panel panel--left">
          <div class="panel__header">
            <ArtSvgIcon icon="ri:apps-2-line" class="text-sm mr-1" />
            字段库
          </div>
          <ElCollapse v-model="collapseNames" class="field-library">
            <ElCollapseItem title="常用字段" name="common">
              <div class="field-chips">
                <div
                  v-for="(f, idx) in commonFields"
                  :key="idx"
                  class="field-chip"
                  :title="f.comment"
                  @click="addFieldFromPreset(f)"
                >
                  <ArtSvgIcon :icon="getFieldIcon(f.designType)" class="text-xs mr-1 opacity-60" />
                  {{ f.title }}
                  <ArtSvgIcon icon="ri:add-line" class="text-xs ml-auto opacity-40" />
                </div>
              </div>
            </ElCollapseItem>
            <ElCollapseItem title="基础字段" name="base">
              <div class="field-chips">
                <div
                  v-for="(f, idx) in baseFields"
                  :key="idx"
                  class="field-chip"
                  :title="f.comment"
                  @click="addFieldFromPreset(f)"
                >
                  <ArtSvgIcon :icon="getFieldIcon(f.designType)" class="text-xs mr-1 opacity-60" />
                  {{ f.title }}
                  <ArtSvgIcon icon="ri:add-line" class="text-xs ml-auto opacity-40" />
                </div>
              </div>
            </ElCollapseItem>
            <ElCollapseItem title="高级字段" name="senior">
              <div class="field-chips">
                <div
                  v-for="(f, idx) in seniorFields"
                  :key="idx"
                  class="field-chip"
                  :title="f.comment"
                  @click="addFieldFromPreset(f)"
                >
                  <ArtSvgIcon :icon="getFieldIcon(f.designType)" class="text-xs mr-1 opacity-60" />
                  {{ f.title }}
                  <ArtSvgIcon icon="ri:add-line" class="text-xs ml-auto opacity-40" />
                </div>
              </div>
            </ElCollapseItem>
          </ElCollapse>
        </div>
      </ElCol>

      <!-- 中栏：设计区 -->
      <ElCol :xs="24" :sm="13" :md="13">
        <div class="panel panel--center">
          <!-- Tab 栏 -->
          <div class="tab-toolbar">
            <ElTabs v-model="activeTab" class="relation-tabs" type="card" style="flex: 1">
              <ElTabPane label="字段列表" name="master" :closable="false">
                <template #label>
                  <div style="display: flex; align-items: center; gap: 4px">
                    <ArtSvgIcon icon="ri:layout-grid-line" class="text-sm" />
                    <span>字段列表</span>
                    <span class="text-xs text-gray-400">({{ modelValue.length }})</span>
                  </div>
                </template>
              </ElTabPane>
              <ElTabPane
                v-for="rel in relationTabs"
                :key="rel.fieldName"
                :name="'rel-' + rel.fieldName"
                :closable="false"
              >
                <template #label>
                  <div style="display: flex; align-items: center; gap: 4px">
                    <ArtSvgIcon icon="ri:links-line" class="text-sm" />
                    <span>{{ rel.label }}</span>
                  </div>
                </template>
              </ElTabPane>
            </ElTabs>
            <ElTooltip content="从数据库同步新增字段到设计器" placement="top">
              <ElButton
                size="small"
                :loading="syncLoading"
                style="margin-left: 8px; margin-right: 10px; flex-shrink: 0"
                @click="handleSyncFromDb"
              >
                <ArtSvgIcon icon="ri:refresh-line" class="text-sm mr-1" />
                同步字段
              </ElButton>
            </ElTooltip>
          </div>

          <!-- 主表字段设计区 -->
          <div v-show="activeTab === 'master'" class="design-area">
            <div class="field-list">
              <div
                v-for="(field, idx) in localColumns"
                :key="field.name + '-' + idx"
                class="field-card"
                :class="{
                  'field-card--active': activeIndex === idx,
                  'field-card--pk': field.isPk === 1
                }"
                @click="activateField(idx)"
              >
                <div class="field-card__drag">
                  <ArtSvgIcon icon="ri:draggable" class="text-sm text-gray-300" />
                </div>
                <div class="field-card__info">
                  <span class="field-card__name">{{ field.name }}</span>
                  <span class="field-card__comment">{{ field.comment || '无注释' }}</span>
                </div>
                <ElTag
                  v-if="field.designType"
                  size="small"
                  :type="getTagType(field.designType)"
                  class="field-card__tag"
                >
                  {{ getDesignTypeName(field.designType) }}
                </ElTag>
                <div class="field-card__badges">
                  <ElTag v-if="field.isList" size="small" effect="plain" class="badge">列</ElTag>
                  <ElTag v-if="field.isEdit" size="small" effect="plain" class="badge">编</ElTag>
                  <ElTag
                    v-if="field.isQuery"
                    size="small"
                    effect="plain"
                    type="warning"
                    class="badge"
                    >搜</ElTag
                  >
                  <ElTag
                    v-if="field.isRequired"
                    size="small"
                    effect="plain"
                    type="danger"
                    class="badge"
                    >必</ElTag
                  >
                  <ElTag
                    v-if="field.isQuery && field.queryType && field.queryType !== 'eq'"
                    size="small"
                    effect="plain"
                    type="info"
                    class="badge"
                    >{{ field.queryType }}</ElTag
                  >
                </div>
                <ElButton
                  v-if="field.isPk !== 1"
                  type="danger"
                  text
                  size="small"
                  class="field-card__delete"
                  @click.stop="removeField(idx)"
                >
                  <ArtSvgIcon icon="ri:delete-bin-line" class="text-sm" />
                </ElButton>
              </div>
            </div>

            <!-- 排序控制 -->
            <div v-if="localColumns.length > 0" class="sort-controls">
              <ElButton size="small" :disabled="activeIndex <= 0" @click="moveUp">
                <ArtSvgIcon icon="ri:arrow-up-s-line" class="text-sm mr-1" />上移
              </ElButton>
              <ElButton
                size="small"
                :disabled="activeIndex >= localColumns.length - 1"
                @click="moveDown"
              >
                <ArtSvgIcon icon="ri:arrow-down-s-line" class="text-sm mr-1" />下移
              </ElButton>
            </div>

            <!-- 空状态 -->
            <div v-if="!localColumns.length" class="design-area__empty">
              <ArtSvgIcon icon="ri:drag-drop-line" class="text-4xl text-gray-300 mb-2" />
              <p class="text-sm text-gray-400">点击左侧字段库添加字段</p>
              <p class="text-xs text-gray-300">或选择数据表自动加载字段</p>
            </div>
          </div>

          <!-- 关联表字段配置表格 -->
          <div
            v-for="rel in relationTabs"
            v-show="activeTab === 'rel-' + rel.fieldName"
            :key="'panel-' + rel.fieldName"
            class="relation-table-wrapper"
          >
            <RelationFieldTable :field="rel.sourceField" :remote-table="rel.remoteTable" />
          </div>
        </div>
      </ElCol>

      <!-- 右栏：属性面板 -->
      <ElCol :xs="24" :sm="6" :md="6">
        <div class="panel panel--right">
          <div class="panel__header">
            <ArtSvgIcon icon="ri:settings-3-line" class="text-sm mr-1" />
            属性配置
          </div>
          <FieldPropertyPanel :field="activeField as any" :selects="selects" />
        </div>
      </ElCol>
    </ElRow>
  </div>
</template>

<script setup lang="ts">
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import FieldPropertyPanel from './field-property-panel.vue'
  import RelationFieldTable from './relation-field-table.vue'
  import { fetchGenCodesColumnList } from '@/api/backend/develop/genCodes'
  import {
    commonFields,
    baseFields,
    seniorFields,
    designTypes,
    getDesignTypeName,
    snakeToPascal,
    snakeToCamel,
    type PresetField
  } from './field-library'

  import type { ColumnConfig, ColumnItem } from '@/api/backend/develop/genCodes'
  import type { GenCodeSelects } from '@/api/backend/develop/genCodes'

  const props = defineProps<{
    modelValue: ColumnConfig[]
    selects: GenCodeSelects
    tableName?: string
  }>()

  const emit = defineEmits<{
    (e: 'update:modelValue', v: ColumnConfig[]): void
  }>()

  const collapseNames = ref(['common', 'base', 'senior'])
  const activeIndex = ref(-1)
  const activeTab = ref('master')

  // 本地副本，用于排序
  const localColumns = ref<ColumnConfig[]>([])

  // 同步 modelValue 到 localColumns
  watch(
    () => props.modelValue,
    (val) => {
      localColumns.value = JSON.parse(JSON.stringify(val))
    },
    { immediate: true, deep: true }
  )

  // 同步 localColumns 变化回父组件
  const syncToParent = () => {
    emit('update:modelValue', JSON.parse(JSON.stringify(localColumns.value)))
  }

  const relationTabs = computed(
    (): Array<{
      fieldName: string
      remoteTable: string
      label: string
      sourceField: ColumnConfig
    }> => {
      return localColumns.value
        .filter((col): boolean => {
          if (col.designType !== 'remoteSelect' && col.designType !== 'remoteSelects') return false
          if (!col._formProps) return false
          return !!col._formProps['remote-table']
        })
        .map((col) => {
          const fp = col._formProps as Record<string, unknown>
          const remoteTable = String(fp['remote-table'] ?? '')
          return {
            fieldName: col.name,
            remoteTable,
            label: `关联表[${remoteTable.replace(/^xy_/, '')}]`,
            sourceField: col
          }
        })
    }
  )

  const syncLoading = ref(false)

  const handleSyncFromDb = async () => {
    if (!props.tableName) {
      ElMessage.warning('请先选择数据表')
      return
    }
    syncLoading.value = true
    try {
      const res = await fetchGenCodesColumnList(props.tableName)
      const dbColumns = res.list || []
      const dbNameSet = new Set(dbColumns.map((c: ColumnItem) => c.name || c.columnName || ''))
      const existingNames = new Set(localColumns.value.map((c: ColumnConfig) => c.name))

      const filtered = localColumns.value.filter(
        (c: ColumnConfig) => dbNameSet.has(c.name) || c.isPk === 1
      )
      const removedCount = localColumns.value.length - filtered.length

      let addedCount = 0
      for (const col of dbColumns) {
        const name = String(col.name || col.columnName || '')
        if (!existingNames.has(name)) {
          const raw: Record<string, unknown> = {
            name,
            goName: snakeToPascal(name),
            tsName: snakeToCamel(name),
            dbType: String(
              (col as ColumnItem).dbType || (col as ColumnItem).columnType || 'varchar(100)'
            ),
            goType: String((col as ColumnItem).goType || 'string'),
            tsType: String((col as ColumnItem).tsType || 'string'),
            comment: String((col as ColumnItem).comment || (col as ColumnItem).columnComment || ''),
            designType: String((col as ColumnItem).designType || 'string'),
            formType: String((col as ColumnItem).formType || 'input'),
            queryType: String((col as ColumnItem).queryType || 'eq'),
            isPk: (col as ColumnItem).isPk ?? 0,
            isList: (col as ColumnItem).isList ?? 1,
            isEdit: (col as ColumnItem).isEdit ?? 1,
            isQuery: (col as ColumnItem).isQuery ?? 0,
            isRequired: (col as ColumnItem).isRequired ?? 0,
            _formProps: {} as Record<string, unknown>,
            _tableProps: {} as Record<string, unknown>
          }
          ;(raw as ColumnConfig).id = 0
          filtered.push(raw as unknown as ColumnConfig)
          addedCount++
        }
      }

      localColumns.value = filtered
      syncToParent()

      if (addedCount > 0 || removedCount > 0) {
        const parts = []
        if (addedCount > 0) parts.push(`新增 ${addedCount} 个`)
        if (removedCount > 0) parts.push(`移除 ${removedCount} 个`)
        ElMessage.success(`同步完成：${parts.join('，')}字段`)
      } else {
        ElMessage.info('设计器字段与数据库一致，无变更')
      }
    } catch (e) {
      console.error('同步字段失败:', e)
    } finally {
      syncLoading.value = false
    }
  }

  const activeField = computed(() => {
    if (activeIndex.value >= 0 && activeIndex.value < localColumns.value.length) {
      return localColumns.value[activeIndex.value]
    }
    return null
  })

  const activateField = (idx: number) => {
    activeIndex.value = idx
  }

  const removeField = (idx: number) => {
    localColumns.value.splice(idx, 1)
    syncToParent()
    if (activeIndex.value === idx) {
      activeIndex.value = -1
    } else if (activeIndex.value > idx) {
      activeIndex.value--
    }
  }

  const moveUp = () => {
    if (activeIndex.value <= 0) return
    const idx = activeIndex.value
    const temp = localColumns.value[idx]
    localColumns.value[idx] = localColumns.value[idx - 1]
    localColumns.value[idx - 1] = temp
    activeIndex.value = idx - 1
    syncToParent()
  }

  const moveDown = () => {
    if (activeIndex.value >= localColumns.value.length - 1) return
    const idx = activeIndex.value
    const temp = localColumns.value[idx]
    localColumns.value[idx] = localColumns.value[idx + 1]
    localColumns.value[idx + 1] = temp
    activeIndex.value = idx + 1
    syncToParent()
  }

  const getFieldIcon = (dt: string): string => {
    const iconMap: Record<string, string> = {
      pk: 'ri:key-line',
      string: 'ri:text',
      number: 'ri:hashtag',
      float: 'ri:percent-line',
      switch: 'ri:toggle-line',
      radio: 'ri:radio-button-line',
      checkbox: 'ri:checkbox-line',
      select: 'ri:arrow-down-s-line',
      selects: 'ri:list-check',
      textarea: 'ri:file-text-line',
      password: 'ri:lock-line',
      datetime: 'ri:calendar-line',
      date: 'ri:calendar-2-line',
      time: 'ri:time-line',
      timestamp: 'ri:timer-line',
      image: 'ri:image-line',
      images: 'ri:image-2-line',
      file: 'ri:file-line',
      files: 'ri:folder-line',
      editor: 'ri:quill-pen-line',
      color: 'ri:palette-line',
      icon: 'ri:star-line',
      city: 'ri:map-pin-line',
      remoteSelect: 'ri:links-line',
      remoteSelects: 'ri:link-m',
      weigh: 'ri:drag-move-line'
    }
    return iconMap[dt] || 'ri:code-line'
  }

  const getTagType = (dt: string): 'primary' | 'success' | 'warning' | 'danger' | 'info' => {
    if (dt === 'pk') return 'danger'
    if (['switch', 'radio', 'checkbox', 'select', 'selects'].includes(dt)) return 'warning'
    if (['image', 'images', 'file', 'files', 'editor'].includes(dt)) return 'success'
    if (['remoteSelect', 'remoteSelects'].includes(dt)) return 'danger'
    if (['datetime', 'date', 'time', 'timestamp'].includes(dt)) return 'info'
    return 'primary'
  }

  const uniqueFieldName = (baseName: string): string => {
    const existing = new Set(localColumns.value.map((f: ColumnConfig) => f.name))
    if (!existing.has(baseName)) return baseName
    for (let i = 2; i < 100; i++) {
      const name = `${baseName}_${i}`
      if (!existing.has(name)) return name
    }
    return `${baseName}_${Date.now()}`
  }

  const createColumnFromPreset = (preset: PresetField): ColumnConfig => {
    const name = uniqueFieldName(preset.name)
    return {
      id: 0,
      genId: 0,
      name,
      goName: snakeToPascal(name),
      tsName: snakeToCamel(name),
      dbType: preset.dbType || designTypes[preset.designType]?.defaultDbType || 'varchar(255)',
      goType: preset.goType || designTypes[preset.designType]?.defaultGoType || 'string',
      tsType: preset.tsType || designTypes[preset.designType]?.defaultTsType || 'string',
      comment: preset.comment,
      isPk: preset.isPk ?? 0,
      isRequired: 0,
      isList: preset.isList ?? 1,
      isEdit: preset.isEdit ?? 1,
      isQuery: 0,
      queryType: 'eq',
      formType: designTypeToFormType(preset.designType),
      designType: preset.designType,
      dictType: '',
      sort: 0,
      _tableProps: {},
      _formProps: {}
    }
  }

  const designTypeToFormType = (dt: string): string => {
    const map: Record<string, string> = {
      pk: 'input',
      string: 'input',
      number: 'inputNumber',
      float: 'inputNumber',
      switch: 'switch',
      radio: 'radio',
      checkbox: 'checkbox',
      select: 'select',
      selects: 'select',
      textarea: 'textarea',
      password: 'input',
      datetime: 'datetime',
      date: 'date',
      time: 'input',
      timestamp: 'datetime',
      image: 'imageUpload',
      images: 'imagesUpload',
      file: 'fileUpload',
      files: 'fileUpload',
      editor: 'richEditor',
      color: 'colorPicker',
      icon: 'iconSelector',
      city: 'input',
      remoteSelect: 'remoteSelect',
      remoteSelects: 'remoteSelect',
      weigh: 'inputNumber'
    }
    return map[dt] || 'input'
  }

  const addFieldFromPreset = (preset: PresetField) => {
    const newField = createColumnFromPreset(preset)
    localColumns.value.push(newField)
    activeIndex.value = localColumns.value.length - 1
    syncToParent()
  }
</script>

<style scoped>
  .field-designer {
    width: 100%;
  }

  .field-designer__row {
    min-height: 500px;
  }

  .panel {
    background: var(--el-fill-color-lightest);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;
    height: 100%;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }

  .panel__header {
    display: flex;
    align-items: center;
    padding: 10px 14px;
    font-size: 13px;
    font-weight: 600;
    color: var(--el-text-color-primary);
    border-bottom: 1px solid var(--el-border-color-lighter);
    background: var(--el-fill-color-lighter);
  }

  .panel--left {
    max-height: calc(100vh - 280px);
    overflow-y: auto;
  }

  .field-library {
    border: none;
  }

  .field-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .field-chip {
    display: inline-flex;
    align-items: center;
    padding: 4px 10px;
    font-size: 12px;
    color: var(--el-text-color-regular);
    background: var(--el-fill-color-light);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 4px;
    cursor: pointer;
    transition: all 0.2s;
    user-select: none;
    min-width: 80px;
  }

  .field-chip:hover {
    border-color: var(--el-color-primary-light-5);
    color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
  }

  .panel--center {
    min-height: 0;
  }

  .tab-toolbar {
    display: flex;
    align-items: flex-end;
    gap: 0;
    margin-bottom: 4px;
  }

  .relation-table-wrapper {
    flex: 1;
    overflow: auto;
    padding: 4px 0;
  }

  .design-area {
    flex: 1;
    overflow-y: auto;
    padding: 10px;
    min-height: 200px;
    max-height: calc(100vh - 360px);
  }

  .field-list {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .design-area__empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 300px;
  }

  .sort-controls {
    display: flex;
    gap: 8px;
    margin-top: 12px;
    padding-top: 12px;
    border-top: 1px dashed var(--el-border-color-lighter);
  }

  .field-card {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 10px;
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 6px;
    background: var(--el-fill-color-lightest);
    cursor: pointer;
    transition: all 0.15s;
  }

  .field-card:hover {
    border-color: var(--el-color-primary-light-5);
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
  }

  .field-card--active {
    border-color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
    box-shadow: 0 0 0 1px var(--el-color-primary-light-5);
  }

  .field-card--pk {
    background: var(--el-fill-color-lighter);
  }

  .field-card__drag {
    cursor: grab;
    flex-shrink: 0;
  }

  .field-card__drag:active {
    cursor: grabbing;
  }

  .field-card__info {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 1px;
  }

  .field-card__name {
    font-size: 13px;
    font-weight: 600;
    color: var(--el-text-color-primary);
    font-family: 'Menlo', 'Monaco', 'Consolas', monospace;
  }

  .field-card__comment {
    font-size: 11px;
    color: var(--el-text-color-secondary);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .field-card__tag {
    flex-shrink: 0;
  }

  .field-card__badges {
    display: flex;
    gap: 2px;
    flex-shrink: 0;
  }

  .field-card__badges .badge {
    padding: 0 4px;
    height: 18px;
    line-height: 18px;
    font-size: 10px;
  }

  .field-card__delete {
    flex-shrink: 0;
    opacity: 0;
    transition: opacity 0.2s;
  }

  .field-card:hover .field-card__delete {
    opacity: 1;
  }

  .panel--right {
    height: calc(100vh - 320px);
    max-height: calc(100vh - 320px);
  }
</style>

<style>
  .field-library .el-collapse-item__header {
    padding: 0 12px;
    font-size: 12px;
    font-weight: 600;
    height: 36px;
    line-height: 36px;
    background: transparent;
  }
  .field-library .el-collapse-item__wrap {
    border-bottom: none;
  }
  .field-library .el-collapse-item__content {
    padding: 4px 10px 10px;
  }
  .relation-tabs .el-tabs__header {
    margin-bottom: 0;
  }
  .relation-tabs .el-tabs__content {
    display: none;
  }
  .panel--right .property-panel {
    flex: 1;
    overflow-y: auto;
    padding: 10px 12px;
    min-height: 0;
    max-height: calc(100vh - 370px);
  }
</style>
