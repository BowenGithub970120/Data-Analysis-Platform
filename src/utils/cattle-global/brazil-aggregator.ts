/**
 * 巴西专属聚合入口（兼容层）。
 *
 * 历史背景：本文件曾是一个 1527 行的单体、且只有 aggregateBrazilData 一个导出，
 * 超出前端架构门禁的单文件 1000 行上限。
 *
 * 2026-09-24 拆分：原文件内部本来就用 `// ── N. 阶段名 ──` 注释把 aggregateBrazilData
 * 这条 618 行的长流水线分成了 1/2/3/3.5/4/5/5b/5c/6/7/7a/8/9/10 十几个阶段，
 * 因此**直接按原注释的阶段边界**把它们抽成 ./brazil-aggregator/pipeline-stages.ts
 * 里的具名函数（buildFaoPrices / buildComtrade / buildIbgeSlaughter /
 * buildIpeaSlaughter / buildCepea / buildB3Futures / loadSecex …），
 * 而不是生造 part1/part2 之类的无意义分层。计算逻辑逐行原样搬运，未做改写。
 *
 * 支撑模块（dicts / helpers / slaughter / b3 / secex）对应原文件顶部那些
 * 已经是独立函数的符号，依赖图为单向无环：
 *   main → pipeline-stages → {dicts, helpers, slaughter, b3, secex}
 *
 * 这里**只再导出 aggregateBrazilData**，与拆分前完全一致（原文件除此以外没有
 * 任何导出），下游 `import { aggregateBrazilData } from './brazil-aggregator'`
 * 无需改动。
 *
 * @see ./brazil-aggregator/ — 拆分后的 7 个模块
 */

export { aggregateBrazilData } from './brazil-aggregator/main'
