#!/usr/bin/env python
"""Replace inline tab templates with Tab components in backtest-hub/index.vue"""


def main():
    with open("src/views/quant-analysis/backtest-hub/index.vue", encoding="utf-8") as f:
        content = f.read()

    lines = content.split("\n")

    # Tab definitions with (start_line, end_line) - 1-indexed
    # Each tab section includes the opening div, content, and closing </div>
    tabs = {
        "overview": (134, 406),
        "evaluation": (408, 485),
        "risk": (487, 525),
        "trade": (527, 580),
    }

    # Component templates for each tab
    components = {
        "overview": """        <OverviewTab
          :batch-result-list="batchResultList"
          :batch-headline="batchHeadline"
          :latest-backtest-result="latestBacktestResult"
          :last-run-summary="lastRunSummary"
          :latest-task-failure-list="latestTaskFailureList"
          :latest-failure-hint="latestFailureHint"
          :latest-failure-reason="latestFailureReason"
          :has-eval-data="hasEvalData"
          :format-percent="formatPercent"
          :visualization-series="visualizationSeries"
          :equity-compare-chart-data="equityCompareChartData"
          :capital-trend-chart-data="capitalTrendChartData"
          :position-pnl-chart-data="positionPnlChartData"
          :trade-signal-kline="tradeSignalKline"
          :trade-signal-trades="tradeSignalTrades"
          @focus-result="focusResult"
          @handle-show-compare="handleShowCompare"
        />""",
        "evaluation": """        <EvaluationTab
          :latest-backtest-result="latestBacktestResult"
          :monthly-return-rows="monthlyReturnRows"
          :month-columns="monthColumns"
          :monthly-heatmap-rows="monthlyHeatmapRows"
          :format-percent="formatPercent"
          :get-monthly-cell-class="getMonthlyCellClass"
          :format-percent-cell="formatPercentCell"
          :yearly-summary-rows="yearlySummaryRows"
          :normalize-backtrader-result="normalizeBacktraderResult"
          :initial-capital="sharedBacktestParams.initialCapital ?? 100000"
        />""",
        "risk": """        <RiskTab
          :drawdown-periods="drawdownPeriods"
          :drawdown-chart-points="drawdownChartPoints"
          :risk-extension-cards="riskExtensionCards"
          :format-percent="formatPercent"
        />""",
        "trade": """        <TradeTab
          :latest-backtest-result="latestBacktestResult"
          :trade-list="tradeList"
          :visualization-series="visualizationSeries"
          :trade-signal-kline="tradeSignalKline"
          :trade-signal-trades="tradeSignalTrades"
          :trade-insight-cards="tradeInsightCards"
          :trade-pnl-chart-ref="tradePnlChartRef"
          :trade-holding-chart-ref="tradeHoldingChartRef"
          :trade-side-chart-ref="tradeSideChartRef"
          :trade-monthly-chart-ref="tradeMonthlyChartRef"
          @focus-result="focusResult"
        />""",
    }

    # Process tabs in reverse order to maintain correct line numbers
    for tab_name in ["trade", "risk", "evaluation", "overview"]:
        start_line, end_line = tabs[tab_name]
        # Convert to 0-indexed
        start_idx = start_line - 1
        end_idx = end_line  # end_line is inclusive, but Python slicing is exclusive

        # Replace the tab section with the component
        new_content = components[tab_name]
        lines = lines[:start_idx] + [new_content] + lines[end_idx + 1 :]

    # Write back
    with open("src/views/quant-analysis/backtest-hub/index.vue", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("Successfully replaced 4 tabs with components!")
    print("Kept optimization and comparison tabs inline.")


if __name__ == "__main__":
    main()
