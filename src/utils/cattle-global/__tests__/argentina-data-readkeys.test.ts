/**
 * Task #4 回归测试：阿根廷 3 张红表前端读取键对齐
 *
 * 验证 loadArgentinaDataViaAggregator 在用「后端归一化列名（小写+去重音）」构造的 allTables 上，
 * 能把 3 张红表正确映射到图表期望的键（归一层：_base_repositories.normalize_column_name）：
 *  - ipcva_avg_weights       -> peso_promedio / periodo
 *  - ipcva_consumer_prices   -> periodo（业务列 asado/paleta/nalga …）
 *  - ipcva_production        -> periodo + 真实产量列 total_mensualtn_res_c_hueso
 *
 * 仅对齐读取键，不涉及后端数据层；mock 列名须与后端归一化输出逐字一致（见 column_normalization_map.txt）。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── Mock fetcher：让 loadArgentinaDataViaAggregator 从内存表读取 ──
// 注意：必须与 argentina-data.ts 内部 import './fetcher' 解析到同一文件（@ 别名展开后一致）
const mockCountryData: Record<string, Record<string, unknown>[]> = {}
const mockCrossData: Record<string, Record<string, unknown>[]> = {}

vi.mock('@/utils/cattle-global/fetcher', () => ({
  fetchCountryTables: vi.fn(async () => ({ data: mockCountryData })),
  fetchCrossSourceData: vi.fn(async () => ({ data: mockCrossData }))
}))

import { loadArgentinaDataViaAggregator } from '@/utils/cattle-global/argentina-data'

describe('Task#4 阿根廷 3 张红表读取键对齐', () => {
  beforeEach(() => {
    // 使用后端归一化列名（小写 + 去重音，与 normalize_column_name 输出逐字一致）
    mockCountryData['ipcva_avg_weights'] = [
      { periodo: '2023-01', peso_promedio: 230.5, novillos: 245, row_hash: 'h1' },
      { periodo: '2023-02', peso_promedio: 232.1, novillos: 248, row_hash: 'h2' },
      // 第三行 peso_promedio 为 null，应被 avgWeight 映射过滤掉
      { periodo: '2023-03', peso_promedio: null, novillos: 250, row_hash: 'h3' }
    ]
    mockCountryData['ipcva_consumer_prices'] = [
      { periodo: '2023-01', asado: 1200, paleta: 1300, nalga: 1500, row_hash: 'c1' },
      { periodo: '2023-02', asado: 1210, paleta: 1310, nalga: 1510, row_hash: 'c2' }
    ]
    mockCountryData['ipcva_production'] = [
      {
        periodo: '2023-01',
        novillos: 100,
        total_mensualtn_res_c_hueso: 50000,
        tn_res_c_huesoacum_anual: 50000,
        row_hash: 'p1'
      },
      {
        periodo: '2023-02',
        novillos: 105,
        total_mensualtn_res_c_hueso: 53000,
        tn_res_c_huesoacum_anual: 103000,
        row_hash: 'p2'
      }
    ]
  })

  it('ipcva_avg_weights: 用真实列名 Peso_Promedio / Período 读取并过滤空值', async () => {
    const data = await loadArgentinaDataViaAggregator()
    expect(data.avgWeightData).toBeDefined()
    expect(data.avgWeightData.length).toBe(2) // null 行被过滤
    expect(data.avgWeightData[0]).toEqual({ date: '2023-01', value: 230.5 })
    expect(data.avgWeightData[1]).toEqual({ date: '2023-02', value: 232.1 })
  })

  it('ipcva_consumer_prices: 时间轴用归一化列名 periodo，业务列归一化保留', async () => {
    const data = await loadArgentinaDataViaAggregator()
    const rec = data.ipcvaConsumerData
    expect(rec['periodo']).toEqual(['2023-01', '2023-02'])
    expect(rec['asado']).toEqual([1200, 1210])
    expect(rec['paleta']).toEqual([1300, 1310])
    expect(rec['nalga']).toEqual([1500, 1510])
    // 小写无重音假键 'period'（缺末尾 o）不应存在，正确键为 'periodo'
    expect(rec['period']).toBeUndefined()
  })

  it('ipcva_production: 时间轴用归一化列名 periodo + 归一化真实产量列', async () => {
    const data = await loadArgentinaDataViaAggregator()
    const rec = data.ipcvaProductionData
    expect(rec['periodo']).toEqual(['2023-01', '2023-02'])
    expect(rec['total_mensualtn_res_c_hueso']).toEqual([50000, 53000])
    expect(rec['period']).toBeUndefined()
    // ipcvaProductionFull 同源
    expect(data.ipcvaProductionFull['periodo']).toEqual(['2023-01', '2023-02'])
    expect(data.ipcvaProductionFull['total_mensualtn_res_c_hueso']).toEqual([50000, 53000])
  })
})
