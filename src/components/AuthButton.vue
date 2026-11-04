<!--
  AuthButton.vue — 按钮级权限控制组件

  用法  A（推荐）action 短名，自动从当前路由 meta.authMark 拼接
    <AuthButton type="primary" action="add" @click="onAdd">新增角色</AuthButton>

  用法  B（兼容）perm 全路径
    <AuthButton type="primary" perm="iam:role:add" @click="onAdd">新增角色</AuthButton>

  用法  C（跨页面复用组件）显式指定 pageAuthMark
    <AuthButton page-auth-mark="iam:role" action="edit" @click="onEdit">编辑</AuthButton>

  设计
    - action prop：短名（如 'add'），自动从 useRoute().meta.authMark 拼接完整权限码
    - perm prop：全路径（如 'iam:role:add'），兼容现有代码
    - pageAuthMark prop：显式指定页面 authMark（用于跨页面复用组件）
    - 优先级：perm > action(+pageAuthMark) > action(+route.authMark)
    - 无权限时整棵 DOM 移除（与 v-auth 指令行为一致），不留占位、不占布局
    - 超级管理员（R_SUPER）自动放行
    - 与 ElButton 行为兼容：透传所有 props / attrs / listeners / slots
-->
<template>
  <!-- explain：无权限时保留按钮但禁用并解释，而不是让功能凭空消失 -->
  <ElTooltip v-if="explain && !hasPermission" content="当前角色无此操作权限" placement="top">
    <span class="auth-btn-explain">
      <ElButton v-bind="$attrs" disabled aria-disabled="true">
        <slot />
      </ElButton>
    </span>
  </ElTooltip>
  <ElButton v-else-if="hasPermission" v-bind="$attrs" @click="(e) => emit('click', e)">
    <slot />
  </ElButton>
</template>

<script setup lang="ts">
  /**
   * AuthButton — 按钮级权限控制
   *
   * 支持三种权限声明方式：
   * 1. perm: 全路径 "iam:role:add"（向后兼容）
   * 2. action: 短名 "add"，自动从路由 meta.authMark 拼接
   * 3. action + pageAuthMark: 短名 + 显式页面标识（跨页面组件）
   *
   * 内部基于 useButtonPermission() 判断权限。
   */
  import { computed } from 'vue'
  import { useRoute } from 'vue-router'
  import { ElButton, ElTooltip } from 'element-plus'
  import { useButtonPermission } from '@/composables/useButtonPermission'

  const props = withDefaults(
    defineProps<{
      /** 所需权限码（全路径），如 "iam:role:add" */
      perm?: string
      /** 按钮动作短名，如 "add"，自动从路由 meta.authMark 拼接 */
      action?: string
      /** 显式指定页面 authMark（用于跨页面复用组件时） */
      pageAuthMark?: string
      /** 任意一个权限命中即可，传入字符串数组时使用（全路径） */
      anyPerm?: string[]
      /** 无权限时禁用并解释，而非隐藏（量化模块默认开启） */
      explain?: boolean
    }>(),
    {
      perm: '',
      action: '',
      pageAuthMark: '',
      anyPerm: undefined,
      explain: false
    }
  )

  const emit = defineEmits<{
    (e: 'click', evt: MouseEvent): void
  }>()

  const route = useRoute()
  const { hasPermission: check, hasAnyPermission } = useButtonPermission()

  /** 解析最终的全路径权限码 */
  const resolvedPerm = computed<string>(() => {
    // 方式 1: perm 全路径优先
    if (props.perm) {
      return props.perm
    }
    // 方式 2/3: action + pageAuthMark 或 action + route.authMark
    if (props.action) {
      const authMark = props.pageAuthMark || (route.meta?.authMark as string | undefined)
      if (authMark) {
        return `${authMark}:${props.action}`
      }
    }
    return ''
  })

  const hasPermission = computed<boolean>(() => {
    // 方式 1/2/3: 解析后的全路径
    if (resolvedPerm.value) {
      return check(resolvedPerm.value)
    }
    // anyPerm 兜底
    if (props.anyPerm?.length) {
      return hasAnyPermission(props.anyPerm)
    }
    // 未声明任何权限时放行（避免误隐藏）
    return true
  })
</script>
