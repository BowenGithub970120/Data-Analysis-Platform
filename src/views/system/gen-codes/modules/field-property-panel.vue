<!-- 字段属性面板（右栏） -->
<template>
  <div class="property-panel">
    <div v-if="!field" class="property-panel__empty">
      <ArtSvgIcon icon="ri:cursor-line" class="text-3xl text-gray-300 mb-2" />
      <p class="text-xs" style="color: var(--el-text-color-placeholder)"
        >点击中间区域的字段查看属性</p
      >
    </div>

    <template v-else>
      <!-- 通用属性 -->
      <div class="prop-section">
        <div class="prop-section__title">通用</div>
        <div class="prop-row">
          <label class="prop-label">设计类型</label>
          <ElSelect
            v-model="field.designType"
            size="small"
            filterable
            class="prop-input"
            @change="onDesignTypeChange"
          >
            <ElOption
              v-for="dt in designTypeList"
              :key="dt.value"
              :label="dt.label"
              :value="dt.value"
            />
          </ElSelect>
        </div>
        <div class="prop-row">
          <label class="prop-label">字段注释</label>
          <ElInput v-model="field.comment" size="small" class="prop-input" />
        </div>
      </div>

      <!-- 字段属性 -->
      <div class="prop-section">
        <div class="prop-section__title">字段属性</div>
        <div class="prop-row">
          <label class="prop-label">字段名</label>
          <ElInput
            v-model="field.name"
            size="small"
            class="prop-input"
            :disabled="(field.id ?? 0) > 0"
            @change="onFieldNameChange"
          />
          <span
            v-if="(field.id ?? 0) > 0"
            class="text-xs"
            style="color: var(--el-text-color-placeholder)"
            >已有字段不可改名</span
          >
        </div>
        <div class="prop-row">
          <label class="prop-label">数据库类型</label>
          <ElInput v-model="field.dbType" size="small" class="prop-input" />
        </div>
        <div class="prop-row">
          <label class="prop-label">Go 类型</label>
          <ElInput v-model="field.goType" size="small" class="prop-input" />
        </div>
        <div class="prop-row">
          <label class="prop-label">TS 类型</label>
          <ElInput v-model="field.tsType" size="small" class="prop-input" />
        </div>
        <div class="prop-row">
          <label class="prop-label">列表显示</label>
          <ElSwitch v-model="field.isList" :active-value="1" :inactive-value="0" size="small" />
        </div>
        <div class="prop-row">
          <label class="prop-label">表单编辑</label>
          <ElSwitch v-model="field.isEdit" :active-value="1" :inactive-value="0" size="small" />
        </div>
        <div class="prop-row">
          <label class="prop-label">搜索条件</label>
          <ElSwitch v-model="field.isQuery" :active-value="1" :inactive-value="0" size="small" />
        </div>
        <div class="prop-row">
          <label class="prop-label">必填</label>
          <ElSwitch v-model="field.isRequired" :active-value="1" :inactive-value="0" size="small" />
        </div>
        <div v-if="field.isQuery" class="prop-row">
          <label class="prop-label">查询方式</label>
          <ElSelect v-model="field.queryType" size="small" class="prop-input">
            <ElOption
              v-for="opt in queryTypes"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
        </div>
      </div>

      <!-- 表格属性 -->
      <div v-if="Object.keys(tableProps).length" class="prop-section">
        <div class="prop-section__title">表格属性</div>
        <div v-for="(prop, key) in tableProps" :key="key" class="prop-row">
          <label class="prop-label">{{ prop.label || key }}</label>
          <template v-if="prop.type === 'select'">
            <ElSelect v-model="tablePropValues[key]" size="small" class="prop-input">
              <ElOption
                v-for="(label, val) in prop.options"
                :key="val"
                :label="label"
                :value="val"
              />
            </ElSelect>
          </template>
          <template v-else-if="prop.type === 'number'">
            <ElInputNumber
              v-model="tablePropValues[key]"
              size="small"
              controls-position="right"
              class="prop-input"
            />
          </template>
          <template v-else-if="prop.type === 'switch'">
            <ElSwitch v-model="tablePropValues[key]" />
          </template>
          <template v-else>
            <ElInput
              v-model="tablePropValues[key]"
              size="small"
              class="prop-input"
              :placeholder="prop.placeholder"
            />
          </template>
        </div>
      </div>

      <!-- 表单属性 -->
      <div v-if="Object.keys(formProps).length" class="prop-section">
        <div class="prop-section__title">表单属性</div>
        <div v-for="(prop, key) in formProps" :key="key" class="prop-row">
          <label class="prop-label">{{ prop.label || key }}</label>

          <!-- 关联表选择 -->
          <template v-if="prop.type === 'remoteTableSelect'">
            <ElSelect
              v-model="formPropValues[key]"
              size="small"
              class="prop-input"
              filterable
              :placeholder="prop.placeholder"
              @change="onRemoteTableChange"
            >
              <ElOption
                v-for="t in tableOptions"
                :key="t.tableName"
                :label="`${t.tableName} (${t.tableComment || ''})`"
                :value="t.tableName"
              />
            </ElSelect>
          </template>

          <!-- 关联字段单选 -->
          <template v-else-if="prop.type === 'remoteColumnSelect'">
            <ElSelect
              v-model="formPropValues[key]"
              size="small"
              class="prop-input"
              filterable
              :placeholder="prop.placeholder"
              :disabled="!remoteColumns.length"
            >
              <ElOption
                v-for="col in remoteColumns"
                :key="col.columnName"
                :label="`${col.columnName} (${col.columnComment || col.dataType})`"
                :value="col.columnName"
              />
            </ElSelect>
          </template>

          <!-- 关联字段设计器 -->
          <template v-else-if="prop.type === 'relationFieldsDesigner'">
            <span class="text-xs" style="color: var(--el-text-color-placeholder)"
              >请在上方「关联表」Tab 中配置</span
            >
          </template>

          <!-- 选项编辑器 -->
          <template v-else-if="prop.type === 'optionsEditor'">
            <div class="options-editor">
              <div v-for="(opt, oi) in dictOptions" :key="oi" class="options-editor__row">
                <ElInput
                  v-model="opt.key"
                  size="small"
                  placeholder="值"
                  style="width: 70px"
                  @change="syncDictOptions"
                />
                <span class="options-editor__sep">=</span>
                <ElInput
                  v-model="opt.label"
                  size="small"
                  placeholder="标签"
                  style="flex: 1"
                  @change="syncDictOptions"
                />
                <ElButton size="small" type="danger" text @click="removeDictOption(oi)">
                  <el-icon><Delete /></el-icon>
                </ElButton>
              </div>
              <ElButton size="small" style="width: 100%; margin-top: 4px" @click="addDictOption"
                >+ 添加选项</ElButton
              >
            </div>
          </template>

          <!-- 其他类型 -->
          <template v-else-if="prop.type === 'selects'">
            <ElSelect
              v-model="formPropValues[key]"
              size="small"
              class="prop-input"
              multiple
              filterable
            >
              <ElOption
                v-for="(label, val) in prop.options"
                :key="val"
                :label="label"
                :value="val"
              />
            </ElSelect>
          </template>
          <template v-else-if="prop.type === 'select'">
            <ElSelect v-model="formPropValues[key]" size="small" class="prop-input">
              <ElOption
                v-for="(label, val) in prop.options"
                :key="val"
                :label="label"
                :value="val"
              />
            </ElSelect>
          </template>
          <template v-else-if="prop.type === 'textarea'">
            <ElInput
              v-model="formPropValues[key]"
              size="small"
              class="prop-input"
              type="textarea"
              :rows="2"
              :placeholder="prop.placeholder"
            />
          </template>
          <template v-else-if="prop.type === 'number'">
            <ElInputNumber
              v-model="formPropValues[key]"
              size="small"
              controls-position="right"
              class="prop-input"
            />
          </template>
          <template v-else-if="prop.type === 'switch'">
            <ElSwitch v-model="formPropValues[key]" />
          </template>
          <template v-else-if="prop.type !== 'hidden'">
            <ElInput
              v-model="formPropValues[key]"
              size="small"
              class="prop-input"
              :placeholder="prop.placeholder"
            />
          </template>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
// 审计#9批次2: 类型错误已修复
  import { Delete } from '@element-plus/icons-vue'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import { designTypes, snakeToPascal, snakeToCamel, type PropItem } from './field-library'
  import {
    fetchGenCodesTableSelect,
    fetchGenCodesColumnList,
    type ColumnItem,
    type TableSelectItem,
    type GenCodeSelects
  } from '@/api/backend/develop/gen-codes'

  interface RelationFieldConfig {
    field: string
    label: string
    inList: boolean
    inSearch: boolean
    inExport: boolean
    searchType: string
    searchComponent: string
    listRender: string
  }

  /** 远程表列的简化视图，避免 ColumnItem 索引签名导致模板类型推断为 unknown */
  interface RemoteColumn {
    columnName: string
    columnComment: string
    dataType: string
  }

  /** 表选项的简化视图，避免 TableSelectItem 索引签名导致模板类型推断为 unknown */
  interface TableOptionItem {
    tableName: string
    tableComment: string
  }

  /** 字段属性面板使用的字段类型（去除索引签名以支持模板类型推断） */
  interface FieldProp {
    name: string
    comment?: string
    dbType?: string
    goType?: string
    tsType?: string
    designType?: string
    formType?: string
    isPk: number
    isList: number
    isEdit: number
    isQuery: number
    isRequired: number
    id: number
    queryType?: string
    goName?: string
    tsName?: string
    _tableProps?: Record<string, string | undefined>
    _formProps?: Record<string, unknown> | null
  }

  const props = defineProps<{
    field: FieldProp | null
    selects: GenCodeSelects
  }>()

  const queryTypes = computed(
    () =>
      props.selects?.queryType || [
        { value: 'eq', label: '精确匹配(=)' },
        { value: 'like', label: '模糊匹配(LIKE)' },
        { value: 'between', label: '区间(BETWEEN)' }
      ]
  )

  const designTypeList = computed(() => {
    if (props.selects?.designTypes?.length) return props.selects.designTypes
    return Object.entries(designTypes).map(([value, def]) => ({ value, label: def.name }))
  })

  // 关联表
  const tableOptions = ref<TableOptionItem[]>([])
  const remoteColumns = ref<RemoteColumn[]>([])
  const relationFieldsConfig = ref<RelationFieldConfig[]>([])

  const loadTableOptions = async () => {
    if (tableOptions.value.length) return
    try {
      const res = await fetchGenCodesTableSelect()
      tableOptions.value = (res.list || []).map((t: TableSelectItem) => ({
        tableName: String(t.tableName || t.table_name || ''),
        tableComment: String(t.tableComment || '')
      }))
    } catch (error: unknown) {
      console.error('[field-property-panel->res] error:', error)
      /* ignore */
    }
  }

  const onRemoteTableChange = async (tableName: string) => {
    remoteColumns.value = []
    relationFieldsConfig.value = []
    if (!tableName) return
    try {
      const res = await fetchGenCodesColumnList(tableName)
      remoteColumns.value = (res.list || []).map((col: ColumnItem) => ({
        columnName: String(col.name || col.columnName || ''),
        columnComment: String(col.comment || col.columnComment || ''),
        dataType: String(col.dbType || col.dataType || '')
      }))
      if (props.field?._formProps) {
        const currentField = String(props.field._formProps['remote-field'] || '')
        const hasField = (n: string) => remoteColumns.value.some((c) => c.columnName === n)
        if (!currentField || !hasField(currentField)) {
          const candidates = ['name', 'title', 'label', 'nickname', 'username']
          const found = candidates.find((c) => hasField(c))
          props.field._formProps['remote-field'] = found || ''
        }
      }
    } catch (error: unknown) {
      console.error('[field-property-panel->found] error:', error)
      /* ignore */
    }
    onRelationConfigChange()
  }

  const onFieldNameChange = (newName: string) => {
    if (!props.field || !newName) return
    props.field.goName = snakeToPascal(newName)
    props.field.tsName = snakeToCamel(newName)
  }

  // 选项编辑器
  const dictOptions = ref<{ key: string; label: string }[]>([])

  const syncDictOptions = () => {
    if (!props.field) return
    if (!props.field._formProps) props.field._formProps = {}
    props.field._formProps['dict-options'] = dictOptions.value
      .filter((o) => o.key !== '' || o.label !== '')
      .map((o) => `${o.key}=${o.label}`)
      .join(',')
  }

  const addDictOption = () => {
    dictOptions.value.push({ key: '', label: '' })
  }

  const removeDictOption = (idx: number) => {
    dictOptions.value.splice(idx, 1)
    syncDictOptions()
  }

  const onRelationConfigChange = () => {
    if (props.field?._formProps) {
      props.field._formProps['relation-fields-config'] = JSON.stringify(relationFieldsConfig.value)
      props.field._formProps['relation-fields'] = relationFieldsConfig.value
        .filter((f) => f.inList)
        .map((f) => f.field)
        .join(',')
      props.field._formProps['relation-search-fields'] = relationFieldsConfig.value
        .filter((f) => f.inSearch)
        .map((f) => f.field)
        .join(',')
      props.field._formProps['relation-export-fields'] = relationFieldsConfig.value
        .filter((f) => f.inExport)
        .map((f) => f.field)
        .join(',')
    }
  }

  function parseCommentOptions(comment: string): { key: string; label: string }[] {
    if (!comment) return []
    let normalized = comment.replace(/，/g, ',').replace(/：/g, ':').replace(/；/g, ';')
    if (!normalized.includes(':') || !normalized.includes('=')) return []
    const ci = normalized.indexOf(':')
    if (ci < 0 || ci + 1 >= normalized.length) return []
    const before = normalized.substring(0, ci + 1)
    const after = normalized.substring(ci + 1)
    let result = ''
    for (let i = 0; i < after.length; i++) {
      if (after[i] === ' ') {
        let j = i + 1
        while (j < after.length && after[j] === ' ') j++
        if (j < after.length && after[j] !== '=') {
          result += ','
          i = j - 1
          continue
        }
      }
      result += after[i]
    }
    normalized = before + result
    if (!normalized.includes(',')) return []
    const items = normalized.substring(ci + 1).split(',')
    const opts: { key: string; label: string }[] = []
    for (const item of items) {
      const eqIdx = item.trim().indexOf('=')
      if (eqIdx > 0) {
        const key = item.trim().substring(0, eqIdx).trim()
        const label = item
          .trim()
          .substring(eqIdx + 1)
          .trim()
        if (key && label) opts.push({ key, label })
      }
    }
    return opts
  }

  watch(
    () => props.field,
    async (newField) => {
      if (!newField) return

      const dictStr = String(newField._formProps?.['dict-options'] || '')
      if (dictStr) {
        dictOptions.value = dictStr
          .split(',')
          .map((item: string) => {
            const eqIdx = item.indexOf('=')
            if (eqIdx <= 0) return { key: item.trim(), label: '' }
            return { key: item.substring(0, eqIdx).trim(), label: item.substring(eqIdx + 1).trim() }
          })
          .filter((o: { key: string; label: string }) => o.key || o.label)
      } else {
        dictOptions.value = parseCommentOptions(newField.comment || '')
        if (dictOptions.value.length > 0) syncDictOptions()
      }

      if (newField.designType === 'remoteSelect' || newField.designType === 'remoteSelects') {
        await loadTableOptions()
        const currentTable = String(newField._formProps?.['remote-table'] || '')
        if (currentTable) await onRemoteTableChange(currentTable)
        const configStr = String(newField._formProps?.['relation-fields-config'] || '')
        if (configStr) {
          try {
            relationFieldsConfig.value = JSON.parse(configStr)
          } catch (error: unknown) {
            console.error('[field-property-panel->configStr] error:', error)
            relationFieldsConfig.value = []
          }
        } else {
          const rf = String(newField._formProps?.['relation-fields'] || '')
          if (rf) {
            relationFieldsConfig.value = rf
              .split(',')
              .map((s: string) => s.trim())
              .filter(Boolean)
              .map((f: string) => ({
                field: f,
                label: f,
                inList: true,
                inSearch: false,
                inExport: true,
                searchType: 'like',
                searchComponent: 'input',
                listRender: 'text'
              }))
          } else {
            relationFieldsConfig.value = []
          }
        }
      }
    },
    { immediate: true }
  )

  const tableProps = computed<Record<string, PropItem>>(() => {
    if (!props.field?.designType) return {}
    return designTypes[props.field.designType]?.table || {}
  })

  const formProps = computed<Record<string, PropItem>>(() => {
    if (!props.field?.designType) return {}
    return designTypes[props.field.designType]?.form || {}
  })

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tablePropValues = computed<Record<string, any>>({
    get() {
      if (!props.field) return {}
      if (!props.field._tableProps) props.field._tableProps = {}
      for (const [key, prop] of Object.entries(tableProps.value)) {
        if (props.field._tableProps[key] === undefined) {
          props.field._tableProps[key] = prop.value as string | undefined
        }
      }
      return props.field._tableProps
    },
    set(val) {
      if (props.field) props.field._tableProps = val
    }
  })

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const formPropValues = computed<Record<string, any>>({
    get() {
      if (!props.field) return {}
      if (!props.field._formProps) props.field._formProps = {}
      for (const [key, prop] of Object.entries(formProps.value)) {
        if (props.field._formProps[key] === undefined) {
          props.field._formProps[key] = prop.value
        }
      }
      return props.field._formProps
    },
    set(val) {
      if (props.field) props.field._formProps = val
    }
  })

  const onDesignTypeChange = (newType: string) => {
    if (!props.field) return
    const def = designTypes[newType]
    if (!def) return

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const newTableProps: Record<string, any> = {}
    for (const [key, prop] of Object.entries(def.table)) {
      newTableProps[key] = prop.value
    }
    props.field._tableProps = newTableProps

    const oldFormProps = props.field._formProps || {}
    const preserveKeys = [
      'dict-options',
      'remote-table',
      'remote-pk',
      'remote-field',
      'relation-fields-config',
      'relation-fields',
      'relation-search-fields',
      'relation-export-fields'
    ]
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const newFormProps: Record<string, any> = {}
    for (const [key, prop] of Object.entries(def.form)) {
      newFormProps[key] =
        preserveKeys.includes(key) && oldFormProps[key] ? oldFormProps[key] : prop.value
    }
    props.field._formProps = newFormProps

    const formTypeMap: Record<string, string> = {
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
    props.field.formType = formTypeMap[newType] || 'input'

    if (newType === 'remoteSelect' || newType === 'remoteSelects') {
      loadTableOptions()
    }
  }
</script>

<style scoped>
  .property-panel {
    padding: 0 2px;
  }

  .property-panel__empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 200px;
    color: var(--el-text-color-placeholder);
  }

  .prop-section {
    margin-bottom: 16px;
  }

  .prop-section__title {
    font-size: 12px;
    font-weight: 600;
    color: var(--el-text-color-secondary);
    padding: 6px 0;
    margin-bottom: 6px;
    border-bottom: 1px solid var(--el-border-color-lighter);
    text-transform: uppercase;
    letter-spacing: 1px;
  }

  .prop-row {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
  }

  .prop-label {
    flex-shrink: 0;
    width: 72px;
    font-size: 12px;
    color: var(--el-text-color-regular);
    text-align: right;
  }

  .prop-input {
    flex: 1;
    min-width: 0;
  }

  .options-editor {
    width: 100%;
  }

  .options-editor__row {
    display: flex;
    align-items: center;
    gap: 4px;
    margin-bottom: 4px;
  }

  .options-editor__sep {
    font-size: 12px;
    color: var(--el-text-color-secondary);
    flex-shrink: 0;
  }
</style>
