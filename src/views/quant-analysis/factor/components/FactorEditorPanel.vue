<template>
  <div class="fe-shell">
    <!-- 左侧：Monaco 编辑器 -->
    <div class="fe-editor-col">
      <div class="fe-editor-header">
        <label class="quant-label">因子代码</label>
        <div class="fe-mode-switch">
          <el-radio-group v-model="currentCodeType" size="small" @change="handleCodeTypeChange">
            <el-radio-button value="公式">公式模式</el-radio-button>
            <el-radio-button value="Python">Python 模式</el-radio-button>
          </el-radio-group>
        </div>
        <span class="fe-editor-hint">{{
          codeType === 'Python'
            ? '继承 FactorBase 实现 compute()'
            : '86 算子 + 自动补全（Ctrl+Space）'
        }}</span>
      </div>
      <div ref="codeEditorRef" class="fe-editor-area"></div>
      <el-input
        v-if="!editorReady"
        v-model="formulaCode"
        type="textarea"
        :rows="14"
        class="fe-editor-fallback"
        placeholder="Monaco 尚未就绪时，这里可直接输入因子代码"
        @input="handleFallbackInput"
      />
    </div>

    <!-- 右侧：属性 + 操作 + 结果 + 规则 -->
    <div class="fe-props-col">
      <!-- 因子属性 -->
      <div class="fe-props-card glass-card">
        <h4 class="fe-props-title">因子属性</h4>
        <el-form label-position="top" size="small">
          <el-form-item label="名称">
            <el-input v-model="factorName" placeholder="如 my_momentum" />
          </el-form-item>
          <el-form-item label="描述">
            <el-input v-model="factorDesc" type="textarea" :rows="2" placeholder="因子逻辑描述" />
          </el-form-item>
          <el-form-item label="分类">
            <el-select v-model="factorCategory" class="fe-full-select">
              <el-option label="自定义" value="custom" />
              <el-option label="动量" value="momentum" />
              <el-option label="波动" value="volatility" />
              <el-option label="量价" value="volume_price" />
              <el-option label="趋势" value="trend" />
              <el-option label="风险" value="risk" />
            </el-select>
          </el-form-item>
          <el-form-item label="方向">
            <el-select v-model="factorDirection" class="fe-full-select">
              <el-option label="正向" value="正向" />
              <el-option label="负向" value="负向" />
            </el-select>
          </el-form-item>
          <el-form-item label="资产类型">
            <el-select v-model="factorAssetClass" class="fe-full-select">
              <el-option label="股票" value="stock" />
              <el-option label="期货" value="future" />
              <el-option label="期权" value="option" />
            </el-select>
          </el-form-item>
        </el-form>
      </div>

      <!-- 操作按钮 -->
      <div class="fe-actions glass-card">
        <el-button type="primary" :loading="isTesting" @click="handleTest">
          <i class="ri-play-line"></i> 验证并测试
        </el-button>
        <el-button :loading="isSaving" @click="handleSave">
          <i class="ri-save-line"></i> 保存因子
        </el-button>
        <el-button @click="handleExportPython">
          <i class="ri-file-code-line"></i> 导出 Python
        </el-button>
        <el-button @click="handleCopyAsJson">
          <i class="ri-clipboard-line"></i> 复制 JSON
        </el-button>
      </div>

      <!-- 测试结果 -->
      <FactorTestResult
        :test-result="testResult"
        :get-i-c-class="getICClass"
        :get-i-c-i-r-class="getICIRClass"
      />

      <!-- 编辑规则 -->
      <FactorEditRules
        :editing-rules="editingRules"
        :code-type="codeType"
      />

      <!-- 已保存因子列表 -->
      <SavedFactorList
        :saved-factors="savedFactors"
        @load-factor="loadFactorToEditor"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
  import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { useFactorEditor } from '../composables/editor/useFactorEditor'
  import { useFactorEditBridge } from '../composables/editor/useFactorEditBridge'
  import { factorApi } from '@/api/quant/factor'
  import FactorTestResult from './FactorTestResult.vue'
  import FactorEditRules from './FactorEditRules.vue'
  import SavedFactorList from './SavedFactorList.vue'

  const {
    codeEditorRef,
    editorReady,
    formulaCode,
    testResult,
    isTesting,
    isSaving,
    savedFactors,
    codeType,
    editingRules,
    initEditor,
    updateEditor,
    switchCodeType,
    dispose,
    testFormula,
    saveFactor,
    loadSavedFactors,
    loadFactorToEditor,
    loadEditingRules
  } = useFactorEditor()

  // ── 桥接：从因子目录加载 ──────────────────────────────────────────────────
  const { pendingFactor, consumePending } = useFactorEditBridge()
  const isLoadingFromRegistry = ref(false)

  /** 从统一因子注册表加载因子源码到编辑器 */
  async function loadFromRegistry(name: string) {
    isLoadingFromRegistry.value = true
    try {
      const res = await factorApi.getRegistrySource(name)
      const data = (res as any)?.data || res
      if (!data?.source_code) {
        ElMessage.warning(`因子 ${name} 没有可加载的源码`)
        return
      }

      // 切换 codeType
      const ct = data.code_type === 'Python' ? 'Python' : '公式'
      if (ct !== codeType.value) {
        switchCodeType(ct)
      }

      // 加载源码到编辑器
      updateEditor(data.source_code)
      formulaCode.value = data.source_code

      // 填充属性面板
      factorName.value = data.name || ''
      factorDesc.value = data.description || ''
      factorCategory.value = data.category || 'custom'

      ElMessage.success(`已加载因子: ${data.name}`)
    } catch (err: unknown) {
      ElMessage.error(err instanceof Error ? err.message : '加载因子源码失败')
    } finally {
      isLoadingFromRegistry.value = false
    }
  }

  /** 尝试消费桥接中的待编辑因子 */
  function tryConsumePending() {
    const factor = consumePending()
    if (factor) {
      loadFromRegistry(factor.value)
    }
  }

  // 监听 pendingFactor 变化（编辑器已就绪时）
  watch(pendingFactor, (val) => {
    if (val && editorReady.value) {
      tryConsumePending()
    }
  })

  // 编辑器就绪后也检查一次（处理时序：目录先设值 → 编辑器后挂载）
  watch(editorReady, (ready) => {
    if (ready && pendingFactor.value) {
      tryConsumePending()
    }
  })

  // ── 因子属性 ────────────────────────────────────────────────────────────────
  const factorName = ref('')
  const factorDesc = ref('')
  const factorCategory = ref('custom')
  const factorDirection = ref('正向')
  const factorAssetClass = ref('stock')

  // ── 代码类型双向绑定 ────────────────────────────────────────────────────────
  const currentCodeType = computed({
    get: () => codeType.value,
    set: (val: '公式' | 'Python') => switchCodeType(val)
  })

  function handleCodeTypeChange(val: string | number | boolean) {
    switchCodeType(val as '公式' | 'Python')
  }

  // ── 事件处理 ────────────────────────────────────────────────────────────────

  async function handleTest() {
    await testFormula()
    if (testResult.value?.valid) {
      ElMessage.success(
        `IC=${testResult.value.ic_mean?.toFixed(4)}, ICIR=${testResult.value.icir?.toFixed(2)}`
      )
    } else if (testResult.value?.error) {
      ElMessage.error(`代码错误：${testResult.value.error}`)
    }
  }

  async function handleSave() {
    if (!factorName.value) {
      ElMessage.warning('请输入因子名称')
      return
    }
    await saveFactor({
      name: factorName.value,
      description: factorDesc.value,
      category: factorCategory.value,
      direction: factorDirection.value,
      asset_class: factorAssetClass.value
    })
    ElMessage.success('因子已保存')
    loadSavedFactors()
  }

  function handleFallbackInput(val: string) {
    formulaCode.value = val
  }

  // ── 导出 Python（C2）────────────────────────────────────────────────────────
  async function handleExportPython() {
    if (!factorName.value) {
      ElMessage.warning('请先输入因子名称')
      return
    }
    try {
      const res = await factorApi.exportPython({
        factor_name: factorName.value,
        code: formulaCode.value,
        code_type: codeType.value === 'Python' ? 'python' : 'formula',
        description: factorDesc.value,
        category: factorCategory.value
      })
      const blob = new Blob([res.content], { type: 'text/x-python;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = res.filename || `${factorName.value}.py`
      a.click()
      URL.revokeObjectURL(url)
      ElMessage.success(`已导出 ${res.filename}`)
    } catch (err: unknown) {
      ElMessage.error(err instanceof Error ? err.message : '导出失败')
    }
  }

  // ── 复制 JSON（C2）──────────────────────────────────────────────────────────
  async function handleCopyAsJson() {
    if (!factorName.value) {
      ElMessage.warning('请先输入因子名称')
      return
    }
    const factorDef = {
      name: factorName.value,
      description: factorDesc.value,
      category: factorCategory.value,
      direction: factorDirection.value,
      asset_class: factorAssetClass.value,
      code_type: codeType.value,
      code: formulaCode.value
    }
    try {
      await navigator.clipboard.writeText(JSON.stringify(factorDef, null, 2))
      ElMessage.success('因子定义 JSON 已复制到剪贴板')
    } catch (error: unknown) {
      console.error('[FactorEditorPanel->factorDef] error:', error)
      ElMessage.error('复制失败，请手动复制')
    }
  }

  function getICClass(v?: number) {
    if (v == null) return ''
    return v > 0.03 ? 'ic-good' : v > 0.01 ? 'ic-ok' : 'ic-weak'
  }

  function getICIRClass(v?: number) {
    if (v == null) return ''
    return v > 1.5 ? 'icir-good' : v > 0.5 ? 'icir-ok' : 'icir-weak'
  }

  // ── 生命周期 ────────────────────────────────────────────────────────────────

  onMounted(() => {
    initEditor(formulaCode.value)
    loadSavedFactors()
    loadEditingRules()
  })

  onBeforeUnmount(() => {
    dispose()
  })
</script>

<style lang="scss" scoped>
  @use '../factor-common';

  .fe-shell {
    display: flex;
    gap: 16px;
    padding: 0 4px;
  }

  // ── 左侧编辑器 ──────────────────────────────────────────────────────────────

  .fe-editor-col {
    display: flex;
    flex: 7;
    flex-direction: column;
    gap: 12px;
    min-width: 0;
  }

  .fe-editor-header {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .fe-mode-switch {
    :deep(.el-radio-button__inner) {
      padding: 4px 12px;
      font-size: 12px;
    }
  }

  .fe-editor-hint {
    margin-left: auto;
    font-size: 12px;
    color: var(--qa-text-sub, #64748b);
  }

  .fe-editor-area {
    flex: 1;
    min-height: 480px;
    overflow: hidden;
    border: 1px solid var(--qa-border, rgb(148 163 184 / 20%));
    border-radius: 8px;
  }

  .fe-editor-fallback {
    font-family: var(--font-mono);
    font-size: 13px;
    line-height: 1.6;
  }

  // ── 右侧属性面板 ────────────────────────────────────────────────────────────

  .fe-props-col {
    display: flex;
    flex: 3;
    flex-direction: column;
    gap: 14px;
    min-width: 260px;
    max-width: 360px;
    max-height: calc(100vh - 200px);
    overflow-y: auto;
  }

  .fe-props-card {
    padding: 16px;
  }

  .fe-props-title {
    display: flex;
    gap: 6px;
    align-items: center;
    margin: 0 0 12px;
    font-size: 14px;
    font-weight: 700;
    color: var(--qa-text, #0f172a);
  }

  .fe-full-select {
    width: 100%;
  }

  .fe-actions {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    padding: 16px;

    :deep(.el-button) {
      width: 100%;
      margin: 0;
    }
  }

  // ── 操作按钮 ──────────────────────────────────────────────────────────────────

  .fe-actions {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    padding: 16px;

    :deep(.el-button) {
      width: 100%;
      margin: 0;
    }
  }
</style>
