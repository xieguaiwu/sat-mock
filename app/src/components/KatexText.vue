<script setup>
import { computed } from 'vue'
import katex from 'katex'

const props = defineProps({ text: { type: String, default: '' } })

// $ 定界符启发式（防货币/转义误判）：
//   1) \$ 转义 → 货币符号，不参与配对（输出时还原为 $）
//   2) $ 后紧跟数字或空白 → 货币/孤立符号（$70.00），不作开定界
//   3) 闭定界 $ 前是空白 → 不作闭定界
//   4) 开定界后找“下一个 $”，不满足闭规则则该开定界按文本处理
const DOLLAR = '$'
const ESC = '' // 占位符：转义美元符（输出时还原）

// 单遍扫描 → [[texStart, texEnd, isDisplay], ...]
function scan(t) {
  const pairs = []
  let i = 0
  while (i < t.length) {
    if (t[i] === '\\' && t[i + 1] === DOLLAR) { i += 2; continue }
    if (t[i] !== DOLLAR) { i++; continue }
    const next = t[i + 1]
    if (next === undefined || /\s/.test(next) || /\d/.test(next)) { i++; continue }
    if (next === DOLLAR) {
      // $$ 展示块：找下一个 $$；块内含单 $ 则放弃整块按文本
      let j = i + 2
      while (j < t.length) {
        if (t[j] === '\\' && t[j + 1] === DOLLAR) { j += 2; continue }
        if (t.startsWith('$$', j)) break
        j++
      }
      if (j >= t.length) break
      const tex = t.slice(i + 2, j)
      if (!tex.includes(DOLLAR)) pairs.push([i + 2, j, true, i, j + 2])
      i = j + 2
      continue
    }
    // 单 $ 行内：找下一个 $
    let j = i + 1
    while (j < t.length) {
      if (t[j] === '\\' && t[j + 1] === DOLLAR) { j += 2; continue }
      if (t[j] === DOLLAR) break
      j++
    }
    if (j >= t.length) break
    const prev = t[j - 1]
    if (prev === undefined || /\s/.test(prev)) { i = j + 1; continue }
    pairs.push([i + 1, j, false, i, j + 1])
    i = j + 1
  }
  return pairs
}

// 渲染顺序：$$...$$ 展示块 → $...$ 行内；其余纯文本；保留换行
const parts = computed(() => {
  const t = (props.text || '').replace(/\\\$/g, ESC)
  const out = []
  const pushMath = (tex, display) => {
    let html = ''
    try { html = katex.renderToString(tex, { throwOnError: false, displayMode: display }) }
    catch { html = tex }
    out.push({ type: display ? 'blockmath' : 'math', html })
  }
  const pushText = (v) => out.push({ type: 'text', v: v.split(ESC).join(DOLLAR) })

  const pairs = scan(t)
  let pos = 0
  // openAt/afterClose 记录定界符位置：文本片段不得包含 $ 定界符本身
  for (const [s, e, display, openAt, afterClose] of pairs) {
    if (openAt > pos) pushText(t.slice(pos, openAt))
    pushMath(t.slice(s, e), display)
    pos = afterClose
  }
  if (pos < t.length) pushText(t.slice(pos))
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
/* 长公式横向滚动而非撑破布局 */
.kt-block { overflow-x: auto; }
</style>
