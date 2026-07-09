<!--
  AuthButton.vue — 按钮级权限控制组件

  用法：
    <AuthButton type="primary" perm="system:role:add" @click="onAdd">新增角色</AuthButton>
    <AuthButton link type="danger" perm="system:role:delete" @click="onDel">删除</AuthButton>

  设计：
    - 通过 perm 属性声明所需权限码（格式：<domain>:<resource>:<action>）
    - 无权限时整棵 DOM 移除（与 v-auth 指令行为一致），不留占位、不占布局
    - 超级管理员（R_SUPER）自动放行
    - R_ADMIN 默认放行（与现有按钮权限配置一致，见 button-permissions.ts 角色映射）
    - 与 ElButton 行为兼容：透传所有 props / attrs / listeners / slots
-->
<template>
  <ElButton v-if="hasPermission" v-bind="$attrs" @click="(e) => emit('click', e)">
    <slot />
  </ElButton>
</template>

<script setup lang="ts">
/**
 * AuthButton — 按钮级权限控制
 *
 * 替代散落的 v-auth 指令写法，提供显式 perm 声明的组件形式。
 * 内部基于 useButtonPermission() 判断权限。
 */
import { computed } from 'vue'
import { ElButton } from 'element-plus'
import { useButtonPermission } from '@/hooks/core/useButtonPermission'

const props = withDefaults(
  defineProps<{
    /** 所需权限码，如 "system:role:add" */
    perm?: string
    /** 任意一个权限命中即可，传入字符串数组时使用 */
    anyPerm?: string[]
  }>(),
  {
    perm: '',
    anyPerm: undefined
  }
)

const emit = defineEmits<{
  (e: 'click', evt: MouseEvent): void
}>()

const { hasPermission: check, hasAnyPermission } = useButtonPermission()

const hasPermission = computed<boolean>(() => {
  if (props.perm) {
    return check(props.perm)
  }
  if (props.anyPerm?.length) {
    return hasAnyPermission(props.anyPerm)
  }
  // 未声明 perm 时放行（避免误隐藏）
  return true
})
</script>
