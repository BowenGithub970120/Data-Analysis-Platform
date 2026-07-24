// charts.js — Cattle-Global Field Audit v4 Visualizations
(function () {
  var style = getComputedStyle(document.documentElement);
  var accent = style.getPropertyValue('--accent').trim();
  var accent2 = style.getPropertyValue('--accent2').trim();
  var accent3 = style.getPropertyValue('--accent3').trim();
  var ink = style.getPropertyValue('--ink').trim();
  var muted = style.getPropertyValue('--muted').trim();
  var rule = style.getPropertyValue('--rule').trim();
  var bg2 = style.getPropertyValue('--bg2').trim();
  var warn = style.getPropertyValue('--warn').trim();

  // ── Chart 1: 各领域未展示字段与可补充数据源分布 ──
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
      data: ['贸易 (Trade)', '饲料/养殖 (Feed)', '气候/金融 (Climate)'],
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
        data: [22, 33, 9],
        itemStyle: {
          color: function (params) {
            var colors = [accent2, accent, accent3];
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
        data: [2, 1, 2],
        itemStyle: {
          color: function (params) {
            var colors = [accent2 + '88', accent + '88', accent3 + '88'];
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

  // ── Chart 2: 字段缺口热力图 — 数据源 × 字段覆盖状态 ──
  var sources = [
    'SECEX 贸易明细',
    'Comtrade 流向',
    'FAS GATS 牛肉贸易',
    'MARS Direct Slaughter',
    'MARS Daily Summary',
    'MARS Feedlot Cost',
    'MARS Boxed Beef',
    'MARS Feeder Cattle',
    'MARS Weekly Slaughter',
    'CFTC COT 高级字段',
    'GEE NDVI',
    'GRACE 地下水',
    'US 干旱监测',
    'NASS 牧场状况',
    '牧区天气(日/月)',
    '牧区天气125km',
    '牧区干旱指数',
    'PDSI 干旱指数',
    'SPEI 蒸散指数'
  ];

  var dimensions = ['数据库采集', 'API 端点', '前端组件', '字段展示'];

  // Values: 0 = 未覆盖(红), 1 = 部分(黄), 2 = 全覆盖(绿)
  var heatData = [
    // SECEX 贸易明细
    [0, 2, 0, 0],
    // Comtrade 流向
    [0, 2, 2, 1],
    // FAS GATS 牛肉贸易
    [0, 0, 0, 0],
    // MARS Direct Slaughter
    [0, 2, 0, 0],
    // MARS Daily Summary
    [0, 2, 0, 0],
    // MARS Feedlot Cost
    [0, 2, 2, 1],
    // MARS Boxed Beef
    [0, 2, 2, 1],
    // MARS Feeder Cattle
    [0, 2, 2, 1],
    // MARS Weekly Slaughter
    [0, 2, 2, 1],
    // CFTC COT
    [0, 2, 2, 1],
    // GEE NDVI
    [0, 2, 2, 2],
    // GRACE
    [0, 2, 2, 2],
    // US Drought
    [0, 2, 2, 2],
    // NASS Pasture
    [0, 2, 2, 2],
    // Pasture Weather
    [0, 2, 2, 2],
    // Pasture Weather 125
    [0, 2, 2, 2],
    // Pasture Drought
    [0, 2, 2, 2],
    // PDSI
    [0, 2, 2, 2],
    // SPEI
    [0, 2, 2, 2]
  ];

  // Flatten for ECharts heatmap format: [xIndex, yIndex, value]
  var flatData = [];
  for (var yi = 0; yi < sources.length; yi++) {
    for (var xi = 0; xi < dimensions.length; xi++) {
      flatData.push([xi, yi, heatData[yi][xi]]);
    }
  }

  var chart2 = echarts.init(document.getElementById('chart-heatmap'), null, { renderer: 'svg' });
  chart2.setOption({
    animation: false,
    tooltip: {
      trigger: 'item',
      backgroundColor: bg2,
      borderColor: rule,
      textStyle: { color: ink, fontSize: 12 },
      appendToBody: true,
      formatter: function (p) {
        var labels = { 0: '未覆盖', 1: '部分覆盖', 2: '全覆盖' };
        return sources[p.value[1]] + ' / ' + dimensions[p.value[0]] + '<br/>状态: <b>' + labels[p.value[2]] + '</b>';
      }
    },
    grid: { left: 160, right: 40, top: 30, bottom: 40 },
    xAxis: {
      type: 'category',
      data: dimensions,
      splitArea: { show: false },
      axisLine: { lineStyle: { color: rule } },
      axisLabel: { color: muted, fontSize: 11 }
    },
    yAxis: {
      type: 'category',
      data: sources,
      splitArea: { show: false },
      axisLine: { lineStyle: { color: rule } },
      axisLabel: { color: muted, fontSize: 10 }
    },
    visualMap: {
      min: 0,
      max: 2,
      show: true,
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
      itemWidth: 12,
      itemHeight: 60,
      textStyle: { color: muted, fontSize: 10 },
      inRange: {
        color: [accent2, warn, accent3]
      },
      text: ['全覆盖', '未覆盖'],
      calculable: false
    },
    series: [{
      name: '字段覆盖',
      type: 'heatmap',
      data: flatData,
      label: {
        show: true,
        formatter: function (p) {
          var icons = { 0: 'X', 1: '~', 2: 'OK' };
          return icons[p.value[2]];
        },
        color: '#fff',
        fontSize: 10,
        fontWeight: 700
      },
      emphasis: {
        itemStyle: { shadowBlur: 8, shadowColor: 'rgba(0,0,0,0.3)' }
      }
    }]
  });
  window.addEventListener('resize', function () { chart2.resize(); });
})();
