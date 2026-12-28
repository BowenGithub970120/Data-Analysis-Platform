import { primaryColor } from '@/utils/ui/runtime-theme'

export const FOOD_EXOG_OPTIONS = [
  { label: '春节前 (spring_pre)', value: 'spring_pre' },
  { label: '春节中 (spring_dur)', value: 'spring_dur' },
  { label: '春节后 (spring_post)', value: 'spring_post' },
  { label: '蔬菜滞后1期 (veg_l1)', value: 'veg_l1' },
  { label: '蔬菜滞后3期 (veg_l3)', value: 'veg_l3' },
  { label: '猪肉滞后1期 (pork_l1)', value: 'pork_l1' },
  { label: '猪肉滞后3期 (pork_l3)', value: 'pork_l3' },
  { label: '母猪存栏滞后6期 (sow_l6)', value: 'sow_l6' },
  { label: '农资价格滞后1期 (agri_input_l1)', value: 'agri_input_l1' },
  { label: '猪粮比滞后3期 (pig_grain_l3)', value: 'pig_grain_l3' },
  { label: 'SOI滞后1期 (soi_l1)', value: 'soi_l1' }
] as const

export const NONFOOD_EXOG_OPTIONS = [
  { label: '春节前 (spring_pre)', value: 'spring_pre' },
  { label: '春节中 (spring_dur)', value: 'spring_dur' },
  { label: '春节后 (spring_post)', value: 'spring_post' },
  { label: 'CRB滞后1期 (crb_l1)', value: 'crb_l1' },
  { label: '原油滞后1期 (crude_l1)', value: 'crude_l1' },
  { label: 'PMI滞后1期 (pmi_l1)', value: 'pmi_l1' },
  { label: 'PPI生活资料滞后1期 (ppi_consumer_l1)', value: 'ppi_consumer_l1' },
  { label: 'M1滞后6期 (m1_l6)', value: 'm1_l6' },
  { label: '国债滞后1期 (bond10y_l1)', value: 'bond10y_l1' },
  { label: '煤炭滞后1期 (coal_l1)', value: 'coal_l1' }
] as const

export function getExogOptionLabel(value: string): string {
  const all = [...FOOD_EXOG_OPTIONS, ...NONFOOD_EXOG_OPTIONS]
  const found = all.find((o) => o.value === value)
  return found?.label ?? value
}

/**
 * 外生变量配色表（预留，当前生产代码未接线）
 * 主色项使用 primaryColor() 在模块导入时求值一次；
 * 若后续接线到图表且需要跟随换色实时更新，改为惰性函数形态并同步更新断言。
 */
export const EXOG_COLORS: Record<string, string> = {
  spring_pre: '#67C23A',
  spring_dur: '#E6A23C',
  spring_post: primaryColor(),
  veg_l1: primaryColor(),
  veg_l3: '#5470C6',
  pork_l1: '#F56C6C',
  pork_l3: '#E6A23C',
  sow_l6: '#67C23A',
  crb_l1: '#909399',
  crude_l1: '#F56C6C',
  pmi_l1: '#67C23A',
  ppi_consumer_l1: '#F56C6C',
  m1_l6: '#E6A23C',
  bond10y_l1: primaryColor(),
  coal_l1: '#909399',
  agri_input_l1: '#67C23A',
  pig_grain_l3: '#E6A23C',
  soi_l1: '#5470C6'
}
