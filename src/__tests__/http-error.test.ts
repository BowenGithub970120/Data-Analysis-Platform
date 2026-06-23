import { describe, it, expect } from 'vitest'
import { HttpError, isHttpError, type ErrorLogData } from '@/utils/http/error'

describe('utils/http/error', () => {
  describe('HttpError', () => {
    it('should create an HttpError with basic properties', () => {
      const error = new HttpError('Not Found', 404)

      expect(error).toBeInstanceOf(Error)
      expect(error).toBeInstanceOf(HttpError)
      expect(error.name).toBe('HttpError')
      expect(error.message).toBe('Not Found')
      expect(error.code).toBe(404)
      expect(error.timestamp).toBeTruthy()
      expect(typeof error.timestamp).toBe('string')
    })

    it('should create an HttpError with all options', () => {
      const error = new HttpError('Server Error', 500, {
        data: { detail: 'Internal failure' },
        url: '/api/users',
        method: 'POST'
      })

      expect(error.code).toBe(500)
      expect(error.data).toEqual({ detail: 'Internal failure' })
      expect(error.url).toBe('/api/users')
      expect(error.method).toBe('POST')
    })

    it('should create an HttpError without optional options', () => {
      const error = new HttpError('Bad Request', 400)

      expect(error.code).toBe(400)
      expect(error.data).toBeUndefined()
      expect(error.url).toBeUndefined()
      expect(error.method).toBeUndefined()
    })

    it('should have valid ISO timestamp', () => {
      const error = new HttpError('Test', 401)
      const timestamp = new Date(error.timestamp)
      expect(isNaN(timestamp.getTime())).toBe(false)
      expect(error.timestamp).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}/)
    })

    describe('toLogData', () => {
      it('should return ErrorLogData object', () => {
        const error = new HttpError('Test', 403, {
          url: '/api/secure',
          method: 'GET'
        })
        const logData = error.toLogData()

        expect(logData.code).toBe(403)
        expect(logData.message).toBe('Test')
        expect(logData.url).toBe('/api/secure')
        expect(logData.method).toBe('GET')
        expect(logData.timestamp).toBe(error.timestamp)
        expect(logData).toHaveProperty('stack')
      })

      it('should include undefined optional fields', () => {
        const error = new HttpError('Minimal', 200)
        const logData = error.toLogData()

        expect(logData.code).toBe(200)
        expect(logData.url).toBeUndefined()
        expect(logData.method).toBeUndefined()
        expect(logData.data).toBeUndefined()
      })
    })
  })

  describe('isHttpError', () => {
    it('should return true for HttpError instances', () => {
      const error = new HttpError('Test', 500)
      expect(isHttpError(error)).toBe(true)
    })

    it('should return false for regular Error', () => {
      const error = new Error('Regular error')
      expect(isHttpError(error)).toBe(false)
    })

    it('should return false for plain objects', () => {
      expect(isHttpError({ message: 'test', code: 500 })).toBe(false)
      expect(isHttpError({})).toBe(false)
    })

    it('should return false for null and undefined', () => {
      expect(isHttpError(null)).toBe(false)
      expect(isHttpError(undefined)).toBe(false)
    })

    it('should return false for strings', () => {
      expect(isHttpError('error')).toBe(false)
    })

    it('should return false for numbers', () => {
      expect(isHttpError(500)).toBe(false)
    })
  })
})
