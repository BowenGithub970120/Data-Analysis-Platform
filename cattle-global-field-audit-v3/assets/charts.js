// assets/charts.js — Cattle Global Field Audit v3.0 Chart Logic
(function () {
  var style = getComputedStyle(document.documentElement);
  var accent = style.getPropertyValue('--accent').trim();
  var accent2 = style.getPropertyValue('--accent2').trim();
  var ink = style.getPropertyValue('--ink').trim();
  var muted = style.getPropertyValue('--muted').trim();
  var rule = style.getPropertyValue('--rule').trim();
  var bg2 = style.getPropertyValue('--bg2').trim();
  var bg3 = style.getPropertyValue('--bg3').trim();
  var green = style.getPropertyValue('--green').trim();
  var red = style.getPropertyValue('--red').trim();

  // ── Chart 1: 各领域未展示字段与可补充数据源数量分布 ──
  var chart1 = echarts.init(document.getElementById('chart-summary'), null, { renderer: 'svg' });
  chart1.setOption({
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: bg2,
      borderColor: rule,
      textStyle: { color: ink, fontSize: 12 },
      appendToBody: true
    },
    legend: {
      data: ['未展示字段', '可补充数据源'],
      bottom: 0,
      textStyle: { color: muted, fontSize: 11 },
      itemWidth: 12,
      itemHeight: 12
    },
    grid: { left: '8%', right: '8%', bottom: 60, top: 40 },
    xAxis: {
      type: 'category',
      data: ['贸易 (Trade)', '饲料 (Feed)', '气候 (Climate)'],
      axisLine: { lineStyle: { color: rule } },
      axisLabel: { color: muted, fontSize: 12 }
    },
    yAxis: {
      type: 'value',
      name: '数量',
      nameTextStyle: { color: muted, fontSize: 11 },
      axisLine: { lineStyle: { color: rule } },
      axisLabel: { color: muted, fontSize: 11 },
      splitLine: { show: false }
    },
    series: [
      {
        name: '未展示字段',
        type: 'bar',
        data: [6, 5, 2],
        itemStyle: {
          color: function (params) {
            var colors = [red, accent2, accent];
            return colors[params.dataIndex];
          },
          borderRadius: [4, 4, 0, 0]
        },
        barWidth: '25%',
        label: {
          show: true,
          position: 'top',
          color: ink,
          fontSize: 14,
          fontWeight: 700
        }
      },
      {
        name: '可补充数据源',
        type: 'bar',
        data: [5, 2, 2],
        itemStyle: {
          color: function (params) {
            var colors = [red + '88', accent2 + '88', accent + '88'];
            return colors[params.dataIndex];
          },
          borderRadius: [4, 4, 0, 0]
        },
        barWidth: '25%',
        label: {
          show: true,
          position: 'top',
          color: muted,
          fontSize: 14,
          fontWeight: 700
        }
      }
    ]
  });
  window.addEventListener('resize', function () { chart1.resize(); });

  // ── Chart 2: 数据就绪状态分布 ──
  var chart2 = echarts.init(document.getElementById('chart-readiness'), null, { renderer: 'svg' });
  chart2.setOption({
    animation: false,
    tooltip: {
      trigger: 'item',
      backgroundColor: bg2,
      borderColor: rule,
      textStyle: { color: ink, fontSize: 12 },
      appendToBody: true,
      formatter: '{b}: {c} 项 ({d}%)'
    },
    legend: {
      bottom: 0,
      textStyle: { color: muted, fontSize: 12 },
      itemWidth: 12,
      itemHeight: 12
    },
    series: [
      {
        type: 'pie',
        radius: ['40%', '70%'],
        center: ['50%', '45%'],
        data: [
          { value: 9, name: '数据/API 就绪', itemStyle: { color: green } },
          { value: 5, name: '字段已提取待渲染', itemStyle: { color: accent2 } },
          { value: 3, name: '需新增组件', itemStyle: { color: accent } }
        ],
        label: {
          color: ink,
          fontSize: 12,
          formatter: '{b}\n{c} 项'
        },
        labelLine: {
          lineStyle: { color: rule }
        },
        itemStyle: {
          borderColor: bg2,
          borderWidth: 2
        }
      }
    ]
  });
  window.addEventListener('resize', function () { chart2.resize(); });
})();
