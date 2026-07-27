/**
 * Global Cattle E2E Audit — Charts
 * 数据源覆盖矩阵图
 */
(function () {
  'use strict';

  var style = getComputedStyle(document.documentElement);
  var accent = style.getPropertyValue('--accent').trim() || '#38bdf8';
  var accent2 = style.getPropertyValue('--accent2').trim() || '#f59e0b';
  var danger = style.getPropertyValue('--danger').trim() || '#ef4444';
  var success = style.getPropertyValue('--success').trim() || '#22c55e';
  var muted = style.getPropertyValue('--muted').trim() || '#94a3b8';
  var ink = style.getPropertyValue('--ink').trim() || '#e2e8f0';
  var rule = style.getPropertyValue('--rule').trim() || '#334155';
  var bg2 = style.getPropertyValue('--bg2').trim() || '#1e293b';

  // ── Chart 1: 数据源覆盖矩阵 ──
  function initCoverageChart() {
    var el = document.getElementById('chart-coverage');
    if (!el || typeof echarts === 'undefined') return;

    // 43 个后端采集器中 42 个在前端有完整映射 + 卡片
    // 1 个(uk)前端有映射但后端无采集器
    // 12 个(usda_psd + 11海运)前端有卡片但无映射
    var data = [
      {
        name: '完全匹配 (后端采集器 + 前端映射 + 卡片)',
        value: 42,
        itemStyle: { color: success }
      },
      {
        name: 'P0: 前端映射存在但后端无采集器 (uk)',
        value: 1,
        itemStyle: { color: danger }
      },
      {
        name: 'P0: 前端卡片存在但无 SCRIPT_KEY 映射 (usda_psd + 11海运)',
        value: 12,
        itemStyle: { color: accent2 }
      }
    ];

    var chart = echarts.init(el);
    chart.setOption({
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: bg2,
        borderColor: rule,
        textStyle: { color: ink }
      },
      legend: {
        data: data.map(function (d) { return d.name; }),
        bottom: 0,
        textStyle: { color: muted, fontSize: 11 },
        itemWidth: 12,
        itemHeight: 12
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '15%',
        top: '8%',
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: ['后端 COLLECTOR_REGISTRY (43)', '前端 SCRIPT_KEY_TO_SOURCE (43+别名)', '前端 CATTLE_GLOBAL_CARDS (62)'],
        axisLine: { lineStyle: { color: rule } },
        axisLabel: { color: muted, fontSize: 11, interval: 0, rotate: 0 }
      },
      yAxis: {
        type: 'value',
        name: '数据源数量',
        nameTextStyle: { color: muted, fontSize: 11 },
        axisLine: { lineStyle: { color: rule } },
        axisLabel: { color: muted },
        splitLine: { lineStyle: { color: rule, type: 'dashed' } }
      },
      series: [
        {
          name: '完全匹配',
          type: 'bar',
          stack: 'total',
          data: [42, 42, 42],
          itemStyle: { color: success },
          barWidth: '40%'
        },
        {
          name: 'P0: 前端映射存在但后端无采集器 (uk)',
          type: 'bar',
          stack: 'total',
          data: [0, 1, 1],
          itemStyle: { color: danger }
        },
        {
          name: 'P0: 前端卡片存在但无 SCRIPT_KEY 映射 (usda_psd + 11海运)',
          type: 'bar',
          stack: 'total',
          data: [0, 0, 12],
          itemStyle: { color: accent2 }
        },
        {
          name: '后端独有(无前端卡片)',
          type: 'bar',
          stack: 'total',
          data: [1, 0, 0],
          itemStyle: { color: muted, opacity: 0.5 }
        }
      ]
    });

    window.addEventListener('resize', function () {
      chart.resize();
    });
  }

  // ── Chart 2: 问题优先级分布饼图 ──
  function initIssuePie() {
    var el = document.getElementById('chart-issues');
    if (!el || typeof echarts === 'undefined') return;

    var chart = echarts.init(el);
    chart.setOption({
      tooltip: {
        trigger: 'item',
        formatter: '{b}: {c} ({d}%)',
        backgroundColor: bg2,
        borderColor: rule,
        textStyle: { color: ink }
      },
      legend: {
        bottom: 0,
        textStyle: { color: muted, fontSize: 12 },
        itemWidth: 12,
        itemHeight: 12
      },
      series: [
        {
          name: '问题优先级',
          type: 'pie',
          radius: ['40%', '70%'],
          center: ['50%', '45%'],
          avoidLabelOverlap: true,
          label: {
            show: true,
            color: ink,
            fontSize: 13,
            formatter: '{b}\n{c} 个'
          },
          labelLine: { lineStyle: { color: rule } },
          data: [
            { value: 3, name: 'P0 严重', itemStyle: { color: danger } },
            { value: 5, name: 'P1 高', itemStyle: { color: accent2 } },
            { value: 7, name: 'P2 中', itemStyle: { color: accent } }
          ]
        }
      ]
    });

    window.addEventListener('resize', function () {
      chart.resize();
    });
  }

  // ── Init on DOM ready ──
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      initCoverageChart();
      initIssuePie();
    });
  } else {
    initCoverageChart();
    initIssuePie();
  }
})();
