<script setup>
import { Database, FlaskConical, Play, Sparkles, Zap } from "lucide-vue-next";
import { onMounted, ref, watch } from "vue";

import { apiGet, apiPost, baseSpec } from "../api";
import DataTable from "../components/DataTable.vue";
import PanelCard from "../components/PanelCard.vue";
import StatusBadge from "../components/StatusBadge.vue";

const props = defineProps({
  refreshKey: { type: Number, default: 0 },
});

const dataForm = ref({ exchange: "binance", market_type: "futures", symbol: "BTC/USDT:USDT", timeframe: "5m", limit: 500 });
const strategyForm = ref({ provider: "template", model: "offline-template", name: "Trend Guard", objective: "趋势跟随，控制回撤，避免过度交易" });
const experimentForm = ref({ candidates: 3, max_drawdown_pct: 20, min_trades: 10, auto_simulate: true });
const status = ref({ data: "就绪", strategy: "就绪", experiment: "就绪" });
const latest = ref(null);
const leaderboard = ref([]);
const error = ref("");

async function ingestData() {
  status.value.data = "运行中";
  error.value = "";
  try {
    await apiPost("/data/ingest", { ...dataForm.value, limit: Number(dataForm.value.limit), source: "sample" });
    status.value.data = "完成";
  } catch (err) {
    status.value.data = "失败";
    error.value = err.message;
  }
}

async function generateStrategy() {
  status.value.strategy = "运行中";
  error.value = "";
  try {
    latest.value = await apiPost("/strategies/generate", {
      model_profile: { provider: strategyForm.value.provider, model: strategyForm.value.model, use_cases: ["strategy_generation"] },
      strategy_spec: baseSpec({ ...strategyForm.value, ...dataForm.value }),
      save: true,
    });
    status.value.strategy = latest.value.validation?.passed ? "通过" : "拦截";
    await loadLeaderboard();
  } catch (err) {
    status.value.strategy = "失败";
    error.value = err.message;
  }
}

async function runExperiment() {
  status.value.experiment = "运行中";
  error.value = "";
  try {
    latest.value = await apiPost("/experiments/run", {
      model_profile: { provider: "template", model: "offline-template", use_cases: ["strategy_generation"] },
      strategy_spec: baseSpec({ ...strategyForm.value, ...dataForm.value, ...experimentForm.value }),
      candidates: Number(experimentForm.value.candidates || 3),
      auto_simulate: Boolean(experimentForm.value.auto_simulate),
    });
    status.value.experiment = "完成";
    await loadLeaderboard();
  } catch (err) {
    status.value.experiment = "失败";
    error.value = err.message;
  }
}

async function loadLeaderboard() {
  leaderboard.value = await apiGet("/leaderboard");
}

onMounted(loadLeaderboard);
watch(() => props.refreshKey, loadLeaderboard);
</script>

<template>
  <div class="page-stack">
    <section class="lab-hero">
      <div>
        <Zap :size="46" />
        <h1>CRYPTO QUANT AI LAB</h1>
        <p>选择模型、生成策略、拉取数据并运行实验。所有流程默认只进入 dry-run 研究环境。</p>
      </div>
      <span>AGENTS: 3 ACTIVE</span>
    </section>

    <div v-if="error" class="notice danger">{{ error }}</div>

    <section class="form-grid">
      <PanelCard title="数据入库" :icon="Database" :aside="status.data">
        <form class="stack-form" @submit.prevent="ingestData">
          <label>交易所<select v-model="dataForm.exchange"><option value="binance">Binance</option><option value="okx">OKX</option><option value="bybit">Bybit</option></select></label>
          <label>市场<select v-model="dataForm.market_type"><option value="futures">永续</option><option value="spot">现货</option></select></label>
          <label>交易对<input v-model="dataForm.symbol" /></label>
          <label>周期<input v-model="dataForm.timeframe" /></label>
          <label>行数<input v-model.number="dataForm.limit" type="number" min="50" max="5000" /></label>
          <button class="primary-btn" type="submit"><Database :size="18" />入库</button>
        </form>
      </PanelCard>

      <PanelCard title="策略生成" :icon="Sparkles" :aside="status.strategy">
        <form class="stack-form" @submit.prevent="generateStrategy">
          <label>供应商<select v-model="strategyForm.provider"><option value="template">Template</option><option value="openai">OpenAI</option><option value="anthropic">Anthropic</option><option value="deepseek">DeepSeek</option></select></label>
          <label>模型<input v-model="strategyForm.model" /></label>
          <label>名称<input v-model="strategyForm.name" /></label>
          <label>目标<textarea v-model="strategyForm.objective"></textarea></label>
          <button class="primary-btn" type="submit"><Sparkles :size="18" />生成</button>
        </form>
      </PanelCard>

      <PanelCard title="自动实验" :icon="FlaskConical" :aside="status.experiment">
        <form class="stack-form" @submit.prevent="runExperiment">
          <label>候选数<input v-model.number="experimentForm.candidates" type="number" min="1" max="10" /></label>
          <label>最大回撤 %<input v-model.number="experimentForm.max_drawdown_pct" type="number" min="1" max="100" /></label>
          <label>最小交易数<input v-model.number="experimentForm.min_trades" type="number" min="0" /></label>
          <label class="checkline"><input v-model="experimentForm.auto_simulate" type="checkbox" />自动模拟</label>
          <button class="primary-btn" type="submit"><Play :size="18" />运行</button>
        </form>
      </PanelCard>
    </section>

    <PanelCard title="最新排行" :icon="FlaskConical">
      <DataTable :rows="leaderboard.slice(0, 8)" :columns="[
        { key: 'strategy_name', label: '策略' },
        { key: 'symbol', label: '交易对' },
        { key: 'total_return_pct', label: '收益' },
        { key: 'max_drawdown_pct', label: '回撤' },
        { key: 'passed', label: '状态' },
      ]">
        <template #total_return_pct="{ row }">{{ Number(row.total_return_pct || 0).toFixed(2) }}%</template>
        <template #max_drawdown_pct="{ row }">{{ Number(row.max_drawdown_pct || 0).toFixed(2) }}%</template>
        <template #passed="{ row }"><StatusBadge :passed="row.passed" /></template>
      </DataTable>
    </PanelCard>
  </div>
</template>
