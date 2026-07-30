import { describe, it, expect } from 'vitest'
import { extractWeeklySlaughterOvinos } from '@/utils/cattle-global/extractors-extended'

describe('extractWeeklySlaughterOvinos', () => {
  it('should extract ovinos weekly slaughter by 5 breeds, sorted by date', () => {
    const tables = {
      inac_weekly_slaughter_ovinos: [
        {
          start_date: '2024-01-08',
          borregos: '100',
          capones: '200',
          carneros: '50',
          corderos: '300',
          ovejas: '150',
          total: '800'
        },
        {
          start_date: '2024-01-01',
          borregos: '90',
          capones: '210',
          carneros: '40',
          corderos: '310',
          ovejas: '160',
          total: '810'
        }
      ]
    }
    const result = extractWeeklySlaughterOvinos('uruguay', tables)
    expect(result).toHaveLength(2)
    expect(result[0].date).toBe('2024-01-01') // sorted ascending
    expect(result[1].date).toBe('2024-01-08')
    expect(result[0].borregos).toBe(90)
    expect(result[0].corderos).toBe(310)
    expect(result[0].total).toBe(810)
    expect(result[1].carneros).toBe(50)
  })

  it('should return [] for non-uruguay countryId', () => {
    const tables = {
      inac_weekly_slaughter_ovinos: [
        {
          start_date: '2024-01-01',
          borregos: '1',
          capones: '1',
          carneros: '1',
          corderos: '1',
          ovejas: '1',
          total: '5'
        }
      ]
    }
    expect(extractWeeklySlaughterOvinos('argentina', tables)).toEqual([])
  })

  it('should skip rows with invalid start_date', () => {
    const tables = {
      inac_weekly_slaughter_ovinos: [
        {
          start_date: 'not-a-date',
          borregos: '1',
          capones: '1',
          carneros: '1',
          corderos: '1',
          ovejas: '1',
          total: '5'
        },
        {
          start_date: '2024-02-01',
          borregos: '50',
          capones: '60',
          carneros: '10',
          corderos: '70',
          ovejas: '20',
          total: '210'
        }
      ]
    }
    const result = extractWeeklySlaughterOvinos('uruguay', tables)
    expect(result).toHaveLength(1)
    expect(result[0].date).toBe('2024-02-01')
    expect(result[0].total).toBe(210)
  })
})
