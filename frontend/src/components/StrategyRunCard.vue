<script setup>
import { Building2, MoreVertical } from "lucide-vue-next";

defineProps({
  strategy: { type: Object, required: true },
  active: { type: Boolean, default: false },
});
</script>

<template>
  <article class="strategy-run-card" :class="{ active }">
    <div class="exchange-tag">
      <Building2 :size="15" />
      {{ strategy.spec?.exchange || strategy.exchange || "binance" }}
    </div>
    <button class="ghost-more" type="button" title="更多">
      <MoreVertical :size="20" />
    </button>
    <strong>{{ strategy.name || strategy.strategy_name }}</strong>
    <span>{{ strategy.spec?.symbol || strategy.symbol || "BTC/USDT:USDT" }}</span>
    <em>{{ strategy.status || "Ready" }}</em>
  </article>
</template>
