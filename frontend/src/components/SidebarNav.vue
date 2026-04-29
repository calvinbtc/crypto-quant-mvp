<script setup>
import {
  BarChart3,
  Bot,
  Gauge,
  LineChart,
  ScrollText,
  Settings,
  Zap,
} from "lucide-vue-next";

const navItems = [
  { to: "/", label: "Dashboard", icon: Gauge },
  { to: "/ai", label: "AI 策略", icon: Zap },
  { to: "/scripts", label: "指标脚本", icon: LineChart },
  { to: "/assistant", label: "交易助手", icon: Bot },
  { to: "/leaderboard", label: "排行榜", icon: BarChart3 },
];
</script>

<template>
  <aside class="sidebar">
    <div class="brand-block">
      <div class="brand-mark">CQ</div>
      <div>
        <h1>Crypto Quant</h1>
        <p>量化编排台</p>
      </div>
    </div>

    <nav class="sidebar-nav">
      <RouterLink v-for="item in navItems" :key="item.to" :to="item.to">
        <component :is="item.icon" :size="20" />
        <span>{{ item.label }}</span>
      </RouterLink>
    </nav>

    <div class="sidebar-footer">
      <div class="footer-card">
        <ScrollText :size="18" />
        <div>
          <strong>Dry-run only</strong>
          <span>研究环境 · 不触发实盘</span>
        </div>
      </div>
      <div class="footer-links">
        <Settings :size="17" />
        <span>系统设置</span>
      </div>
      <p>© 2026 Crypto Quant MVP</p>
    </div>
  </aside>
</template>
