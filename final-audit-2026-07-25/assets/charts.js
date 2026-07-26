(function() {
  var style = getComputedStyle(document.documentElement);
  var bg = style.getPropertyValue('--bg').trim();
  var bg2 = style.getPropertyValue('--bg2').trim();
  var bg3 = style.getPropertyValue('--bg3').trim();
  var ink = style.getPropertyValue('--ink').trim();
  var inkStrong = style.getPropertyValue('--ink-strong').trim();
  var muted = style.getPropertyValue('--muted').trim();
  var rule = style.getPropertyValue('--rule').trim();
  var accent = style.getPropertyValue('--accent').trim();
  var accent2 = style.getPropertyValue('--accent2').trim();
  var p0 = style.getPropertyValue('--p0').trim();
  var p1 = style.getPropertyValue('--p1').trim();
  var p2 = style.getPropertyValue('--p2').trim();

  // ── Chart 1: 10 个收尾维度问题分布（堆叠柱状图） ──
  var chart1 = echarts.init(document.getElementById('chart-distribution'), null, { renderer: 'svg' });
  chart1.setOption({
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: bg2,
      borderColor: rule,
      textStyle: { color: ink, fontSize: 12 }
    },
    legend: {
      data: ['P0 阻断性', 'P1 应修复', 'P2 建议优化'],
      top: 0,
      textStyle: { color: muted, fontSize: 11 },
      itemWidth: 12,
      itemHeight: 12
    },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '40px', containLabel: true },
    xAxis: {
      type: 'category',
      data: ['i18n', 'a11y', 'API限流', 'HTTP安全头', '数据库索引', '代码复杂度', '内存管理', '性能基准', '配置一致性', '数据迁移'],
      axisLabel: { color: muted, fontSize: 9, interval: 0, rotate: 35 },
      axisLine: { lineStyle: { color: rule } }
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: muted, fontSize: 11 },
      splitLine: { lineStyle: { color: rule, type: 'dashed' } }
    },
    series: [
      { name: 'P0 阻断性', type: 'bar', stack: 'total', barWidth: '50%', data: [1, 0, 0, 0, 0, 0, 0, 1, 4, 2], itemStyle: { color: p0 }, emphasis: { focus: 'series' } },
      { name: 'P1 应修复', type: 'bar', stack: 'total', data: [3, 3, 3, 1, 2, 3, 3, 2, 3, 2], itemStyle: { color: p1 }, emphasis: { focus: 'series' } },
      { name: 'P2 建议优化', type: 'bar', stack: 'total', data: [2, 2, 2, 4, 4, 3, 3, 2, 2, 3], itemStyle: { color: p2 }, emphasis: { focus: 'series' } }
    ]
  });

  // ── Chart 2: 10 维度雷达评分 ──
  var chart2 = echarts.init(document.getElementById('chart-radar'), null, { renderer: 'svg' });
  chart2.setOption({
    tooltip: {
      backgroundColor: bg2,
      borderColor: rule,
      textStyle: { color: ink, fontSize: 12 }
    },
    radar: {
      indicator: [
        { name: 'i18n国际化', max: 10 },
        { name: '无障碍访问', max: 10 },
        { name: 'API限流', max: 10 },
        { name: 'HTTP安全头', max: 10 },
        { name: '数据库索引', max: 10 },
        { name: '代码复杂度', max: 10 },
        { name: '内存管理', max: 10 },
        { name: '性能基准', max: 10 },
        { name: '配置一致性', max: 10 },
        { name: '数据迁移', max: 10 }
      ],
      center: ['50%', '55%'],
      radius: '68%',
      axisName: { color: inkStrong, fontSize: 11 },
      splitLine: { lineStyle: { color: rule } },
      splitArea: { areaStyle: { color: [bg, bg2] } },
      axisLine: { lineStyle: { color: rule } }
    },
    series: [{
      type: 'radar',
      data: [{
        value: [1, 3, 7, 8, 6, 5, 5, 4, 2, 3],
        name: '当前评分',
        areaStyle: { color: 'rgba(56,189,248,0.15)' },
        lineStyle: { color: accent, width: 2 },
        itemStyle: { color: accent },
        symbolSize: 6
      }]
    }]
  });

  // ── Chart 3: 各阶段问题数与预估工作量 ──
  var chart3 = echarts.init(document.getElementById('chart-phases'), null, { renderer: 'svg' });
  chart3.setOption({
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: bg2,
      borderColor: rule,
      textStyle: { color: ink, fontSize: 12 }
    },
    legend: {
      data: ['问题数', '预估周数'],
      top: 0,
      textStyle: { color: muted, fontSize: 11 },
      itemWidth: 12,
      itemHeight: 12
    },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '40px', containLabel: true },
    xAxis: {
      type: 'category',
      data: ['阶段1: 紧急修复(P0)', '阶段2: 系统性修复(P1)', '阶段3: 渐进优化(P2)'],
      axisLabel: { color: muted, fontSize: 10, interval: 0, rotate: 15 },
      axisLine: { lineStyle: { color: rule } }
    },
    yAxis: [
      { type: 'value', name: '问题数', nameTextStyle: { color: muted, fontSize: 10 }, axisLabel: { color: muted, fontSize: 11 }, splitLine: { lineStyle: { color: rule, type: 'dashed' } } },
      { type: 'value', name: '预估周数', nameTextStyle: { color: muted, fontSize: 10 }, axisLabel: { color: muted, fontSize: 11 }, splitLine: { show: false } }
    ],
    series: [
      { name: '问题数', type: 'bar', barWidth: '35%', data: [8, 28, 28], itemStyle: { color: accent, borderRadius: [4, 4, 0, 0] }, label: { show: true, position: 'top', color: inkStrong, fontSize: 12, fontWeight: 'bold' } },
      { name: '预估周数', type: 'line', yAxisIndex: 1, data: [1.5, 4.5, 0], itemStyle: { color: accent2 }, lineStyle: { width: 2, type: 'dashed' }, symbol: 'circle', symbolSize: 8, label: { show: true, position: 'top', color: accent2, fontSize: 11, formatter: function(p) { return p.value > 0 ? p.value + 'w' : '持续'; } } }
    ]
  });

  // ── Chart 4: 4 轮审查发现分布 ──
  var chart4 = echarts.init(document.getElementById('chart-rounds'), null, { renderer: 'svg' });
  chart4.setOption({
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: bg2,
      borderColor: rule,
      textStyle: { color: ink, fontSize: 12 }
    },
    legend: {
      data: ['P0', 'P1', 'P2', '其他'],
      top: 0,
      textStyle: { color: muted, fontSize: 11 },
      itemWidth: 12,
      itemHeight: 12
    },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '40px', containLabel: true },
    xAxis: {
      type: 'category',
      data: ['第1轮\n架构/冗余/死代码', '第2轮\n冗余重复专项', '第3轮\n12维度全审', '第4轮\n8扩展维度', '第5轮\n10收尾维度'],
      axisLabel: { color: muted, fontSize: 9, interval: 0 },
      axisLine: { lineStyle: { color: rule } }
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: muted, fontSize: 11 },
      splitLine: { lineStyle: { color: rule, type: 'dashed' } }
    },
    series: [
      { name: 'P0', type: 'bar', stack: 'total', barWidth: '45%', data: [0, 2, 12, 6, 8], itemStyle: { color: p0 }, emphasis: { focus: 'series' } },
      { name: 'P1', type: 'bar', stack: 'total', data: [0, 33, 46, 20, 28], itemStyle: { color: p1 }, emphasis: { focus: 'series' } },
      { name: 'P2', type: 'bar', stack: 'total', data: [0, 22, 48, 15, 28], itemStyle: { color: p2 }, emphasis: { focus: 'series' } },
      { name: '其他', type: 'bar', stack: 'total', data: [137, 0, 0, 0, 0], itemStyle: { color: muted }, emphasis: { focus: 'series' } }
    ]
  });

  // 响应式
  window.addEventListener('resize', function() {
    chart1.resize();
    chart2.resize();
    chart3.resize();
    chart4.resize();
  });
})();
