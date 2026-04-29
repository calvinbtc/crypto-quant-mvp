import { createRouter, createWebHashHistory } from "vue-router";

const routes = [
  {
    path: "/",
    name: "dashboard",
    component: () => import("./views/Dashboard.vue"),
    meta: { title: "Dashboard" },
  },
  {
    path: "/ai",
    name: "ai",
    component: () => import("./views/AiStrategy.vue"),
    meta: { title: "AI 策略" },
  },
  {
    path: "/scripts",
    name: "scripts",
    component: () => import("./views/ScriptLab.vue"),
    meta: { title: "指标脚本" },
  },
  {
    path: "/assistant",
    name: "assistant",
    component: () => import("./views/TradingAssistant.vue"),
    meta: { title: "交易助手" },
  },
  {
    path: "/leaderboard",
    name: "leaderboard",
    component: () => import("./views/Leaderboard.vue"),
    meta: { title: "排行榜" },
  },
  { path: "/runs", redirect: "/assistant" },
  { path: "/adapter", redirect: "/scripts" },
  { path: "/workspace", redirect: "/ai" },
  { path: "/:pathMatch(.*)*", redirect: "/" },
];

export default createRouter({
  history: createWebHashHistory(),
  routes,
});
