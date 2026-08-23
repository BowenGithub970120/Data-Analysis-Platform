<template>
  <div class="wf-config glass-card">
    <template v-if="selectedFlowNode">
      <h3 class="wf-config__title"><i class="ri-settings-3-line"></i> 节点配置</h3>
      <el-form :model="selectedFlowNode.data" label-width="80px" size="small">
        <el-form-item label="节点标签">
          <el-input v-model="selectedFlowNode.data.label" placeholder="输入标签" />
        </el-form-item>
        <el-form-item
          v-for="(def, key) in getNodeParams(selectedFlowNode.data.nodeType)"
          :key="key"
          :label="def.label"
        >
          <el-input
            v-if="def.type === 'string'"
            v-model="selectedFlowNode.data[key]"
            :placeholder="def.placeholder"
          />
          <el-input-number
            v-else-if="def.type === 'number'"
            v-model="selectedFlowNode.data[key]"
            :step="def.step || 1"
            style="width: 100%"
          />
          <el-select
            v-else-if="def.type === 'select'"
            v-model="selectedFlowNode.data[key]"
            style="width: 100%"
          >
            <el-option v-for="opt in def.options" :key="opt" :label="opt" :value="opt" />
          </el-select>
        </el-form-item>
      </el-form>
      <el-divider />
      <!-- 端口类型提示 -->
      <div v-if="getNodePortInfo(selectedFlowNode.data.nodeType)" class="wf-config__ports">
        <div class="wf-config__ports-title">端口类型</div>
        <div
          v-if="getNodePortInfo(selectedFlowNode.data.nodeType)!.inputs.length"
          class="wf-config__port-group"
        >
          <span class="wf-config__port-label">输入：</span>
          <el-tag
            v-for="port in getNodePortInfo(selectedFlowNode.data.nodeType)!.inputs"
            :key="port.id"
            size="small"
            type="info"
            style="margin: 2px"
          >
            {{ port.label }} ({{ getPortTypeLabel(port.type) }})
          </el-tag>
        </div>
        <div
          v-if="getNodePortInfo(selectedFlowNode.data.nodeType)!.outputs.length"
          class="wf-config__port-group"
        >
          <span class="wf-config__port-label">输出：</span>
          <el-tag
            v-for="port in getNodePortInfo(selectedFlowNode.data.nodeType)!.outputs"
            :key="port.id"
            size="small"
            type="success"
            style="margin: 2px"
          >
            {{ port.label }} ({{ getPortTypeLabel(port.type) }})
          </el-tag>
        </div>
      </div>
      <el-divider />
      <el-button
        size="small"
        type="danger"
        style="width: 100%"
        @click="$emit('remove-selected-node')"
      >
        <i class="ri-delete-bin-line"></i> 删除节点
      </el-button>
    </template>
    <div v-else class="wf-config__empty">
      <i class="ri-cursor-line"></i>
      <p>选中画布中的节点以配置</p>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { ParamDef } from '../types'

  /** 端口信息 */
  interface PortInfo {
    id: string
    type: string
    label: string
  }

  interface NodePortInfo {
    inputs: PortInfo[]
    outputs: PortInfo[]
  }

  /** 选中的流程节点（最小接口） */
  interface SelectedFlowNode {
    id: string
    data: {
      label: string
      nodeType: string
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      [key: string]: any
    }
  }

  interface Props {
    getNodeParams: (nodeType: string) => Record<string, ParamDef>
    getNodePortInfo: (nodeType: string) => NodePortInfo
    getPortTypeLabel: (portType: string) => string
  }

  defineProps<Props>()

  // 选中节点以 v-model 双向绑定：子组件编辑节点 data 需回写父级状态（vue/no-mutating-props 修复）
  const selectedFlowNode = defineModel<SelectedFlowNode | null>('selectedFlowNode', {
    required: true
  })

  defineEmits<{
    'remove-selected-node': []
  }>()
</script>

<style lang="scss" scoped>
  @use '../../quant-common' as *;

  .wf-config {
    padding: 12px;
    overflow-y: auto;

    &__title {
      display: flex;
      gap: 6px;
      align-items: center;
      margin-bottom: 12px;
      font-size: 14px;
      font-weight: 600;
    }

    &__empty {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      height: 200px;
      color: var(--quant-text-muted, var(--art-gray-700));

      i {
        margin-bottom: 8px;
        font-size: 32px;
        opacity: 0.4;
      }

      p {
        font-size: 13px;
      }
    }

    &__ports {
      margin-bottom: 12px;
    }

    &__ports-title {
      margin-bottom: 6px;
      font-size: 12px;
      font-weight: 600;
      color: var(--quant-text-muted, var(--art-gray-700));
    }

    &__port-group {
      display: flex;
      flex-wrap: wrap;
      gap: 2px;
      align-items: center;
      margin-bottom: 4px;
    }

    &__port-label {
      min-width: 40px;
      font-size: 11px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }
  }
</style>
