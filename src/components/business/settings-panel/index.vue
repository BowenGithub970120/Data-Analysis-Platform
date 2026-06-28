<!-- 全局设置面板 -->
<template>
  <ElDrawer
    v-model="visible"
    title="系统设置"
    size="450px"
    direction="rtl"
    :close-on-click-modal="false"
  >
    <div class="settings-panel">
      <ElForm label-width="120px" label-position="left">
        <!-- 数据源设置 -->
        <ElDivider content-position="left">
          <ArtSvgIcon icon="ri:database-2-line" class="mr-2" />
          数据源设置
        </ElDivider>

        <ElFormItem label="数据源">
          <ElRadioGroup v-model="localSettings.dataSource" @change="handleDataSourceChange">
            <ElRadio value="supabase">
              <ArtSvgIcon icon="ri:cloud-line" class="mr-1" />
              Supabase
            </ElRadio>
            <ElRadio value="sqlite">
              <ArtSvgIcon icon="ri:database-line" class="mr-1" />
              SQLite
            </ElRadio>
          </ElRadioGroup>
          <div class="form-tip">
            {{ dataSourceTip }}
          </div>
        </ElFormItem>

        <!-- 自动刷新设置 -->
        <ElDivider content-position="left">
          <ArtSvgIcon icon="ri:refresh-line" class="mr-2" />
          自动刷新
        </ElDivider>

        <ElFormItem label="启用自动刷新">
          <ElSwitch v-model="localSettings.autoRefresh" />
        </ElFormItem>

        <ElFormItem v-if="localSettings.autoRefresh" label="刷新间隔">
          <ElSelect v-model="localSettings.refreshInterval" style="width: 100%">
            <ElOption label="30秒" :value="30000" />
            <ElOption label="1分钟" :value="60000" />
            <ElOption label="2分钟" :value="120000" />
            <ElOption label="5分钟" :value="300000" />
            <ElOption label="10分钟" :value="600000" />
          </ElSelect>
        </ElFormItem>

        <!-- 图表设置 -->
        <ElDivider content-position="left">
          <ArtSvgIcon icon="ri:bar-chart-box-line" class="mr-2" />
          图表设置
        </ElDivider>

        <ElFormItem label="图表主题">
          <ElRadioGroup v-model="localSettings.chartTheme">
            <ElRadio value="light">
              <ArtSvgIcon icon="ri:sun-line" class="mr-1" />
              浅色
            </ElRadio>
            <ElRadio value="dark">
              <ArtSvgIcon icon="ri:moon-line" class="mr-1" />
              深色
            </ElRadio>
          </ElRadioGroup>
        </ElFormItem>

        <ElFormItem label="显示迷你图">
          <ElSwitch v-model="localSettings.showMiniCharts" />
          <div class="form-tip"> 在指标卡片中显示趋势迷你图 </div>
        </ElFormItem>

        <ElFormItem label="图表动画">
          <ElSwitch v-model="localSettings.chartAnimation" />
          <div class="form-tip"> 关闭可提升性能 </div>
        </ElFormItem>

        <!-- 表格设置 -->
        <ElDivider content-position="left">
          <ArtSvgIcon icon="ri:table-line" class="mr-2" />
          表格设置
        </ElDivider>

        <ElFormItem label="默认每页条数">
          <ElSelect v-model="localSettings.defaultPageSize" style="width: 100%">
            <ElOption label="10条" :value="10" />
            <ElOption label="20条" :value="20" />
            <ElOption label="50条" :value="50" />
            <ElOption label="100条" :value="100" />
          </ElSelect>
        </ElFormItem>

        <ElFormItem label="显示行号">
          <ElSwitch v-model="localSettings.showRowNumber" />
        </ElFormItem>

        <!-- 性能设置 -->
        <ElDivider content-position="left">
          <ArtSvgIcon icon="ri:speed-line" class="mr-2" />
          性能设置
        </ElDivider>

        <ElFormItem label="启用数据缓存">
          <ElSwitch v-model="localSettings.enableCache" />
          <div class="form-tip"> 缓存可减少服务器请求，提升响应速度 </div>
        </ElFormItem>

        <ElFormItem v-if="localSettings.enableCache" label="缓存过期时间">
          <ElSelect v-model="localSettings.cacheExpiry" style="width: 100%">
            <ElOption label="1分钟" :value="1" />
            <ElOption label="5分钟" :value="5" />
            <ElOption label="10分钟" :value="10" />
            <ElOption label="30分钟" :value="30" />
            <ElOption label="1小时" :value="60" />
          </ElSelect>
        </ElFormItem>

        <!-- 导出设置 -->
        <ElDivider content-position="left">
          <ArtSvgIcon icon="ri:download-line" class="mr-2" />
          导出设置
        </ElDivider>

        <ElFormItem label="默认导出格式">
          <ElRadioGroup v-model="localSettings.exportFormat">
            <ElRadio value="excel">
              <ArtSvgIcon icon="ri:file-excel-2-line" class="mr-1" />
              Excel
            </ElRadio>
            <ElRadio value="csv">
              <ArtSvgIcon icon="ri:file-text-line" class="mr-1" />
              CSV
            </ElRadio>
          </ElRadioGroup>
        </ElFormItem>

        <ElFormItem label="最大导出行数">
          <ElInputNumber
            v-model="localSettings.exportMaxRows"
            :min="100"
            :max="100000"
            :step="1000"
            style="width: 100%"
          />
          <div class="form-tip"> 建议不超过 50000 行 </div>
        </ElFormItem>
      </ElForm>

      <!-- 操作按钮 -->
      <div class="settings-actions">
        <ElButton type="primary" :loading="saving" @click="handleSave">
          <ArtSvgIcon icon="ri:save-line" class="mr-1" />
          保存设置
        </ElButton>
        <ElButton @click="handleReset">
          <ArtSvgIcon icon="ri:refresh-line" class="mr-1" />
          恢复默认
        </ElButton>
        <ElButton @click="handleClearCache">
          <ArtSvgIcon icon="ri:delete-bin-line" class="mr-1" />
          清除缓存
        </ElButton>
      </div>

      <!-- 统计信息 -->
      <div class="settings-stats">
        <ElDivider content-position="left">
          <ArtSvgIcon icon="ri:information-line" class="mr-2" />
          统计信息
        </ElDivider>

        <div class="stat-item">
          <span class="stat-label">缓存数据量：</span>
          <span class="stat-value">{{ cacheSize }}</span>
        </div>
        <div class="stat-item">
          <span class="stat-label">最后更新：</span>
          <span class="stat-value">{{ lastUpdateTime }}</span>
        </div>
        <div class="stat-item">
          <span class="stat-label">自动刷新状态：</span>
          <ElTag :type="localSettings.autoRefresh ? 'success' : 'info'" size="small">
            {{ localSettings.autoRefresh ? '已启用' : '已禁用' }}
          </ElTag>
        </div>
      </div>
    </div>
  </ElDrawer>
</template>

<script setup lang="ts">
  import { ref, computed, watch } from 'vue'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import { useBusinessStore } from '@/store/modules/business'
  import dayjs from 'dayjs'

  defineOptions({ name: 'SettingsPanel' })

  const businessStore = useBusinessStore()
  const visible = defineModel<boolean>('visible')
  const saving = ref(false)

  // 本地设置副本
  const localSettings = ref({ ...businessStore.settings })

  // 数据源提示
  const dataSourceTip = computed(() => {
    return localSettings.value.dataSource === 'supabase'
      ? '使用 Supabase 云数据库，支持实时同步'
      : '使用本地 SQLite 数据库，需要启动后端服务'
  })

  // 缓存大小
  const cacheSize = computed(() => {
    const cache = businessStore.cachedData
    const size = cache.products.length + cache.inventory.length + (cache.statistics ? 1 : 0)
    return size > 0 ? `${size} 项` : '无缓存'
  })

  // 最后更新时间
  const lastUpdateTime = computed(() => {
    const lastUpdate = businessStore.cachedData.lastUpdate
    return lastUpdate ? dayjs(lastUpdate).format('YYYY-MM-DD HH:mm:ss') : '从未更新'
  })

  // 监听抽屉打开，同步最新设置
  watch(visible, (newVal) => {
    if (newVal) {
      localSettings.value = { ...businessStore.settings }
    }
  })

  // 数据源变化提示
  const handleDataSourceChange = (value: string | number | boolean | undefined) => {
    if (value === 'sqlite') {
      ElMessage.warning({
        message: '切换到 SQLite 需要启动后端服务',
        duration: 3000
      })
    }
  }

  // 保存设置
  const handleSave = async () => {
    saving.value = true
    try {
      // 更新 store
      businessStore.updateSettings(localSettings.value)

      // 模拟保存延迟
      await new Promise((resolve) => setTimeout(resolve, 500))

      ElMessage.success('设置已保存')
      visible.value = false

      // 触发全局刷新事件
      window.dispatchEvent(new CustomEvent('settings-updated'))
    } catch (error) {
      console.error('保存设置失败:', error)
      ElMessage.error('保存设置失败')
    } finally {
      saving.value = false
    }
  }

  // 恢复默认设置
  const handleReset = async () => {
    try {
      await ElMessageBox.confirm('确定要恢复默认设置吗？此操作不可撤销。', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })

      businessStore.resetSettings()
      localSettings.value = { ...businessStore.settings }

      ElMessage.success('已恢复默认设置')
    } catch (error) {
      // 用户取消
    }
  }

  // 清除缓存
  const handleClearCache = async () => {
    try {
      await ElMessageBox.confirm('确定要清除所有缓存数据吗？', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })

      businessStore.clearCache()
      ElMessage.success('缓存已清除')
    } catch (error) {
      // 用户取消
    }
  }
</script>

<style scoped lang="scss">
  .settings-panel {
    padding: 0 20px 20px;

    .form-tip {
      margin-top: 4px;
      font-size: 12px;
      line-height: 1.5;
      color: var(--el-text-color-secondary);
    }

    :deep(.el-divider) {
      margin: 24px 0 16px;

      .el-divider__text {
        display: flex;
        align-items: center;
        font-weight: 500;
        color: var(--el-text-color-primary);
      }
    }

    :deep(.el-form-item) {
      margin-bottom: 20px;
    }

    :deep(.el-radio),
    :deep(.el-radio-button) {
      display: flex;
      align-items: center;
    }

    .settings-actions {
      display: flex;
      flex-direction: column;
      gap: 12px;
      padding-top: 20px;
      margin-top: 32px;
      border-top: 1px solid var(--el-border-color-light);

      .el-button {
        width: 100%;
      }
    }

    .settings-stats {
      padding: 16px;
      margin-top: 24px;
      background: var(--el-fill-color-light);
      border-radius: 8px;

      .stat-item {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 8px 0;

        &:not(:last-child) {
          border-bottom: 1px solid var(--el-border-color-lighter);
        }

        .stat-label {
          font-size: 14px;
          color: var(--el-text-color-secondary);
        }

        .stat-value {
          font-size: 14px;
          font-weight: 500;
          color: var(--el-text-color-primary);
        }
      }
    }
  }
</style>
