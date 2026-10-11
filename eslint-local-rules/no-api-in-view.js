/**
 * ESLint custom rule: no-api-in-view
 *
 * 禁止在 view 组件中直接调用 API（axios/fetch）或定义 API 函数。
 * 所有 API 调用应通过 `@/api/` 层统一管理，保持视图层与数据层分离。
 *
 * 适用文件：src/views/** 下的 .vue 和 .ts 文件
 *
 * 错误示例：
 *   // 直接使用 axios
 *   import axios from 'axios'
 *   axios.get('/api/users')
 *
 *   // 直接使用 fetch
 *   fetch('/api/users')
 *
 *   // 在 view 中定义 api 函数
 *   const fetchUsers = () => axios.get('/api/users')
 *
 * 正确示例：
 *   import { fetchUsers } from '@/api/system'
 *   fetchUsers()
 */

export default {
  meta: {
    type: 'problem',
    docs: {
      description: 'Disallow direct API calls in view components; use @/api/ layer instead',
      recommended: true
    },
    schema: [],
    messages: {
      noAxiosInView: '禁止在 view 组件中直接使用 axios，请将 API 调用封装到 @/api/ 层后再导入使用',
      noFetchInView: '禁止在 view 组件中直接使用 fetch，请将 API 调用封装到 @/api/ 层后再导入使用',
      noApiFunctionInView: '禁止在 view 组件中定义 API 函数，请在 @/api/ 层统一定义后导入'
    }
  },

  create(context) {
    const sourceCode = context.getSourceCode()

    // 只检查 views 目录下的文件
    const filename = context.filename || context.getFilename()
    const normalizedPath = filename.replace(/\\/g, '/')
    if (!normalizedPath.includes('/src/views/')) {
      return {}
    }

    // 检测 axios 的 import
    function checkAxiosImport(node) {
      const source = node.source && node.source.value
      if (source === 'axios') {
        context.report({
          node: node.source,
          messageId: 'noAxiosInView'
        })
      }
    }

    // 检测 fetch 调用（排除 mock/测试场景）
    function checkFetchCall(node) {
      if (node.callee.type !== 'Identifier') return
      if (node.callee.name !== 'fetch') return

      // 检查是否在某个函数体内定义（更可能是 api 函数定义）
      context.report({
        node,
        messageId: 'noFetchInView'
      })
    }

    // 检测 axios.get/post/... 调用
    function checkAxiosCall(node) {
      if (node.callee.type !== 'MemberExpression') return
      const obj = node.callee.object
      const prop = node.callee.property

      if (obj.type === 'Identifier' && obj.name === 'axios') {
        if (
          prop.type === 'Identifier' &&
          ['get', 'post', 'put', 'delete', 'patch', 'request', 'interceptors'].includes(prop.name)
        ) {
          context.report({
            node,
            messageId: 'noAxiosInView'
          })
        }
      }

      // 检测 useAxios / http 等封装的直接调用（简单启发式）
      if (obj.type === 'Identifier' && ['http', 'request', '$http'].includes(obj.name)) {
        if (
          prop.type === 'Identifier' &&
          ['get', 'post', 'put', 'delete', 'patch'].includes(prop.name)
        ) {
          context.report({
            node,
            messageId: 'noAxiosInView'
          })
        }
      }
    }

    return {
      ImportDeclaration: checkAxiosImport,
      CallExpression(node) {
        checkFetchCall(node)
        checkAxiosCall(node)
      }
    }
  }
}
