/**
 * ESLint custom rule: no-hardcoded-colors
 *
 * 禁止在代码中硬编码色值，应使用设计令牌（design tokens）/ CSS 变量。
 *
 * 检查范围：
 * - JavaScript/TypeScript 字符串字面量中的 hex 颜色值 (#fff, #ffffff, #f0f0f0 等)
 * - rgb() / rgba() / hsl() / hsla() 函数调用
 *
 * 豁免：
 * - 注释中的颜色
 * - 纯 #000 / #fff（黑白两色，使用频率高且通常不需要主题化）
 * - 以 transparent / currentColor 为值的情况
 * - 测试文件（.test.ts/.spec.ts）
 *
 * 注意：本规则为简单模式匹配，不能完全覆盖所有场景（如动态计算颜色等），
 * 作为门禁主要防止新增硬编码色值。
 */

export default {
  meta: {
    type: 'suggestion',
    docs: {
      description: 'Disallow hardcoded color values; use design tokens / CSS variables instead',
      recommended: false
    },
    schema: [
      {
        type: 'object',
        properties: {
          allowHex: {
            type: 'array',
            items: { type: 'string' },
            description: '允许的 hex 颜色值（不区分大小写）'
          },
          checkCssVars: {
            type: 'boolean',
            description: '是否检查 .vue 文件 style 块（默认不检查，stylelint 负责）',
            default: false
          }
        },
        additionalProperties: false
      }
    ],
    messages: {
      noHardcodedColor:
        "禁止硬编码色值 '{{color}}'。请使用设计令牌（@/config/design-tokens）或 CSS 变量替代，确保主题一致性。"
    }
  },

  create(context) {
    const options = context.options[0] || {}
    const allowHex = (options.allowHex || ['#000', '#fff', '#000000', '#ffffff']).map((c) =>
      c.toLowerCase()
    )

    // 测试文件豁免
    const filename = context.filename || context.getFilename()
    if (/\.(test|spec)\.(ts|js|vue)$/.test(filename)) {
      return {}
    }

    // hex 颜色正则：# + 3/4/6/8 位十六进制字符
    const hexColorRegex = /#([0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b/g

    // rgb/rgba/hsl/hsla 函数颜色
    const colorFuncRegex = /\b(rgb|rgba|hsl|hsla)\s*\(/gi

    function checkStringForColors(str, node) {
      if (!str || typeof str !== 'string') return
      if (str.length < 4) return

      // 跳过明显不是颜色的场景（如 url 中的 #、哈希值等）
      if (str.includes('://') || str.startsWith('#/') || str.includes('#/')) return
      if (/^#[0-9a-f]{12,}$/i.test(str)) return // 太长的 hex 可能是哈希

      // 检查 hex 颜色
      let match
      hexColorRegex.lastIndex = 0
      while ((match = hexColorRegex.exec(str)) !== null) {
        const color = match[0].toLowerCase()
        // 豁免纯黑纯白
        if (allowHex.includes(color)) continue
        // 3 位 hex 扩展为 6 位后再比较
        if (color.length === 4) {
          const expanded = '#' + color[1] + color[1] + color[2] + color[2] + color[3] + color[3]
          if (allowHex.includes(expanded)) continue
        }
        context.report({
          node,
          messageId: 'noHardcodedColor',
          data: { color: match[0] }
        })
        break // 一个字面量只报一次
      }

      // 检查颜色函数（简单匹配）
      if (colorFuncRegex.test(str)) {
        colorFuncRegex.lastIndex = 0
        const funcMatch = str.match(colorFuncRegex)
        if (funcMatch) {
          context.report({
            node,
            messageId: 'noHardcodedColor',
            data: { color: funcMatch[0].replace(/\s*\($/, '()') }
          })
        }
      }
    }

    return {
      // 检查字符串字面量
      Literal(node) {
        if (typeof node.value !== 'string') return
        checkStringForColors(node.value, node)
      },
      // 检查模板字符串的静态部分
      TemplateElement(node) {
        const value = node.value && (node.value.raw || node.value.cooked)
        checkStringForColors(value, node)
      }
    }
  }
}
