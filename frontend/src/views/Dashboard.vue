<script setup>
import {
  Activity,
  BarChart3,
  CalendarDays,
  Gauge,
  Layers,
  LineChart,
  TrendingDown,
  Trophy,
  WalletCards,
  Zap,
} from "lucide-vue-next";
import { computed, onMounted, ref, watch } from "vue";

import { loadWorkspaceData } from "../api";
import ChartCard from "../components/ChartCard.vue";
import MetricCard from "../components/MetricCard.vue";
import PanelCard from "../components/PanelCard.vue";
import { buildCalendarRows, formatMoney, formatNumber, formatPercent } from "../utils";

const props = defineProps({
  refreshKey: { type: Number, default: 0 },
});

const loading = ref(false);
const error = ref("");
const data = ref({ leaderboard: [], strategies: [], backtests: [], simulations: [], datasets: [] });

const reports = computed(() => data.value.backtests?.length ? data.value.backtests : data.value.leaderboard);
const passedReports = computed(() => reports.value.filter((item) => item.passed));
const totalTrades = computed(() => reports.value.reduce((sum, item) => sum + Number(item.trade_count || 0), 0));
const bestReturn = computed(() => Math.max(0, ...reports.value.map((item) => Number(item.total_return_pct || 0))));
const maxDrawdown = computed(() => Math.max(0, ...reports.value.map((item) => Number(item.max_drawdown_pct || 0))));
const runningCount = computed(() => data.value.simulations.filter((item) => item.status === "running").length);
const winRate = computed(() => reports.value.length ? (passedReports.value.length / reports.value.length) * 100 : 0);
const equity = computed(() => 10000 + reports.value.reduce((sum, item) => sum + Number(item.total_return_pct || 0) * 10, 0));
const profitFactor = computed(() => {
  const wins = reports.value.reduce((sum, item) => sum + Math.max(0, Number(item.total_return_pct || 0)), 0);
  const losses = reports.value.reduce((sum, item) => sum + Math.abs(Math.min(0, Number(item.total_return_pct || 0))), 0);
  return losses ? wins / losses : wins ? wins : 0;
});
const calendarRows = computed(() => buildCalendarRows(reports.value));

const allocationOption = computed(() => ({
  tooltip: { trigger: "item" },
  color: ["#2f5cff", "#22c55e", "#f59e0b"],
  series: [
    {
      type: "pie",
      radius: ["58%", "78%"],
      center: ["50%", "50%"],
      label: { show: false },
      data: [
        { name: "AI 策略", value: Math.max(1, data.value.strategies.length) },
        { name: "脚本策略", value: Math.max(0, data.value.strategies.filter((item) => item.model_profile?.provider === "quantdinger").length) },
        { name: "模拟运行", value: Math.max(0, data.value.simulations.length) },
      ],
    },
  ],
}));

const drawdownOption = computed(() => ({
  grid: { left: 42, right: 18, top: 28, bottom: 28 },
  xAxis: { type: "category", boundaryGap: false, data: reports.value.map((_, index) => `#${index + 1}`) },
  yAxis: { type: "value", axisLabel: { formatter: "{value}%" }, splitLine: { lineStyle: { type: "dashed", color: "#dfe6f0" } } },
  series: [
    {
      type: "line",
      smooth: true,
      showSymbol: false,
      lineStyle: { color: "#ff5a67", width: 3 },
      areaStyle: { color: "rgba(255, 90, 103, 0.08)" },
      data: reports.value.map((item) => -Number(item.max_drawdown_pct || 0)),
    },
  ],
}));

const hourlyOption = computed(() => ({
  grid: { left: 36, right: 18, top: 28, bottom: 28 },
  xAxis: { type: "category", data: Array.from({ length: 12 }, (_, index) => `${index * 2}:00`) },
  yAxis: { type: "value", splitLine: { lineStyle: { type: "dashed", color: "#dfe6f0" } } },
  series: [
    {
      type: "bar",
      barWidth: 18,
      itemStyle: { color: "#4a8df7", borderRadius: [5, 5, 0, 0] },
      data: Array.from({ length: 12 }, (_, index) => {
        const report = reports.value[index % Math.max(1, reports.value.length)];
        return report ? Math.max(1, Math.round(Number(report.trade_count || 0) / 4)) : 0;
      }),
    },
    {
      type: "line",
      smooth: true,
      showSymbol: false,
      lineStyle: { color: "#a855f7", width: 3 },
      data: Array.from({ length: 12 }, (_, index) => (index % 5 === 0 ? -1 : 0)),
    },
  ],
}));

async function load() {
  loading.value = true;
  error.value = "";
  try {
    data.value = await loadWorkspaceData();
  } catch (err) {
    error.value = err.message;
  } finally {
    loading.value = false;
  }
}

onMounted(load);
watch(() => props.refreshKey, load);
</script>

<template>
  <div class="page-stack">
    <div class="metrics-grid">
      <MetricCard featured title="TOTAL EQUITY" :value="formatMoney(equity)" :subtitle="`${formatPercent(bestReturn)} 最佳收益`" :icon="WalletCards" />
      <MetricCard title="WIN RATE" :value="formatPercent(winRate, 1)" :subtitle="`${passedReports.length} W / ${Math.max(0, reports.length - passedReports.length)} L`" tone="green" :icon="Trophy" />
      <MetricCard title="PROFIT FACTOR" :value="profitFactor.toFixed(2)" subtitle="Avg Profit factor" tone="purple" :icon="LineChart" />
      <MetricCard title="MAX DRAWDOWN" :value="formatPercent(maxDrawdown, 1)" subtitle="风险阈值监控" tone="red" :icon="TrendingDown" />
      <MetricCard title="TOTAL TRADES" :value="formatNumber(totalTrades)" subtitle="累计回测交易" tone="cyan" :icon="Activity" />
      <MetricCard title="RUNNING STRATEGIES" :value="String(runningCount)" :subtitle="`${data.strategies.length} 策略 · ${data.datasets.length} 数据集`" tone="amber" :icon="Zap" />
    </div>

    <div v-if="error" class="notice danger">{{ error }}</div>
    <div v-if="loading" class="notice">正在刷新量化工作区...</div>

    <section class="dashboard-grid">
      <PanelCard title="收益日历" :icon="CalendarDays" aside="本月">
        <div class="calendar-summary">
          <div><span>TOTAL PROFIT</span><strong>{{ formatPercent(reports.reduce((sum, item) => sum + Number(item.total_return_pct || 0), 0)) }}</strong></div>
          <div><span>W</span><strong class="green-text">{{ passedReports.length }}</strong></div>
          <div><span>L</span><strong class="red-text">{{ Math.max(0, reports.length - passedReports.length) }}</strong></div>
        </div>
        <div class="calendar-grid">
          <div v-for="day in calendarRows" :key="day.day" class="calendar-day" :class="{ win: day.profit > 0, loss: day.profit < 0 }">
            <strong>{{ day.day }}</strong>
            <span v-if="day.hasData">{{ day.profit > 0 ? "+" : "" }}{{ day.profit.toFixed(1) }}</span>
          </div>
        </div>
      </PanelCard>

      <PanelCard title="策略分布" :icon="Layers">
        <ChartCard :option="allocationOption" :empty="!data.strategies.length && !data.simulations.length" />
      </PanelCard>

      <PanelCard title="回撤曲线" :icon="BarChart3">
        <ChartCard :option="drawdownOption" :empty="!reports.length" />
      </PanelCard>

      <PanelCard title="小时分布" :icon="Gauge">
        <ChartCard :option="hourlyOption" :empty="!reports.length" />
      </PanelCard>
    </section>
  </div>
</template>
