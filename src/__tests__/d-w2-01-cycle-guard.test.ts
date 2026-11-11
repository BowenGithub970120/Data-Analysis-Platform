/**
 * D-W2-01 循环依赖 TDZ 回归锁
 *
 * 背景（2026-11-11 W2 走查实证）：
 *   HEAD 时 locales/index.ts 位于一个 81 节点的循环簇中：
 *     utils/storage/storage-key-manager.ts
 *       → utils/storage/index.ts（barrel）
 *       → utils/storage/storage.ts
 *       → router/index.ts
 *       → utils/router.ts
 *       → locales/index.ts
 *       → utils/storage/index.ts / utils/storage/storage-key-manager.ts（求值进行中）
 *
 *   i18n 在模块顶层就要读语言偏好（i18nOptions.locale = getDefaultLanguage()），
 *   此时 StorageKeyManager / StorageCompatibilityManager 尚处于 TDZ，浏览器控制台报：
 *     ReferenceError: Cannot access 'StorageKeyManager' before initialization
 *
 * 修复：切断两条静态边
 *   1) storage-key-manager.ts：'@/utils/storage'（barrel） → '@/utils/storage/storage-config'
 *   2) locales/index.ts：      '@/utils/storage'（barrel） → '@/utils/storage/storage-config'
 *
 * 本文件锁死这两条边，防止后续改动把环接回去。
 */
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const read = (relPath: string): string => readFileSync(resolve(process.cwd(), relPath), 'utf8')

describe('D-W2-01 循环依赖回归锁 — storage 相关模块不得经 barrel 取依赖', () => {
  it('storage-key-manager.ts 不得 import barrel `@/utils/storage`', () => {
    const src = read('src/utils/storage/storage-key-manager.ts')
    expect(src).not.toMatch(/from\s+['"]@\/utils\/storage['"]/)
    expect(src).toMatch(/from\s+['"]@\/utils\/storage\/storage-config['"]/)
  })

  it('locales/index.ts 不得 import barrel `@/utils/storage`', () => {
    const src = read('src/locales/index.ts')
    expect(src).not.toMatch(/from\s+['"]@\/utils\/storage['"]/)
    expect(src).toMatch(/from\s+['"]@\/utils\/storage\/storage-config['"]/)
  })

  it('locales/index.ts 不得直接引用 storage.ts（只允许走 storage-config 叶子）', () => {
    const src = read('src/locales/index.ts')
    expect(src).not.toMatch(/from\s+['"]@\/utils\/storage\/storage['"]/)
  })

  it('StorageKeyManager 只允许在 getDefaultLanguage() 函数体内实例化', () => {
    const src = read('src/locales/index.ts')
    const fnIdx = src.indexOf('const getDefaultLanguage')
    const newIdx = src.indexOf('new StorageKeyManager()')
    expect(fnIdx).toBeGreaterThan(-1)
    expect(newIdx).toBeGreaterThan(-1)
    // 实例化必须发生在 getDefaultLanguage 声明之后（即函数体内），不得在模块顶层
    expect(newIdx).toBeGreaterThan(fnIdx)
  })

  it('i18n 仍能从版本化存储读到语言偏好（修复未削弱读路径）', () => {
    const src = read('src/locales/index.ts')
    expect(src).toMatch(/getDefaultLanguage/)
    expect(src).toMatch(/StorageConfig\.generateLegacyKey/)
  })
})
