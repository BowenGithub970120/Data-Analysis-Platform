/**
 * Tests for src/utils/error-handler.ts
 */
import { describe, it, expect } from 'vitest'
import { AppError } from '@/utils/error-handler'

describe('AppError', () => {
  it('should create error with message', () => {
    const err = new AppError('Something went wrong')
    expect(err.message).toBe('Something went wrong')
    expect(err.name).toBe('AppError')
  })

  it('should create error with code and statusCode', () => {
    const err = new AppError('Not found', 'NOT_FOUND', 404)
    expect(err.code).toBe('NOT_FOUND')
    expect(err.statusCode).toBe(404)
  })

  it('should create error with details', () => {
    const details = { field: 'email', reason: 'invalid' }
    const err = new AppError('Validation error', 'VALIDATION_ERROR', 400, details)
    expect(err.details).toEqual(details)
  })

  it('should be instance of Error', () => {
    const err = new AppError('Test')
    expect(err).toBeInstanceOf(Error)
    expect(err).toBeInstanceOf(AppError)
  })
})
