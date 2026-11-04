/**
 * v-auth 权限指令
 *
 * 适用于后端权限控制模式，基于权限标识控制 DOM 元素的显示和隐藏。
 * 如果用户没有对应权限，元素将从 DOM 中移除。
 *
 * ## 主要功能
 *
 * - 权限验证 - 根据路由 meta 中的权限列表验证用户权限
 * - DOM 控制 - 无权限时自动移除元素，而非隐藏
 * - 响应式更新 - 权限变化时自动更新元素状态
 *
 * ## 使用示例
 *
 * ```vue
 * <!-- 只有拥有 'add' 权限的用户才能看到新增按钮 -->
 * <el-button v-auth="'add'">新增</el-button>
 *
 * <!-- 只有拥有 'edit' 权限的用户才能看到编辑按钮 -->
 * <el-button v-auth="'edit'">编辑</el-button>
 *
 * <!-- 只有拥有 'delete' 权限的用户才能看到删除按钮 -->
 * <el-button v-auth="'delete'">删除</el-button>
 * ```
 *
 * ## 注意事项
 *
 * - 默认直接移除 DOM 元素；使用 `v-auth.explain` 时改为禁用 + 悬浮说明
 * - 权限列表从当前路由的 meta.authList 中获取
 *
 * @module directives/auth
 */

import { type App, type Directive, type DirectiveBinding } from 'vue'
import { useUserStore } from '@/store/modules/user'

interface AuthBinding extends DirectiveBinding {
  value: string
}

const DENIED_TEXT = '当前角色无此操作权限'

function checkAuthPermission(el: HTMLElement, binding: AuthBinding): void {
  const userStore = useUserStore()

  // 超级管理员自动拥有所有权限
  const isSuperAdmin = userStore.info?.roles?.includes('R_SUPER')
  if (isSuperAdmin) {
    if (binding.modifiers?.explain) restoreElement(el)
    return
  }

  const buttonPermissions = userStore.buttonPermissions || []
  const hasPermission = binding.value ? buttonPermissions.includes(binding.value) : true

  if (!hasPermission) {
    // .explain：保留按钮但禁用并解释原因，避免功能「凭空消失」
    if (binding.modifiers?.explain) explainElement(el)
    else removeElement(el)
  } else if (binding.modifiers?.explain) {
    restoreElement(el)
  }
}

function removeElement(el: HTMLElement): void {
  if (el.parentNode) {
    el.parentNode.removeChild(el)
  }
}

/** 禁用 + 说明：点击在捕获阶段拦截，title 与 aria 提供解释 */
function explainElement(el: HTMLElement): void {
  el.setAttribute('aria-disabled', 'true')
  el.setAttribute('title', DENIED_TEXT)
  el.classList.add('is-auth-disabled')
  if (el instanceof HTMLButtonElement) el.disabled = true
  if (!el.dataset.authGuard) {
    el.dataset.authGuard = '1'
    el.addEventListener(
      'click',
      (event) => {
        if (el.dataset.authGuard !== '1') return
        event.preventDefault()
        event.stopImmediatePropagation()
      },
      true
    )
  }
}

function restoreElement(el: HTMLElement): void {
  delete el.dataset.authGuard
  el.removeAttribute('aria-disabled')
  el.removeAttribute('title')
  el.classList.remove('is-auth-disabled')
  if (el instanceof HTMLButtonElement) el.disabled = false
}

const authDirective: Directive = {
  mounted: checkAuthPermission,
  updated: checkAuthPermission
}

export function setupAuthDirective(app: App): void {
  app.directive('auth', authDirective)
}
