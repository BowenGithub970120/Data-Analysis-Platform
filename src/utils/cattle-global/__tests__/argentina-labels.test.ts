/**
 * #4.5 回归测试：标签映射 key 与后端归一化列名逐字一致
 *
 * 验证 argentina-labels.ts 中 PIE/GANCHO/CONSUMER 三套标签映射的 key 已对齐到
 * 后端归一化输出列名（小写 + 去重音，见 _base_repositories.normalize_column_name），
 * 图例/下拉 lookup（CONSUMER_LABELS[s] || s 等，s 即后端归一化列名）能解析为中文标签
 * 而非回退为原始列名。
 *
 * 归一化列名经 column_normalization_map.txt 复核确认（零碰撞，31 阿根廷表）。
 */
import { describe, it, expect } from 'vitest'
import { PIE_LABELS, GANCHO_LABELS, CONSUMER_LABELS } from '@/utils/cattle-global/argentina-labels'

describe('#4.5 标签键与 DB 列名逐字对齐', () => {
  it('PIE_LABELS：键对齐归一化列名（520 / novillo_de_exportacion / especiales）', () => {
    expect(PIE_LABELS['520']).toBe('520kg以上')
    expect(PIE_LABELS['novillo_de_exportacion']).toBe('出口阉公牛')
    expect(PIE_LABELS['especiales']).toBe('特选品')
    // 旧原始大写/重音键已归一化移除
    expect(PIE_LABELS['Novillo_de_Exportación']).toBeUndefined()
    expect(PIE_LABELS['520_plus']).toBeUndefined()
  })

  it('GANCHO_LABELS：键对齐归一化列名（expor_480 / consumo_420_440 / especial_a_buena / manufactura）', () => {
    expect(GANCHO_LABELS['expor_480']).toBe('出口(480kg)')
    expect(GANCHO_LABELS['consumo_420_440']).toBe('消费(420-440kg)')
    expect(GANCHO_LABELS['especial_a_buena']).toBe('特选-优')
    expect(GANCHO_LABELS['manufactura']).toBe('加工品')
    // 旧原始大写键已归一化移除
    expect(GANCHO_LABELS['Expor_480']).toBeUndefined()
  })

  it('CONSUMER_LABELS：键逐字对齐归一化列名（含 vacío -> vacio / bola_de_lombo）', () => {
    expect(CONSUMER_LABELS['asado']).toBe('烤肋排')
    expect(CONSUMER_LABELS['paleta']).toBe('肩肉')
    expect(CONSUMER_LABELS['vacio']).toBe('母牛肉')
    expect(CONSUMER_LABELS['carnaza_comun']).toBe('普通碎肉')
    expect(CONSUMER_LABELS['picada_comun']).toBe('普通绞肉')
    expect(CONSUMER_LABELS['bife_ancho']).toBe('宽牛排')
    expect(CONSUMER_LABELS['bola_de_lomo']).toBe('腰圆肉')
    // 旧原始大写/重音键已归一化移除（不再保留 Vacío / Bola_de_Lombo 等）
    expect(CONSUMER_LABELS['Vacío']).toBeUndefined()
    expect(CONSUMER_LABELS['Bola_de_Lombo']).toBeUndefined()
    expect(CONSUMER_LABELS['Carnaza_Común']).toBeUndefined()
  })

  it('图例 lookup 用归一化列名能解析为中文而非回退原始列名', () => {
    // 模拟模板 :label="PIE_LABELS[s] || s"（s 为后端归一化列名）
    const pieKey = 'novillo_de_exportacion'
    expect(PIE_LABELS[pieKey] || pieKey).toBe('出口阉公牛')

    const consumerKey = 'vacio'
    expect(CONSUMER_LABELS[consumerKey] || consumerKey).toBe('母牛肉')

    const ganchoKey = 'expor_480'
    expect(GANCHO_LABELS[ganchoKey] || ganchoKey).toBe('出口(480kg)')
  })

  it('CONSUMER_LABELS 覆盖全部 28 个 ipcva_consumer_prices 数据列', () => {
    const dbColumns = [
      'asado',
      'paleta',
      'carne_picada',
      'nalga',
      'cuadril',
      'bife_angosto',
      'hamburguesas',
      'pollo_entero',
      'bife_ancho',
      'bola_de_lomo',
      'carnaza_comun',
      'cuadrada',
      'falda',
      'hamburguesas_caseras',
      'hamburguesas_cong_4u',
      'lomo',
      'osobuco',
      'peceto',
      'pechito_de_cerdo',
      'picada_comun',
      'picada_especial',
      'roast_beef',
      'tapa_de_nalga',
      'vacio',
      'colita_de_cuadril',
      'matambre',
      'tapa_de_asado',
      'tortuguita'
    ]
    for (const col of dbColumns) {
      expect(CONSUMER_LABELS[col], `CONSUMER_LABELS 缺少列 ${col}`).toBeDefined()
      expect(typeof CONSUMER_LABELS[col]).toBe('string')
    }
  })
})
