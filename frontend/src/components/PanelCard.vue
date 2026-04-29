<script setup>
defineProps({
  title: { type: String, required: true },
  icon: { type: Object, default: null },
  aside: { type: String, default: "" },
});
</script>

<template>
  <section class="panel-card">
    <header class="panel-title">
      <div>
        <component :is="icon" v-if="icon" :size="19" />
        <h2>{{ title }}</h2>
      </div>
      <span v-if="aside">{{ aside }}</span>
    </header>
    <slot />
  </section>
</template>
