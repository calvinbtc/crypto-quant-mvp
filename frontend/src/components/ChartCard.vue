<script setup>
import * as echarts from "echarts";
import { onBeforeUnmount, onMounted, ref, watch } from "vue";

const props = defineProps({
  option: { type: Object, required: true },
  empty: { type: Boolean, default: false },
});

const chartEl = ref(null);
let chart;

function render() {
  if (!chart && chartEl.value) {
    chart = echarts.init(chartEl.value);
  }
  if (chart) {
    chart.setOption(props.option, true);
    chart.resize();
  }
}

onMounted(() => {
  render();
  window.addEventListener("resize", render);
});

watch(() => props.option, render, { deep: true });

onBeforeUnmount(() => {
  window.removeEventListener("resize", render);
  chart?.dispose();
});
</script>

<template>
  <div class="chart-wrap">
    <div ref="chartEl" class="chart-canvas"></div>
    <div v-if="empty" class="empty-overlay">暂无数据</div>
  </div>
</template>
