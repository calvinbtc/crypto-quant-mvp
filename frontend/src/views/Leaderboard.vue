<script setup>
import { Trophy } from "lucide-vue-next";
import { onMounted, ref, watch } from "vue";

import { apiGet } from "../api";
import DataTable from "../components/DataTable.vue";
import PanelCard from "../components/PanelCard.vue";
import StatusBadge from "../components/StatusBadge.vue";

const props = defineProps({
  refreshKey: { type: Number, default: 0 },
});

const rows = ref([]);
const error = ref("");

async function load() {
  error.value = "";
  try {
    rows.value = await apiGet("/leaderboard");
  } catch (err) {
    error.value = err.message;
  }
}

onMounted(load);
watch(() => props.refreshKey, load);
</script>

<template>
  <div class="page-stack">
    <PanelCard title="策略排行榜" :icon="Trophy" :aside="`${rows.length} 条`">
      <div v-if="error" class="notice danger">{{ error }}</div>
      <DataTable :rows="rows" :columns="[
        { key: 'strategy_name', label: '策略' },
        { key: 'symbol', label: '交易对' },
        { key: 'timeframe', label: '周期' },
        { key: 'total_return_pct', label: '收益' },
        { key: 'max_drawdown_pct', label: '回撤' },
        { key: 'sharpe', label: 'Sharpe' },
        { key: 'trade_count', label: '交易数' },
        { key: 'passed', label: '状态' },
      ]">
        <template #total_return_pct="{ row }">{{ Number(row.total_return_pct || 0).toFixed(2) }}%</template>
        <template #max_drawdown_pct="{ row }">{{ Number(row.max_drawdown_pct || 0).toFixed(2) }}%</template>
        <template #sharpe="{ row }">{{ Number(row.sharpe || 0).toFixed(2) }}</template>
        <template #passed="{ row }"><StatusBadge :passed="row.passed" /></template>
      </DataTable>
    </PanelCard>
  </div>
</template>
