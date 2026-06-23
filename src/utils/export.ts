/**
 * 导出工具函数
 * 支持导出 CSV 和 Excel 格式
 */

/**
 * 导出数据为 CSV 格式
 * @param data 要导出的数据数组
 * @param filename 文件名（不含扩展名）
 */
export function exportToCSV(data: Record<string, unknown>[], filename: string = 'export') {
  if (!data || data.length === 0) {
    throw new Error('没有数据可导出')
  }

  // 获取表头
  const headers = Object.keys(data[0])

  // 构建 CSV 内容
  let csvContent = '\uFEFF' // UTF-8 BOM，确保中文正常显示
  csvContent += headers.join(',') + '\n'

  // 添加数据行
  data.forEach((row) => {
    const values = headers.map((header) => {
      const value = row[header]
      // 处理包含逗号、引号或换行符的值
      if (value === null || value === undefined) {
        return ''
      }
      const stringValue = String(value)
      if (stringValue.includes(',') || stringValue.includes('"') || stringValue.includes('\n')) {
        return `"${stringValue.replace(/"/g, '""')}"`
      }
      return stringValue
    })
    csvContent += values.join(',') + '\n'
  })

  // 创建 Blob 并下载
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
  downloadBlob(blob, `${filename}.csv`)
}

/**
 * 导出数据为 Excel 格式
 * @param data 要导出的数据数组
 * @param filename 文件名（不含扩展名）
 * @param sheetName 工作表名称
 */
export async function exportToExcel(
  data: Record<string, unknown>[],
  filename: string = 'export',
  sheetName: string = 'Sheet1'
) {
  if (!data || data.length === 0) {
    throw new Error('没有数据可导出')
  }

  const XLSX = await import('xlsx')

  // 创建工作簿
  const worksheet = XLSX.utils.json_to_sheet(data)
  const workbook = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(workbook, worksheet, sheetName)

  // 生成 Excel 文件并下载
  XLSX.writeFile(workbook, `${filename}.xlsx`)
}

/**
 * 下载 Blob 对象
 * @param blob Blob 对象
 * @param filename 文件名
 */
function downloadBlob(blob: Blob, filename: string) {
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.style.display = 'none'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
}

/**
 * 导出多个工作表的 Excel 文件
 * @param sheets 工作表数组，每个元素包含 name 和 data
 * @param filename 文件名（不含扩展名）
 */
export async function exportMultiSheetExcel(
  sheets: Array<{ name: string; data: Record<string, unknown>[] }>,
  filename: string = 'export'
) {
  if (!sheets || sheets.length === 0) {
    throw new Error('没有数据可导出')
  }

  const XLSX = await import('xlsx')
  const workbook = XLSX.utils.book_new()

  sheets.forEach((sheet) => {
    if (sheet.data && sheet.data.length > 0) {
      const worksheet = XLSX.utils.json_to_sheet(sheet.data)
      XLSX.utils.book_append_sheet(workbook, worksheet, sheet.name)
    }
  })

  XLSX.writeFile(workbook, `${filename}.xlsx`)
}
