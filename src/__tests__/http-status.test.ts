import { describe, it, expect } from 'vitest'
import { ApiStatus } from '@/utils/http/status'

describe('http/status', () => {
  describe('ApiStatus enum', () => {
    it('should have success status code 200', () => {
      expect(ApiStatus.success).toBe(200)
    })

    it('should have error status code 400', () => {
      expect(ApiStatus.error).toBe(400)
    })

    it('should have unauthorized status code 401', () => {
      expect(ApiStatus.unauthorized).toBe(401)
    })

    it('should have forbidden status code 403', () => {
      expect(ApiStatus.forbidden).toBe(403)
    })

    it('should have notFound status code 404', () => {
      expect(ApiStatus.notFound).toBe(404)
    })

    it('should have server error status codes', () => {
      expect(ApiStatus.internalServerError).toBe(500)
      expect(ApiStatus.badGateway).toBe(502)
      expect(ApiStatus.serviceUnavailable).toBe(503)
      expect(ApiStatus.gatewayTimeout).toBe(504)
    })

    it('should have all expected status codes', () => {
      const codes = [
        ApiStatus.success,
        ApiStatus.error,
        ApiStatus.unauthorized,
        ApiStatus.forbidden,
        ApiStatus.notFound,
        ApiStatus.methodNotAllowed,
        ApiStatus.requestTimeout,
        ApiStatus.internalServerError,
        ApiStatus.notImplemented,
        ApiStatus.badGateway,
        ApiStatus.serviceUnavailable,
        ApiStatus.gatewayTimeout,
        ApiStatus.httpVersionNotSupported
      ]
      expect(codes.length).toBe(13)
    })
  })
})
