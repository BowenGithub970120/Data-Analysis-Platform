/**
 * ESLint custom rule: route-order-unique
 *
 * 检测同一父路由下子路由的 `order` 值是否重复。
 * 该规则在文件级别工作，检查每个文件中所有路由定义的 children 数组，
 * 确保同一父路由下的子路由具有唯一的 `order` 值。
 *
 * 适用文件：src/router/modules/*.ts
 *
 * 正确示例：
 *   children: [
 *     { meta: { order: 1 } },
 *     { meta: { order: 2 } },
 *     { meta: { order: 3 } }
 *   ]
 *
 * 错误示例：
 *   children: [
 *     { meta: { order: 1 } },
 *     { meta: { order: 1 } }  // 重复！
 *   ]
 */

export default {
  meta: {
    type: 'problem',
    docs: {
      description: 'Ensure route `order` values are unique within the same parent route',
      recommended: true
    },
    schema: [],
    messages: {
      duplicateOrder:
        "Duplicate order value '{{order}}' found in sibling routes of '{{parent}}'. Order values must be unique within the same parent."
    }
  },

  create(context) {
    /**
     * 从路由对象中提取 name 或 path 作为标识。
     */
    function getRouteIdentifier(routeObj) {
      if (routeObj.type !== 'ObjectExpression') return '<unknown>'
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

    /**
     * 从路由对象的 meta 中提取 order 值。
     */
    function getOrderValue(routeObj) {
      if (routeObj.type !== 'ObjectExpression') return undefined
      const metaProp = routeObj.properties.find(
        (p) => p.key.type === 'Identifier' && p.key.name === 'meta'
      )
      if (!metaProp || metaProp.value.type !== 'ObjectExpression') return undefined
      const orderProp = metaProp.value.properties.find(
        (p) => p.key.type === 'Identifier' && p.key.name === 'order'
      )
      if (!orderProp) return undefined
      if (orderProp.value.type === 'Literal' && typeof orderProp.value.value === 'number') {
        return orderProp.value.value
      }
      // 也处理一元表达式如 -1
      if (orderProp.value.type === 'UnaryExpression' && orderProp.value.operator === '-') {
        if (
          orderProp.value.argument.type === 'Literal' &&
          typeof orderProp.value.argument.value === 'number'
        ) {
          return -orderProp.value.argument.value
        }
      }
      return undefined
    }

    return {
      Property(node) {
        // 找到 children 属性
        if (node.key.type !== 'Identifier' || node.key.name !== 'children') return
        if (node.value.type !== 'ArrayExpression') return

        const childrenArray = node.value
        const parentRoute = node.parent

        // 确认父级是路由对象
        if (!parentRoute || parentRoute.type !== 'ObjectExpression') return

        const parentName = getRouteIdentifier(parentRoute)

        // 收集所有子路由的 order 值及其位置
        const orderMap = new Map() // order值 → [{routeName, node}]

        for (const element of childrenArray.elements) {
          if (!element || element.type !== 'ObjectExpression') continue

          const orderValue = getOrderValue(element)
          if (orderValue === undefined) continue

          const routeName = getRouteIdentifier(element)

          if (!orderMap.has(orderValue)) {
            orderMap.set(orderValue, [])
          }
          orderMap.get(orderValue).push({ routeName, node: element })
        }

        // 报告重复的 order 值
        for (const [order, routes] of orderMap) {
          if (routes.length > 1) {
            // 对每个重复项报告（第一个除外，作为参考）
            for (let i = 1; i < routes.length; i++) {
              context.report({
                node: routes[i].node,
                messageId: 'duplicateOrder',
                data: { order, parent: parentName }
              })
            }
          }
        }
      }
    }
  }
}
