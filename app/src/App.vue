<script setup>
import { ref, onMounted } from 'vue'
import Home from './views/Home.vue'
import Test from './views/Test.vue'
import Report from './views/Report.vue'

const route = ref(window.location.hash || '#/')
function onHash() { route.value = window.location.hash || '#/' }
onMounted(() => window.addEventListener('hashchange', onHash))

function parseRoute() {
  const h = route.value.replace(/^#\//, '')
  const [page, a, b] = h.split('/')
  return { page: page || 'home', a, b }
}
</script>

<template>
  <div class="app-shell">
    <Home v-if="parseRoute().page === 'home'" />
    <Test v-else-if="parseRoute().page === 'test'" :packId="parseRoute().a" :mode="parseRoute().b || 'full'" />
    <Report v-else-if="parseRoute().page === 'report'" :packId="parseRoute().a" :mode="parseRoute().b || 'full'" />
    <div v-else class="center-note">404 — <a href="#/">返回首页</a></div>
  </div>
</template>

<style>
* { box-sizing: border-box; }
body { margin: 0; font-family: 'Segoe UI', 'PingFang SC', 'Noto Sans CJK SC', sans-serif; background: #f4f6f9; color: #1c2733; }
.app-shell { min-height: 100vh; }
.center-note { text-align: center; padding: 80px 20px; color: #67788c; }
a { color: #2456c4; }
button { font-family: inherit; }
</style>
