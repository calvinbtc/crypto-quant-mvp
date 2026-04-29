<script setup>
defineProps({
  title: { type: String, required: true },
  value: { type: String, required: true },
  subtitle: { type: String, default: "" },
  tone: { type: String, default: "blue" },
  icon: { type: Object, default: null },
  featured: { type: Boolean, default: false },
});
</script>

<template>
  <article class="metric-card" :class="[{ featured }, `tone-${tone}`]">
    <div class="metric-head">
      <span class="metric-icon">
        <component :is="icon" v-if="icon" :size="22" />
      </span>
      <span>{{ title }}</span>
    </div>
    <strong>{{ value }}</strong>
    <p>{{ subtitle }}</p>
  </article>
</template>
