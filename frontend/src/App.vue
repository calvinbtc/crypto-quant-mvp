<script setup>
import { computed, ref } from "vue";
import { useRoute } from "vue-router";

import SidebarNav from "./components/SidebarNav.vue";
import TopBar from "./components/TopBar.vue";

const route = useRoute();
const refreshKey = ref(0);

const pageTitle = computed(() => route.meta.title || "Dashboard");

function refresh() {
  refreshKey.value += 1;
}
</script>

<template>
  <div class="app-shell">
    <SidebarNav />
    <main class="main-shell">
      <TopBar :title="pageTitle" @refresh="refresh" />
      <RouterView :refresh-key="refreshKey" />
    </main>
  </div>
</template>
