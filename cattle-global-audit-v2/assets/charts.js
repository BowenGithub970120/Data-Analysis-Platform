(function() {
  var style = getComputedStyle(document.documentElement);
  var accent = style.getPropertyValue('--accent').trim();
  var accent2 = style.getPropertyValue('--accent2').trim();
  var ink = style.getPropertyValue('--ink').trim();
  var muted = style.getPropertyValue('--muted').trim();
  var rule = style.getPropertyValue('--rule').trim();
  var bg2 = style.getPropertyValue('--bg2').trim();
  var warn = style.getPropertyValue('--warn').trim();
  var danger = style.getPropertyValue('--danger').trim();

  // ── Chart 1: 前端表引用状态分布 (Donut) ──
  var chart1 = echarts.init(document.getElementById('chart-status'), null, { renderer: 'svg' });
  chart1.setOption({
    animation: false,
    tooltip: {
      trigger: 'item',
      appendToBody: true,
      formatter: '{b}: {c} 个 ({d}%)'
    },
    legend: {
      bottom: 0,
      left: 'center',
      textStyle: { color: muted, fontSize: 12 },
      itemWidth: 12,
      itemHeight: 12,
      itemGap: 16
    },
    series: [{
      type: 'pie',
      radius: ['42%', '68%'],
      center: ['50%', '42%'],
      avoidLabelOverlap: true,
      label: {
        show: true,
        formatter: '{c}',
        fontSize: 14,
        fontWeight: 600,
        color: ink
      },
      labelLine: { length: 12, length2: 8 },
      data: [
        { value: 92, name: '正常有数据', itemStyle: { color: accent } },
        { value: 2, name: '待爬虫采集', itemStyle: { color: warn } },
        { value: 10, name: '跨库/回退/注释', itemStyle: { color: accent2 } },
        { value: 1, name: 'SKIP冲突(设计决策)', itemStyle: { color: '#6b7b94' } }
      ]
    }]
  });
  window.addEventListener('resize', function() { chart1.resize(); });

  // ── Chart 2: v1/v2 清理后引用状态 (Bar) ──
  var chart2 = echarts.init(document.getElementById('chart-v2'), null, { renderer: 'svg' });
  chart2.setOption({
    animation: false,
    tooltip: {
      trigger: 'axis',
      appendToBody: true,
      axisPointer: { type: 'shadow' }
    },
    legend: {
      bottom: 0,
      textStyle: { color: muted, fontSize: 12 },
      itemWidth: 12,
      itemHeight: 12
    },
    grid: { left: '3%', right: '4%', bottom: '12%', top: '8%', containLabel: true },
    xAxis: {
      type: 'category',
      data: ['euro_cattle_herds', 'aus_slaughter', 'aus_meat_prod', 'magyp_mercosur_price', 'magyp_intl_price'],
      axisLabel: {
        color: muted,
        fontSize: 11,
        rotate: 15,
        interval: 0
      },
      axisLine: { lineStyle: { color: rule } }
    },
    yAxis: {
      type: 'value',
      name: '引用处数',
      nameTextStyle: { color: muted, fontSize: 11 },
      axisLabel: { color: muted, fontSize: 11 },
      splitLine: { lineStyle: { color: rule, type: 'dashed' } },
      axisLine: { show: false }
    },
    series: [
      {
        name: '前端 v2 引用',
        type: 'bar',
        stack: 'total',
        data: [4, 6, 4, 0, 0],
        itemStyle: { color: accent, borderRadius: [0, 0, 0, 0] },
        barWidth: '35%'
      },
      {
        name: '前端 v1 引用',
        type: 'bar',
        stack: 'total',
        data: [0, 0, 0, 1, 1],
        itemStyle: { color: accent2, borderRadius: [0, 0, 0, 0] }
      },
      {
        name: '后端 v2 引用',
        type: 'bar',
        stack: 'total',
        data: [3, 2, 2, 0, 0],
        itemStyle: { color: '#2a8a6e', borderRadius: [3, 3, 0, 0] }
      },
      {
        name: '后端 v1 引用',
        type: 'bar',
        stack: 'total',
        data: [0, 0, 0, 1, 1],
        itemStyle: { color: '#3a7bc8', borderRadius: [3, 3, 0, 0] }
      }
    ]
  });
  window.addEventListener('resize', function() { chart2.resize(); });

  // ── Chart 3: 各国已激活数据表数量 (Horizontal Bar) ──
  var chart3 = echarts.init(document.getElementById('chart-country'), null, { renderer: 'svg' });
  chart3.setOption({
    animation: false,
    tooltip: {
      trigger: 'axis',
      appendToBody: true,
      axisPointer: { type: 'shadow' },
      formatter: function(params) {
        var p = params[0];
        return p.name + ': ' + p.value + ' 个已激活表';
      }
    },
    grid: { left: '3%', right: '8%', bottom: '3%', top: '3%', containLabel: true },
    xAxis: {
      type: 'value',
      axisLabel: { color: muted, fontSize: 11 },
      splitLine: { lineStyle: { color: rule, type: 'dashed' } },
      axisLine: { show: false }
    },
    yAxis: {
      type: 'category',
      data: [
        '南非', '巴拉圭', '墨西哥', '韩国', '日本', '新西兰', '英国', '澳大利亚',
        '巴西', '欧洲', '加拿大', 'MLA', '美国', '乌拉圭', '阿根廷'
      ],
      axisLabel: { color: ink, fontSize: 12 },
      axisLine: { lineStyle: { color: rule } }
    },
    series: [{
      type: 'bar',
      data: [1, 1, 1, 1, 2, 2, 3, 3, 4, 4, 6, 8, 17, 16, 23],
      itemStyle: {
        color: function(params) {
          var colors = [accent, accent, accent, accent, accent2, accent2, accent, accent,
                        accent2, accent, accent2, accent, accent, accent2, accent];
          return colors[params.dataIndex];
        },
        borderRadius: [0, 4, 4, 0]
      },
      barWidth: '55%',
      label: {
        show: true,
        position: 'right',
        color: ink,
        fontSize: 12,
        fontWeight: 600
      }
    }]
  });
  window.addEventListener('resize', function() { chart3.resize(); });
})();
