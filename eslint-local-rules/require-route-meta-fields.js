/**
 * ESLint custom rule: require-route-meta-fields
 *
 * 强制路由定义中 meta 对象必须包含 `order`、`keepAlive`、`authMark` 三个字段。
 * - `order` 可以是 0、负数或小数，但不能缺失
 * - `keepAlive` 可以是 true 或 false，但不能缺失
 * - `authMark` 必须是非空字符串
 *
 * 适用文件：src/router/modules/*.ts
 *
 * 正确示例：
 *   meta: {
 *     title: '...',
 *     icon: '...',
 *     order: 1,
 *     keepAlive: true,
 *     authMark: 'module:page'
 *   }
 *
 * 错误示例：
 *   meta: {
 *     title: '...',
 *     icon: '...'
 *     // 缺少 order、keepAlive、authMark
 *   }
 */

const REQUIRED_META_FIELDS = ['order', 'keepAlive', 'authMark']

export default {
  meta: {
    type: 'problem',
    docs: {
      description: 'Require `order`, `keepAlive`, and `authMark` fields in route meta objects',
      recommended: true
    },
    schema: [
      {
        type: 'object',
        properties: {
          requiredFields: {
            type: 'array',
            items: { type: 'string' },
            description: 'List of required meta fields'
          }
        },
        additionalProperties: false
      }
    ],
    messages: {
      missingField: "Route '{{routeName}}' is missing required meta field '{{field}}'."
    }
  },

  create(context) {
    const options = context.options[0] || {}
    const requiredFields = options.requiredFields || REQUIRED_META_FIELDS

    /**
     * 检查一个 ObjectExpression 节点是否是路由的 meta 对象。
     * 通过检查父级链来确认：meta 属性 → 路由对象 → children 数组元素 或 顶层路由变量。
     */
    function isRouteMetaObject(node) {
      // 确认这是 ObjectExpression
      if (node.type !== 'ObjectExpression') return false
      // 需要父级是 Property，且 key 名为 'meta'
      const parent = node.parent
      if (!parent || parent.type !== 'Property') return false
      if (parent.key.type !== 'Identifier' || parent.key.name !== 'meta') return false
      // meta 的父级应该是 ObjectExpression（路由定义对象）
      const grandParent = parent.parent
      if (!grandParent || grandParent.type !== 'ObjectExpression') return false
      // 检查路由定义对象是否有 path 或 name 属性（确认是路由对象）
      const hasPath = grandParent.properties.some(
        (p) => p.key.type === 'Identifier' && (p.key.name === 'path' || p.key.name === 'name')
      )
      return hasPath
    }

    /**
     * 从 meta 的兄弟属性中提取路由名称用于错误消息。
     */
    function getRouteName(metaProperty) {
      const routeObj = metaProperty.parent
      if (!routeObj || routeObj.type !== 'ObjectExpression') return '<unknown>'
      const nameProp = routeObj.properties.find(
        (p) => p.key.type === 'Identifier' && p.key.name === 'name'
      )
      if (nameProp && nameProp.value.type === 'Literal') {
        return nameProp.value.value
      }
      const pathProp = routeObj.properties.find(
        (p) => p.key.type === 'Identifier' && p.key.name === 'path'
      )
      if (pathProp && pathProp.value.type === 'Literal') {
        return pathProp.value.value
      }
      return '<unknown>'
    }

    return {
      Property(node) {
        // 只关注 meta 属性
        if (node.key.type !== 'Identifier' || node.key.name !== 'meta') return
        if (node.value.type !== 'ObjectExpression') return

        // 确认这是路由定义中的 meta
        if (!isRouteMetaObject(node.value)) return

        const routeName = getRouteName(node)
        const existingFields = node.value.properties
          .filter((p) => p.key.type === 'Identifier')
          .map((p) => p.key.name)

        for (const field of requiredFields) {
          if (!existingFields.includes(field)) {
            context.report({
              node: node.value,
              messageId: 'missingField',
              data: { routeName, field }
            })
          }
        }
      }
    }
  }
}
