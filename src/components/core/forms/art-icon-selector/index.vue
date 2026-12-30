<!-- 图标选择器组件 -->
<template>
  <div class="art-icon-selector">
    <ElInput :model-value="modelValue" placeholder="请选择图标" readonly @click="showDialog = true">
      <template #prepend>
        <div class="icon-preview">
          <ArtSvgIcon v-if="modelValue" :icon="modelValue" :size="18" />
          <ArtSvgIcon v-else icon="ri:image-line" :size="18" />
        </div>
      </template>
      <template #append>
        <ElButton v-if="modelValue && clearable" @click.stop="handleClear">
          <ArtSvgIcon icon="ri:close-line" :size="16" />
        </ElButton>
        <div v-else class="search-icon-append">
          <ArtSvgIcon icon="ri:search-line" :size="16" />
        </div>
      </template>
    </ElInput>

    <!-- 图标选择弹窗 -->
    <ElDialog
      v-model="showDialog"
      title="选择图标"
      width="900px"
      :close-on-click-modal="false"
      class="icon-selector-dialog"
    >
      <div class="icon-selector-content">
        <!-- 搜索和筛选 -->
        <div class="selector-header">
          <div class="input-group">
            <ElInput
              v-model="searchText"
              placeholder="搜索图标名称..."
              clearable
              class="search-input"
            >
              <template #prefix>
                <ArtSvgIcon icon="ri:search-line" :size="16" />
              </template>
            </ElInput>
            <ElButton type="primary" plain @click="showCustomInput = !showCustomInput">
              <ArtSvgIcon icon="ri:edit-line" :size="16" style="margin-right: 4px" />
              {{ showCustomInput ? '选择图标' : '自定义输入' }}
            </ElButton>
          </div>

          <ElRadioGroup
            v-if="!showCustomInput"
            v-model="currentCategory"
            class="category-tabs"
            size="default"
          >
            <ElRadioButton value="local">Remix</ElRadioButton>
            <ElRadioButton value="solar">Solar</ElRadioButton>
          </ElRadioGroup>

          <div v-if="!showCustomInput" class="sub-category-bar">
            <span class="icon-stats">
              <span class="icon-count">共 {{ filteredIcons.length }} 个</span>
              <ElButton
                v-if="hasMore"
                type="primary"
                link
                size="small"
                @click="displayLimit = filteredIcons.length"
              >
                显示全部（当前 {{ displayLimit }}）
              </ElButton>
            </span>
          </div>

          <!-- 自定义输入区域 -->
          <div v-if="showCustomInput" class="custom-input-area">
            <ElInput
              v-model="customIconName"
              placeholder="输入完整图标名称，如：ri:wechat-line"
              clearable
            >
              <template #prepend>
                <ArtSvgIcon v-if="customIconName" :icon="customIconName" :size="18" />
                <ArtSvgIcon v-else icon="ri:quill-pen-line" :size="18" />
              </template>
            </ElInput>
            <div class="custom-hint">
              <span>提示：访问 </span>
              <a href="https://icon-sets.iconify.design/" target="_blank" class="icon-link">
                Iconify 图标库
              </a>
              <span> 查找更多图标</span>
            </div>
          </div>
        </div>

        <!-- 图标列表 -->
        <div v-if="!showCustomInput" class="icon-list-wrapper">
          <div v-if="iconLoading" class="loading-state">
            <ArtSvgIcon
              icon="ri:loader-4-line"
              class="text-theme"
              style="font-size: 32px; animation: spin 1s linear infinite"
            />
            <span>正在加载图标库...</span>
          </div>
          <ElScrollbar v-else height="420px">
            <div v-if="displayIcons.length > 0" class="icon-list">
              <div
                v-for="icon in displayIcons"
                :key="icon"
                class="icon-item"
                :class="{ active: tempSelectedIcon === icon }"
                @click="handleSelectIcon(icon)"
              >
                <ArtSvgIcon :icon="icon" :size="24" />
                <div class="icon-name">{{ formatIconName(icon) }}</div>
              </div>
            </div>
            <div v-if="hasMore" class="load-more" @click="displayLimit += 500">
              点击加载更多（剩余 {{ filteredIcons.length - displayLimit }} 个）
            </div>
            <ElEmpty
              v-if="!iconLoading && displayIcons.length === 0"
              description="未找到匹配的图标"
              :image-size="120"
            />
          </ElScrollbar>
        </div>

        <!-- 自定义输入预览 -->
        <div v-else class="custom-preview-area">
          <div class="preview-title">预览效果</div>
          <div class="preview-box">
            <div class="preview-icon-large">
              <ArtSvgIcon v-if="customIconName" :icon="customIconName" :size="64" />
              <span v-else class="preview-placeholder">输入图标名称查看预览</span>
            </div>
            <div v-if="customIconName" class="preview-icon-name">{{ customIconName }}</div>
          </div>
          <div class="preview-sizes">
            <div class="size-item">
              <span class="size-label">小</span>
              <ArtSvgIcon v-if="customIconName" :icon="customIconName" :size="16" />
            </div>
            <div class="size-item">
              <span class="size-label">中</span>
              <ArtSvgIcon v-if="customIconName" :icon="customIconName" :size="24" />
            </div>
            <div class="size-item">
              <span class="size-label">大</span>
              <ArtSvgIcon v-if="customIconName" :icon="customIconName" :size="32" />
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <div class="dialog-footer">
          <div class="selected-info">
            <template v-if="modelValue">
              已选择: <strong>{{ modelValue }}</strong>
            </template>
          </div>
          <div>
            <ElButton @click="showDialog = false">取消</ElButton>
            <ElButton type="primary" @click="handleConfirm">确定</ElButton>
          </div>
        </div>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, watch } from 'vue'
  import { addCollection } from '@iconify/vue'
  // 导入优化后的 RI 图标数据（51KB，189 个图标），用于构建 "Remix" tab 列表
  import riOptimizedData from '@/utils/ui/optimized-icons.json'

  defineOptions({ name: 'ArtIconSelector' })

  interface Props {
    modelValue?: string
    clearable?: boolean
  }

  const props = withDefaults(defineProps<Props>(), {
    modelValue: '',
    clearable: true
  })

  const emit = defineEmits<{
    'update:modelValue': [value: string]
    change: [value: string]
  }>()

  const showDialog = ref(false)
  const searchText = ref('')
  const currentCategory = ref('local')
  const tempSelectedIcon = ref('')
  const showCustomInput = ref(false)
  const customIconName = ref('')
  const displayLimit = ref(500)

  // Solar 图标集懒加载（仅在打开选择器并切换到 Solar tab 时加载）
  let solarLoaded = false
  const solarAllIcons = ref<string[]>([])
  async function loadSolarIconSet() {
    if (solarLoaded) return
    try {
      const res = await fetch(`${import.meta.env.BASE_URL}icons/solar.json`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const solarData = await res.json()
      // addCollection 期望 { prefix, icons } 结构
      addCollection({ prefix: 'solar', icons: solarData.icons })
      solarAllIcons.value = Object.keys(solarData.icons).map((n) => `solar:${n}`)
      solarLoaded = true
    } catch (e) {
      console.error('[ArtIconSelector] Failed to load solar icons:', e)
    }
  }

  // 从已加载的优化 RI 数据构建 Remix 列表
  const riAllIcons: string[] = Object.keys(riOptimizedData.icons).map((n) => `ri:${n}`)

  // 图标集映射（Remix 用优化数据，Solar 按需加载）
  const iconSetsMap: Record<string, { prefix: string; allIcons: string[] }> = {
    local: { prefix: 'ri', allIcons: riAllIcons },
    solar: { prefix: 'solar', allIcons: solarAllIcons.value }
  }

  // 切换到 Solar tab 时触发加载
  watch(currentCategory, (val) => {
    if (val === 'solar') {
      loadSolarIconSet()
    }
  })

  // 打开对话框时如果是 Solar tab，也触发加载
  watch(showDialog, (val) => {
    if (val && currentCategory.value === 'solar') {
      loadSolarIconSet()
    }
  })

  const filteredIcons = computed(() => {
    const data = iconSetsMap[currentCategory.value]
    if (!data) return []
    const icons = currentCategory.value === 'solar' ? solarAllIcons.value : riAllIcons
    if (searchText.value) {
      const s = searchText.value.toLowerCase()
      return icons.filter((i) => i.toLowerCase().includes(s))
    }
    return icons
  })

  const displayIcons = computed(() => filteredIcons.value.slice(0, displayLimit.value))
  const hasMore = computed(() => filteredIcons.value.length > displayLimit.value)
  const iconLoading = ref(false)

  function formatIconName(icon: string): string {
    const idx = icon.indexOf(':')
    return idx >= 0 ? icon.substring(idx + 1) : icon
  }

  function getDefaultLimit(key: string): number {
    const total = iconSetsMap[key]?.allIcons.length || 0
    return total <= 1000 ? total : 500
  }

  // 切换 Tab 时重置分页
  watch(currentCategory, (val) => {
    displayLimit.value = getDefaultLimit(val)
    searchText.value = ''
  })

  // 搜索时显示全部匹配结果
  watch(searchText, () => {
    displayLimit.value = 9999
  })

  // 监听弹窗打开，同步当前值
  watch(showDialog, (val) => {
    if (val) {
      tempSelectedIcon.value = props.modelValue
      customIconName.value = props.modelValue
      showCustomInput.value = false
      displayLimit.value = getDefaultLimit(currentCategory.value)
    }
  })

  // 监听自定义输入，同步到临时选中值
  watch(customIconName, (val) => {
    if (showCustomInput.value && val) {
      tempSelectedIcon.value = val
    }
  })

  // 选择图标
  const handleSelectIcon = (icon: string) => {
    tempSelectedIcon.value = icon
    customIconName.value = icon
  }

  // 确认选择
  const handleConfirm = () => {
    const iconValue = showCustomInput.value ? customIconName.value : tempSelectedIcon.value
    emit('update:modelValue', iconValue)
    emit('change', iconValue)
    showDialog.value = false
  }

  // 清空选择
  const handleClear = () => {
    emit('update:modelValue', '')
    emit('change', '')
  }
</script>

<style scoped lang="scss">
  @keyframes spin {
    from {
      transform: rotate(0deg);
    }

    to {
      transform: rotate(360deg);
    }
  }

  .art-icon-selector {
    width: 100%;

    :deep(.el-input) {
      cursor: pointer;
    }

    :deep(.el-input__inner) {
      cursor: pointer;
    }
  }

  .icon-preview {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    color: var(--el-text-color-placeholder);
  }

  .search-icon-append {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 0 8px;
    color: var(--el-text-color-secondary);
    cursor: pointer;
  }

  .icon-selector-content {
    display: flex;
    flex-direction: column;
    max-height: 600px;
    overflow: hidden;
  }

  .selector-header {
    padding: 20px 20px 16px;
    background: var(--el-fill-color-lightest);
    border-bottom: 1px solid var(--el-border-color-lighter);

    .input-group {
      display: flex;
      gap: 12px;
      margin-bottom: 16px;

      .search-input {
        flex: 1;
      }
    }

    .category-tabs {
      display: flex;
      justify-content: center;

      :deep(.el-radio-button__inner) {
        padding: 8px 16px;
      }
    }

    .sub-category-bar {
      display: flex;
      align-items: center;
      justify-content: flex-end;
      margin-top: 12px;

      .icon-stats {
        display: flex;
        gap: 12px;
        align-items: center;
      }

      .icon-count {
        font-size: 12px;
        color: var(--el-text-color-secondary);
      }
    }

    .custom-input-area {
      margin-top: 16px;

      .custom-hint {
        margin-top: 8px;
        font-size: 12px;
        color: var(--el-text-color-secondary);
        text-align: center;

        .icon-link {
          color: var(--el-color-primary);
          text-decoration: none;

          &:hover {
            text-decoration: underline;
          }
        }
      }
    }
  }

  .loading-state {
    display: flex;
    flex-direction: column;
    gap: 16px;
    align-items: center;
    justify-content: center;
    height: 300px;
    font-size: 14px;
    color: var(--el-text-color-secondary);
  }

  .load-more {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 16px;
    margin-top: 12px;
    font-size: 13px;
    color: var(--el-color-primary);
    cursor: pointer;
    border: 1px dashed var(--el-border-color);
    border-radius: 8px;
    transition: all 0.2s;

    &:hover {
      background: var(--el-color-primary-light-9);
      border-color: var(--el-color-primary);
    }
  }

  .icon-list-wrapper {
    flex: 1;
    padding: 20px;
    overflow: hidden;
  }

  .icon-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
    gap: 12px;
  }

  .icon-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 16px 8px;
    cursor: pointer;
    background: var(--el-fill-color-lightest);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;
    transition: all 0.2s;

    &:hover {
      background: var(--el-color-primary-light-9);
      border-color: var(--el-color-primary-light-5);
      box-shadow: var(--shadow-md);
      transform: translateY(-2px);
    }

    &.active {
      background: var(--el-color-primary-light-9);
      border-color: var(--el-color-primary);

      .icon-name {
        font-weight: 600;
        color: var(--el-color-primary);
      }
    }

    .icon-name {
      display: -webkit-box;
      max-width: 100%;
      margin-top: 8px;
      overflow: hidden;
      font-size: 11px;
      line-height: 1.2;
      color: var(--el-text-color-secondary);
      text-align: center;
      text-overflow: ellipsis;
      word-break: break-all;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
    }
  }

  .custom-preview-area {
    padding: 40px 20px;
    text-align: center;

    .preview-title {
      margin-bottom: 24px;
      font-size: 14px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .preview-box {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      min-height: 200px;
      padding: 40px;
      margin-bottom: 32px;
      background: var(--el-fill-color-lightest);
      border: 2px dashed var(--el-border-color);
      border-radius: 12px;
    }

    .preview-icon-large {
      margin-bottom: 16px;
      color: var(--el-color-primary);
    }

    .preview-placeholder {
      font-size: 14px;
      color: var(--el-text-color-placeholder);
    }

    .preview-icon-name {
      padding: 4px 12px;
      font-family: var(--font-mono);
      font-size: 13px;
      color: var(--el-text-color-secondary);
      background: var(--el-fill-color-lighter);
      border-radius: 4px;
    }

    .preview-sizes {
      display: flex;
      gap: 48px;
      justify-content: center;

      .size-item {
        display: flex;
        flex-direction: column;
        gap: 12px;
        align-items: center;

        .size-label {
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }
      }
    }
  }

  .dialog-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;

    .selected-info {
      font-size: 14px;
      color: var(--el-text-color-secondary);

      strong {
        margin-left: 4px;
        color: var(--el-color-primary);
      }
    }
  }
</style>
