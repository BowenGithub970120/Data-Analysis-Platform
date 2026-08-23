<template>
  <el-dialog
    :model-value="visible"
    title="新建实验"
    width="520px"
    @update:model-value="(v) => $emit('update:visible', v)"
  >
    <el-form :model="localForm" label-width="100px" size="default">
      <el-form-item label="实验名称" required>
        <el-input
          v-model="localForm.name"
          placeholder="请输入实验名称"
          maxlength="50"
          show-word-limit
        />
      </el-form-item>
      <el-form-item label="来源" required>
        <el-radio-group v-model="localForm.sourceMode">
          <el-radio value="strategy">从策略导入</el-radio>
          <el-radio value="workflow">从工作流导入</el-radio>
        </el-radio-group>
      </el-form-item>
      <el-form-item v-if="localForm.sourceMode === 'strategy'" label="选择策略" required>
        <el-select
          v-model="localForm.selectedStrategyId"
          placeholder="选择已有策略"
          :loading="form.strategyLoading"
          style="width: 100%"
          clearable
          filterable
          @change="$emit('strategy-selected', $event)"
        >
          <el-option
            v-for="s in form.strategyList"
            :key="s.id"
            :label="s.name || s.id"
            :value="s.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item v-if="localForm.sourceMode === 'workflow'" label="选择工作流" required>
        <el-select
          v-model="localForm.selectedWorkflowId"
          placeholder="选择已有工作流"
          :loading="form.workflowLoading"
          style="width: 100%"
          clearable
          filterable
        >
          <el-option v-for="wf in form.workflowList" :key="wf.id" :label="wf.name" :value="wf.id" />
        </el-select>
        <div
          v-if="form.workflowLoading"
          style="
            margin-top: 4px;
            font-size: 12px;
            color: var(--quant-text-muted, var(--art-gray-700));
          "
        >
          加载工作流列表中...
        </div>
      </el-form-item>
      <el-form-item label="策略 ID">
        <el-input
          v-model="localForm.strategy_id"
          :placeholder="form.sourceMode === 'strategy' ? '自动填充' : '从工作流自动填充'"
          :disabled="true"
        />
      </el-form-item>
      <el-form-item label="开始日期" required>
        <el-date-picker
          v-model="localForm.start_date"
          type="date"
          value-format="YYYY-MM-DD"
          style="width: 100%"
        />
      </el-form-item>
      <el-form-item label="结束日期" required>
        <el-date-picker
          v-model="localForm.end_date"
          type="date"
          value-format="YYYY-MM-DD"
          style="width: 100%"
        />
      </el-form-item>
      <el-form-item label="参数空间（自动提取）">
        <el-input
          v-model="localForm.paramSpaceText"
          type="textarea"
          :rows="3"
          placeholder="选择策略或工作流后自动填充"
          :disabled="true"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="$emit('update:visible', false)">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="handleSubmit">创建并运行</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  interface StrategyOption {
    id: string
    name?: string
  }
  interface WorkflowOption {
    id: string
    name: string
  }
  interface CreateForm {
    name: string
    sourceMode: 'strategy' | 'workflow'
    selectedStrategyId: string
    selectedWorkflowId: string
    strategyList: StrategyOption[]
    workflowList: WorkflowOption[]
    strategyLoading: boolean
    workflowLoading: boolean
    strategy_id: string
    start_date: string
    end_date: string
    paramSpaceText: string
  }

  import { reactive, watch } from 'vue'

  const props = defineProps<{
    visible: boolean
    form: CreateForm
    submitting: boolean
  }>()

  const emit = defineEmits<{
    'update:visible': [val: boolean]
    submit: [form: CreateForm]
    'strategy-selected': [id: string]
  }>()

  // props.form 只读：本地可编辑副本，父级变更时同步（vue/no-mutating-props 修复）
  const localForm = reactive<CreateForm>({ ...props.form })
  watch(
    () => props.form,
    (v) => Object.assign(localForm, v),
    { deep: true }
  )

  const handleSubmit = () => emit('submit', { ...localForm })
</script>
