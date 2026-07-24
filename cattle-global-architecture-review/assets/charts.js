(function() {
  var style = getComputedStyle(document.documentElement);
  var accent = style.getPropertyValue('--accent').trim();
  var accent2 = style.getPropertyValue('--accent2').trim();
  var ink = style.getPropertyValue('--ink').trim();
  var muted = style.getPropertyValue('--muted').trim();
  var rule = style.getPropertyValue('--rule').trim();
  var bg2 = style.getPropertyValue('--bg2').trim();

  // ── Chart: Architecture Assessment Radar ──
  var radarEl = document.getElementById('chart-radar');
  if (radarEl) {
    var chart = echarts.init(radarEl, null, { renderer: 'svg' });
    chart.setOption({
      animation: false,
      tooltip: {
        trigger: 'item',
        backgroundColor: bg2,
        borderColor: rule,
        textStyle: { color: ink, fontSize: 12 },
        appendToBody: true
      },
      radar: {
        indicator: [
          { name: 'DDD 分层规范', max: 10 },
          { name: 'CQRS 读写分离', max: 10 },
          { name: '错误处理与降级', max: 10 },
          { name: '并发控制', max: 10 },
          { name: '缓存策略', max: 10 },
          { name: '安全设计', max: 10 },
          { name: '实时通信', max: 10 },
          { name: '可维护性', max: 10 },
          { name: '数据一致性', max: 10 },
          { name: '代码组织', max: 10 }
        ],
        center: ['50%', '55%'],
        radius: '65%',
        axisName: {
          color: ink,
          fontSize: 12,
          fontWeight: 600
        },
        splitLine: {
          lineStyle: { color: rule, width: 1 }
        },
        splitArea: {
          areaStyle: {
            color: [bg2, 'transparent', bg2, 'transparent', bg2]
          }
        },
        axisLine: {
          lineStyle: { color: rule }
        }
      },
      series: [{
        type: 'radar',
        data: [{
          value: [9.5, 9.5, 8, 8, 6.5, 9, 8, 7, 8.5, 9],
          name: '架构评估',
          areaStyle: {
            color: accent + '33'
          },
          lineStyle: {
            color: accent,
            width: 2
          },
          itemStyle: {
            color: accent2,
            borderColor: accent,
            borderWidth: 2
          },
          symbol: 'circle',
          symbolSize: 6,
          label: {
            show: true,
            color: ink,
            fontSize: 11,
            fontWeight: 700,
            formatter: function(params) {
              return params.value.toFixed(1);
            }
          }
        }]
      }]
    });
    window.addEventListener('resize', function() { chart.resize(); });
  }
})();
