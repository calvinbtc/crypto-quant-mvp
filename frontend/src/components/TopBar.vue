<script setup>
import { Globe2, Menu, RefreshCw, Settings } from "lucide-vue-next";

defineProps({
  title: { type: String, default: "Dashboard" },
});

defineEmits(["refresh"]);
</script>

<template>
  <header class="topbar">
    <div class="topbar-left">
      <button class="toolbar-icon" type="button" title="菜单">
        <Menu :size="25" />
      </button>
      <button class="toolbar-icon" type="button" title="刷新" @click="$emit('refresh')">
        <RefreshCw :size="25" />
      </button>
      <div class="page-title">
        <span>Crypto Quant MVP</span>
        <strong>{{ title }}</strong>
      </div>
    </div>
    <div class="topbar-right">
      <span class="system-pill">SYSTEM: <strong>ONLINE</strong></span>
      <button class="toolbar-icon" type="button" title="语言">
        <Globe2 :size="22" />
      </button>
      <button class="toolbar-icon" type="button" title="设置">
        <Settings :size="22" />
      </button>
    </div>
  </header>
</template>
