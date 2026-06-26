<template>
  <ElDrawer v-model="visible" title="统一设置面板" size="540px">
    <div class="drawer-settings-body">
      <div class="drawer-settings-scroll">
        <!-- ── 第 1 组：数据源配置 ─────────────────────────────── -->
        <div class="settings-section" :class="{ 'is-open': activeGroups.includes('source') }">
          <div class="settings-section__header" @click="toggleGroup('source')">
            <span class="settings-section__title">数据源配置</span>
            <span class="settings-section__badge"
              >{{ store.dataSourceMode === 'preset' ? '2' : '4' }} 项</span
            >
            <ElIcon :class="{ 'is-rotate': activeGroups.includes('source') }"><ArrowDown /></ElIcon>
          </div>
          <div v-show="activeGroups.includes('source')" class="settings-section__body">
            <!-- 数据源类型切换 -->
            <div class="datasource-switch">
              <ElSegmented v-model="store.dataSourceMode" :options="dataSourceOptions" block />
            </div>

            <!-- 预置模式 -->
            <div v-if="store.dataSourceMode === 'preset'" class="preset-panel">
              <div class="drawer-guide"
                >使用内置牛肉进口 SQLite 数据，目标列与特征列从以下指标中选择。</div
              >
              <ElForm label-position="top" @submit.prevent>
                <ElFormItem label="目标列">
                  <ElSelect v-model="store.targetCol" class="w-full" placeholder="请选择目标指标">
                    <ElOption
                      v-for="item in presetTargetOptions"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </ElSelect>
                  <div class="drawer-help-text">
                    数据来源：内置 SQLite（与「数据」菜单牛肉进口 Tab 一致）
                  </div>
                </ElFormItem>
                <ElFormItem label="特征列">
                  <FeatureColumnTreeSelect
                    v-model="store.selectedFeatureColumns"
                    mode="preset"
                    :available-columns="
                      store.trainingFeaturePlan?.columns || store.availableColumns
                    "
                    :schema-tree="store.trainingFeaturePlan?.feature_tree || []"
                    :target-col="store.targetCol"
                  />
                  <div class="drawer-help-text">
                    这里展示的是训练口径特征计划，不会改动 `data` 菜单牛肉进口 Tab 的筛选项。
                  </div>
                </ElFormItem>
                <ElFormItem label="目标列">
                  <ElInput
                    v-model="store.targetLabel"
                    placeholder="如：到港数量（当期合计）"
                    class="w-full"
                  />
                  <div class="drawer-help-text">用于图表和报告展示</div>
                </ElFormItem>
              </ElForm>
              <div class="source-save-row">
                <ElButton
                  type="primary"
                  native-type="button"
                  :loading="store.savingTargetConfig"
                  @click="saveTargetConfig"
                >
                  保存数据源配置
                </ElButton>
              </div>
            </div>

            <!-- 自定义模式 -->
            <div v-else class="custom-panel">
              <div class="drawer-guide"
                >上传 Excel
                后系统将<strong>自动识别第一列为目标列，其余列为特征列</strong>。如需调整可手动修改。</div
              >
              <ElForm label-position="top" @submit.prevent>
                <ElFormItem label="上传文件">
                  <ElUpload
                    :show-file-list="false"
                    accept=".xlsx,.xls"
                    :before-upload="handleBeforeUpload"
                    class="w-full"
                  >
                    <ElButton :loading="uploadingSource" class="w-full">
                      {{ uploadingSource ? '上传中…' : '选择 Excel 文件' }}
                    </ElButton>
                  </ElUpload>
                  <div v-if="uploadedFilename" class="drawer-help-text">
                    当前：{{ uploadedFilename }} · 已识别 {{ store.availableColumns.length }} 列
                  </div>
                </ElFormItem>
                <ElFormItem label="目标列">
                  <ElSelect
                    v-model="store.targetCol"
                    class="w-full"
                    :disabled="store.availableColumns.length === 0"
                    placeholder="请先上传 Excel"
                    @change="onTargetColChange"
                  >
                    <ElOption
                      v-for="col in store.availableColumns"
                      :key="col.col_key"
                      :label="col.col_label"
                      :value="col.col_key"
                    >
                      <span>{{ col.col_label }}</span>
                      <span v-if="col.sample_values?.length" class="col-sample">
                        近期：{{ col.sample_values.join(' / ') }}
                      </span>
                    </ElOption>
                  </ElSelect>
                  <div v-if="store.availableColumns.length === 0" class="drawer-help-text">
                    上传 Excel 后自动加载可选列（首列默认为目标）
                  </div>
                </ElFormItem>
                <ElFormItem label="特征列">
                  <FeatureColumnTreeSelect
                    v-if="store.availableColumns.length > 0"
                    v-model="store.selectedFeatureColumns"
                    mode="custom"
                    :available-columns="store.availableColumns"
                    :schema-tree="store.featureColumnSchema?.feature_tree || []"
                    :target-col="store.targetCol"
                  />
                  <div v-else class="drawer-help-text">上传 Excel 后自动识别所有特征列</div>
                </ElFormItem>
                <ElFormItem label="目标列">
                  <ElInput v-model="store.targetLabel" placeholder="如：总进口量" class="w-full" />
                  <div class="drawer-help-text">用于图表和报告展示，不影响计算逻辑</div>
                </ElFormItem>
              </ElForm>
              <div class="source-save-row">
                <ElButton
                  type="primary"
                  native-type="button"
                  :loading="store.savingTargetConfig"
                  @click="saveTargetConfig"
                >
                  保存数据源配置
                </ElButton>
              </div>
            </div>
          </div>
        </div>

        <!-- 第 2 组：预测参数（基础设置） -->
        <div class="settings-section" :class="{ 'is-open': activeGroups.includes('forecast') }">
          <div class="settings-section__header" @click="toggleGroup('forecast')">
            <span class="settings-section__title">基础设置</span>
            <span class="settings-section__badge">2 项</span>
            <ElIcon :class="{ 'is-rotate': activeGroups.includes('forecast') }"
              ><ArrowDown
            /></ElIcon>
          </div>
          <div v-show="activeGroups.includes('forecast')" class="settings-section__body">
            <ElForm label-position="top" @submit.prevent>
              <ElFormItem label="预测期数">
                <ElInputNumber
                  v-model="store.forecastHorizon"
                  :min="1"
                  :max="12"
                  :step="1"
                  class="w-full"
                />
                <div class="drawer-help-text">向前预测 1~12 期（月度），1 期为下月</div>
              </ElFormItem>
              <ElFormItem label="历史窗口">
                <ElInputNumber
                  v-model="store.historyWindow"
                  :min="3"
                  :max="60"
                  controls-position="right"
                  class="w-full"
                />
                <div class="drawer-help-text">图表展示的历史月份数量</div>
              </ElFormItem>
            </ElForm>
          </div>
        </div>

        <!-- 第 3 组：高级设置（算法调优） -->
        <div class="settings-section" :class="{ 'is-open': activeGroups.includes('advanced') }">
          <div class="settings-section__header" @click="toggleGroup('advanced')">
            <span class="settings-section__title">高级设置（算法调优）</span>
            <span class="settings-section__badge">专业</span>
            <ElIcon :class="{ 'is-rotate': activeGroups.includes('advanced') }"
              ><ArrowDown
            /></ElIcon>
          </div>
          <div v-show="activeGroups.includes('advanced')" class="settings-section__body">
            <div class="drawer-guide" style="color: var(--el-color-warning)">
              <i class="ri:alert-line" style="margin-right: 4px"></i>
              非专业人员请保持默认设置，随意更改可能导致预测结果失真。
            </div>
            <ElForm label-position="top" @submit.prevent>
              <ElFormItem label="模型策略">
                <div class="model-strategy-picker">
                  <div class="model-strategy-quick">
                    <button
                      class="strategy-chip"
                      :class="{ active: store.modelMode === '自动优选' }"
                      @click="store.modelMode = '自动优选'"
                    >
                      自动优选
                    </button>
                    <button
                      class="strategy-chip"
                      :class="{ active: store.modelMode === '系统推荐' }"
                      @click="store.modelMode = '系统推荐'"
                    >
                      系统推荐
                    </button>
                  </div>
                  <div class="model-strategy-manual">
                    <ElSelect
                      v-model="store.modelMode"
                      class="w-full"
                      filterable
                      placeholder="手动选择模型"
                      @change="onManualModelChange"
                    >
                      <ElOptionGroup
                        v-for="[cat, items] in modelCategoryEntries"
                        :key="cat"
                        :label="categoryLabels[cat] || cat"
                      >
                        <ElOption
                          v-for="item in items"
                          :key="item.key"
                          :label="item.label"
                          :value="item.key"
                        >
                          <span>{{ item.label }}</span>
                          <span v-if="item.scenario_tags.length" class="model-tag-hint">
                            {{ item.scenario_tags.slice(0, 2).join('·') }}
                          </span>
                        </ElOption>
                      </ElOptionGroup>
                    </ElSelect>
                  </div>
                  <div v-if="currentControls?.recommended_model_reason" class="drawer-help-text">
                    推荐依据：{{ currentControls.recommended_model_reason }}
                  </div>
                </div>
              </ElFormItem>
            </ElForm>
            <!-- 模型信息卡片 -->
            <div v-if="currentModelInfo" class="model-info-card">
              <div class="model-info-card__header">
                <span class="model-info-card__name">{{ currentModelInfo.label }}</span>
                <span class="model-info-card__category">{{ currentModelInfo.category }}</span>
              </div>
              <p class="model-info-card__desc">{{ currentModelInfo.description }}</p>
              <div v-if="currentModelInfo.scenario_tags.length" class="model-info-card__tags">
                <span v-for="tag in currentModelInfo.scenario_tags" :key="tag" class="model-tag">{{
                  tag
                }}</span>
              </div>
            </div>
            <!-- 模型参数（独立区域） -->
            <div v-if="hasSchemaParams" class="model-params-panel">
              <div class="model-params-panel__title">
                <span class="model-params-panel__accent"></span>
                模型参数
              </div>
              <ElForm label-position="top" size="small" @submit.prevent>
                <template
                  v-for="group in modelStore.currentSchema?.schema.groups"
                  :key="group.name"
                >
                  <ElFormItem v-for="field in group.fields" :key="field.key" :label="field.label">
                    <ElInputNumber
                      v-if="field.component === 'input-number' || !field.component"
                      :model-value="(modelStore.formValues[field.key] ?? undefined) as number"
                      :min="field.min"
                      :max="field.max"
                      :step="field.step ?? 1"
                      controls-position="right"
                      class="w-full"
                      @update:model-value="modelStore.updateField(field.key, $event)"
                    />
                    <ElSelect
                      v-else-if="field.component === 'select' && field.options"
                      :model-value="modelStore.formValues[field.key] as any"
                      class="w-full"
                      @update:model-value="modelStore.updateField(field.key, $event)"
                    >
                      <ElOption
                        v-for="opt in field.options"
                        :key="String(opt.value)"
                        :label="opt.label"
                        :value="opt.value"
                      />
                    </ElSelect>
                    <ElSwitch
                      v-else-if="field.component === 'switch'"
                      :model-value="Boolean(modelStore.formValues[field.key])"
                      @update:model-value="modelStore.updateField(field.key, $event)"
                    />
                    <ElInput
                      v-else
                      :model-value="String(modelStore.formValues[field.key] ?? '')"
                      class="w-full"
                      @update:model-value="modelStore.updateField(field.key, $event)"
                    />
                    <div v-if="field.description" class="drawer-help-text">{{
                      field.description
                    }}</div>
                  </ElFormItem>
                </template>
              </ElForm>
            </div>
          </div>
        </div>

        <!-- 第 3 组：模型开关 -->
        <div class="settings-section" :class="{ 'is-open': activeGroups.includes('toggles') }">
          <div class="settings-section__header" @click="toggleGroup('toggles')">
            <span class="settings-section__title">模型开关</span>
            <span class="settings-section__badge"
              >{{ enabledCount }} / {{ modelStore.models.length }} 个</span
            >
            <ElIcon :class="{ 'is-rotate': activeGroups.includes('toggles') }"
              ><ArrowDown
            /></ElIcon>
          </div>
          <div v-show="activeGroups.includes('toggles')" class="settings-section__body">
            <div class="model-toggle-toolbar">
              <ElCheckbox
                :model-value="allModelsEnabled"
                :indeterminate="isIndeterminate"
                label="全选 / 全不选"
                @change="(val: any) => toggleAllModels(Boolean(val))"
              />
              <span class="model-toggle-toolbar__hint"
                >仅勾选的模型在结果中显示（训练始终运行全部模型）</span
              >
            </div>
            <div
              v-for="catEntry in modelCategoryEntries2"
              :key="catEntry[0]"
              class="model-toggle-category"
            >
              <div class="model-toggle-category__head">
                <span class="model-toggle-category__label">{{
                  categoryLabels[catEntry[0]] || catEntry[0]
                }}</span>
                <span class="model-toggle-category__count">{{ catEntry[1].length }} 个</span>
              </div>
              <div class="model-toggle-category__grid">
                <label
                  v-for="item in catEntry[1]"
                  :key="item.key"
                  class="model-toggle-chip"
                  :class="{ 'is-on': store.enabledModels.includes(item.key) }"
                >
                  <ElCheckbox
                    :model-value="store.enabledModels.includes(item.key)"
                    @change="(val: any) => toggleModel(item.key, Boolean(val))"
                  />
                  <span class="model-toggle-chip__label">{{ item.label }}</span>
                </label>
              </div>
            </div>
          </div>
        </div>

        <!-- 第 4 组：显示偏好 -->
        <div class="settings-section" :class="{ 'is-open': activeGroups.includes('display') }">
          <div class="settings-section__header" @click="toggleGroup('display')">
            <span class="settings-section__title">显示偏好</span>
            <span class="settings-section__badge">5 项</span>
            <ElIcon :class="{ 'is-rotate': activeGroups.includes('display') }"
              ><ArrowDown
            /></ElIcon>
          </div>
          <div v-show="activeGroups.includes('display')" class="settings-section__body">
            <div class="drawer-guide">调整图表展示方式，不影响预测计算结果。</div>
            <ElForm label-position="top" @submit.prevent>
              <ElFormItem label="图表重心">
                <ElSelect v-model="store.chartFocus" class="w-full">
                  <ElOption label="总量趋势优先" value="total" />
                  <ElOption label="结构展开优先" value="structure" />
                </ElSelect>
              </ElFormItem>
              <ElFormItem label="指标口径">
                <ElSelect v-model="store.chartMetricMode" class="w-full">
                  <ElOption label="吨数" value="level" />
                  <ElOption label="份额" value="share" />
                </ElSelect>
              </ElFormItem>
              <div class="form-row--2">
                <ElFormItem label="预测带" class="form-item--switch">
                  <ElSwitch v-model="store.chartShowForecastBand" />
                </ElFormItem>
                <ElFormItem label="显示国别" class="form-item--switch">
                  <ElSwitch v-model="store.chartShowCountryShare" />
                </ElFormItem>
              </div>
              <ElFormItem label="回看月份">
                <ElSelect
                  v-model="store.selectedBackcastTargets"
                  class="w-full"
                  multiple
                  collapse-tags
                  collapse-tags-tooltip
                >
                  <ElOption
                    v-for="item in store.availableBackcastMonths"
                    :key="item"
                    :label="item"
                    :value="item"
                  />
                </ElSelect>
              </ElFormItem>
            </ElForm>
          </div>
        </div>

        <!-- 第 5 组：机器学习特征 -->
        <div class="settings-section" :class="{ 'is-open': activeGroups.includes('ml') }">
          <div class="settings-section__header" @click="toggleGroup('ml')">
            <span class="settings-section__title">机器学习特征</span>
            <span class="settings-section__badge">8 项</span>
            <ElIcon :class="{ 'is-rotate': activeGroups.includes('ml') }"><ArrowDown /></ElIcon>
          </div>
          <div v-show="activeGroups.includes('ml')" class="settings-section__body">
            <div class="feature-config-strip">
              <div class="feature-config-strip__label">特征配置摘要</div>
              <p>{{ featureConfigSummary }}</p>
            </div>
            <div class="training-plan-preview">
              <div class="training-plan-preview__header">
                <div>
                  <div class="training-plan-preview__title">训练特征计划预览</div>
                  <p class="training-plan-preview__desc">
                    直接预览当前设置下会保留哪些训练列、哪些列会被剔除，以及预计还能保住多少训练样本。
                  </p>
                </div>
              </div>
              <div class="training-plan-preview__stats">
                <div class="training-plan-preview__stat">
                  <span class="training-plan-preview__stat-label">保留特征</span>
                  <strong>{{ trainingFeatureRetainedCount }}</strong>
                </div>
                <div class="training-plan-preview__stat">
                  <span class="training-plan-preview__stat-label">自动剔除</span>
                  <strong>{{ trainingFeatureAutoDroppedCount }}</strong>
                </div>
                <div class="training-plan-preview__stat">
                  <span class="training-plan-preview__stat-label">当前未纳入</span>
                  <strong>{{ trainingFeatureManualExcludedCount }}</strong>
                </div>
              </div>
              <div class="training-plan-preview__sample">
                <span>预计保住训练样本</span>
                <strong>{{ trainingFeatureSampleMonthsLabel }}</strong>
                <span v-if="trainingFeatureSampleHint">{{ trainingFeatureSampleHint }}</span>
              </div>
              <div
                v-if="store.dataSourceMode === 'preset' && trainingFeatureAutoDroppedRows.length"
                class="training-plan-preview__group"
              >
                <div class="training-plan-preview__group-title">系统自动剔除列</div>
                <div class="training-plan-preview__drop-list">
                  <div
                    v-for="item in trainingFeatureAutoDroppedRows"
                    :key="`auto-${item.key}`"
                    class="training-plan-preview__drop-item"
                  >
                    <div class="training-plan-preview__drop-head">
                      <span class="training-plan-preview__drop-label">{{ item.label }}</span>
                      <span class="training-plan-preview__drop-key">{{ item.key }}</span>
                    </div>
                    <div class="training-plan-preview__drop-reason">{{ item.reason }}</div>
                  </div>
                </div>
              </div>
              <div
                v-if="trainingFeatureManualExcludedRows.length"
                class="training-plan-preview__group"
              >
                <div class="training-plan-preview__group-title">当前设置未纳入训练的列</div>
                <div class="training-plan-preview__drop-list">
                  <div
                    v-for="item in trainingFeatureManualExcludedRows"
                    :key="`manual-${item.key}`"
                    class="training-plan-preview__drop-item"
                  >
                    <div class="training-plan-preview__drop-head">
                      <span class="training-plan-preview__drop-label">{{ item.label }}</span>
                      <span class="training-plan-preview__drop-key">{{ item.key }}</span>
                    </div>
                    <div class="training-plan-preview__drop-reason">{{ item.reason }}</div>
                  </div>
                </div>
              </div>
              <div
                v-if="
                  store.dataSourceMode !== 'preset' &&
                  !trainingFeatureAutoDroppedRows.length &&
                  !trainingFeatureManualExcludedRows.length
                "
                class="drawer-help-text"
              >
                当前为 Excel
                自定义模式，已保留全部已识别特征列；样本估算会在训练时按上传数据重新计算。
              </div>
              <div
                v-else-if="
                  !trainingFeatureAutoDroppedRows.length &&
                  !trainingFeatureManualExcludedRows.length
                "
                class="drawer-help-text"
              >
                当前训练计划没有额外剔除列。
              </div>
            </div>
            <ElForm v-if="store.runtimeConfig" label-position="top" @submit.prevent>
              <div class="form-row--2">
                <ElFormItem label="日历特征" class="form-item--switch">
                  <ElSwitch v-model="store.runtimeConfig.feature_calendar_enabled" />
                </ElFormItem>
                <ElFormItem label="到港特征" class="form-item--switch">
                  <ElSwitch v-model="store.runtimeConfig.feature_include_arrive" />
                </ElFormItem>
              </div>
              <div class="form-row--2">
                <ElFormItem label="装船特征" class="form-item--switch">
                  <ElSwitch v-model="store.runtimeConfig.feature_include_shipment" />
                </ElFormItem>
                <ElFormItem label="价格特征" class="form-item--switch">
                  <ElSwitch v-model="store.runtimeConfig.feature_include_price" />
                </ElFormItem>
              </div>
              <div class="form-row--2">
                <ElFormItem label="残差修正" class="form-item--switch">
                  <ElSwitch v-model="store.runtimeConfig.residual_correction_enabled" />
                </ElFormItem>
              </div>
              <ElFormItem label="滞后阶数">
                <ElCheckboxGroup v-model="store.runtimeConfig.selected_feature_lags">
                  <ElCheckbox v-for="lag in featureLagOptions" :key="lag" :label="lag"
                    >lag {{ lag }}</ElCheckbox
                  >
                </ElCheckboxGroup>
              </ElFormItem>
              <ElFormItem label="滚动窗口">
                <ElCheckboxGroup v-model="store.runtimeConfig.feature_rolling_windows">
                  <ElCheckbox
                    v-for="window in featureRollingWindowOptions"
                    :key="window"
                    :label="window"
                  >
                    {{ window }} 期
                  </ElCheckbox>
                </ElCheckboxGroup>
              </ElFormItem>
              <ElFormItem label="集成上限">
                <ElInputNumber
                  v-model="store.runtimeConfig.ensemble_max_models"
                  :min="2"
                  :max="8"
                  class="w-full"
                />
              </ElFormItem>
            </ElForm>
          </div>
        </div>

        <!-- 第 6 组：季节分解 & 运行参数 -->
        <div class="settings-section" :class="{ 'is-open': activeGroups.includes('seasonal') }">
          <div class="settings-section__header" @click="toggleGroup('seasonal')">
            <span class="settings-section__title">季节分解 & 运行参数</span>
            <span class="settings-section__badge">13 项</span>
            <ElIcon :class="{ 'is-rotate': activeGroups.includes('seasonal') }"
              ><ArrowDown
            /></ElIcon>
          </div>
          <div v-show="activeGroups.includes('seasonal')" class="settings-section__body">
            <ElForm v-if="store.runtimeConfig" label-position="top" @submit.prevent>
              <!-- 子组 A：季节分解 -->
              <div class="settings-subgroup">
                <div class="settings-subgroup__title">季节分解</div>
                <div class="drawer-guide">影响结构 Tab 的分解视图</div>
                <div class="form-row--2">
                  <ElFormItem label="季节周期">
                    <ElInputNumber
                      v-model="store.seasonalPeriod"
                      :min="2"
                      :max="24"
                      controls-position="right"
                      class="w-full"
                    />
                  </ElFormItem>
                  <ElFormItem label="分解模型">
                    <ElSelect v-model="store.seasonalModel" class="w-full">
                      <ElOption
                        v-for="item in store.availableSeasonalModels"
                        :key="item.value"
                        :label="item.label"
                        :value="item.value"
                      />
                    </ElSelect>
                  </ElFormItem>
                </div>
              </div>

              <!-- 子组 B：建模参数 -->
              <div class="settings-subgroup">
                <div class="settings-subgroup__title">建模参数</div>
                <div class="form-row--2">
                  <ElFormItem label="最小样本">
                    <ElInputNumber
                      v-model="store.runtimeConfig.min_train_size"
                      :min="6"
                      :max="120"
                      class="w-full"
                    />
                  </ElFormItem>
                  <ElFormItem label="回测窗口">
                    <ElInputNumber
                      v-model="store.runtimeConfig.backtest_horizon"
                      :min="3"
                      :max="36"
                      class="w-full"
                    />
                  </ElFormItem>
                </div>
                <div class="form-row--2">
                  <ElFormItem label="均值窗口">
                    <ElInputNumber
                      v-model="store.runtimeConfig.rolling_mean_window"
                      :min="2"
                      :max="24"
                      class="w-full"
                    />
                  </ElFormItem>
                  <ElFormItem label="国别窗口">
                    <ElInputNumber
                      v-model="store.runtimeConfig.country_share_window"
                      :min="3"
                      :max="24"
                      class="w-full"
                    />
                  </ElFormItem>
                </div>
              </div>

              <!-- 子组 C：情景参数 -->
              <div class="settings-subgroup">
                <div class="settings-subgroup__title">情景参数</div>
                <div class="drawer-guide">控制预测区间的乐观/悲观幅度</div>
                <div class="form-row--2">
                  <ElFormItem label="区间比例">
                    <ElInputNumber
                      v-model="store.runtimeConfig.interval_min_ratio"
                      :min="0.01"
                      :max="0.5"
                      :step="0.01"
                      class="w-full"
                    />
                  </ElFormItem>
                  <ElFormItem label="乐观变动">
                    <ElInputNumber
                      v-model="store.runtimeConfig.scenario_optimistic_pct"
                      :min="0"
                      :max="1"
                      :step="0.01"
                      class="w-full"
                    />
                  </ElFormItem>
                </div>
                <div class="form-row--2">
                  <ElFormItem label="悲观变动">
                    <ElInputNumber
                      v-model="store.runtimeConfig.scenario_pessimistic_pct"
                      :min="-1"
                      :max="0"
                      :step="0.01"
                      class="w-full"
                    />
                  </ElFormItem>
                </div>
              </div>

              <!-- 子组 D：系统参数 -->
              <div class="settings-subgroup">
                <div class="settings-subgroup__title">系统参数</div>
                <div class="form-row--2">
                  <ElFormItem label="版本保留">
                    <ElInputNumber
                      v-model="store.runtimeConfig.version_retention_limit"
                      :min="1"
                      :max="200"
                      class="w-full"
                    />
                  </ElFormItem>
                  <ElFormItem label="列表条数">
                    <ElInputNumber
                      v-model="store.runtimeConfig.version_list_limit"
                      :min="1"
                      :max="50"
                      class="w-full"
                    />
                  </ElFormItem>
                </div>
                <div class="form-row--2">
                  <ElFormItem label="预览条数">
                    <ElInputNumber
                      v-model="store.runtimeConfig.bias_preview_limit"
                      :min="1"
                      :max="20"
                      class="w-full"
                    />
                  </ElFormItem>
                  <ElFormItem label="默认回看">
                    <ElInputNumber
                      v-model="store.runtimeConfig.default_backcast_count"
                      :min="1"
                      :max="12"
                      class="w-full"
                    />
                  </ElFormItem>
                </div>
              </div>
            </ElForm>
            <div v-else class="drawer-guide">运行参数加载中...</div>
          </div>
        </div>

        <!-- 第 7 组：MAPE 评估 -->
        <div class="settings-section" :class="{ 'is-open': activeGroups.includes('mape') }">
          <div class="settings-section__header" @click="toggleGroup('mape')">
            <span class="settings-section__title">MAPE 评估</span>
            <span class="settings-section__badge">4 项</span>
            <ElIcon :class="{ 'is-rotate': activeGroups.includes('mape') }"><ArrowDown /></ElIcon>
          </div>
          <div v-show="activeGroups.includes('mape')" class="settings-section__body">
            <div class="drawer-guide">配置衰减MAPE与分段时间窗，更精准地衡量近期预测能力。</div>
            <ElForm label-position="top" @submit.prevent>
              <ElFormItem label="启用衰减MAPE">
                <div class="form-item--with-desc">
                  <ElSwitch v-model="store.mapeDecayEnabled" />
                  <div class="drawer-help-text"
                    >启用后，近期的预测误差将获得更高权重，更准确反映当前预测能力</div
                  >
                </div>
              </ElFormItem>
              <ElFormItem v-if="store.mapeDecayEnabled" label="衰减强度">
                <ElSlider
                  v-model="store.mapeDecayRate"
                  :min="0.5"
                  :max="0.95"
                  :step="0.05"
                  :marks="decayMarks"
                  show-stops
                />
                <div class="drawer-help-text"
                  >控制近期误差的权重比例。轻度=近6期权重≈60%，中度=近3期权重≈60%，强衰减=近1期权重≈50%</div
                >
              </ElFormItem>
              <ElFormItem label="近期窗口">
                <ElCheckboxGroup v-model="store.mapeSegmentWindows">
                  <ElCheckbox :value="3">近3期</ElCheckbox>
                  <ElCheckbox :value="6">近6期</ElCheckbox>
                  <ElCheckbox :value="12">近12期</ElCheckbox>
                </ElCheckboxGroup>
                <div class="drawer-help-text">计算"近N期MAPE"时使用的窗口大小，可多选</div>
              </ElFormItem>
              <ElFormItem label="显示趋势信号">
                <div class="form-item--with-desc">
                  <ElSwitch v-model="store.mapeShowTrendSignal" />
                  <div class="drawer-help-text">对比近期与全期MAPE，显示改善↑/稳定→/恶化↓信号</div>
                </div>
              </ElFormItem>
            </ElForm>
          </div>
        </div>

        <!-- 第 8 组：分国预测 -->
        <div class="settings-section" :class="{ 'is-open': activeGroups.includes('country') }">
          <div class="settings-section__header" @click="toggleGroup('country')">
            <span class="settings-section__title">分国预测</span>
            <span class="settings-section__badge">可选</span>
            <ElIcon :class="{ 'is-rotate': activeGroups.includes('country') }"
              ><ArrowDown
            /></ElIcon>
          </div>
          <div v-show="activeGroups.includes('country')" class="settings-section__body">
            <CountryModelSelector />
          </div>
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="drawer-footer-actions">
        <ElButton @click="visible = false">关闭</ElButton>
        <ElButton type="primary" :loading="savingSettings" @click="saveSettingsOnly">
          保存设置
        </ElButton>
      </div>
    </div>
  </ElDrawer>
</template>

<script setup lang="ts">
  import { ref, computed, watch, onMounted } from 'vue'
  import { ArrowDown } from '@element-plus/icons-vue'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useMarketInsightModelStore } from '@/store/modules/market-insight'
  import type { InsightModelInfo } from '@/api/market/market-insight'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { useInsightComputed } from '../composables/useInsightComputed'
  import CountryModelSelector from './CountryModelSelector.vue'
  import FeatureColumnTreeSelect from './FeatureColumnTreeSelect.vue'
  import {
    saveMarketInsightRuntimeConfig,
    setMarketInsightTargetConfig,
    getMarketInsightAvailableColumns,
    getMarketInsightSourceConfig,
    uploadMarketInsightSource
  } from '@/api/market/market-insight'
  import { ElMessage } from '@/utils/element'
  import { useInsightActions, buildRuntimePayload } from '../composables/useInsightActions'
  import { useInsightCharts } from '../composables/useInsightCharts'

  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()
  const computedModule = useInsightComputed({
    buildMonthRangeFromList: () => [],
    calculateForecastHorizon: () => 1
  })
  const chartsModule = useInsightCharts(computedModule as any)
  const actionsModule = useInsightActions(chartsModule as any)

  const visible = defineModel<boolean>('visible', { required: true })

  // ── 面板打开时加载预设特征列 ─────────────────────────────
  watch(visible, (val) => {
    if (val && store.dataSourceMode === 'preset') {
      store.loadTrainingFeaturePlan(true)
    }
  })

  // ── 数据源选项 ────────────────────────────────────────
  const dataSourceOptions: Array<{ label: string; value: string }> = [
    { label: '🥩 牛肉进口预置', value: 'preset' },
    { label: '📁 Excel 自定义', value: 'custom' }
  ]

  /** 预置模式：目标列候选（保持原始固定选项） */
  const presetTargetOptions = [
    { value: 'total_import', label: '总进口量（当月值）' },
    { value: 'arrive_actual', label: '到港数量（当期合计）' },
    { value: 'arrive_forecast_current', label: '到港数量（当月预报合计）' },
    { value: 'arrive_forecast_next', label: '到港数量（下月预报合计）' },
    { value: 'arrive_forecast_phase_next', label: '到港数量（下期预报合计）' },
    { value: 'import_yoy', label: '进口数量（当月同比）' },
    { value: 'frozen_import_total', label: '冻牛肉进口量（合计当月值）' },
    { value: 'frozen_import_amount', label: '冻牛肉进口金额（合计当月值）' },
    { value: 'frozen_import_price', label: '冻牛肉进口均价（当月值）' },
    { value: 'shipment_actual_total', label: '装船数量（当期合计）' },
    { value: 'shipment_forecast_current_total', label: '装船数量（当月预报合计）' },
    { value: 'shipment_forecast_next_total', label: '装船数量（下月预报合计）' }
  ]

  // ── 模型目录相关 ──────────────────────────────────────────────
  const categoryLabels: Record<string, string> = {
    seasonal_baseline: '季节基线',
    moving_average: '移动平均',
    regression: '回归',
    feature_regression: '特征回归',
    residual_regression: '残差回归',
    autoregressive: '自回归',
    seasonal_trend: '季节趋势',
    arima: 'ARIMA 族',
    ensemble: '集成',
    general: '通用'
  }

  const modelCategoryEntries = computed(() => {
    const entries = Array.from(modelStore.modelCategories.entries())
    return entries as [string, InsightModelInfo[]][]
  })

  const currentModelInfo = computed(() => {
    const key = store.modelMode
    if (!key || key === '自动优选' || key === '系统推荐') return null
    return modelStore.models.find((m) => m.key === key) || null
  })

  const hasSchemaParams = computed(() => {
    const groups = modelStore.currentSchema?.schema.groups
    return groups && groups.length > 0 && groups.some((g) => g.fields.length > 0)
  })

  // ── 模型策略选择变化时，立即从缓存切换显示（无需等保存） ──────────
  // 之前：下拉变更只更新 store.modelMode，前端展示的模型仍是切换前的旧值，
  //       必须点「保存设置」才会触发 switchDisplayedModel。
  // 修复：watch + change 双重保险，覆盖 ElSelect 输入、chips 点击等所有写入路径。
  const onManualModelChange = (val: string | number | undefined) => {
    const key = val == null ? '' : String(val)
    if (!key || key === '自动优选' || key === '系统推荐') {
      // 切回自动/推荐模式 → 清空 model store 的 schema，避免参数面板残留旧模型的参数
      if (modelStore.selectedModel) {
        modelStore.selectedModel = ''
        modelStore.currentSchema = null
      }
      return
    }
    // 同步 modelStore.selectedModel，触发 watch → loadSchema，让「模型参数」面板随之刷新
    if (key !== modelStore.selectedModel) {
      modelStore.selectedModel = key
    }
    // 缓存里有该模型结果 → 立即切换显示
    if (store.modelDetailMap[key]) {
      store.switchDisplayedModel(key)
    } else {
      const meta = modelStore.models.find((m) => m.key === key)
      ElMessage.warning(`模型「${meta?.label || key}」暂无缓存结果，请先点击「训练模型」`)
    }
  }

  watch(
    () => store.modelMode,
    (newVal, oldVal) => {
      if (newVal === oldVal) return
      onManualModelChange(newVal)
    }
  )

  // ── 模型开关逻辑 ─────────────────────────────────────────────
  const modelCategoryEntries2 = computed(() => {
    const entries = Array.from(modelStore.modelCategories.entries())
    return entries as [string, InsightModelInfo[]][]
  })

  const enabledCount = computed(() => store.enabledModels.length)

  const allModelsEnabled = computed(() => {
    const allKeys = modelStore.models.map((m) => m.key)
    return allKeys.length > 0 && allKeys.every((k) => store.enabledModels.includes(k))
  })

  const isIndeterminate = computed(() => {
    const allKeys = modelStore.models.map((m) => m.key)
    const enabledCount = allKeys.filter((k) => store.enabledModels.includes(k)).length
    return enabledCount > 0 && enabledCount < allKeys.length
  })

  const toggleModel = (key: string, enabled: boolean) => {
    if (enabled) {
      if (!store.enabledModels.includes(key)) {
        store.enabledModels.push(key)
      }
    } else {
      store.enabledModels = store.enabledModels.filter((k) => k !== key)
    }
  }

  const toggleAllModels = (enabled: boolean) => {
    if (enabled) {
      store.enabledModels = modelStore.models.map((m) => m.key)
    } else {
      store.enabledModels = []
    }
  }

  // ── 设置面板折叠组（默认展开 预测参数 组）────────────────────────
  const activeGroups = ref<string[]>(['source', 'forecast'])

  // ── 衰减强度滑块刻度 ─────────────────────────────────────────
  const decayMarks: Record<number, string> = {
    0.5: '强衰减',
    0.7: '中度',
    0.85: '轻度',
    0.95: '微弱'
  }

  const toggleGroup = (name: string) => {
    const idx = activeGroups.value.indexOf(name)
    if (idx >= 0) {
      activeGroups.value.splice(idx, 1)
    } else {
      activeGroups.value.push(name)
    }
  }

  // ── 轻量初始化：仅 formatters + computed，不初始化 charts ──────
  const { buildMonthRangeFromList } = useInsightFormatters()
  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: () => 1
  })

  const { currentControls, featureConfigSummary, featureLagOptions, featureRollingWindowOptions } =
    computedResults

  const trainingFeatureAutoDroppedRows = computed(() => {
    return (store.trainingFeaturePlan?.dropped_columns || []).map((col) => {
      const reasonParts = [
        col.drop_reason,
        col.training_rule,
        typeof col.coverage_ratio === 'number'
          ? `覆盖率 ${(col.coverage_ratio * 100).toFixed(1)}%`
          : ''
      ].filter(Boolean)
      return {
        key: col.col_key,
        label: col.col_label,
        reason: reasonParts.join('；') || '未通过训练特征筛选规则'
      }
    })
  })

  const trainingFeatureManualExcludedRows = computed(() => {
    const availableFeatureColumns =
      store.dataSourceMode === 'preset'
        ? store.trainingFeaturePlan?.columns || []
        : store.availableColumns || []
    const selectedKeys = new Set(store.selectedFeatureColumns)
    return availableFeatureColumns
      .filter((col) => col.col_key !== store.targetCol && !selectedKeys.has(col.col_key))
      .map((col) => ({
        key: col.col_key,
        label: col.col_label,
        reason: '当前设置未勾选，不参与训练'
      }))
  })

  const trainingFeatureRetainedCount = computed(() => {
    return store.selectedFeatureColumns.filter((key) => key && key !== store.targetCol).length
  })

  const trainingFeatureAutoDroppedCount = computed(
    () => trainingFeatureAutoDroppedRows.value.length
  )
  const trainingFeatureManualExcludedCount = computed(
    () => trainingFeatureManualExcludedRows.value.length
  )
  const trainingFeatureSampleMonthsLabel = computed(() => {
    const sampleMonths = store.trainingFeaturePlan?.sample_months
    return typeof sampleMonths === 'number' && sampleMonths > 0
      ? `${sampleMonths} 期`
      : '待训练时计算'
  })
  const trainingFeatureSampleHint = computed(() => {
    const sampleMonths = store.trainingFeaturePlan?.sample_months
    const minTrainSize = store.runtimeConfig?.min_train_size
    if (typeof minTrainSize === 'number' && minTrainSize > 0) {
      if (typeof sampleMonths === 'number' && sampleMonths > 0) {
        return sampleMonths >= minTrainSize
          ? `高于最小训练样本 ${minTrainSize} 期`
          : `低于最小训练样本 ${minTrainSize} 期`
      }
      return `当前最小训练样本要求 ${minTrainSize} 期`
    }
    return ''
  })

  // ── 数据源配置 ────────────────────────────────────────────────
  const uploadingSource = ref(false)
  const uploadedFilename = ref('')

  /** 防止 loadSourceConfig 回写 dataSourceMode 时触发 watcher 重置已加载的值 */
  let _skipModeWatch = false

  const loadSourceConfig = async () => {
    const res = await getMarketInsightSourceConfig()
    if (res.data) {
      // 预置模式：校验后端返回的 target_col 是否在候选列表中，否则回退到默认 total_import
      const presetKeys = new Set(presetTargetOptions.map((o) => o.value))
      const rawTargetCol = res.data.target_col
      if (rawTargetCol && res.data.data_source_mode === 'preset' && !presetKeys.has(rawTargetCol)) {
        store.targetCol = 'total_import'
        store.targetLabel = '总进口量（当月值）'
      } else if (rawTargetCol) {
        store.targetCol = rawTargetCol
      }
      if (res.data.target_label) store.targetLabel = res.data.target_label
      if (res.data.uploaded_filename) uploadedFilename.value = res.data.uploaded_filename
      if (res.data.data_source_mode) {
        _skipModeWatch = true
        store.dataSourceMode = res.data.data_source_mode as 'preset' | 'custom'
      }
      if (res.data.selected_feature_columns?.length)
        store.selectedFeatureColumns = res.data.selected_feature_columns
    }
  }

  const loadAvailableColumns = async () => {
    if (store.dataSourceMode === 'preset') {
      await store.loadTrainingFeaturePlan(true)
      const trainingColumns = store.trainingFeaturePlan?.columns || []
      store.availableColumns = trainingColumns
      const validKeys = new Set(trainingColumns.map((c) => c.col_key))
      store.selectedFeatureColumns = store.selectedFeatureColumns.filter(
        (key) => validKeys.has(key) && key !== store.targetCol
      )
      if (store.selectedFeatureColumns.length === 0) {
        store.selectedFeatureColumns = trainingColumns
          .map((c) => c.col_key)
          .filter((k) => k !== store.targetCol)
      }
      return
    }
    const res = await getMarketInsightAvailableColumns()
    if (!res.data || res.data.length === 0) {
      // 无可用列：清空（自定义模式未上传时走到这里）
      if (store.dataSourceMode === 'custom') {
        store.availableColumns = []
        store.selectedFeatureColumns = []
      }
      return
    }
    store.availableColumns = res.data
    const validKeys = new Set(res.data.map((c) => c.col_key))
    store.selectedFeatureColumns = store.selectedFeatureColumns.filter(
      (key) => validKeys.has(key) && key !== store.targetCol
    )
    // 自定义模式：有数据时才同步
    store.selectedFeatureColumns = res.data
      .map((c) => c.col_key)
      .filter((k) => k !== store.targetCol)
    await store.loadFeatureColumnSchema(true)
  }

  onMounted(async () => {
    await Promise.all([
      loadSourceConfig(),
      loadAvailableColumns(),
      store.loadFeatureColumnSchema(true),
      store.loadTrainingFeaturePlan(true),
      modelStore.loadModels()
    ])
  })

  // 每次抽屉打开时重新从后端同步最新配置，避免保存后重新打开时显示旧值
  watch(visible, async (isOpen) => {
    if (isOpen) {
      await Promise.all([
        loadSourceConfig(),
        loadAvailableColumns(),
        store.loadFeatureColumnSchema(true),
        store.loadTrainingFeaturePlan(true)
      ])
    }
  })

  // ── 数据源模式切换自动处理 ──────────────────────────────────────
  watch(
    () => store.dataSourceMode,
    async (mode) => {
      // 由 loadSourceConfig 回写触发时跳过重置，避免覆盖后端返回的值
      if (_skipModeWatch) {
        _skipModeWatch = false
        return
      }
      if (mode === 'preset') {
        store.targetCol = 'total_import'
        store.targetLabel = '总进口量（当月值）'
        // 预置模式：清空自定义残留，加载预置列
        store.availableColumns = []
        store.featureColumnSchema = null
        store.selectedFeatureColumns = []
        store.trainingFeaturePlan = null
        await loadAvailableColumns()
        await store.loadFeatureColumnSchema(true)
      } else {
        // 自定义模式：清空预置模式的残留列和目标列
        store.availableColumns = []
        store.trainingFeaturePlan = null
        store.featureColumnSchema = null
        store.selectedFeatureColumns = []
        store.targetCol = ''
        store.targetLabel = ''
      }
    },
    { immediate: false }
  )

  const handleBeforeUpload = async (file: File) => {
    uploadingSource.value = true
    try {
      const res = await uploadMarketInsightSource(file)
      if (res.error) throw new Error(res.error)
      uploadedFilename.value = file.name
      ElMessage.success('Excel 上传成功，正在加载可选列…')
      await loadAvailableColumns()
      await store.loadFeatureColumnSchema(true)
    } catch (e) {
      ElMessage.error(e instanceof Error ? e.message : '上传失败')
    } finally {
      uploadingSource.value = false
    }
    return false
  }

  const onTargetColChange = (colKey: string) => {
    const found = store.availableColumns.find((c) => c.col_key === colKey)
    if (found) {
      store.targetLabel = found.col_label
    } else {
      const preset = presetTargetOptions.find((item) => item.value === colKey)
      if (preset) store.targetLabel = preset.label
    }
    store.selectedFeatureColumns = store.selectedFeatureColumns.filter((key) => key !== colKey)
  }

  const saveTargetConfig = async () => {
    store.savingTargetConfig = true
    try {
      const res = await setMarketInsightTargetConfig(
        store.targetCol,
        store.targetLabel,
        store.dataSourceMode,
        store.selectedFeatureColumns
      )
      if (res.error) throw new Error(res.error)
      ElMessage.success('数据源配置已保存，正在刷新分析结果…')
      visible.value = false
      setTimeout(() => emit('saved'), 320)
    } catch (e) {
      ElMessage.error(e instanceof Error ? e.message : '保存失败')
    } finally {
      store.savingTargetConfig = false
    }
  }

  // ── 保存设置（不触发训练）─────────────────────────────────────
  const savingSettings = ref(false)

  const saveSettingsOnly = async () => {
    savingSettings.value = true
    try {
      // 1. 保存运行时配置到后端（模型参数、MAPE 参数等）
      const payload = buildRuntimePayload(true)
      const result = await saveMarketInsightRuntimeConfig(payload)
      if (result.error) throw new Error(result.error)
      store.runtimeConfig = payload

      // 2. 保存数据源/目标列配置（如果数据源模式有变化）
      if (store.targetCol) {
        await setMarketInsightTargetConfig(
          store.targetCol,
          store.targetLabel,
          store.dataSourceMode,
          store.selectedFeatureColumns
        )
      }

      // 3. 如果当前是手动指定模型 → 尝试从缓存切换展示
      const manualModel =
        store.modelMode && store.modelMode !== '自动优选' && store.modelMode !== '系统推荐'
          ? store.modelMode
          : null
      if (manualModel) {
        if (store.modelDetailMap[manualModel]) {
          store.switchDisplayedModel(manualModel)
        } else {
          ElMessage.warning('该模型暂无缓存结果，请先点击「训练模型」')
        }
      }

      ElMessage.success('设置已保存（下次打开页面仍生效）')
      visible.value = false
      // 修复：原代码只保存配置但不触发数据刷新，导致用户改了 forecastHorizon (1→3)
      //      后图表还停留在 1 期预测。现在发出 'saved'，父组件 onSettingsSaved 会
      //      调用 loadPageData() → 重新拉 /report 用新参数。
      emit('saved')
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '保存设置失败')
    } finally {
      savingSettings.value = false
    }
  }

  // ── 事件声明 ──────────────────────────────────────────────────
  const emit = defineEmits<{
    saved: []
  }>()
</script>

<style lang="scss" scoped>
  /* ── 分区折叠面板 ────────────────────────────────────────────── */
  .settings-section {
    margin-bottom: 12px;
    overflow: hidden;
    border: 1px solid var(--el-border-color); /* Fallback: for Chrome<111, Firefox<113 */
    border: 1px solid color-mix(in srgb, var(--el-border-color) 48%, transparent);
    border-radius: 14px;

    &__header {
      display: flex;
      gap: 8px;
      align-items: center;
      height: 40px;
      padding: 0 16px;
      font-size: 13px;
      font-weight: 500;
      color: var(--insight-text-main);
      cursor: pointer;
      user-select: none;
      background: var(--el-fill-color-light); /* Fallback */
      background: color-mix(in srgb, var(--el-fill-color-light) 60%, transparent);
      transition: background 0.15s ease;

      &:hover {
        background: var(--el-fill-color); /* Fallback */
        background: color-mix(in srgb, var(--el-fill-color-light) 80%, transparent);
      }
    }

    &__title {
      flex: 1;
      padding-left: 8px;
    }

    &__badge {
      flex-shrink: 0;
      padding: 1px 8px;
      font-size: 11px;
      font-weight: 400;
      line-height: 1.6;
      color: var(--el-text-color-secondary);
      background: var(--el-fill-color); /* Fallback */
      background: color-mix(in srgb, var(--el-fill-color) 80%, transparent);
      border-radius: 10px;
    }

    &__body {
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding: 12px 16px 16px;

      // 统一表单间距
      :deep(.el-form) {
        margin-bottom: 0;
      }

      :deep(.el-form-item) {
        margin-bottom: 12px;
      }

      :deep(.el-form-item:last-child),
      :deep(.el-form .el-form-item:last-of-type) {
        margin-bottom: 0;
      }
    }

    .el-icon {
      flex-shrink: 0;
      transition: transform 0.2s ease;

      &.is-rotate {
        transform: rotate(180deg);
      }
    }
  }

  /* ── 子分组（轻量级，替代 ElDivider）─────────────────────────── */
  .settings-subgroup {
    padding-top: 12px;
    margin-top: 8px;
    border-top: 1px dashed var(--el-border-color); /* Fallback */
    border-top: 1px dashed color-mix(in srgb, var(--el-border-color) 50%, transparent);

    &:first-child {
      padding-top: 0;
      margin-top: 0;
      border-top: none;
    }

    &__title {
      padding-left: 8px;
      margin-bottom: 4px;
      font-size: 12px;
      font-weight: 500;
      line-height: 1.4;
      color: var(--el-text-color-primary);
      border-left: 3px solid var(--el-color-primary-light-5);
    }
  }

  /* ── 两列并排布局 ────────────────────────────────────────────── */
  .form-row--2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;

    :deep(.el-form-item) {
      display: flex;
      flex-direction: row !important;
      align-items: center;
      margin-bottom: 0;

      .el-form-item__label {
        float: none !important;
        width: auto !important;
        padding-right: 8px;
        line-height: 32px;
        text-align: left;
        white-space: nowrap;
      }

      .el-form-item__content {
        flex: 1;
        min-width: 0;
        margin-left: auto !important;
      }
    }
  }

  /* ── Switch 表单项右对齐 ────────────────────────────────────── */
  .form-item--switch :deep(.el-form-item__content) {
    justify-content: flex-end;
  }

  /* ── 数据源保存行 ────────────────────────────────────────────── */
  .source-save-row {
    display: flex;
    justify-content: flex-end;
    padding-top: 12px;
    margin-top: 4px;
    border-top: 1px solid var(--el-border-color); /* Fallback */
    border-top: 1px solid color-mix(in srgb, var(--el-border-color) 30%, transparent);
  }

  /* ── 列样本提示 ──────────────────────────────────────────────── */
  .col-sample {
    margin-left: 8px;
    font-size: 11px;
    color: var(--el-text-color-secondary);
    opacity: 0.8;
  }

  /* ── 模型策略选择器 ──────────────────────────────────────────── */
  .model-strategy-picker {
    display: flex;
    flex-direction: column;
    gap: 10px;
    width: 100%;
  }

  .model-strategy-quick {
    display: flex;
    gap: 8px;
  }

  .strategy-chip {
    flex: 1;
    padding: 6px 12px;
    font-size: 13px;
    color: var(--el-text-color-regular);
    text-align: center;
    cursor: pointer;
    background: var(--el-fill-color-light);
    border: 1px solid var(--el-border-color);
    border-radius: 8px;
    transition: all 0.15s ease;

    &:hover {
      color: var(--el-color-primary);
      border-color: var(--el-color-primary-light-3);
    }

    &.active {
      font-weight: 500;
      color: var(--el-color-primary);
      background: var(--el-color-primary-light-9);
      border-color: var(--el-color-primary);
    }
  }

  .model-tag-hint {
    margin-left: 6px;
    font-size: 11px;
    color: var(--el-text-color-secondary);
    opacity: 0.7;
  }

  /* ── 模型信息卡片（不含参数）─────────────────────────────────── */
  .model-info-card {
    padding: 10px 12px;
    background: var(--el-fill-color-lighter); /* Fallback */
    background: color-mix(in srgb, var(--el-fill-color-lighter) 60%, transparent);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 10px;

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 4px;
    }

    &__name {
      font-size: 13px;
      font-weight: 500;
      color: var(--el-text-color-primary);
    }

    &__category {
      padding: 1px 8px;
      font-size: 11px;
      color: var(--el-text-color-secondary);
      background: var(--el-fill-color);
      border-radius: 4px;
    }

    &__desc {
      margin: 4px 0 8px;
      font-size: 12px;
      line-height: 1.5;
      color: var(--el-text-color-regular);
    }

    &__tags {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
    }
  }

  .model-tag {
    padding: 1px 6px;
    font-size: 11px;
    color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
    border-radius: 4px;
  }

  /* ── 模型参数面板（独立区域）─────────────────────────────────── */
  .model-params-panel {
    padding: 12px;
    margin-top: 8px;
    background: var(--el-fill-color-blank, #0000); /* Fallback */
    background: color-mix(in srgb, var(--el-fill-color-blank) 60%, var(--el-fill-color-lighter));
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 10px;

    &__title {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-bottom: 8px;
      font-size: 12px;
      font-weight: 500;
      line-height: 1.4;
      color: var(--el-text-color-primary);
    }

    &__accent {
      flex-shrink: 0;
      width: 3px;
      height: 14px;
      background: var(--el-color-primary);
      border-radius: 2px;
    }
  }

  /* ── 数据源切换器 ────────────────────────────────────────────── */
  .datasource-switch {
    margin-bottom: 12px;
  }

  /* ── 开关+说明行 ────────────────────────────────────────────── */
  .form-item--with-desc {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .training-plan-preview {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 12px;
    margin-bottom: 4px;
    background: var(--el-fill-color-lighter); /* Fallback */
    background: color-mix(in srgb, var(--el-fill-color-lighter) 70%, transparent);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 10px;

    &__title {
      font-size: 13px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    &__desc {
      margin: 4px 0 0;
      font-size: 12px;
      line-height: 1.5;
      color: var(--el-text-color-secondary);
    }

    &__stats {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
    }

    &__stat {
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding: 10px;
      background: var(--el-bg-color);
      border-radius: 8px;

      strong {
        font-size: 18px;
        line-height: 1.1;
        color: var(--el-text-color-primary);
      }
    }

    &__stat-label {
      font-size: 11px;
      color: var(--el-text-color-secondary);
    }

    &__sample {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      font-size: 12px;
      color: var(--el-text-color-regular);

      strong {
        font-size: 16px;
        color: var(--el-color-primary);
      }
    }

    &__group {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }

    &__group-title {
      font-size: 12px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    &__drop-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
      max-height: 240px;
      overflow: auto;
    }

    &__drop-item {
      padding: 10px;
      background: var(--el-bg-color);
      border: 1px solid var(--el-border-color-lighter);
      border-radius: 8px;
    }

    &__drop-head {
      display: flex;
      gap: 8px;
      align-items: flex-start;
      justify-content: space-between;
      margin-bottom: 4px;
    }

    &__drop-label {
      font-size: 12px;
      font-weight: 500;
      color: var(--el-text-color-primary);
    }

    &__drop-key {
      max-width: 50%;
      font-size: 11px;
      color: var(--el-text-color-secondary);
      text-align: right;
      word-break: break-all;
    }

    &__drop-reason {
      font-size: 12px;
      line-height: 1.5;
      color: var(--el-text-color-regular);
    }
  }

  /* ── 模型开关：紧凑 chips 布局 ──────────────────────────────── */
  .model-toggle-toolbar {
    display: flex;
    gap: 8px;
    align-items: center;
    padding-bottom: 10px;
    margin-bottom: 12px;
    border-bottom: 1px solid var(--el-border-color-lighter);

    &__hint {
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
  }

  .model-toggle-category {
    margin-bottom: 14px;

    &:last-child {
      margin-bottom: 0;
    }

    &__head {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-bottom: 8px;
    }

    &__label {
      font-size: 12px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }

    &__count {
      font-size: 11px;
      color: var(--el-text-color-placeholder);
    }

    &__grid {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
  }

  .model-toggle-chip {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    padding: 4px 10px;
    cursor: pointer;
    background: var(--el-fill-color-blank);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;
    transition:
      border-color 0.15s,
      background 0.15s;

    &:hover {
      border-color: var(--el-color-primary-light-3);
    }

    &.is-on {
      background: var(--el-color-primary-light-9);
      border-color: var(--el-color-primary);
    }

    :deep(.el-checkbox) {
      height: auto;
      margin-right: 0;
    }

    :deep(.el-checkbox__label) {
      display: none;
    }

    :deep(.el-checkbox__inner) {
      width: 14px;
      height: 14px;
    }

    &__label {
      font-size: 12px;
      color: var(--el-text-color-regular);
      white-space: nowrap;
    }
  }
</style>
