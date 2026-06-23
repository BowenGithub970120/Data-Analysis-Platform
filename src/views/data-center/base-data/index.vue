<template>
  <div class="base-data-page art-full-height">
    <div class="tabs-container">
      <ElTabs v-model="activeTab" class="art-tabs" @tab-change="handleTabChange">
        <ElTabPane v-for="tab in tabs" :key="tab.name" :label="tab.label" :name="tab.name">
          <ElCard class="art-table-card" shadow="never">
            <BaseDataTable
              v-if="activeTab === tab.name"
              :data-key="tab.name"
              :data-type="tab.dataType"
              :columns="tab.columns"
              @save="handleSave"
            />
          </ElCard>
        </ElTabPane>
      </ElTabs>

      <div class="tabs-actions">
        <ElButton
          v-ripple
          v-auth="'data:basedata:addTab'"
          type="primary"
          size="small"
          @click="handleAddTab"
        >
          <ArtSvgIcon icon="ri:add-line" class="mr-1" />
          新增
        </ElButton>
        <ElButton
          v-ripple
          v-auth="'data:basedata:manage'"
          type="info"
          size="small"
          @click="handleManageTabs"
        >
          <ArtSvgIcon icon="ri:settings-3-line" class="mr-1" />
          管理
        </ElButton>
      </div>
    </div>

    <!-- 新增/编辑 Tab 对话框 -->
    <TabEditDialog
      v-model:visible="tabDialogVisible"
      :title="tabDialogTitle"
      :is-editing="isEditingTab"
      :editing-tab="editingTab"
      @success="handleTabEditSuccess"
    />

    <!-- 管理 Tab 对话框 -->
    <TabManageDialog
      v-model:visible="manageDialogVisible"
      :tabs="tabs"
      @edit="handleManageEdit"
      @delete="handleManageDelete"
    />
  </div>
</template>

<script setup lang="tsx">
  import { ref } from 'vue'
  import { ElMessage } from '@/utils/element'
  import type { TabPaneName } from '@/utils/element'
  import BaseDataTable from './modules/base-data-table.vue'
  import TabEditDialog from './modules/TabEditDialog.vue'
  import TabManageDialog from './modules/TabManageDialog.vue'
  import { saveBaseData } from '@/api/other/data-center'
  import { authFetch } from '@/utils/http/auth-fetch'
  import { API_PREFIX } from '@/config/app.config'
  import type { TabConfig, ColumnDef } from './types'

  defineOptions({ name: 'BaseData' })

  const activeTab = ref('payment_banks')
  const tabDialogVisible = ref(false)
  const manageDialogVisible = ref(false)
  const tabDialogTitle = ref('新增 Tab')
  const isEditingTab = ref(false)
  const editingTab = ref<TabConfig | null>(null)

  // 默认 Tab 配置 - 基于最新的 base_data.db 数据库结构
  const defaultTabs: TabConfig[] = [
    {
      name: 'payment_banks',
      label: '付款银行费率',
      dataType: 'dict',
      columns: [
        { prop: 'bank_name', label: '银行名称', width: 200, editable: true, type: 'text' },
        { prop: 'rate', label: '费率', editable: true, type: 'number', precision: 4 },
        { prop: 'min_fee', label: '最低费用', editable: true, type: 'number', precision: 2 },
        { prop: 'max_fee', label: '最高费用', editable: true, type: 'number', precision: 2 },
        { prop: 'telegram_fee', label: '电报费', editable: true, type: 'number', precision: 2 },
        { prop: 'discount_spread', label: '优惠点差', editable: true, type: 'number', precision: 4 }
      ]
    },
    {
      name: 'financing_banks',
      label: '押汇银行费率',
      dataType: 'dict',
      columns: [
        { prop: 'bank_name', label: '银行名称', width: 200, editable: true, type: 'text' },
        {
          prop: 'financing_period_days',
          label: '融资期限(天)',
          editable: true,
          type: 'number',
          precision: 0
        },
        {
          prop: 'financing_interest_rate',
          label: '融资利率',
          editable: true,
          type: 'number',
          precision: 6
        }
      ]
    },
    {
      name: 'customers',
      label: '客户信息',
      dataType: 'dict',
      columns: [
        { prop: 'customer_name', label: '客户名称', width: 300, editable: true, type: 'text' },
        {
          prop: 'default_penalty_rate',
          label: '违约费率',
          editable: true,
          type: 'number',
          precision: 6
        },
        { prop: 'currency', label: '币种', editable: true, type: 'text', width: 100 },
        { prop: 'sales_person', label: '业务人员', editable: true, type: 'text', width: 120 }
      ]
    },
    {
      name: 'products',
      label: '产品信息',
      dataType: 'dict',
      columns: [
        { prop: 'product_name', label: '产品名称', width: 250, editable: true, type: 'text' },
        { prop: 'vat_rate', label: '增值税率', editable: true, type: 'number', precision: 4 },
        { prop: 'product_type', label: '产品类型', editable: true, type: 'text', width: 120 },
        { prop: 'meat_type', label: '肉类品种', editable: true, type: 'text', width: 120 }
      ]
    },
    {
      name: 'countries',
      label: '国别信息',
      dataType: 'dict',
      columns: [
        { prop: 'country_name', label: '国家名称', width: 200, editable: true, type: 'text' },
        {
          prop: 'default_payment_days',
          label: '默认付款天数',
          editable: true,
          type: 'number',
          precision: 1
        },
        {
          prop: 'has_trade_agreement',
          label: '有贸易协定',
          editable: true,
          type: 'number',
          precision: 0
        }
      ]
    },
    {
      name: 'categories',
      label: '品类信息',
      dataType: 'dict',
      columns: [
        { prop: 'category_name', label: '品类名称', width: 250, editable: true, type: 'text' },
        { prop: 'meat_type', label: '肉类品种', editable: true, type: 'text', width: 120 }
      ]
    },
    {
      name: 'tax_rates',
      label: '税率配置',
      dataType: 'dict',
      columns: [
        { prop: 'country_name', label: '国家名称', width: 150, editable: true, type: 'text' },
        { prop: 'category_name', label: '品类名称', width: 150, editable: true, type: 'text' },
        { prop: 'tariff_rate', label: '关税率', editable: true, type: 'number', precision: 4 },
        { prop: 'vat_rate', label: '增值税率', editable: true, type: 'number', precision: 4 },
        {
          prop: 'effective_date',
          label: '生效日期',
          editable: true,
          type: 'date',
          format: 'YYYY-MM-DD'
        },
        { prop: 'notes', label: '备注', editable: true, type: 'text', width: 200 }
      ]
    },
    {
      name: 'category_overdue_rules',
      label: '品类逾期规则',
      dataType: 'dict',
      columns: [
        { prop: 'category_name', label: '品类名称', width: 250, editable: true, type: 'text' },
        { prop: 'overdue_days', label: '逾期天数', editable: true, type: 'number', precision: 0 }
      ]
    },
    {
      name: 'warehouses',
      label: '仓库列表',
      dataType: 'dict',
      columns: [
        { prop: 'warehouse_name', label: '仓库名称', width: 300, editable: true, type: 'text' }
      ]
    },
    {
      name: 'transport_types',
      label: '运输方式',
      dataType: 'dict',
      columns: [
        { prop: 'transport_type', label: '运输方式', width: 200, editable: true, type: 'text' }
      ]
    },
    {
      name: 'execution_statuses',
      label: '执行状态',
      dataType: 'dict',
      columns: [
        { prop: 'status_name', label: '状态名称', width: 200, editable: true, type: 'text' }
      ]
    },
    {
      name: 'document_submission_modes',
      label: '交单方式',
      dataType: 'dict',
      columns: [{ prop: 'mode_name', label: '交单方式', width: 200, editable: true, type: 'text' }]
    },
    {
      name: 'currencies',
      label: '货币类型',
      dataType: 'dict',
      columns: [
        { prop: 'currency_code', label: '货币代码', width: 120, editable: true, type: 'text' },
        { prop: 'currency_name', label: '货币名称', editable: true, type: 'text', width: 150 }
      ]
    },
    {
      name: 'suppliers',
      label: '供应商信息',
      dataType: 'dict',
      columns: [
        { prop: 'supplier_name', label: '供应商名称', width: 300, editable: true, type: 'text' },
        { prop: 'country', label: '国别', editable: true, type: 'text', width: 120 },
        { prop: 'notes', label: '备注', editable: true, type: 'text', width: 200 }
      ]
    },
    {
      name: 'receiving_banks',
      label: '收款银行',
      dataType: 'dict',
      columns: [
        { prop: 'bank_account', label: '银行账户', width: 400, editable: true, type: 'text' },
        { prop: 'bank_name', label: '银行名称', editable: true, type: 'text', width: 150 }
      ]
    },
    {
      name: 'shipping_schedule',
      label: '船期数据',
      dataType: 'dict',
      columns: [
        { prop: 'order_number', label: '订单号', width: 200, editable: true, type: 'text' },
        {
          prop: 'arrival_date',
          label: '到港日期',
          editable: true,
          type: 'date',
          format: 'YYYY-MM-DD',
          width: 130
        },
        {
          prop: 'production_date',
          label: '生产日期',
          editable: true,
          type: 'date',
          format: 'YYYY-MM-DD',
          width: 130
        }
      ]
    },
    {
      name: 'customs_clearance_fees',
      label: '清关费用',
      dataType: 'dict',
      columns: [
        { prop: 'order_number', label: '订单号', width: 200, editable: true, type: 'text' },
        {
          prop: 'total_fee',
          label: '合计费用',
          editable: true,
          type: 'number',
          precision: 2,
          width: 120
        },
        {
          prop: 'payment_date',
          label: '实付日期',
          editable: true,
          type: 'date',
          format: 'YYYY-MM-DD',
          width: 130
        }
      ]
    }
  ]

  // 从 localStorage 加载 Tab 配置
  const tabs = ref<TabConfig[]>([])
  const TABS_VERSION = '2.2' // 版本号，修改此版本号会强制重新加载默认配置

  const loadTabs = () => {
    const saved = localStorage.getItem('base_data_tabs')
    const savedVersion = localStorage.getItem('base_data_tabs_version')

    // 如果版本不匹配或没有保存的配置，使用默认配置
    if (!saved || savedVersion !== TABS_VERSION) {
      tabs.value = [...defaultTabs]
      localStorage.setItem('base_data_tabs_version', TABS_VERSION)
      saveTabs()
    } else {
      try {
        tabs.value = JSON.parse(saved)
      } catch (error: unknown) {
        console.error('[index->savedVersion] error:', error)
        tabs.value = [...defaultTabs]
        saveTabs()
      }
    }
  }

  const saveTabs = () => {
    localStorage.setItem('base_data_tabs', JSON.stringify(tabs.value))
  }

  onMounted(() => {
    loadTabs()
  })

  const handleTabChange = (_name: TabPaneName) => {}

  const handleAddTab = () => {
    tabDialogTitle.value = '新增 Tab'
    isEditingTab.value = false
    editingTab.value = null
    tabDialogVisible.value = true
  }

  const handleManageEdit = (tab: TabConfig) => {
    tabDialogTitle.value = '编辑 Tab'
    isEditingTab.value = true
    editingTab.value = tab
    tabDialogVisible.value = true
  }

  const handleManageDelete = (tab: TabConfig) => {
    tabs.value = tabs.value.filter((t) => t.name !== tab.name)
    saveTabs()
    if (activeTab.value === tab.name && tabs.value.length > 0) {
      activeTab.value = tabs.value[0].name
    }
  }

  const handleTabEditSuccess = (updatedTab: Partial<TabConfig>) => {
    if (isEditingTab.value) {
      const index = tabs.value.findIndex((t) => t.name === updatedTab.name)
      if (index !== -1) {
        tabs.value[index] = { ...tabs.value[index], ...updatedTab }
      }
    } else {
      tabs.value.push(updatedTab as TabConfig)
      activeTab.value = updatedTab.name!
    }
    saveTabs()
  }

  const handleManageTabs = async () => {
    manageDialogVisible.value = true
    // 获取数据统计
    try {
      const response = await authFetch(`${API_PREFIX.BASE_DATA}/stats`, {
        method: 'GET'
      })
      if (response.ok) {
        const result = await response.json()
        const stats = result.data || {}
        tabs.value.forEach((tab) => {
          tab.dataCount = stats[tab.name] || 0
        })
      }
    } catch (error) {
      console.error('获取数据统计失败:', error)
    }
  }

  interface BaseDataSaveRow {
    key?: string | number
    name?: string | number
    [key: string]: unknown
  }

  const handleSave = async (data: BaseDataSaveRow) => {
    try {
      // 后端 save-item 期望 { dataKey, key, value } 结构
      // data 是行数据对象，需要提取 key 和 value 字段
      const key =
        typeof data.key === 'string' || typeof data.key === 'number'
          ? data.key
          : typeof data.name === 'string' || typeof data.name === 'number'
            ? data.name
            : String(Object.values(data)[0] ?? '')
      const value = { ...data }
      await saveBaseData({
        dataKey: activeTab.value,
        key: key,
        value: value
      })
      ElMessage.success('保存成功')
    } catch (error) {
      const msg = error instanceof Error ? error.message : '保存失败'
      ElMessage.error(msg)
    }
  }
</script>

<style scoped lang="scss">
  .base-data-page {
    display: flex;
    flex-direction: column;
    height: 100%;
    padding: 20px;

    .tabs-container {
      position: relative;
      display: flex;
      flex: 1;
      flex-direction: column;

      .tabs-actions {
        position: absolute;
        top: 8px;
        right: 20px;
        z-index: 10;
        display: flex;
        gap: 8px;
        padding-left: 20px;
        background: var(--el-bg-color);
      }
    }

    .art-tabs {
      display: flex;
      flex: 1;
      flex-direction: column;

      :deep(.el-tabs__header) {
        padding-right: 180px;
        margin-bottom: 20px;
      }

      :deep(.el-tabs__content) {
        flex: 1;
        overflow: hidden;
      }

      :deep(.el-tab-pane) {
        height: 100%;
      }
    }

    .art-table-card {
      display: flex;
      flex-direction: column;
      height: 100%;

      :deep(.el-card__body) {
        display: flex;
        flex: 1;
        flex-direction: column;
        overflow: hidden;
      }
    }
  }
</style>
