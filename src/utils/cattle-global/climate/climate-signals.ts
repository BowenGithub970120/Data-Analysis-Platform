/**
 * climate-signals.ts — 气候信号诊断模块聚合入口（兼容层）。
 *
 * 历史背景：本文件曾是一个 1063 行的单体，超出前端架构门禁的单文件 1000 行上限。
 * 2026-09-24 按气候指数主题拆分为 6 个模块：
 *   enso / iod-pdoamo / mjo / analog / superposition / judgment
 *
 * 拆分依据：先 strip 注释再统计符号间调用，得到真实依赖图（未 strip 会因「下一段
 * 标题注释里写着下一个函数名」而得到每个函数都调用下一个的假图）。真实依赖是
 * **单向无环**的：
 *   analog       → enso / iod-pdoamo / mjo   （调用四个指数诊断做特征匹配）
 *   superposition→ iod-pdoamo                （仅用 IodDiagnosis 类型）
 *   judgment     → iod-pdoamo                （仅用 IodDiagnosis / PdoAmoDiagnosis 类型）
 * 其余模块彼此零依赖，因此不存在循环 import。
 *
 * 这里只做再导出，**对外 API 完全不变**——下游文件无需改动即可继续
 * `import { xxx } from './climate-signals'`。
 *
 * @see ./climate-signals/ — 拆分后的 6 个模块
 * @see ./climate-base.ts — 气候数据基础聚合
 */

export * from './climate-signals/enso'
export * from './climate-signals/iod-pdoamo'
export * from './climate-signals/mjo'
export * from './climate-signals/analog'
export * from './climate-signals/superposition'
export * from './climate-signals/judgment'
