import { describe, it, expect } from 'vitest'
import { EmojiText } from '@/utils/ui/emojo'
import EmojiTextDefault from '@/utils/ui/emojo'

describe('utils/ui/emojo', () => {
  describe('EmojiText', () => {
    it('should export named EmojiText', () => {
      expect(EmojiText).toBeDefined()
    })

    it('should export default EmojiText', () => {
      expect(EmojiTextDefault).toBeDefined()
      expect(EmojiTextDefault).toBe(EmojiText)
    })

    it('should have success emoji for 200', () => {
      expect(EmojiText['200']).toBe('^_^')
    })

    it('should have error emoji for 400', () => {
      expect(EmojiText['400']).toBe('T_T')
    })

    it('should have server error emoji for 500', () => {
      expect(EmojiText['500']).toBe('X_X')
    })

    it('should have empty emoji for 0', () => {
      expect(EmojiText['0']).toBe('O_O')
    })

    it('should be a plain object', () => {
      expect(typeof EmojiText).toBe('object')
    })
  })
})
