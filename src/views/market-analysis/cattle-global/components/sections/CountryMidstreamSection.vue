<template>
  <div v-if="embedded" class="cgv2-cs-midstream">
    <template v-for="c in cards" :key="c.k">
      <ChartTableCard
        v-if="c.has"
        :title="c.t"
        :option="c.o.value"
        :meta="c.m"
        :loading="loading"
        :height="c.h"
        class="cgv2-cs-midstream__card"
      >
        <template v-if="c.k === 'u2'" #actions>
          <el-switch
            v-model="showU2PreviousYear"
            active-text="含上年对比"
            inactive-text="仅当年"
            size="small"
          />
        </template>
      </ChartTableCard>
      <div v-else-if="c.e" class="cgv2-cs-midstream__empty-cell"
        ><CountryEmptyState :variant="c.e.v" :meta="c.e.m"
      /></div>
    </template>
  </div>
  <ChainSection
    v-else
    chain="midstream"
    :title="chainTitle || '中游 · 屠宰 / 产量 / 存栏'"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="cgv2-cs-midstream">
      <template v-for="c in cards" :key="c.k">
        <ChartTableCard
          v-if="c.has"
          :title="c.t"
          :option="c.o.value"
          :meta="c.m"
          :loading="loading"
          :height="c.h"
          class="cgv2-cs-midstream__card"
        >
          <template v-if="c.k === 'u2'" #actions>
            <el-switch
              v-model="showU2PreviousYear"
              active-text="含上年对比"
              inactive-text="仅当年"
              size="small"
            />
          </template>
        </ChartTableCard>
        <div v-else-if="c.e" class="cgv2-cs-midstream__empty-cell"
          ><CountryEmptyState :variant="c.e.v" :meta="c.e.m"
        /></div>
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * CountryMidstreamSection — 中游段（屠宰/产量/存栏）29 张（5+13+11）
   * 翻译字典 → @/utils/cattle-global/midstream-labels
   * cards 构建 → composables/use-midstream-cards
   */
  defineOptions({ name: 'CountryMidstreamSection' })
  import { computed } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { useMidstreamCards } from '../../composables/use-midstream-cards'

  const props = defineProps<
    CountrySectionProps & { open: boolean; chainTitle?: string; embedded?: boolean }
  >()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const { cards, showU2PreviousYear } = useMidstreamCards(
    props.countryId,
    props.data,
    props.loading
  )

  const chartCount = computed(() => cards.value.filter((c) => c.has).length)
</script>

<style scoped lang="scss">
  // CRITICAL: 子卡片不能继承父 flex-direction:column（否则破坏 ChainSection 2 列 grid）
  .cgv2-cs-midstream {
    display: contents;
  }

  .cgv2-cs-midstream__card {
    width: 100%;
  }

  .cgv2-cs-midstream__empty-cell {
    min-height: 360px;
    background: var(--default-box-color);
    border: 1px dashed var(--default-border);
    border-radius: 8px;
  }
</style>
