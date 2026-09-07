/**
 * Task engineering-argentina-resumen-wireup 回归测试
 *
 * 验证 resumenPreciosOption 已接回孤儿数据 mag_resumenPreciosRows（表 mag_resumen_precios）：
 *   - 序列键规则：raza_cotas 匹配 ^\d+/\d+$ → `${categoría} ${raza_cotas}`（体重段明细行）；
 *     否则（Totales 占位行）→ `${categoría}`。
 *   - 取值：p_r_e_c_i_o_s_prom，null/NaN 回退 p_r_e_c_i_o_s_med，两者都无效跳过。
 *   - fecha 为空或取值无效的行被过滤。
 *   - x 轴按 fecha 字符串排序（localeCompare）。
 *
 * Mock 严格使用真实 DB 列名（categoría / raza_cotas / p_r_e_c_i_o_s_prom / p_r_e_c_i_o_s_med / fecha）。
 */
import { describe, it, expect } from 'vitest'
import type { TableRow } from '@/utils/cattle-global/argentina-data'
import { buildResumenSeries } from '@/utils/cattle-global/argentina-resumen'
import { useArgentinaLiveCattleCharts } from '@/views/market-analysis/cattle-global/composables/use-argentina-live-cattle-charts'
import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'

// ── 用真实 DB 列名构造 mock magResumenPreciosRows ──
function makeRows(): TableRow[] {
  return [
    // NOVILLOS 三个体重段明细行（raza_cotas 匹配 ^\d+/\d+$）
    {
      categoría: 'NOVILLOS',
      raza_cotas: '431/460',
      p_r_e_c_i_o_s_prom: 1234.5,
      p_r_e_c_i_o_s_med: 1220,
      fecha: '2026-08-02',
      row_hash: 'h1'
    },
    {
      categoría: 'NOVILLOS',
      raza_cotas: '431/460',
      p_r_e_c_i_o_s_prom: 1240,
      p_r_e_c_i_o_s_med: 1230,
      fecha: '2026-08-01',
      row_hash: 'h1b'
    },
    {
      categoría: 'NOVILLOS',
      raza_cotas: '461/490',
      p_r_e_c_i_o_s_prom: 1280,
      p_r_e_c_i_o_s_med: 1270,
      fecha: '2026-08-01',
      row_hash: 'h2'
    },
    {
      categoría: 'NOVILLOS',
      raza_cotas: '491/520',
      p_r_e_c_i_o_s_prom: 1320,
      p_r_e_c_i_o_s_med: 1310,
      fecha: '2026-08-01',
      row_hash: 'h3'
    },
    // VACAS Totales（raza_cotas 占位 'None'）→ 序列名 = VACAS
    {
      categoría: 'VACAS',
      raza_cotas: 'None',
      p_r_e_c_i_o_s_prom: 980,
      fecha: '2026-08-01',
      row_hash: 'h4'
    },
    // NOVILLITOS Totales（raza_cotas 占位 '-500.0'）→ 序列名 = NOVILLITOS
    {
      categoría: 'NOVILLITOS',
      raza_cotas: '-500.0',
      p_r_e_c_i_o_s_prom: 1120,
      fecha: '2026-08-01',
      row_hash: 'h5'
    },
    // prom 为 null，但 med 有效 → 应回退 med（序列 VAQUILLONAS，值 1050）
    {
      categoría: 'VAQUILLONAS',
      raza_cotas: 'None',
      p_r_e_c_i_o_s_prom: null,
      p_r_e_c_i_o_s_med: 1050,
      fecha: '2026-08-01',
      row_hash: 'h8'
    },
    // 无效行：prom 与 med 均为 null → 跳过（不应出现 TOROS 系列）
    {
      categoría: 'TOROS',
      raza_cotas: '-470.0',
      p_r_e_c_i_o_s_prom: null,
      p_r_e_c_i_o_s_med: null,
      fecha: '2026-08-01',
      row_hash: 'h6'
    },
    // 无效行：fecha 为空 → 跳过（不应污染 VACAS 系列）
    { categoría: 'VACAS', raza_cotas: 'None', p_r_e_c_i_o_s_prom: 985, fecha: '', row_hash: 'h7' }
  ]
}

describe('buildResumenSeries（mag_resumen_precios 聚合）', () => {
  it('应产出 3 个体重段 + 品类 Totales 期望系列', () => {
    const series = buildResumenSeries(makeRows())
    const names = series.map((s) => s.name)
    expect(names).toContain('NOVILLOS 431/460')
    expect(names).toContain('NOVILLOS 461/490')
    expect(names).toContain('NOVILLOS 491/520')
    expect(names).toContain('VACAS')
    expect(names).toContain('NOVILLITOS')
    expect(names).toContain('VAQUILLONAS')
  })

  it('无效行被过滤：null 均价且不回退 med 的 TOROS、fecha 为空的 VACAS 不出现', () => {
    const series = buildResumenSeries(makeRows())
    const names = series.map((s) => s.name)
    expect(names).not.toContain('TOROS')
    // VACAS 仅含 fecha 有效的一行（值 980），空 fecha 的 985 被丢弃
    const vacas = series.find((s) => s.name === 'VACAS')
    expect(vacas).toBeDefined()
    expect(vacas!.data).toEqual([{ date: '2026-08-01', value: 980 }])
  })

  it('取值优先级：prom 优先，prom 为 null 时回退 med', () => {
    const series = buildResumenSeries(makeRows())
    const nov431 = series.find((s) => s.name === 'NOVILLOS 431/460')!
    const byDate = Object.fromEntries(nov431.data.map((p) => [p.date, p.value]))
    // 2026-08-01 → prom 1240；2026-08-02 → prom 1234.5
    expect(byDate['2026-08-01']).toBeCloseTo(1240)
    expect(byDate['2026-08-02']).toBeCloseTo(1234.5)
    const vaq = series.find((s) => s.name === 'VAQUILLONAS')
    expect(vaq!.data[0].value).toBeCloseTo(1050)
  })

  it('x 轴按 fecha 字符串排序（localeCompare）', () => {
    const series = buildResumenSeries(makeRows())
    const nov431 = series.find((s) => s.name === 'NOVILLOS 431/460')!
    const dates = nov431.data.map((p) => p.date)
    expect(dates).toEqual(['2026-08-01', '2026-08-02'])
  })

  it('空输入 / 全无效行 → 返回空数组（resumenPreciosOption 据此为 null）', () => {
    expect(buildResumenSeries([])).toEqual([])
    const allInvalid: TableRow[] = [
      {
        categoría: 'TOROS',
        raza_cotas: '-470.0',
        p_r_e_c_i_o_s_prom: null,
        p_r_e_c_i_o_s_med: null,
        fecha: '2026-08-01',
        row_hash: 'x1'
      }
    ]
    expect(buildResumenSeries(allInvalid)).toEqual([])
  })

  it('同一 (key, fecha) 多行按日期取均值（防 buildMultiLineChart 静默丢弃重复日期）', () => {
    const rows = [
      {
        categoría: 'VACAS',
        raza_cotas: 'None',
        p_r_e_c_i_o_s_prom: 900,
        fecha: '2026-08-01',
        row_hash: 'a'
      },
      {
        categoría: 'VACAS',
        raza_cotas: 'None',
        p_r_e_c_i_o_s_prom: 1000,
        fecha: '2026-08-01',
        row_hash: 'b'
      }
    ]
    const series = buildResumenSeries(rows)
    const vacas = series.find((s) => s.name === 'VACAS')!
    expect(vacas.data).toEqual([{ date: '2026-08-01', value: 950 }])
  })

  it('非重音 categoria 回退分支：用 categoria（非重音）列也能正确聚合', () => {
    const rows: TableRow[] = [
      {
        categoria: 'VACAS',
        raza_cotas: 'None',
        p_r_e_c_i_o_s_prom: 970,
        fecha: '2026-08-01',
        row_hash: 'c'
      }
    ]
    const series = buildResumenSeries(rows)
    expect(series.map((s) => s.name)).toContain('VACAS')
    expect(series.find((s) => s.name === 'VACAS')!.data).toEqual([
      { date: '2026-08-01', value: 970 }
    ])
  })
})

describe('resumenPreciosOption（composable 接回孤儿数据）', () => {
  it('消费 magResumenPreciosRows 后非 null，且包含期望系列', () => {
    const mockData = {
      ipcvaGanchoData: {},
      ipcvaPieData: {},
      magResumenPreciosRows: makeRows()
    } as unknown as ArgentinaDashboardData

    const charts = useArgentinaLiveCattleCharts(() => mockData)
    const option = charts.resumenPreciosOption.value
    expect(option).not.toBeNull()

    const seriesNames = (option as unknown as { series: Array<{ name: string }> }).series.map(
      (s) => s.name
    )
    expect(seriesNames).toContain('NOVILLOS 431/460')
    expect(seriesNames).toContain('NOVILLOS 461/490')
    expect(seriesNames).toContain('NOVILLITOS')
    expect(seriesNames).not.toContain('TOROS')
  })

  it('magCategoriaRows 缺失不影响本卡片（数据隔离）', () => {
    const mockData = {
      ipcvaGanchoData: {},
      ipcvaPieData: {},
      magCategoriaRows: [], // 另一张卡片的数据，本卡片不依赖
      magResumenPreciosRows: makeRows()
    } as unknown as ArgentinaDashboardData

    const charts = useArgentinaLiveCattleCharts(() => mockData)
    expect(charts.resumenPreciosOption.value).not.toBeNull()
  })
})
