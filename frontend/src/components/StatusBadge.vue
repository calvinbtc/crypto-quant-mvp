<script setup>
defineProps({
  passed: { type: Boolean, default: true },
  label: { type: String, default: "" },
});
</script>

<template>
  <span class="status-badge" :class="passed ? 'success' : 'danger'">
    {{ label || (passed ? "通过" : "拦截") }}
  </span>
</template>
