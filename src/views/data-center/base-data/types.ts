/** 数据中心共享类型 */
export interface ColumnDef {
  prop: string
  label: string
  width?: string | number
  editable?: boolean
  type?: 'text' | 'number' | 'date' | 'datetime'
  precision?: number
  format?: string
}

export interface TabConfig {
  name: string
  label: string
  dataType: 'list' | 'dict'
  columns: ColumnDef[]
  closable?: boolean
  dataCount?: number
}
