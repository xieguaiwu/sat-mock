<script setup>
import { ref, computed, onMounted } from 'vue'
import { loadPack } from '../loader.js'
import { session, restoreSession, clearSession } from '../store.js'
import KatexText from '../components/KatexText.vue'

const props = defineProps({ packId: String, mode: String })
const err = ref('')
const ready = ref(false)
const noRecord = ref(false)

onMounted(async () => {
  try {
    if (session.packId !== props.packId || session.mode !== props.mode) {
      const pack = await loadPack(props.packId)
      if (!restoreSession(pack, props.mode)) {
        noRecord.value = true
        return
      }
    }
    ready.value = true
  } catch (e) { err.value = String(e) }
})

// —— 评分 ——
function norm(v) { return (v ?? '').toString().trim().toUpperCase() }

// 数值等价：'3.5' 与 '7/2'、'4' 与 '4.0' 视为相同（纯数值形式，1e-9 容差）
function numVal(s) {
  if (typeof s !== 'string') return null
  const t = s.trim()
  let m = t.match(/^-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$/)
  if (m) { const v = Number(t); return Number.isFinite(v) ? v : null }
  m = t.match(/^(-?\d+)\s*\/\s*(-?\d+)$/)
  if (m && Number(m[2]) !== 0) return Number(m[1]) / Number(m[2])
  return null
}

function judge(q) {
  if (q.answer === null || q.answer === undefined || q.answer === '') return 'nokey'
  const a = session.answers[q.qid]
  if (a === undefined || a === null || a === '') return 'omit'
  if (q.type === 'spr') {
    // SCHEMA §4：answer 可用 | 分隔多个可接受形式，answerAlt 亦同
    const acc = [q.answer, ...(q.answerAlt || [])]
      .flatMap(v => (v ?? '').toString().split('|'))
      .map(norm).filter(Boolean)
    const na = norm(a)
    if (acc.includes(na)) return 'correct'
    const nv = numVal(a)
    if (nv !== null && acc.some(x => { const kv = numVal(x); return kv !== null && Math.abs(kv - nv) < 1e-9 })) return 'correct'
    return 'wrong'
  }
  return norm(a) === norm(q.answer) ? 'correct' : 'wrong'
}

const secStats = computed(() => session.sections.map(s => {
  const st = { name: s.name, correct: 0, wrong: 0, omit: 0, nokey: 0, total: s.questions.length,
    domains: {}, questions: [] }
  for (const q of s.questions) {
    const r = judge(q)
    if (r === 'nokey') st.nokey++
    st[r]++
    const d = q.domain || '未分类'
    st.domains[d] = st.domains[d] || { correct: 0, total: 0 }
    st.domains[d].total++
    if (r === 'correct') st.domains[d].correct++
    st.questions.push({ q, result: r, user: session.answers[q.qid] })
  }
  return st
}))

const totals = computed(() => secStats.value.reduce(
  (a, s) => ({ correct: a.correct + s.correct, wrong: a.wrong + s.wrong, omit: a.omit + s.omit,
    nokey: (a.nokey || 0) + (s.nokey || 0), total: a.total + s.total }),
  { correct: 0, wrong: 0, omit: 0, nokey: 0, total: 0 }))

// 分数估算（粗略线性映射，仅参考；官方等值表不公开）
// 单科 200-800（base 200 + 600*正确率），总分 400-1600，与页面披露一致
const scoreEstimate = computed(() => {
  const math = secStats.value.filter(s => /math|数学/i.test(s.name))
  const rw = secStats.value.filter(s => /reading|阅读|rw/i.test(s.name))
  const raw = a => a.reduce((x, s) => x + s.correct, 0)
  const tot = a => a.reduce((x, s) => x + s.total - (s.nokey || 0), 0)
  const est = (rawV, totV) => totV ? Math.round(200 + 600 * rawV / totV) : null
  const mEst = math.length ? est(raw(math), tot(math)) : null
  const rEst = rw.length ? est(raw(rw), tot(rw)) : null
  return {
    math: mEst,
    rw: rEst,
    total: (mEst !== null && rEst !== null) ? mEst + rEst : null
  }
})

// 错题导出（供后续错题本/重练）
function exportWrong() {
  const wrong = []
  for (const s of secStats.value) for (const it of s.questions) {
    if (it.result === 'correct') continue
    wrong.push({
      packId: props.packId, section: s.name, qid: it.q.qid, result: it.result,
      userAnswer: it.user ?? null, correctAnswer: it.q.answer,
      stem: it.q.stem, options: it.q.options, passage: it.q.passage,
      domain: it.q.domain, skill: it.q.skill
    })
  }
  const blob = new Blob([JSON.stringify({ packId: props.packId, exportedAt: new Date().toISOString(), wrong }, null, 2)], { type: 'application/json' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `wrong-${props.packId}-${props.mode}.json`
  a.click()
}

const openReview = ref(false)
const reviewFilter = ref('wrong') // wrong | all | flag
const reviewList = computed(() => {
  const out = []
  for (const s of secStats.value) for (const it of s.questions) {
    if (reviewFilter.value === 'wrong' && it.result === 'correct') continue
    if (reviewFilter.value === 'flag' && !session.flags[it.q.qid]) continue
    out.push({ ...it, sec: s.name })
  }
  return out
})

function restartSame() {
  clearSession(props.packId, props.mode)
  location.hash = '#/'
}
</script>

<template>
  <div class="report" v-if="ready">
    <header class="rp-head">
      <h1>模考报告 · {{ session.pack?.title }}</h1>
      <div class="rp-actions">
        <button class="btn ghost" @click="exportWrong">导出错题 JSON</button>
        <button class="btn ghost" @click="restartSame">重考这套</button>
        <a class="btn ghost" href="#/">返回题库</a>
      </div>
    </header>

    <div class="cards">
      <div class="card total-card">
        <div class="big">{{ totals.correct }} / {{ totals.total }}</div>
        <div class="lab">答对 / 总题数</div>
        <div class="mini">错 {{ totals.wrong }} · 空 {{ totals.omit }}<template v-if="totals.nokey"> · 无答案键 {{ totals.nokey }}（不计分）</template></div>
      </div>
      <div class="card" v-for="s in secStats" :key="s.name">
        <div class="card-t">{{ s.name }}</div>
        <div class="bar">
          <span class="b-ok" :style="{width: (s.total ? s.correct/s.total*100 : 0)+'%'}"></span>
          <span class="b-no" :style="{width: (s.total ? s.wrong/s.total*100 : 0)+'%'}"></span>
        </div>
        <div class="mini">对 {{ s.correct }} · 错 {{ s.wrong }} · 空 {{ s.omit }}<template v-if="s.nokey"> · 无答案键 {{ s.nokey }}</template></div>
        <div class="domains">
          <div v-for="(d, dn) in s.domains" :key="dn" class="dom-row">
            <span class="dom-n">{{ dn }}</span>
            <span class="dom-v">{{ d.correct }}/{{ d.total }}</span>
          </div>
        </div>
      </div>
      <div class="card" v-if="scoreEstimate.math || scoreEstimate.rw">
        <div class="card-t">分数估算（粗略）</div>
        <div class="big">{{ scoreEstimate.total ?? (scoreEstimate.math ?? scoreEstimate.rw) }}</div>
        <div class="mini">RW {{ scoreEstimate.rw ?? '—' }} · Math {{ scoreEstimate.math ?? '—' }}</div>
        <div class="disc">线性近似，非官方等值；官方 400-1600 换算表不公开</div>
      </div>
    </div>

    <div class="review-sec">
      <div class="rv-head">
        <h2>逐题回顾</h2>
        <div class="rv-filter">
          <label :class="{ on: reviewFilter === 'wrong' }"><input type="radio" value="wrong" v-model="reviewFilter" /> 错题+空题</label>
          <label :class="{ on: reviewFilter === 'flag' }"><input type="radio" value="flag" v-model="reviewFilter" /> 标记题</label>
          <label :class="{ on: reviewFilter === 'all' }"><input type="radio" value="all" v-model="reviewFilter" /> 全部</label>
        </div>
      </div>
      <div class="rv-item" v-for="it in reviewList" :key="it.sec + it.q.qid">
        <div class="rv-meta">
          <span class="rv-badge" :class="it.result">{{ it.result === 'correct' ? '✓ 对' : it.result === 'wrong' ? '✗ 错' : it.result === 'nokey' ? '? 无键' : '— 空' }}</span>
          <span class="rv-qid">{{ it.q.qid }}</span>
          <span class="rv-sec">{{ it.sec }}</span>
          <span class="rv-ans">你的答案: <b>{{ it.user ?? '未作答' }}</b> · 正确: <b>{{ it.q.answer ?? '未配答案' }}</b></span>
          <span class="rv-skill" v-if="it.q.skill || it.q.domain">{{ it.q.domain }}<template v-if="it.q.skill"> / {{ it.q.skill }}</template></span>
        </div>
        <div class="rv-stem"><KatexText :text="it.q.stem" /></div>
        <div class="fig-note" v-if="it.q.figureNote">📐 {{ it.q.figureNote }}</div>
        <div class="rv-opts" v-if="it.q.options?.length">
          <div v-for="o in it.q.options" :key="o.label" class="rv-opt"
               :class="{ ok: o.label === it.q.answer, bad: o.label === it.user && it.q.answer !== it.user }">
            <b>{{ o.label }}</b> <KatexText :text="o.text" />
          </div>
        </div>
      </div>
      <div v-if="!reviewList.length" class="center-note">没有符合筛选条件的题目 🎉</div>
    </div>
  </div>
  <div v-else-if="err" class="center-note">加载失败：{{ err }}</div>
  <div v-else-if="noRecord" class="center-note">未找到该会话的答题记录（可能已重考或清除）— <a href="#/">返回题库</a></div>
  <div v-else class="center-note">生成报告中…</div>
</template>

<style scoped>
.report { max-width: 1000px; margin: 0 auto; padding: 26px 20px 70px; }
.rp-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; }
.rp-head h1 { font-size: 24px; margin: 0; }
.rp-actions { display: flex; gap: 8px; }
.btn { border: none; border-radius: 20px; padding: 8px 16px; font-size: 13px; cursor: pointer; text-decoration: none; display: inline-block; }
.btn.ghost { background: #eef1f5; color: #37465c; }
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; margin: 22px 0; }
.card { background: #fff; border: 1px solid #dde3ea; border-radius: 14px; padding: 18px; }
.card-t { font-weight: 650; margin-bottom: 8px; }
.big { font-size: 34px; font-weight: 750; }
.lab { color: #67788c; font-size: 13px; }
.mini { color: #51617a; font-size: 13px; margin-top: 6px; }
.disc { color: #9aa7b6; font-size: 11.5px; margin-top: 8px; }
.bar { display: flex; height: 10px; border-radius: 6px; overflow: hidden; background: #eef1f5; margin: 6px 0; }
.b-ok { background: #4d9d5f; }
.b-no { background: #d96b62; }
.domains { margin-top: 10px; }
.dom-row { display: flex; justify-content: space-between; font-size: 12.5px; padding: 2px 0; color: #51617a; }
.review-sec { margin-top: 26px; }
.rv-head { display: flex; align-items: center; gap: 18px; flex-wrap: wrap; }
.rv-head h2 { font-size: 19px; }
.rv-filter label { margin-right: 10px; color: #51617a; cursor: pointer; font-size: 13.5px; }
.rv-filter label.on { color: #2456c4; font-weight: 600; }
.rv-item { background: #fff; border: 1px solid #dde3ea; border-radius: 12px; padding: 14px 18px; margin: 10px 0; }
.rv-meta { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; font-size: 13px; color: #51617a; }
.rv-badge { border-radius: 14px; padding: 2px 10px; font-size: 12px; font-weight: 650; }
.rv-badge.correct { background: #dcead9; color: #2f5e2a; }
.rv-badge.wrong { background: #fdecec; color: #b3261e; }
.rv-badge.omit { background: #eef1f5; color: #67788c; }
.rv-badge.nokey { background: #f3ecda; color: #8a6d1a; }
.rv-qid { font-weight: 700; color: #1c2733; }
.rv-skill { margin-left: auto; }
.rv-stem { margin: 10px 0 8px; font-size: 14.5px; }
.fig-note { color: #8b6d1a; background: #fdf9ec; border: 1px dashed #e3d19a; border-radius: 8px; padding: 6px 10px; font-size: 12.5px; margin: 6px 0; }
.rv-opt { padding: 6px 10px; border-radius: 8px; font-size: 13.5px; margin: 3px 0; }
.rv-opt.ok { background: #e5f2e4; }
.rv-opt.bad { background: #fdecec; }
</style>
