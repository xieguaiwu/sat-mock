<script setup>
import { computed } from 'vue'
import katex from 'katex'

const props = defineProps({ text: { type: String, default: '' } })

// 渲染顺序：$$...$$ 展示块 → $...$ 行内；其余纯文本；保留换行
const parts = computed(() => {
  const t = props.text || ''
  const out = []
  const pushMath = (tex, display) => {
    let html = ''
    try { html = katex.renderToString(tex, { throwOnError: false, displayMode: display }) }
    catch { html = tex }
    out.push({ type: display ? 'blockmath' : 'math', html })
  }
  let rest = t
  let last = 0
  // 先扫 $$ 块
  const blocks = []
  let i = 0
  while ((i = t.indexOf('$$', last)) !== -1) {
    const j = t.indexOf('$$', i + 2)
    if (j === -1) break
    blocks.push([i, j + 2, t.slice(i + 2, j)])
    last = j + 2
  }
  if (!blocks.length) {
    // 仅行内 $...$
    last = 0
    while ((i = t.indexOf('$', last)) !== -1) {
      const j = t.indexOf('$', i + 1)
      if (j === -1) break
      if (i > last) out.push({ type: 'text', v: t.slice(last, i) })
      pushMath(t.slice(i + 1, j), false)
      last = j + 1
    }
    if (last < t.length) out.push({ type: 'text', v: t.slice(last) })
    return out
  }
  // 有 $$ 块：块间文本再做行内扫描
  let pos = 0
  for (const [s, e, tex] of blocks) {
    if (s > pos) {
      const mid = t.slice(pos, s)
      let l2 = 0, k2
      while ((k2 = mid.indexOf('$', l2)) !== -1) {
        const j2 = mid.indexOf('$', k2 + 1)
        if (j2 === -1) break
        if (k2 > l2) out.push({ type: 'text', v: mid.slice(l2, k2) })
        pushMath(mid.slice(k2 + 1, j2), false)
        l2 = j2 + 1
      }
      if (l2 < mid.length) out.push({ type: 'text', v: mid.slice(l2) })
    }
    pushMath(tex, true)
    pos = e
  }
  if (pos < t.length) out.push({ type: 'text', v: t.slice(pos) })
  return out
})
</script>

<template>
  <span class="kt" style="white-space: pre-wrap">
    <template v-for="(p, k) in parts" :key="k">
      <span v-if="p.type === 'text'">{{ p.v }}</span>
      <span v-else-if="p.type === 'math'" class="kt-math" v-html="p.html"></span>
      <span v-else class="kt-block" v-html="p.html"></span>
    </template>
  </span>
</template>

<style>
.kt-math .katex { font-size: 1.02em; }
.kt { line-height: 1.65; }
.kt-block { display: block; text-align: center; margin: 8px 0; }
.kt-block .katex-display { margin: 0; }
</style>
