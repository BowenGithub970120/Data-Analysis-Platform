/**
 * 离线图标加载器
 *
 * 将 ri（Remix Icons）图标集注册为本地数据，
 * 避免 @iconify/vue 运行时向 api.iconify.design 发起 CDN 请求。
 *
 * 优化：只加载使用的图标（189个），从 1MB 减少到 51KB
 * 生成脚本：node scripts/optimize-icons.mjs
 *
 * Solar 图标集（6.3MB）已移出主包，通过 public/icons/solar.json 按需加载。
 * 如需 Solar 图标，使用 loadSolarIcons() 异步获取。
 *
 * @module utils/ui/iconify-loader
 */

import { addCollection } from '@iconify/vue'

// 只导入使用的 Remix Icons（优化后 51KB，原 1MB）
import riIcons from './optimized-icons.json'

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
addCollection(riIcons as any)

/**
 * 按需加载 Solar 图标集（6.3MB）
 * 通过 public/icons/solar.json 加载，不打包进 JS chunk
 * 仅在需要 Solar 图标时调用（登录页拖拽验证、图标选择器）
 */
export async function loadSolarIcons(): Promise<void> {
  const res = await fetch(`${import.meta.env.BASE_URL}icons/solar.json`)
  if (!res.ok) throw new Error(`Failed to load solar icons: ${res.status}`)
  const solarData = await res.json()
  addCollection({ prefix: 'solar', icons: solarData.icons })
}
