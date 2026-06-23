/**
 * Market Sktime Repository — 时序预测领域数据访问层
 * 封装 @/api/market/market-sktime 调用，解耦 Store 与 API 直连
 *
 * 仅封装 Store 实际使用的 API 方法，不暴露未使用的接口
 */
import {
  exportMarketSktimeResultArtifact,
  fetchMarketSeries,
  fetchProjectSeries,
  getMarketSktimeBiasReviews,
  getMarketSktimeHealth,
  getMarketSktimeImpulseScenarios,
  getMarketSktimeModelSchema,
  getMarketSktimeModels,
  getMarketSktimeOverview,
  getMarketSktimeResultVersions,
  getMarketSktimeTask,
  getMarketSktimeTemplates,
  impulseMarketSktime,
  predictMarketSktime,
  preprocessMarketSktime,
  previewProjectSeries,
  saveMarketSktimeImpulseScenario,
  saveMarketSktimeTemplate,
  submitMarketSktimeAnalyzeTask,
  testProjectSeriesSource,
  trainMarketSktime,
  type SktimeExogenousRow,
  updateMarketSktimeBiasReview,
  updateMarketSktimeResultVersion,
  visualizeMarketSktime
} from '@/api/market/market-sktime'

export class MarketSktimeRepository {
  // ── Model Store ─────────────────────────────────────────────────────────
  async getModels() {
    return getMarketSktimeModels()
  }
  async getOverview() {
    return getMarketSktimeOverview()
  }
  async getHealth() {
    return getMarketSktimeHealth()
  }
  async getModelSchema(modelKey: string) {
    return getMarketSktimeModelSchema(modelKey)
  }

  // ── Template Store ──────────────────────────────────────────────────────
  async getTemplates() {
    return getMarketSktimeTemplates()
  }
  async getImpulseScenarios() {
    return getMarketSktimeImpulseScenarios()
  }
  async saveTemplate(params: Parameters<typeof saveMarketSktimeTemplate>[0]) {
    return saveMarketSktimeTemplate(params)
  }
  async saveImpulseScenario(params: Parameters<typeof saveMarketSktimeImpulseScenario>[0]) {
    return saveMarketSktimeImpulseScenario(params)
  }
  async loadMarketSeries(params: Parameters<typeof fetchMarketSeries>[0]) {
    return fetchMarketSeries(params)
  }
  async loadProjectSeries(params: Parameters<typeof fetchProjectSeries>[0]) {
    return fetchProjectSeries(params)
  }

  // ── Execution Store ─────────────────────────────────────────────────────
  async previewProject(params: Parameters<typeof previewProjectSeries>[0]) {
    return previewProjectSeries(params)
  }
  async testProjectSource(params: Parameters<typeof testProjectSeriesSource>[0]) {
    return testProjectSeriesSource(params)
  }
  async preprocess(params: Parameters<typeof preprocessMarketSktime>[0]) {
    return preprocessMarketSktime(params)
  }
  async train(params: Parameters<typeof trainMarketSktime>[0]) {
    return trainMarketSktime(params)
  }
  async predict(modelId: string, horizon: number, exogenous?: SktimeExogenousRow[]) {
    return predictMarketSktime(modelId, horizon, exogenous)
  }
  async visualize(predictionId: string) {
    return visualizeMarketSktime(predictionId)
  }
  async impulse(params: Parameters<typeof impulseMarketSktime>[0]) {
    return impulseMarketSktime(params)
  }
  async submitAnalyzeTask(params: Parameters<typeof submitMarketSktimeAnalyzeTask>[0]) {
    return submitMarketSktimeAnalyzeTask(params)
  }
  async getTask(taskId: string) {
    return getMarketSktimeTask(taskId)
  }
  async getResultVersions(resultId: string) {
    return getMarketSktimeResultVersions(resultId)
  }
  async updateResultVersion(
    resultId: string,
    versionId: string,
    payload: Parameters<typeof updateMarketSktimeResultVersion>[2]
  ) {
    return updateMarketSktimeResultVersion(resultId, versionId, payload)
  }
  async getBiasReviews(resultId: string) {
    return getMarketSktimeBiasReviews(resultId)
  }
  async updateBiasReview(
    reviewId: string,
    payload: Parameters<typeof updateMarketSktimeBiasReview>[1]
  ) {
    return updateMarketSktimeBiasReview(reviewId, payload)
  }
  async exportArtifact(
    resultId: string,
    artifactKey: Parameters<typeof exportMarketSktimeResultArtifact>[1]
  ) {
    return exportMarketSktimeResultArtifact(resultId, artifactKey)
  }
}

let _instance: MarketSktimeRepository | null = null
export const useMarketSktimeRepository = () => {
  if (!_instance) _instance = new MarketSktimeRepository()
  return _instance
}
