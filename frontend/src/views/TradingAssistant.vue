<script setup>
import { CirclePause, Clock3, PlayCircle, WalletCards } from "lucide-vue-next";
import { computed, onMounted, ref, watch } from "vue";

import { apiPost, loadWorkspaceData } from "../api";
import DataTable from "../components/DataTable.vue";
import MetricCard from "../components/MetricCard.vue";
import PanelCard from "../components/PanelCard.vue";
import StrategyRunCard from "../components/StrategyRunCard.vue";
import { deriveTradingRows, formatMoney } from "../utils";

const props = defineProps({
  refreshKey: { type: Number, default: 0 },
});

const data = ref({ leaderboard: [], strategies: [], backtests: [], simulations: [], datasets: [] });
const selectedId = ref("");
const status = ref("");
const error = ref("");

const selectedStrategy = computed(() => data.value.strategies.find((item) => item.id === selectedId.value) || data.value.strategies[0]);
const tradingRows = computed(() => deriveTradingRows(data.value.backtests, data.value.strategies));
const totalPnl = computed(() => data.value.backtests.reduce((sum, item) => sum + Number(item.total_return_pct || 0), 0));
const currentEquity = computed(() => 1000 + totalPnl.value * 10);
const running = computed(() => data.value.simulations.filter((item) => item.status === "running").length);

async function load() {
  data.value = await loadWorkspaceData();
  if (!selectedId.value && data.value.strategies.length) {
    selectedId.value = data.value.strategies[0].id;
  }
}

async function startDryRun() {
  if (!selectedStrategy.value) return;
  status.value = "启动中";
  error.value = "";
  try {
    await apiPost("/simulations/start", {
      strategy_id: selectedStrategy.value.id,
      strategy_name: selectedStrategy.value.name,
      exchange: selectedStrategy.value.spec?.exchange || "binance",
      symbol: selectedStrategy.value.spec?.symbol || "BTC/USDT:USDT",
      stake_amount: 1000,
    });
    status.value = "已启动 dry-run";
    await load();
  } catch (err) {
    status.value = "失败";
    error.value = err.message;
  }
}

onMounted(load);
watch(() => props.refreshKey, load);
</script>

<template>
  <section class="assistant-layout">
    <PanelCard title="策略列表" :icon="PlayCircle">
      <div class="strategy-list">
        <button v-for="strategy in data.strategies" :key="strategy.id" type="button" class="strategy-button" @click="selectedId = strategy.id">
          <StrategyRunCard :strategy="strategy" :active="selectedId === strategy.id" />
        </button>
        <div v-if="!data.strategies.length" class="empty-state">暂无策略，请先生成或导入策略。</div>
      </div>
    </PanelCard>

    <div class="assistant-main">
      <section class="run-banner">
        <div>
          <h1>{{ selectedStrategy?.name || "暂无运行策略" }}</h1>
          <span class="run-pill"><span></span>{{ running ? "Running" : "Ready" }}</span>
        </div>
        <button class="primary-btn danger-btn" type="button" disabled><CirclePause :size="18" />实盘禁用</button>
      </section>

      <div class="assistant-metrics">
        <MetricCard title="总投入" value="$1,000" subtitle="dry-run 纸面资金" :icon="WalletCards" />
        <MetricCard title="当前权益" :value="formatMoney(currentEquity)" subtitle="由回测收益派生" tone="green" :icon="WalletCards" />
        <MetricCard title="总 P&L" :value="`${totalPnl >= 0 ? '+' : ''}${totalPnl.toFixed(2)}%`" subtitle="累计回测表现" tone="purple" :icon="Clock3" />
      </div>

      <div class="tag-row">
        <span>{{ selectedStrategy?.spec?.symbol || "BTC/USDT:USDT" }}</span>
        <span>{{ selectedStrategy?.spec?.timeframe || "5m" }}</span>
        <span>Dry-run only</span>
        <button class="primary-btn small" type="button" :disabled="!selectedStrategy" @click="startDryRun">启动 dry-run</button>
      </div>
      <div v-if="status" class="notice">{{ status }}</div>
      <div v-if="error" class="notice danger">{{ error }}</div>

      <PanelCard title="交易记录" :icon="Clock3">
        <DataTable :rows="tradingRows" :columns="[
          { key: 'time', label: '时间' },
          { key: 'type', label: '类型' },
          { key: 'price', label: '价格' },
          { key: 'amount', label: '数量' },
          { key: 'value', label: '价值' },
          { key: 'pnl', label: 'P&L' },
        ]">
          <template #type="{ row }"><span class="trade-type">{{ row.type }}</span></template>
          <template #pnl="{ row }"><span :class="String(row.pnl).startsWith('-') ? 'red-text' : 'green-text'">{{ row.pnl }}</span></template>
        </DataTable>
      </PanelCard>
    </div>
  </section>
</template>
