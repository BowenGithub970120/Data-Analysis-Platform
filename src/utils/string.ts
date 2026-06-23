/**
 * 字符串命名转换工具
 */

const CAMEL_RE = /_([a-z0-9])/g
const SNAKE_RE = /([A-Z])/g

export function toCamelCase(value: string): string {
  return value.replace(CAMEL_RE, (_, c: string) => c.toUpperCase())
}

export function toSnakeCase(value: string): string {
  return value.replace(SNAKE_RE, '_$1').replace(/^_/, '').toLowerCase()
}

function isPlainObject(input: unknown): input is Record<string, unknown> {
  return (
    input !== null &&
    typeof input === 'object' &&
    (input as Record<string, unknown>).constructor === Object
  )
}

export function keysToCamelCaseDeep<T = unknown>(input: unknown): T {
  if (Array.isArray(input)) {
    return input.map((item) => keysToCamelCaseDeep(item)) as T
  }

  if (isPlainObject(input)) {
    const output: Record<string, unknown> = {}
    Object.entries(input).forEach(([key, value]) => {
      output[toCamelCase(key)] = keysToCamelCaseDeep(value)
    })
    return output as T
  }

  return input as T
}

export function keysToSnakeCaseDeep<T = unknown>(input: unknown): T {
  if (Array.isArray(input)) {
    return input.map((item) => keysToSnakeCaseDeep(item)) as T
  }

  if (isPlainObject(input)) {
    const output: Record<string, unknown> = {}
    Object.entries(input).forEach(([key, value]) => {
      output[toSnakeCase(key)] = keysToSnakeCaseDeep(value)
    })
    return output as T
  }

  return input as T
}
