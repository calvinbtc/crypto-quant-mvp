<script setup>
import { FileInput, ShieldCheck, SlidersHorizontal } from "lucide-vue-next";
import { ref } from "vue";

import { apiPost, baseSpec } from "../api";
import PanelCard from "../components/PanelCard.vue";

const defaultCode = `# @param short_window int 5 2 20 短均线
# @param long_window int 20 10 100 长均线
# @risk max_drawdown 0.15
df["short_ma"] = df["close"].rolling(short_window).mean()
df["long_ma"] = df["close"].rolling(long_window).mean()
df["cross"] = df["short_ma"] > df["long_ma"]
df["cross_prev"] = df["cross"].shift(1).fillna(False)
df["buy"] = df["cross"] & ~df["cross_prev"]
df["sell"] = ~df["cross"] & df["cross_prev"]
output = {
    "name": "均线交叉",
    "plots": {"short_ma": {"color": "blue"}, "long_ma": {"color": "orange"}},
    "signals": {"buy": "buy", "sell": "sell"},
}
`;

const form = ref({ name: "QuantDinger MA", symbol: "BTC/USDT:USDT", timeframe: "5m", code: defaultCode });
const report = ref(null);
const artifact = ref(null);
const status = ref("就绪");
const error = ref("");

async function importScript() {
  status.value = "检查中";
  error.value = "";
  try {
    const result = await apiPost("/strategies/quantdinger/import", {
      name: form.value.name,
      code: form.value.code,
      strategy_spec: baseSpec({
        name: form.value.name,
        symbol: form.value.symbol,
        timeframe: form.value.timeframe,
        objective: "QuantDinger 风格信号脚本导入",
        prompt_context: "脚本使用 df['buy'] 与 df['sell'] 作为信号列。",
      }),
      save: true,
    });
    report.value = result.compatibility;
    artifact.value = result.artifact;
    status.value = result.artifact ? "已导入" : "未通过";
  } catch (err) {
    status.value = "失败";
    error.value = err.message;
  }
}
</script>

<template>
  <div class="page-stack">
    <section class="split-lab">
      <PanelCard title="QuantDinger 指标脚本" :icon="FileInput" :aside="status">
        <form class="script-form" @submit.prevent="importScript">
          <div class="inline-fields">
            <label>名称<input v-model="form.name" /></label>
            <label>交易对<input v-model="form.symbol" /></label>
            <label>周期<input v-model="form.timeframe" /></label>
          </div>
          <label>脚本<textarea v-model="form.code" class="code-editor" spellcheck="false"></textarea></label>
          <button class="primary-btn" type="submit"><FileInput :size="18" />导入为策略</button>
        </form>
      </PanelCard>

      <aside class="analysis-panel">
        <PanelCard title="安全与质量" :icon="ShieldCheck">
          <div v-if="!report" class="empty-state">导入前会检查信号列、参数注解、风控注解和危险代码。</div>
          <template v-else>
            <div class="score-card" :class="report.passed ? 'ok' : 'bad'">
              <span>QUALITY SCORE</span>
              <strong>{{ Number(report.quality_score || 0).toFixed(1) }}</strong>
              <em>{{ report.passed ? "通过" : "拦截" }}</em>
            </div>
            <div class="mini-grid">
              <div><span>信号列</span><strong>{{ (report.signal_columns || []).join(", ") || "-" }}</strong></div>
              <div><span>参数</span><strong>{{ report.parameters?.length || 0 }}</strong></div>
              <div><span>风控</span><strong>{{ report.risk_hints?.length || 0 }}</strong></div>
              <div><span>产物</span><strong>{{ artifact?.name || "无" }}</strong></div>
            </div>
          </template>
        </PanelCard>

        <PanelCard title="参数空间" :icon="SlidersHorizontal">
          <div v-if="!report?.parameters?.length" class="empty-state">暂无参数注解</div>
          <div v-for="param in report.parameters" v-else :key="param.name" class="param-row">
            <strong>{{ param.name }}</strong>
            <span>{{ param.kind }} · 默认 {{ param.default }} · {{ param.min_value }}-{{ param.max_value }}</span>
          </div>
        </PanelCard>

        <div v-if="error" class="notice danger">{{ error }}</div>
        <div v-if="report?.errors?.length" class="message-list danger">
          <strong>错误</strong>
          <span v-for="item in report.errors" :key="item">{{ item }}</span>
        </div>
        <div v-if="report?.warnings?.length" class="message-list warn">
          <strong>提示</strong>
          <span v-for="item in report.warnings" :key="item">{{ item }}</span>
        </div>
      </aside>
    </section>
  </div>
</template>
