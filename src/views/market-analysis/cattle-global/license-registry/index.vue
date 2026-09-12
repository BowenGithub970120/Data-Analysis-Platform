<template>
  <div class="lr-page">
    <!-- 顶部说明条 -->
    <el-alert
      class="lr-alert"
      :closable="false"
      description="本清单为合规跟踪工具，不构成法律意见。带「待核」标记的条目来自交付文档遗留待办（U-01/U-02），其余条目的许可类型为按公开信息预标，待正式确认。"
      show-icon
      title="数据源许可清单（只读）"
      type="info"
    />

    <!-- 统计摘要 -->
    <div class="lr-summary">
      <el-tag effect="plain" size="large" type="success">✅ 已核：{{ verifiedCount }}</el-tag>
      <el-tag effect="plain" size="large" type="warning">⚠️ 待核：{{ pendingCount }}</el-tag>
      <span class="lr-summary__total">共 {{ registry.length }} 个数据源</span>
    </div>

    <!-- 只读清单表 -->
    <el-table :data="registry" border class="lr-table" size="default">
      <el-table-column label="数据源" min-width="170" prop="source" show-overflow-tooltip />
      <el-table-column label="国家/地区" min-width="130" prop="country" />
      <el-table-column label="官方地址" min-width="220">
        <template #default="{ row }">
          <el-link :href="row.officialUrl" target="_blank" type="primary">
            {{ row.officialUrl }}
          </el-link>
        </template>
      </el-table-column>
      <el-table-column label="许可类型" min-width="200" prop="licenseType" show-overflow-tooltip />
      <el-table-column label="使用限制" min-width="260" prop="restrictions" show-overflow-tooltip />
      <el-table-column label="合规状态" min-width="110">
        <template #default="{ row }">
          <el-tag :type="row.status === 'verified' ? 'success' : 'warning'" size="small">
            {{ row.status === 'verified' ? '✅ 已核' : '⚠️ 待核' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="备注" min-width="260" prop="remark" show-overflow-tooltip />
    </el-table>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'CattleGlobalLicenseRegistry' })

  import { computed } from 'vue'
  import { LICENSE_REGISTRY } from './license-registry'

  const registry = LICENSE_REGISTRY

  const verifiedCount = computed(() => registry.filter((e) => e.status === 'verified').length)
  const pendingCount = computed(() => registry.filter((e) => e.status === 'pending').length)
</script>

<style scoped>
  .lr-page {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .lr-alert {
    border-radius: 8px;
  }

  .lr-summary {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .lr-summary__total {
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }
</style>
