/**
 * ESLint custom rule: route-name-convention
 *
 * 强制路由 `name` 遵循 PascalCase 命名规范，且不与其他路由重复。
 * - PascalCase：每个单词首字母大写，无分隔符（如 `SystemUser`、`DataCenter`）
 * - 唯一性：在同一个文件内，所有路由的 name 必须唯一
 *
 * 适用文件：src/router/modules/*.ts
 *
 * 正确示例：
 *   { name: 'SystemUser', path: 'user' }
 *   { name: 'DataCenterBaseData', path: 'base-data' }
 *
 * 错误示例：
 *   { name: 'system_user', path: 'user' }    // 非 PascalCase
 *   { name: 'systemUser', path: 'user' }     // 非 PascalCase
 *   { name: 'user', path: 'user' }           // 非 PascalCase（单单词应为 'User'）
 */

export default {
  meta: {
    type: 'problem',
    docs: {
      description: 'Enforce PascalCase naming convention and uniqueness for route names',
      recommended: true
    },
    schema: [
      {
        type: 'object',
        properties: {
          allowedPatterns: {
            type: 'array',
            items: { type: 'string' },
            description: 'Additional regex patterns for allowed route names'
          }
        },
        additionalProperties: false
      }
    ],
    messages: {
      notPascalCase:
        "Route name '{{name}}' is not in PascalCase. Expected format: PascalCase (e.g., 'SystemUser', 'DataCenter').",
      duplicateName:
        "Duplicate route name '{{name}}' found. Route names must be unique across the module file."
    }
  },

  create(context) {
    const options = context.options[0] || {}
    const allowedPatterns = options.allowedPatterns || []

    // 跟踪文件内所有已见过的 route name
    const seenNames = new Map() // name → node（第一个出现的）

    /**
     * 检查字符串是否为 PascalCase。
     * PascalCase：以大写字母开头，只包含字母和数字，无下划线/连字符。
     */
    function isPascalCase(name) {
      // PascalCase: 以大写字母开头，后续可以是字母或数字
      return /^[A-Z][a-zA-Z0-9]*$/.test(name)
    }

    /**
     * 检查节点是否是路由定义对象的 name 属性。
     */
    function isRouteNameProperty(node) {
      if (node.key.type !== 'Identifier' || node.key.name !== 'name') return false
      // name 的父级应该是有 path 或 component 属性的对象
      const parent = node.parent
      if (!parent || parent.type !== 'ObjectExpression') return false
      // 确认这是路由对象（有 path、component、meta 或 children 属性）
      const hasRouteProps = parent.properties.some(
        (p) =>
          p.key.type === 'Identifier' &&
          ['path', 'component', 'meta', 'children'].includes(p.key.name)
      )
      return hasRouteProps
    }

    return {
      Property(node) {
        // 只关注 name 属性
        if (!isRouteNameProperty(node)) return

        // name 值必须是字符串字面量
        if (node.value.type !== 'Literal' || typeof node.value.value !== 'string') return

        const routeName = node.value.value

        // 检查 PascalCase
        let isAllowed = isPascalCase(routeName)

        // 检查额外的允许模式
        if (!isAllowed) {
          for (const pattern of allowedPatterns) {
            try {
              if (new RegExp(pattern).test(routeName)) {
                isAllowed = true
                break
              }
            } catch {
              // 无效的正则，跳过
            }
          }
        }

        if (!isAllowed) {
          context.report({
            node: node.value,
            messageId: 'notPascalCase',
            data: { name: routeName }
          })
        }

        // 检查唯一性
        if (seenNames.has(routeName)) {
          context.report({
            node: node.value,
            messageId: 'duplicateName',
            data: { name: routeName }
          })
        } else {
          seenNames.set(routeName, node.value)
        }
      }
    }
  }
}
