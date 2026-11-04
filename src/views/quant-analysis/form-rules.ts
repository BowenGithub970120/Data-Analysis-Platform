/**
 * 量化分析表单校验规则工厂（字段级即时提示的唯一来源）
 * ---------------------------------------------------------------------------
 * 背景：此前 20 个 el-form 全部只有 `required` 视觉标记、0 个 :rules，
 * 仅靠按钮 :disabled 做粗粒度拦截，价格/数量为负、必填为空、日期倒置
 * 都能提交到后端。本文件提供可复用的规则，所有资金 / 配置类表单必须引用。
 */
import type { FormItemRule } from 'element-plus'

/** 必填（可指定触发时机） */
export function required(message: string, trigger: 'blur' | 'change' = 'blur'): FormItemRule {
  return { required: true, message, trigger }
}

/** 证券代码：字母 / 数字 / 点 / 下划线 / 连字符，如 000001.SZ、600519.SH */
export const SYMBOL_RULES: FormItemRule[] = [
  required('请输入交易标的'),
  {
    pattern: /^[A-Za-z0-9._-]+$/,
    message: '标的格式不正确，如 000001.SZ',
    trigger: 'blur'
  }
]

/** 金额 / 价格：必须大于 0 */
export function positiveNumber(label: string): FormItemRule[] {
  return [
    { required: true, message: `请输入${label}`, trigger: 'change' },
    { type: 'number', min: 0.01, message: `${label}必须大于 0`, trigger: 'change' }
  ]
}

/** 数量 / 整数：至少 min */
export function integerAtLeast(label: string, min = 1): FormItemRule[] {
  return [
    { required: true, message: `请输入${label}`, trigger: 'change' },
    { type: 'integer', min, message: `${label}必须为不小于 ${min} 的整数`, trigger: 'change' }
  ]
}

export const EMAIL_RULES: FormItemRule[] = [
  required('请输入邮箱地址'),
  { type: 'email', message: '邮箱格式不正确', trigger: 'blur' }
]

export const PHONE_RULES: FormItemRule[] = [
  required('请输入手机号'),
  { pattern: /^1[3-9]\d{9}$/, message: '手机号格式不正确', trigger: 'blur' }
]

/**
 * 日期区间：结束日期不得早于开始日期。
 * 用法：{ validator: dateOrderValidator(() => form.start, () => form.end), trigger: 'change' }
 */
export function dateOrderValidator(
  getStart: () => string | undefined,
  getEnd: () => string | undefined
): FormItemRule['validator'] {
  return (_rule, _value, callback) => {
    const start = getStart()
    const end = getEnd()
    if (start && end && end < start) {
      callback(new Error('结束日期不得早于开始日期'))
      return
    }
    callback()
  }
}
