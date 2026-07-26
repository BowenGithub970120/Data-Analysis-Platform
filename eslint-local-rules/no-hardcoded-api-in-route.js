/**
 * ESLint custom rule: no-hardcoded-api-in-route
 *
 * 禁止在 src/router/modules/ 下任何文件中直接写 `/api/` 字符串字面量。
 * - 排除注释中的 `/api/`
 * - 排除字符串模板中引用 `API_PREFIX` 的情况（如 `${API_PREFIX}/xxx`）
 * - 允许在 import 路径中出现（如 `@/api/xxx`）
 *
 * 适用文件：src/router/modules/*.ts
 *
 * 正确示例：
 *   const url = `${API_PREFIX}/user/list`
 *
 * 错误示例：
 *   const url = '/api/user/list'
 *   fetch('/api/user/list')
 */

export default {
  meta: {
    type: 'problem',
    docs: {
      description: 'Disallow hardcoded `/api/` string literals in router module files',
      recommended: true
    },
    schema: [
      {
        type: 'object',
        properties: {
          allowedPatterns: {
            type: 'array',
            items: { type: 'string' },
            description: 'Regex patterns that are allowed even if they contain /api/'
          }
        },
        additionalProperties: false
      }
    ],
    messages: {
      noHardcodedApi:
        "Hardcoded API path '{{value}}' is not allowed in router modules. Use API_PREFIX constant instead."
    }
  },

  create(context) {
    const options = context.options[0] || {}
    const allowedPatterns = options.allowedPatterns || []
    const sourceCode = context.getSourceCode()

    /**
     * 检查当前节点是否在 import 声明中（允许 import 路径中的 /api/）
     */
    function isInsideImport(node) {
      let current = node.parent
      while (current) {
        if (current.type === 'ImportDeclaration') return true
        if (current.type === 'CallExpression') {
          // import() 动态导入
          if (current.callee.type === 'Import') return true
        }
        current = current.parent
      }
      return false
    }

    /**
     * 检查节点是否在模板字符串中且引用了 API_PREFIX
     */
    function isInsideApiPrefixTemplate(node) {
      // 检查是否在 TemplateElement 或 TemplateLiteral 中
      let current = node.parent
      while (current) {
        if (current.type === 'TemplateLiteral') {
          // 检查模板字符串中是否有 API_PREFIX 标识符
          const hasApiPrefix = current.expressions.some(
            (expr) => expr.type === 'Identifier' && expr.name === 'API_PREFIX'
          )
          if (hasApiPrefix) return true
        }
        current = current.parent
      }
      return false
    }

    /**
     * 检查节点是否在注释中
     */
    function isInsideComment(node) {
      const comments = sourceCode.getCommentsBefore(node)
      // 检查字面量是否完全在某个注释范围内
      // 对于 Literal 节点，ESLint 不会为注释内容生成 Literal 节点
      // 所以我们只需要检查节点本身是否在注释范围内
      return false // ESLint 不会为注释内的字符串创建 Literal 节点
    }

    return {
      Literal(node) {
        // 只检查字符串字面量
        if (typeof node.value !== 'string') return

        const value = node.value

        // 检查是否包含 /api/
        if (!value.includes('/api/')) return

        // 排除 import 语句中的路径
        if (isInsideImport(node)) return

        // 排除模板字符串中引用了 API_PREFIX 的情况
        if (isInsideApiPrefixTemplate(node)) return

        // 检查是否匹配允许的模式
        for (const pattern of allowedPatterns) {
          try {
            if (new RegExp(pattern).test(value)) return
          } catch {
            // 无效的正则，跳过
          }
        }

        context.report({
          node,
          messageId: 'noHardcodedApi',
          data: { value }
        })
      },

      TemplateElement(node) {
        // 检查模板字符串的静态部分
        const value = node.value.raw || node.value.cooked || ''

        if (!value.includes('/api/')) return

        // 排除 import 语句中的路径
        if (isInsideImport(node)) return

        // 排除引用了 API_PREFIX 的模板字符串
        if (isInsideApiPrefixTemplate(node)) return

        // 检查是否匹配允许的模式
        for (const pattern of allowedPatterns) {
          try {
            if (new RegExp(pattern).test(value)) return
          } catch {
            // 无效的正则，跳过
          }
        }

        context.report({
          node,
          messageId: 'noHardcodedApi',
          data: { value: value.length > 50 ? value.substring(0, 50) + '...' : value }
        })
      }
    }
  }
}
