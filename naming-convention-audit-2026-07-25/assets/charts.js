(function () {
  var style = getComputedStyle(document.documentElement);
  var accent = style.getPropertyValue('--accent').trim();
  var accent2 = style.getPropertyValue('--accent2').trim();
  var ink = style.getPropertyValue('--ink').trim();
  var muted = style.getPropertyValue('--muted').trim();
  var rule = style.getPropertyValue('--rule').trim();
  var bg2 = style.getPropertyValue('--bg2').trim();
  var highColor = style.getPropertyValue('--high').trim();
  var medColor = style.getPropertyValue('--med').trim();
  var lowColor = style.getPropertyValue('--low').trim();

  // --- Chart 1: 三大模块合规率对比 ---
  var chart1 = echarts.init(document.getElementById('chart-compliance'), null, { renderer: 'svg' });
  chart1.setOption({
    animation: false,
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, appendToBody: true, formatter: function (p) { return p[0].name + '<br/>合规率: ' + p[0].value + '%'; } },
    grid: { left: '3%', right: '8%', top: '15%', bottom: '8%', containLabel: true },
    xAxis: { type: 'value', max: 100, axisLabel: { color: muted, formatter: '{value}%' }, splitLine: { lineStyle: { color: rule } }, axisLine: { show: false } },
    yAxis: { type: 'category', data: ['脚本/配置/文档', '前端 Vue/TS', '后端 Python'], axisLabel: { color: ink, fontSize: 13, fontWeight: 600 }, axisLine: { lineStyle: { color: rule } }, axisTick: { show: false } },
    series: [{
      type: 'bar',
      data: [
        { value: 50, itemStyle: { color: medColor } },
        { value: 90, itemStyle: { color: accent } },
        { value: 99.2, itemStyle: { color: lowColor } }
      ],
      barWidth: '45%',
      label: { show: true, position: 'right', formatter: '{c}%', color: ink, fontWeight: 600 },
      itemStyle: { borderRadius: [0, 4, 4, 0] }
    }]
  });
  window.addEventListener('resize', function () { chart1.resize(); });

  // --- Chart 2: 违规类型分布 ---
  var chart2 = echarts.init(document.getElementById('chart-violation-types'), null, { renderer: 'svg' });
  chart2.setOption({
    animation: false,
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, appendToBody: true },
    grid: { left: '3%', right: '12%', top: '8%', bottom: '5%', containLabel: true },
    xAxis: { type: 'value', axisLabel: { color: muted }, splitLine: { lineStyle: { color: rule } }, axisLine: { show: false } },
    yAxis: {
      type: 'category',
      data: ['调试/临时文件残留', '命名分隔符不统一', '大小写风格不统一', '中英文混用文件名', '文档日期格式不统一', 'camelCase与kebab混用', '版本号/重复文件', 'Vue组件命名混用', '缩写/单复数不一致', 'PascalCase .ts文件', '拼写错误', '其他可疑命名'],
      axisLabel: { color: ink, fontSize: 12 }, axisLine: { lineStyle: { color: rule } }, axisTick: { show: false },
      inverse: true
    },
    series: [{
      type: 'bar',
      data: [50, 43, 33, 29, 13, 28, 12, 8, 11, 7, 2, 10],
      barWidth: '55%',
      itemStyle: { color: accent, borderRadius: [0, 4, 4, 0] },
      label: { show: true, position: 'right', color: ink, fontWeight: 600 }
    }]
  });
  window.addEventListener('resize', function () { chart2.resize(); });

  // --- Chart 3: 严重程度分布 ---
  var chart3 = echarts.init(document.getElementById('chart-severity'), null, { renderer: 'svg' });
  chart3.setOption({
    animation: false,
    tooltip: { trigger: 'item', appendToBody: true, formatter: '{b}: {c} 项 ({d}%)' },
    legend: { bottom: '2%', textStyle: { color: muted, fontSize: 13 }, itemGap: 24 },
    series: [{
      type: 'pie',
      radius: ['42%', '68%'],
      center: ['50%', '44%'],
      avoidLabelOverlap: true,
      label: { show: true, formatter: '{b}\n{c} 项', color: ink, fontSize: 13, fontWeight: 600 },
      labelLine: { length: 12, length2: 10 },
      data: [
        { value: 57, name: '高', itemStyle: { color: highColor } },
        { value: 130, name: '中', itemStyle: { color: medColor } },
        { value: 160, name: '低', itemStyle: { color: lowColor } }
      ]
    }]
  });
  window.addEventListener('resize', function () { chart3.resize(); });

  // --- Chart 4: 各区域违规数量 ---
  var chart4 = echarts.init(document.getElementById('chart-areas'), null, { renderer: 'svg' });
  chart4.setOption({
    animation: false,
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, appendToBody: true },
    legend: { bottom: '2%', textStyle: { color: muted, fontSize: 12 }, itemGap: 20 },
    grid: { left: '3%', right: '5%', top: '12%', bottom: '14%', containLabel: true },
    xAxis: { type: 'category', data: ['scripts/', 'docs/', 'artifacts/', 'src/utils/', 'src/__tests__/', 'deliverables/', 'src/views/', 'src/api/', 'backend/', 'src/router/', '根目录'], axisLabel: { color: muted, fontSize: 11, rotate: 30 }, axisLine: { lineStyle: { color: rule } }, axisTick: { show: false } },
    yAxis: { type: 'value', axisLabel: { color: muted }, splitLine: { lineStyle: { color: rule } }, axisLine: { show: false } },
    series: [
      { name: '高', type: 'bar', stack: 'total', data: [42, 0, 0, 0, 0, 0, 3, 0, 0, 0, 3], itemStyle: { color: highColor }, barWidth: '50%' },
      { name: '中', type: 'bar', stack: 'total', data: [30, 33, 32, 18, 10, 10, 8, 5, 6, 7, 3], itemStyle: { color: medColor } },
      { name: '低', type: 'bar', stack: 'total', data: [18, 5, 5, 2, 0, 0, 10, 0, 6, 0, 5], itemStyle: { color: lowColor } }
    ]
  });
  window.addEventListener('resize', function () { chart4.resize(); });
})();
