import { describe, it, expect } from 'vitest'
import { StorageConfig } from '@/utils/storage/storage-config'

describe('StorageConfig — Constants', () => {
  it('should define CURRENT_VERSION', () => {
    expect(StorageConfig.CURRENT_VERSION).toBeTruthy()
    expect(typeof StorageConfig.CURRENT_VERSION).toBe('string')
  })

  it('should define STORAGE_PREFIX', () => {
    expect(StorageConfig.STORAGE_PREFIX).toBe('sys-v')
  })

  it('should define VERSION_KEY', () => {
    expect(StorageConfig.VERSION_KEY).toBe('sys-version')
  })

  it('should define THEME_KEY', () => {
    expect(StorageConfig.THEME_KEY).toBe('sys-theme')
  })

  it('should define SKIP_UPGRADE_VERSION', () => {
    expect(StorageConfig.SKIP_UPGRADE_VERSION).toBe('1.0.0')
  })
})

describe('StorageConfig — generateStorageKey', () => {
  it('should generate versioned key with default version', () => {
    const key = StorageConfig.generateStorageKey('user')
    expect(key).toMatch(/^sys-v/)
    expect(key).toContain('-user')
  })

  it('should generate key with explicit version', () => {
    const key = StorageConfig.generateStorageKey('setting', '2.0.0')
    expect(key).toBe('sys-v2.0.0-setting')
  })
})

describe('StorageConfig — generateLegacyKey', () => {
  it('should generate legacy key', () => {
    const key = StorageConfig.generateLegacyKey('1.0.0')
    expect(key).toBe('sys-v1.0.0')
  })

  it('should use current version by default', () => {
    const key = StorageConfig.generateLegacyKey()
    expect(key).toBe(`sys-v${StorageConfig.CURRENT_VERSION}`)
  })
})

describe('StorageConfig — createKeyPattern', () => {
  it('should match keys for a specific storeId', () => {
    const pattern = StorageConfig.createKeyPattern('user')
    expect(pattern.test('sys-v1.0.0-user')).toBe(true)
    expect(pattern.test('sys-v2.0.0-user')).toBe(true)
    expect(pattern.test('sys-v1.0.0-setting')).toBe(false)
    expect(pattern.test('random-key')).toBe(false)
  })

  it('should not match partial storeId matches', () => {
    const pattern = StorageConfig.createKeyPattern('user')
    expect(pattern.test('sys-v1.0.0-users')).toBe(false)
    expect(pattern.test('sys-v1.0.0-user-extra')).toBe(false)
  })
})

describe('StorageConfig — createCurrentVersionPattern', () => {
  it('should match keys with current version prefix', () => {
    const pattern = StorageConfig.createCurrentVersionPattern()
    const ver = StorageConfig.CURRENT_VERSION
    expect(pattern.test(`sys-v${ver}-user`)).toBe(true)
    expect(pattern.test(`sys-v${ver}-`)).toBe(true)
  })

  it('should not match keys with different version prefix', () => {
    // Different version won't match since pattern uses CURRENT_VERSION
    const pattern = StorageConfig.createCurrentVersionPattern()
    expect(pattern.test('sys-v0.0.1-user')).toBe(false)
  })
})

describe('StorageConfig — createVersionPattern', () => {
  it('should match any versioned key', () => {
    const pattern = StorageConfig.createVersionPattern()
    expect(pattern.test('sys-v1.0.0-user')).toBe(true)
    expect(pattern.test('sys-v2.0.0-setting')).toBe(true)
    expect(pattern.test('sys-v0.0.1-anything')).toBe(true)
    expect(pattern.test('not-sys-key')).toBe(false)
  })
})

describe('StorageConfig — isCurrentVersionKey', () => {
  it('should return true for current version prefixed keys', () => {
    const ver = StorageConfig.CURRENT_VERSION
    expect(StorageConfig.isCurrentVersionKey(`sys-v${ver}-user`)).toBe(true)
  })

  it('should return false for other version prefixed keys', () => {
    expect(StorageConfig.isCurrentVersionKey('sys-v0.0.1-user')).toBe(false)
  })

  it('should return false for non-versioned keys', () => {
    expect(StorageConfig.isCurrentVersionKey('random')).toBe(false)
  })
})

describe('StorageConfig — isVersionedKey', () => {
  it('should return true for any versioned key', () => {
    expect(StorageConfig.isVersionedKey('sys-v1.0.0-user')).toBe(true)
    expect(StorageConfig.isVersionedKey('sys-v0.0.1-setting')).toBe(true)
  })

  it('should return false for non-versioned keys', () => {
    expect(StorageConfig.isVersionedKey('other-key')).toBe(false)
    expect(StorageConfig.isVersionedKey('')).toBe(false)
  })
})

describe('StorageConfig — extractVersionFromKey', () => {
  it('should extract version from valid key', () => {
    expect(StorageConfig.extractVersionFromKey('sys-v1.0.0-user')).toBe('1.0.0')
    expect(StorageConfig.extractVersionFromKey('sys-v2.1.0-setting')).toBe('2.1.0')
    expect(StorageConfig.extractVersionFromKey('sys-v0.0.1-anything')).toBe('0.0.1')
  })

  it('should return null for invalid keys', () => {
    expect(StorageConfig.extractVersionFromKey('not-a-key')).toBeNull()
    expect(StorageConfig.extractVersionFromKey('')).toBeNull()
  })
})

describe('StorageConfig — extractStoreIdFromKey', () => {
  it('should extract storeId from valid key', () => {
    expect(StorageConfig.extractStoreIdFromKey('sys-v1.0.0-user')).toBe('user')
    expect(StorageConfig.extractStoreIdFromKey('sys-v2.1.0-setting')).toBe('setting')
    expect(StorageConfig.extractStoreIdFromKey('sys-v1.0.0-with-dashes')).toBe('with-dashes')
  })

  it('should return null for keys without storeId', () => {
    expect(StorageConfig.extractStoreIdFromKey('sys-v1.0.0')).toBeNull()
    expect(StorageConfig.extractStoreIdFromKey('not-a-key')).toBeNull()
  })
})
