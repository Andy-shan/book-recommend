<script setup lang="ts">
import AppHeader from '@/components/AppHeader.vue'
</script>

<template>
  <div class="app-shell">
    <AppHeader />
    <main class="app-main">
      <router-view />
    </main>
    <footer class="app-footer">
      <span>书海 · 图书推荐系统</span>
      <span class="app-footer__sep">|</span>
      <span>ItemCF 协同过滤 + 热门榜冷启动</span>
    </footer>
  </div>
</template>
