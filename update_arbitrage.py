import re

# --- Update useBeefSetArbitrage.ts ---
with open("src/views/market-analysis/macro-analysis/composables/useBeefSetArbitrage.ts", encoding="utf-8") as f:
    ts_content = f.read()

# 1. Update SetPartConfig
ts_content = ts_content.replace(
    "  part: string\n  weight: number // 0-100", "  part: string\n  factoryCodes: string[]\n  weight: number // 0-100"
)

# 2. Update DEFAULT_SET_CONFIGS (add factoryCodes: [])
ts_content = re.sub(
    r"(\{ part: '[^']+', weight: [\d.]+ \})",
    lambda m: m.group(1).replace("weight:", "factoryCodes: [], weight:"),
    ts_content,
)

# 3. Remove partFactoryCodes, partParts
ts_content = re.sub(r"  const partFactoryCodes = ref<string\[\]>\(\[\]\)\n", "", ts_content)
ts_content = re.sub(r"  const partParts = ref<string\[\]>\(\[\]\)\n", "", ts_content)

# 4. Update availableFactoryCodes and availableParts to be mutually dependent
old_available = """  // 依据共用筛选后剩余的结果，提取厂号和部位
  const availableFactoryCodes = computed(() => {
    const set = new Set<string>()
    for (const r of sharedFilteredRecords.value as any[]) {
      if (r.factoryCode) set.add(r.factoryCode)
    }
    return Array.from(set).sort()
  })

  const availableParts = computed(() => {
    const set = new Set<string>()
    for (const r of sharedFilteredRecords.value as any[]) {
      if (r.part) set.add(r.part)
    }
    return Array.from(set).sort()
  })"""

new_available = """  // 依据共用筛选后剩余的结果，提取厂号和部位（相互依赖）
  const availableSetFactoryCodes = computed(() => {
    const set = new Set<string>()
    for (const r of sharedFilteredRecords.value as any[]) {
      if (setParts.value.length > 0 && !setParts.value.includes(r.part)) continue
      if (r.factoryCode) set.add(r.factoryCode)
    }
    return Array.from(set).sort()
  })

  const availableSetParts = computed(() => {
    const set = new Set<string>()
    for (const r of sharedFilteredRecords.value as any[]) {
      if (setFactoryCodes.value.length > 0 && !setFactoryCodes.value.includes(r.factoryCode)) continue
      if (r.part) set.add(r.part)
    }
    return Array.from(set).sort()
  })"""
ts_content = ts_content.replace(old_available, new_available)

# 5. Update chartData computation
old_chart_data_loop = """      // 检查是否是散件
      for (const pConfig of activeConfig.parts) {
        if (r.part.includes(pConfig.part)) {
          const matchFactory = !partFactoryCodes.value.length || partFactoryCodes.value.includes(r.factoryCode)
          const matchPart = !partParts.value.length || partParts.value.includes(r.part)
          if (matchFactory && matchPart) {
            if (!dayData.partPrices[pConfig.part]) {
              dayData.partPrices[pConfig.part] = []
            }
            dayData.partPrices[pConfig.part].push(r.price)
          }
        }
      }"""

new_chart_data_loop = """      // 检查是否是散件
      for (const pConfig of activeConfig.parts) {
        if (r.part.includes(pConfig.part)) {
          const matchFactory = !pConfig.factoryCodes || pConfig.factoryCodes.length === 0 || pConfig.factoryCodes.includes(r.factoryCode)
          if (matchFactory) {
            if (!dayData.partPrices[pConfig.part]) {
              dayData.partPrices[pConfig.part] = []
            }
            dayData.partPrices[pConfig.part].push(r.price)
          }
        }
      }"""
ts_content = ts_content.replace(old_chart_data_loop, new_chart_data_loop)

# 6. Update return block
ts_content = ts_content.replace(
    "availableFactoryCodes,", "availableSetFactoryCodes,\n    availableSetParts,\n    sharedFilteredRecords,"
)
ts_content = ts_content.replace("availableParts,", "")
ts_content = ts_content.replace("partFactoryCodes,\n", "")
ts_content = ts_content.replace("partParts,\n", "")

with open("src/views/market-analysis/macro-analysis/composables/useBeefSetArbitrage.ts", "w", encoding="utf-8") as f:
    f.write(ts_content)

# --- Update BeefSetArbitrageChart.vue ---
with open("src/views/market-analysis/macro-analysis/components/BeefSetArbitrageChart.vue", encoding="utf-8") as f:
    vue_content = f.read()

# 1. Remove 散件单独筛选
part_filter_regex = r'<div class="config-section">\s*<div class="config-section-title">散件单独筛选 \(依据共用筛选结果\)</div>.*?</div>\s*</div>\s*<div class="config-section">'
vue_content = re.sub(part_filter_regex, '<div class="config-section">', vue_content, flags=re.DOTALL)

# 2. Update 件套单独筛选 options
vue_content = vue_content.replace("arbitrage.availableFactoryCodes.value", "arbitrage.availableSetFactoryCodes.value")
vue_content = vue_content.replace("arbitrage.availableParts.value", "arbitrage.availableSetParts.value")

# 3. Add 厂号 column to table
old_table_col = """                  <ElTableColumn label="部位名称">
                    <template #default="{ row }">
                      <ElSelect
                        v-model="row.part"
                        size="small"
                        placeholder="选择或输入部位"
                        filterable
                        allow-create
                        default-first-option
                        style="width: 100%"
                      >
                        <ElOption
                          v-for="p in arbitrage.allParts.value"
                          :key="p"
                          :label="p"
                          :value="p"
                        />
                      </ElSelect>
                    </template>
                  </ElTableColumn>"""

new_table_col = (
    old_table_col
    + """
                  <ElTableColumn label="厂号">
                    <template #default="{ row }">
                      <ElSelect
                        v-model="row.factoryCodes"
                        size="small"
                        multiple
                        collapse-tags
                        collapse-tags-tooltip
                        placeholder="全部"
                        style="width: 100%"
                      >
                        <ElOption
                          v-for="f in getAvailableFactoryCodesForPart(row.part)"
                          :key="f"
                          :label="f"
                          :value="f"
                        />
                      </ElSelect>
                    </template>
                  </ElTableColumn>"""
)
vue_content = vue_content.replace(old_table_col, new_table_col)

# 4. Add getAvailableFactoryCodesForPart method
script_addition = """
function getAvailableFactoryCodesForPart(part: string) {
  const set = new Set<string>()
  for (const r of arbitrage.sharedFilteredRecords.value) {
    if (!part || r.part === part) {
      if (r.factoryCode) set.add(r.factoryCode)
    }
  }
  return Array.from(set).sort()
}
"""
vue_content = vue_content.replace(
    "function getWeightSum(setId: string) {", script_addition + "\nfunction getWeightSum(setId: string) {"
)

# 5. Update addPart to include factoryCodes: []
vue_content = vue_content.replace(
    "config.parts.push({ part: '', weight: 0 })", "config.parts.push({ part: '', factoryCodes: [], weight: 0 })"
)

with open("src/views/market-analysis/macro-analysis/components/BeefSetArbitrageChart.vue", "w", encoding="utf-8") as f:
    f.write(vue_content)

print("Done updating files.")
