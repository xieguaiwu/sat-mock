<script setup>
// 渲染 markdown 管道表格：|a|b| 行，第二行若是 ---|--- 视为表头分隔
import { computed } from 'vue'
const props = defineProps({ table: { type: String, default: '' } })

const rows = computed(() => {
  const lines = (props.table || '').split('\n').map(l => l.trim()).filter(Boolean)
  const parsed = lines
    .filter(l => l.includes('|'))
    .map(l => l.replace(/^\||\|$/g, '').split('|').map(c => c.trim()))
    .filter(cells => !cells.every(c => /^:?-{2,}:?$/.test(c)))
  // 第二行全为分隔单元格时才视为表头行；否则整表作无表头数据处理
  const sepRow = cells => cells.length > 0 && cells.every(c => /^:?-{2,}:?$/.test(c))
  const body = parsed.filter(cells => !sepRow(cells))
  const header = (parsed.length >= 2 && sepRow(parsed[1])) ? parsed[0] : null
  return { header, body: header ? parsed.slice(2) : body }
})
const hasHeader = computed(() => (rows.value.length > 1))
</script>

<template>
  <table class="mk-table" v-if="rows.header || rows.body.length">
    <thead v-if="rows.header">
      <tr><th v-for="(c, i) in rows.header" :key="i">{{ c }}</th></tr>
    </thead>
    <tbody>
      <tr v-for="(r, ri) in rows.body" :key="ri">
        <td v-for="(c, ci) in r" :key="ci">{{ c }}</td>
      </tr>
    </tbody>
  </table>
</template>

<style>
.mk-table { border-collapse: collapse; margin: 10px 0; font-size: 0.95em; }
.mk-table th, .mk-table td { border: 1px solid #b8bfc9; padding: 5px 12px; text-align: center; }
.mk-table th { background: #eef1f5; font-weight: 600; }
</style>
