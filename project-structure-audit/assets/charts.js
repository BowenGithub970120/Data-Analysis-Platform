(function() {
  var style = getComputedStyle(document.documentElement);
  var accent = style.getPropertyValue('--accent').trim();
  var accent2 = style.getPropertyValue('--accent2').trim();
  var ink = style.getPropertyValue('--ink').trim();
  var muted = style.getPropertyValue('--muted').trim();
  var rule = style.getPropertyValue('--rule').trim();
  var bg2 = style.getPropertyValue('--bg2').trim();
  var warn = style.getPropertyValue('--warn').trim();
  var ok = style.getPropertyValue('--ok').trim();

  // --- Chart 1: Radar — 结构健康度 ---
  var radarEl = document.getElementById('chart-radar');
  if (radarEl) {
    var radar = echarts.init(radarEl, null, { renderer: 'svg' });
    radar.setOption({
      animation: false,
      tooltip: { appendToBody: true },
      radar: {
        indicator: [
          { name: '文档组织', max: 10 },
          { name: '部署配置', max: 10 },
          { name: '前端模块化', max: 10 },
          { name: '后端DDD', max: 10 },
          { name: '数据层', max: 10 },
          { name: '脚本管理', max: 10 },
          { name: '根目录整洁', max: 10 },
          { name: '配置统一', max: 10 }
        ],
        radius: '65%',
        splitNumber: 5,
        axisName: { color: ink, fontSize: 12, fontFamily: 'WorkSans' },
        splitLine: { lineStyle: { color: rule } },
        splitArea: { areaStyle: { color: [bg2, '#f9fafb'] } },
        axisLine: { lineStyle: { color: rule } }
      },
      series: [{
        type: 'radar',
        data: [{
          value: [8.5, 8.0, 6.5, 6.0, 4.0, 3.5, 4.0, 3.0],
          name: '当前评分',
          areaStyle: { color: accent + '33' },
          lineStyle: { color: accent, width: 2 },
          itemStyle: { color: accent },
          symbol: 'circle',
          symbolSize: 6
        }]
      }]
    });
    window.addEventListener('resize', function() { radar.resize(); });
  }

  // --- Chart 2: Bar — 优先级问题分布 ---
  var barEl = document.getElementById('chart-bar');
  if (barEl) {
    var bar = echarts.init(barEl, null, { renderer: 'svg' });
    bar.setOption({
      animation: false,
      tooltip: { appendToBody: true, trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: 80, right: 30, top: 20, bottom: 30 },
      xAxis: {
        type: 'value',
        max: 8,
        splitLine: { lineStyle: { color: rule } },
        axisLabel: { color: muted, fontFamily: 'JetBrainsMono' }
      },
      yAxis: {
        type: 'category',
        data: ['P0 紧急', 'P1 高优', 'P2 常规'],
        axisLine: { lineStyle: { color: rule } },
        axisLabel: { color: ink, fontSize: 13, fontWeight: 600, fontFamily: 'InstrumentSans' }
      },
      series: [{
        type: 'bar',
        data: [
          { value: 6, itemStyle: { color: accent2 } },
          { value: 6, itemStyle: { color: warn } },
          { value: 3, itemStyle: { color: accent } }
        ],
        barWidth: 36,
        label: {
          show: true,
          position: 'right',
          color: ink,
          fontWeight: 700,
          fontFamily: 'JetBrainsMono',
          formatter: '{c} 项'
        }
      }]
    });
    window.addEventListener('resize', function() { bar.resize(); });
  }
})();
