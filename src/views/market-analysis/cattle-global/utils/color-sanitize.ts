/**
 * oklch / lch / lab / color-mix → RGB 颜色转换工具
 *
 * html2canvas 不支持 CSS Color Level 4 函数（oklch/lch/lab/color-mix），
 * 需在截图前将所有此类颜色转换为 rgb/rgba。
 *
 * 核心思路：利用浏览器 Canvas 2D Context 的 fillStyle 赋值 + getImageData 读取，
 * 浏览器内部完成颜色解析，无需手动实现色彩空间转换。
 */

/** 共享 1×1 Canvas，All-in-one：读 oklch 写回 rgb，免创建 */
const _cv = document.createElement('canvas')
_cv.width = _cv.height = 1
const _cx = _cv.getContext('2d', { willReadFrequently: true })!

/**
 * 将任意 CSS 颜色字符串转换为 rgb/rgba 格式。
 *
 * 利用 Canvas 2D Context 的 fillStyle → getImageData 链路，
 * 浏览器自动解析 oklch/lch/lab/color-mix 等 CSS Color 4 函数。
 *
 * @param c - 原始 CSS 颜色字符串（如 `oklch(0.7 0.1 120)`）
 * @returns rgb/rgba 格式字符串；转换失败时返回原值
 */
export function toRgb(c: string): string {
  try {
    _cx.fillStyle = c
    _cx.fillRect(0, 0, 1, 1)
    const [r, g, b, a] = _cx.getImageData(0, 0, 1, 1).data
    return a === 255 ? `rgb(${r},${g},${b})` : `rgba(${r},${g},${b},${(a / 255).toFixed(3)})`
  } catch {
    return c
  }
}

/** 匹配 CSS Color Level 4 函数调用的 global regex */
const COLOR_4_RE = /(oklch|lch|lab|color-mix)\s*\([^)]*\)/gi

/** 检测字符串中是否包含 CSS Color 4 函数 */
const COLOR_4_DETECT = /(oklch|lch|lab|color-mix)\s*\(/i

/**
 * 清理 DOM 克隆节点中的 CSS Color 4 颜色函数。
 *
 * html2canvas 内部会 cloneNode，外部 sanitize 无效。
 * 必须在 onclone 回调里处理 html2canvas 自己的克隆文档。
 *
 * 处理范围：
 * 1. `<style>` 标签内的文本正则替换
 * 2. `<link rel="stylesheet">` 跨域样式表删除
 * 3. 元素 inline style 的 color/background-color/fill/stroke 属性
 * 4. SVG 元素的 fill/stroke 属性
 *
 * @param clone - 被清理的根元素（html2canvas 克隆文档的 documentElement 或普通 HTMLElement）
 */
export function sanitizeClone(clone: HTMLElement): void {
  // 1) <style> 文本正则替换 oklch/lch/lab/color-mix → rgb
  for (const s of Array.from(clone.querySelectorAll('style'))) {
    if (s.textContent?.match(COLOR_4_DETECT)) {
      s.textContent = s.textContent.replace(COLOR_4_RE, (m: string) => toRgb(m))
    }
  }
  // 2) <link> 跨域删掉（少量）
  clone.querySelectorAll('link[rel="stylesheet"]').forEach((l) => l.remove())
  // 3) inline style + SVG attr
  for (const el of Array.from(clone.querySelectorAll('*'))) {
    if (!(el instanceof HTMLElement) && !(el instanceof SVGElement)) continue
    for (const prop of ['color', 'background-color', 'fill', 'stroke'] as const) {
      const v = el.style.getPropertyValue(prop)
      if (v && COLOR_4_DETECT.test(v)) {
        const rgb = toRgb(v)
        if (rgb !== v) (el as HTMLElement).style.setProperty(prop, rgb)
      }
    }
    for (const attr of ['fill', 'stroke'] as const) {
      const a = el.getAttribute(attr)
      if (a && COLOR_4_DETECT.test(a)) {
        const rgb = toRgb(a)
        if (rgb !== a) el.setAttribute(attr, rgb)
      }
    }
  }
}
