(function() {
  var style = getComputedStyle(document.documentElement);
  var accent = style.getPropertyValue('--accent').trim();
  var accent2 = style.getPropertyValue('--accent2').trim();
  var ink = style.getPropertyValue('--ink').trim();
  var muted = style.getPropertyValue('--muted').trim();
  var rule = style.getPropertyValue('--rule').trim();
  var bg2 = style.getPropertyValue('--bg2').trim();
  var danger = style.getPropertyValue('--danger').trim();
  var ok = style.getPropertyValue('--ok').trim();

  // --- Chart: overview (stacked bar: displayed vs not-displayed) ---
  var el = document.getElementById('chart-overview');
  if (!el) return;
  var chart = echarts.init(el, null, { renderer: 'svg' });

  var countries = [
    '美国 USA', 'MLA(澳)', '加拿大', '乌拉圭', '阿根廷',
    '欧盟', '日本', '巴西', '澳大利亚', '新西兰',
    '英国', '韩国', '墨西哥', '巴拉圭', '南非'
  ];
  var displayed = [36, 9, 6, 20, 23, 6, 6, 14, 3, 2, 3, 2, 2, 2, 2];
  var notDisplayed = [19, 4, 4, 3, 2, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0];

  chart.setOption({
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      appendToBody: true,
      backgroundColor: bg2,
      borderColor: rule,
      textStyle: { color: ink },
      formatter: function(params) {
        var name = params[0].name;
        var html = '<b>' + name + '</b><br/>';
        params.forEach(function(p) {
          html += p.marker + ' ' + p.seriesName + ': <b>' + p.value + '</b><br/>';
        });
        return html;
      }
    },
    legend: {
      data: ['已展示', '未展示'],
      top: 6,
      textStyle: { color: muted, fontSize: 12 },
      itemWidth: 14,
      itemHeight: 10
    },
    grid: { left: 70, right: 24, top: 48, bottom: 24 },
    xAxis: {
      type: 'value',
      axisLine: { lineStyle: { color: rule } },
      axisLabel: { color: muted, fontSize: 11 },
      splitLine: { lineStyle: { color: rule, type: 'dashed', opacity: 0.5 } }
    },
    yAxis: {
      type: 'category',
      data: countries,
      axisLine: { lineStyle: { color: rule } },
      axisLabel: { color: ink, fontSize: 11.5 },
      axisTick: { show: false }
    },
    series: [
      {
        name: '已展示',
        type: 'bar',
        stack: 'total',
        data: displayed,
        itemStyle: { color: accent2, borderRadius: [0, 0, 0, 0] },
        barWidth: '60%',
        label: {
          show: true,
          position: 'insideRight',
          color: '#0f1419',
          fontSize: 10,
          fontWeight: 600,
          formatter: function(p) { return p.value > 0 ? p.value : ''; }
        }
      },
      {
        name: '未展示',
        type: 'bar',
        stack: 'total',
        data: notDisplayed,
        itemStyle: {
          color: danger,
          borderRadius: [0, 4, 4, 0]
        },
        label: {
          show: true,
          position: 'right',
          color: danger,
          fontSize: 10,
          fontWeight: 600,
          formatter: function(p) { return p.value > 0 ? p.value : ''; }
        }
      }
    ]
  });

  window.addEventListener('resize', function() { chart.resize(); });
})();
