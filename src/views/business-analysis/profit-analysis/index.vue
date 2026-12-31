<!-- 利润分析主页面 -->
<template>
  <div class="profit-analysis-page">
    <div class="page-header">
      <h2>利润分析</h2>
      <AuthButton type="primary" action="add" @click="handleCreate">
        <i class="ri-add-line"></i>
        新建业务
      </AuthButton>
    </div>

    <!-- 标签页：已提交 / 草稿 -->
    <ElTabs v-model="activeTab" @tab-change="handleTabChange">
      <ElTabPane label="已提交记录" name="submitted">
        <ArtTableHeader
          v-model:columns="columnChecks"
          :loading="loading"
          @refresh="loadBusinessList"
        >
          <template #left>
            <ElSpace wrap>
              <ElInput
                v-model="searchKeyword"
                placeholder="搜索厂号、品类..."
                clearable
                class="profit-search-input"
                @clear="applySearch"
                @keyup.enter="applySearch"
              >
                <template #prefix>
                  <ArtSvgIcon icon="ri:search-line" />
                </template>
              </ElInput>
              <ElButton v-ripple type="primary" plain @click="applySearch">
                <ArtSvgIcon icon="ri:search-line" class="mr-1" />
                搜索
              </ElButton>

              <!-- 日期筛选器 -->
              <ElTooltip
                content="选择不同日期可查看该日期的成本和利润情况（自动重新计算）"
                placement="top"
              >
                <div>
                  <ElDatePicker
                    v-model="calculationDate"
                    type="date"
                    placeholder="计算日期"
                    format="YYYY/MM/DD"
                    style="width: 160px"
                    @change="handleDateChange"
                  >
                    <template #prefix>
                      <ArtSvgIcon icon="ri:calendar-line" />
                    </template>
                  </ElDatePicker>
                </div>
              </ElTooltip>

              <AuthButton v-ripple type="info" plain action="export" @click="handleExportDialog">
                <ArtSvgIcon icon="ri:download-line" class="mr-1" />
                导出数据
              </AuthButton>
            </ElSpace>
          </template>
        </ArtTableHeader>

        <!-- 表格组件 -->
        <ProfitTable
          :table-data="filteredTableData"
          :loading="loading"
          :is-border="isBorder"
          :is-zebra="isZebra"
          :table-size="tableSize"
          :is-header-background="isHeaderBackground"
          :column-checks="columnChecks"
          :is-admin="isAdmin"
          @edit="handleEdit"
          @delete="handleDelete"
          @analyze="handleAnalyze"
        />

        <!-- 综合分析图表 -->
        <ComprehensiveAnalysisChart
          v-if="selectedAnalysisRow"
          :business-data="selectedAnalysisRow"
          @close="handleCloseAnalysis"
          @apply-reverse="handleApplyReverseResult"
        />
      </ElTabPane>

      <ElTabPane name="draft">
        <template #label>
          <span>草稿 <ElBadge v-if="draftData" :value="1" class="draft-badge" /></span>
        </template>
        <div v-if="draftData" class="draft-card">
          <div class="draft-header">
            <div class="draft-info">
              <h3>未完成的业务草稿</h3>
              <p class="draft-time"
                >保存于：{{ new Date(draftData.updateTime).toLocaleDateString('zh-CN') }}</p
              >
              <p class="draft-step">当前步骤：{{ getStepName(draftData.currentStep) }}</p>
            </div>
            <div class="draft-actions">
              <ElButton type="primary" @click="handleContinueDraft">
                <i class="ri-edit-line"></i>
                继续编辑
              </ElButton>
              <ElButton type="danger" @click="handleDeleteDraft">
                <i class="ri-delete-bin-line"></i>
                删除草稿
              </ElButton>
            </div>
          </div>
          <div class="draft-preview">
            <div v-if="draftData.draftData.form?.goods?.factoryNumber" class="preview-item">
              <span class="label">厂号：</span>
              <span class="value">{{ draftData.draftData.form.goods.factoryNumber }}</span>
            </div>
            <div v-if="draftData.draftData.form?.goods?.category" class="preview-item">
              <span class="label">品类：</span>
              <span class="value">{{ draftData.draftData.form.goods.category }}</span>
            </div>
            <div v-if="draftData.draftData.form?.supplier?.country" class="preview-item">
              <span class="label">国别：</span>
              <span class="value">{{ draftData.draftData.form.supplier.country }}</span>
            </div>
            <div v-if="draftData.draftData.form?.purchase?.contractWeight" class="preview-item">
              <span class="label">重量：</span>
              <span class="value">{{ draftData.draftData.form.purchase.contractWeight }} 吨</span>
            </div>
          </div>
        </div>
        <ElEmpty v-else description="暂无草稿" />
      </ElTabPane>
    </ElTabs>

    <!-- 导出对话框组件 -->
    <ExportDialog
      v-model:visible="exportDialogVisible"
      :table-data-count="tableData.length"
      :filtered-data-count="filteredTableData.length"
      @confirm="handleExportConfirm"
    />

    <!-- 表单弹窗 -->
    <ProfitFormDialog
      v-model:visible="formVisible"
      :form-data="currentRow ?? undefined"
      :is-edit="isEdit"
      @submit="handleSubmit"
      @draft-deleted="loadDraft"
    />
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ProfitAnalysis' })
  import { ref, onMounted, computed } from 'vue'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import type { TabPaneName } from '@/utils/element'
  import ProfitFormDialog from './components/ProfitFormDialog.vue'
  import ComprehensiveAnalysisChart from './components/ComprehensiveAnalysisChart.vue'
  import ProfitTable from './components/ProfitTable.vue'
  import ExportDialog from './components/ExportDialog.vue'
  import AuthButton from '@/components/AuthButton.vue'
  import { useUserStore } from '@/store/modules/user'
  import { useTableStore } from '@/store/modules/table'
  import { storeToRefs } from '@/store'
  import {
    fetchBusinessList,
    createBusiness,
    updateBusiness,
    deleteBusiness,
    fetchDraft,
    deleteDraft as deleteDraftApi
  } from '@/api/business/profit-analysis'
  import { createDefaultForm } from './utils/profitFormDefaults'
  import { buildExportData } from './utils/helpers/exportHelpers'
  import { mapBusinessRow, recalculateRow } from './utils/helpers/businessHelpers'
  import { createDefaultColumnChecks } from './utils/constants'
  import type { CalculationResult, DraftData, ProfitFormData, BusinessRecord } from './utils/types'
  import type { ReverseCalculationResult } from './utils/types/reverseTypes'

  type AnalysisRow = BusinessRecord & CalculationResult
  type FormDialogRow =
    | (AnalysisRow & { _formData: ProfitFormData })
    | { _formData: ProfitFormData }
    | null

  const userStore = useUserStore()
  const tableStore = useTableStore()
  const { tableSize, isZebra, isBorder, isHeaderBackground } = storeToRefs(tableStore)
  const tableData = ref<AnalysisRow[]>([])
  const draftData = ref<DraftData | null>(null)
  const formVisible = ref(false)
  const currentRow = ref<FormDialogRow>(null)
  const isEdit = ref(false)
  const loading = ref(false)
  const activeTab = ref('submitted')
  const searchKeyword = ref('')
  // 已生效的搜索关键字：输入框只改 searchKeyword，点击「搜索」/回车/清空才生效
  const appliedKeyword = ref('')
  const exportDialogVisible = ref(false)
  const selectedAnalysisRow = ref<AnalysisRow | null>(null)
  const calculationDate = ref(new Date())

  // 列显示控制（初始值从常量工厂函数生成）
  const columnChecks = ref(createDefaultColumnChecks())

  // 获取列的显示状态（供 handleExportConfirm 使用）
  const getColumnVisible = (prop: string): boolean => {
    const col = columnChecks.value.find((c) => c.prop === prop)
    return col ? (col.visible ?? col.checked ?? true) : true
  }

  // 过滤后的表格数据（基于已生效关键字）
  const filteredTableData = computed(() => {
    if (!appliedKeyword.value) return tableData.value
    const keyword = appliedKeyword.value.toLowerCase()
    return tableData.value.filter((item: AnalysisRow) => {
      const row = item as Partial<BusinessRecord>
      return (
        item.goodsFactoryNumber?.toLowerCase().includes(keyword) ||
        item.goodsCategory?.toLowerCase().includes(keyword) ||
        row.userName?.toLowerCase().includes(keyword)
      )
    })
  })

  // 判断是否为管理员
  const isAdmin = computed(() => {
    const roles = userStore.info.roles || []
    return roles.includes('R_SUPER') || roles.includes('R_ADMIN')
  })

  // 获取当前用户信息
  const currentUser = computed(() => ({
    userId: userStore.info.userId,
    userEmail: userStore.info.userEmail || userStore.info.email,
    userName: userStore.info.nickName || userStore.info.userName || '未知用户'
  }))

  // 获取步骤名称
  const getStepName = (step: number) => {
    const steps = ['基础信息', '采购成本', '税款仓储', '销售信息', '预览提交']
    return steps[step] || '未知步骤'
  }

  /**
   * 批量重算 tableData（供 handleDateChange 和 onMounted 复用）
   * @param date 用于计算的基准日期
   * @param silent 是否静默（不显示成功提示）
   */
  const recalculateAll = async (date: Date, silent = false) => {
    if (tableData.value.length === 0) return
    loading.value = true
    try {
      tableData.value = (await Promise.all(
        tableData.value.map((item: AnalysisRow) => recalculateRow(item, date))
      )) as AnalysisRow[]
      if (!silent) ElMessage.success(`已按 ${date.toLocaleDateString('zh-CN')} 重新计算`)
    } catch (error) {
      console.error('批量计算失败:', error)
      ElMessage.error('重新计算失败')
    } finally {
      loading.value = false
    }
  }

  // 日期变化时重新计算
  const handleDateChange = () => recalculateAll(calculationDate.value)

  // 加载业务列表
  const loadBusinessList = async (silent = false) => {
    loading.value = true
    try {
      if (currentUser.value.userId == null) {
        loading.value = false
        if (!silent) ElMessage.warning('用户信息未加载，请刷新页面')
        return
      }
      // 一次性拉取全量，配合表格内客户端分页；记录量超过上限时显式告警而非静默截断
      const response = await fetchBusinessList({
        userId: String(currentUser.value.userId),
        pageSize: 5000
      })
      if (response && response.success) {
        if (response.total > response.data.length) {
          ElMessage.warning(
            `共 ${response.total} 条记录，当前仅加载前 ${response.data.length} 条，请缩小范围后重试`
          )
        }
        tableData.value = response.data
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          .map(mapBusinessRow as any)
          .map((item) => item as AnalysisRow)
        if (!silent) ElMessage.success('数据刷新成功')
      }
    } catch (error) {
      console.error('加载业务列表失败:', error)
      ElMessage.error('加载业务列表失败')
    } finally {
      loading.value = false
    }
  }

  // 加载草稿
  const loadDraft = async () => {
    if (!currentUser.value.userId) return
    try {
      const response = await fetchDraft(String(currentUser.value.userId))
      draftData.value = response ? (response as DraftData) : null
    } catch (error) {
      console.error('加载草稿失败:', error)
      draftData.value = null
    }
  }

  // 标签页切换
  const handleTabChange = (tabName: TabPaneName) => {
    if (tabName === 'draft') loadDraft()
  }

  // 继续编辑草稿
  const handleContinueDraft = () => {
    currentRow.value = null
    isEdit.value = false
    formVisible.value = true
  }

  // 删除草稿
  const handleDeleteDraft = () => {
    ElMessageBox.confirm('确定删除草稿吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
      .then(async () => {
        try {
          await deleteDraftApi(String(currentUser.value.userId!))
          ElMessage.success('草稿已删除')
          draftData.value = null
        } catch (error) {
          console.error('删除草稿失败:', error)
          ElMessage.error('删除草稿失败')
        }
      })
      .catch(() => {})
  }

  const handleCreate = () => {
    currentRow.value = null
    isEdit.value = false
    formVisible.value = true
  }

  // 应用反算结果（从分析弹窗）
  const handleApplyReverseResult = (
    result: ReverseCalculationResult | ReverseCalculationResult[]
  ) => {
    if (!selectedAnalysisRow.value?._formData) {
      ElMessage.error('无法获取业务数据')
      return
    }
    const newFormData = createDefaultForm()
    newFormData.sales.businessMode =
      selectedAnalysisRow.value._formData.sales.businessMode || 'self'

    const resultArray = Array.isArray(result) ? result : [result]
    for (const item of resultArray) {
      if (item.calculatedSalesPrice !== undefined)
        newFormData.sales.unitPrice = item.calculatedSalesPrice
      else if (item.calculatedClientServiceFeeRate !== undefined)
        newFormData.sales.clientServiceFeeRate = item.calculatedClientServiceFeeRate
      else if (item.calculatedClientWarehouseUnitPrice !== undefined)
        newFormData.sales.clientWarehouseUnitPrice = item.calculatedClientWarehouseUnitPrice
      else if (item.calculatedClientInOutFee !== undefined)
        newFormData.sales.clientInOutFee = item.calculatedClientInOutFee
      else if (item.calculatedClientOtherFees !== undefined)
        newFormData.sales.clientOtherFees = item.calculatedClientOtherFees
    }

    selectedAnalysisRow.value = null
    currentRow.value = { _formData: newFormData }
    isEdit.value = false
    formVisible.value = true
    ElMessage.success('已应用反算结果到表单，请填写其他必填项后提交')
  }

  const handleEdit = (row: AnalysisRow) => {
    currentRow.value = row
    isEdit.value = true
    formVisible.value = true
  }

  const handleSubmit = async (data: CalculationResult) => {
    try {
      const payload = data as unknown as Record<string, unknown>
      if (isEdit.value && currentRow.value && 'id' in currentRow.value) {
        await updateBusiness(String(currentRow.value.id), { businessData: payload })
        ElMessage.success('更新成功')
      } else {
        await createBusiness({
          userId: String(currentUser.value.userId!),
          userEmail: currentUser.value.userEmail!,
          userName: currentUser.value.userName,
          businessData: payload
        })
        ElMessage.success('创建成功')
      }
      formVisible.value = false
      loadBusinessList()
      loadDraft()
    } catch (error) {
      console.error('保存失败:', error)
      ElMessage.error('保存失败')
    }
  }

  const handleDelete = (row: AnalysisRow) => {
    ElMessageBox.confirm('确定删除该业务吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
      .then(async () => {
        try {
          await deleteBusiness(String(row.id))
          ElMessage.success('删除成功')
          loadBusinessList()
        } catch (error) {
          console.error('删除失败:', error)
          ElMessage.error('删除失败')
        }
      })
      .catch(() => {})
  }

  // 打开分析
  const handleAnalyze = (row: AnalysisRow) => {
    selectedAnalysisRow.value = row
    setTimeout(() => {
      const chartElement = document.querySelector('.comprehensive-analysis-chart')
      if (chartElement) chartElement.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }, 100)
  }

  // 关闭分析
  const handleCloseAnalysis = () => {
    selectedAnalysisRow.value = null
  }

  // 执行搜索：把输入框内容提交为生效关键字（过滤由 computed 完成）
  const applySearch = () => {
    appliedKeyword.value = searchKeyword.value.trim()
  }

  // 打开导出对话框
  const handleExportDialog = () => {
    exportDialogVisible.value = true
  }

  // 确认导出（由 ExportDialog 的 confirm 事件触发，携带 format 和 range）
  const handleExportConfirm = (format: string, range: string) => {
    try {
      const dataToExport = range === 'all' ? tableData.value : filteredTableData.value
      if (dataToExport.length === 0) {
        ElMessage.warning('没有数据可导出')
        return
      }

      const exportData = buildExportData(dataToExport, getColumnVisible, isAdmin.value)

      import('xlsx').then((XLSX) => {
        const ws = XLSX.utils.json_to_sheet(exportData)
        const wb = XLSX.utils.book_new()
        XLSX.utils.book_append_sheet(wb, ws, '利润分析')
        const ts = new Date()
        const fileName = `利润分析_${ts.toLocaleDateString('zh-CN').replace(/\//g, '')}_${ts.toLocaleTimeString('zh-CN', { hour12: false }).replace(/:/g, '')}`
        XLSX.writeFile(wb, `${fileName}.${format === 'excel' ? 'xlsx' : 'csv'}`)
        ElMessage.success(`成功导出 ${dataToExport.length} 条数据`)
        exportDialogVisible.value = false
      })
    } catch (error) {
      console.error('导出失败:', error)
      ElMessage.error('导出失败')
    }
  }

  // 页面加载时获取数据，然后用当前日期做初始重算
  onMounted(async () => {
    await loadBusinessList(true)
    loadDraft()
    await recalculateAll(calculationDate.value, true)
  })
</script>

<style scoped lang="scss">
  .profit-analysis-page {
    padding: 20px;
  }

  .page-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 20px;

    h2 {
      margin: 0;
      font-size: 24px;
      font-weight: 600;
    }
  }

  .text-success {
    font-weight: 600;
    color: var(--art-success);
  }

  .text-warning {
    font-weight: 600;
    color: var(--art-warning);
  }

  .text-danger {
    font-weight: 600;
    color: var(--art-error);
  }

  .draft-card {
    padding: 24px;
    background: var(--art-gray-200);
    border: 2px dashed var(--art-primary);
    border-radius: 12px;
  }

  .draft-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    padding-bottom: 20px;
    margin-bottom: 20px;
    border-bottom: 1px solid var(--default-border);
  }

  .draft-info {
    h3 {
      margin: 0 0 8px;
      font-size: 18px;
      color: var(--art-gray-900);
    }

    p {
      margin: 4px 0;
      font-size: 14px;
      color: var(--art-gray-600);
    }

    .draft-step {
      font-weight: 600;
      color: var(--art-primary);
    }
  }

  .draft-actions {
    display: flex;
    gap: 12px;
  }

  .draft-preview {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 16px;

    .preview-item {
      display: flex;
      gap: 8px;
      align-items: center;

      .label {
        font-size: 14px;
        color: var(--art-gray-600);
      }

      .value {
        font-size: 14px;
        font-weight: 600;
        color: var(--art-gray-900);
      }
    }
  }

  .draft-badge {
    margin-left: 8px;
  }

  // 响应式搜索输入框
  .profit-search-input {
    width: 200px;
  }

  @media (width <= 640px) {
    .profit-search-input {
      width: 100%;
    }

    .page-header {
      flex-direction: column;
      gap: 12px;
      align-items: flex-start;
    }
  }
</style>
