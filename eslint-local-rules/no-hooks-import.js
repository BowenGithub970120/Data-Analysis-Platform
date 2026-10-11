/**
 * ESLint custom rule: no-hooks-import
 *
 * 禁止从 `@/hooks` 导入，引导使用 `@/composables`。
 * 背景：项目已将 hooks 统一迁移到 composables 目录，@/hooks 仅作为兼容层保留。
 * 新代码应直接从 @/composables/ 导入，避免使用 @/hooks。
 *
 * 错误示例：
 *   import { useLogin } from '@/hooks'
 *   import { useTable } from '@/hooks/index'
 *
 * 正确示例：
 *   import { useLogin } from '@/composables/useLogin'
 *   import { useTable } from '@/composables/useTable'
 */

export default {
  meta: {
    type: 'suggestion',
    docs: {
      description: 'Disallow imports from @/hooks, use @/composables instead',
      recommended: true
    },
    schema: [],
    messages: {
      noHooksImport:
        "禁止从 '@/hooks' 导入，请使用 '@/composables' 替代。请改为从具体的 composable 文件导入：`import { xxx } from '@/composables/useXxx'`"
    }
  },

  create(context) {
    function checkImportSource(node) {
      const source = node.source && node.source.value
      if (!source || typeof source !== 'string') return

      // 匹配 @/hooks 或 @/hooks/...
      if (source === '@/hooks' || source.startsWith('@/hooks/')) {
        context.report({
          node: node.source,
          messageId: 'noHooksImport'
        })
      }
    }

    return {
      ImportDeclaration: checkImportSource,
      // 动态 import()
      ImportExpression(node) {
        const source = node.source && node.source.value
        if (!source || typeof source !== 'string') return
        if (source === '@/hooks' || source.startsWith('@/hooks/')) {
          context.report({
            node: node.source,
            messageId: 'noHooksImport'
          })
        }
      }
    }
  }
}
