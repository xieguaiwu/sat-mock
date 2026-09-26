<script setup>
import { ref, onMounted } from 'vue'
import { listPacks, loadPack } from '../loader.js'
import { startSession, restoreMeta, clearSession } from '../store.js'

const packs = ref([])
const selected = ref(null)   // pack 对象（加载后）
const mode = ref('full')
const timed = ref(true)
const err = ref('')

onMounted(async () => {
  try {
    const list = await listPacks()
    packs.value = list
  } catch (e) { err.value = String(e) }
})

async function pick(p) {
  err.value = ''
  try { selected.value = await loadPack(p.packId) }
  catch (e) { err.value = String(e) }
}

function secCount(pack, m) {
  if (!pack) return 0
  return pack.sections.filter(s =>
    m === 'full' ? true :
    m === 'rw' ? /reading|阅读|rw/i.test(s.name) :
    /math|数学/i.test(s.name)
  ).length
}
function qCount(pack, m) {
  return pack.sections.filter(s =>
    m === 'full' ? true :
    m === 'rw' ? /reading|阅读|rw/i.test(s.name) :
    /math|数学/i.test(s.name)
  ).reduce((n, s) => n + s.questions.length, 0)
}

function begin(fresh) {
  const pack = selected.value
  if (fresh) clearSession(pack.packId, mode.value)
  const saved = !fresh && restoreMeta(pack.packId, mode.value)
  if (saved && !saved.finished && saved.secIdx != null) {
    // 有存档 → 直接进考试页，由 Test.vue 恢复
    location.hash = `#/test/${pack.packId}/${mode.value}`
    return
  }
  startSession(pack, mode.value, timed.value)
  location.hash = `#/test/${pack.packId}/${mode.value}`
}
</script>

<template>
  <div class="home">
    <header class="hero">
      <h1>SAT 本地模考</h1>
      <p class="sub">Bluebook 风格 · 真题离线作答 · 数据全部本地</p>
    </header>

    <div class="pack-grid" v-if="!selected">
      <div v-if="err" class="err">{{ err }}</div>
      <div v-if="!packs.length && !err" class="center-note">没有找到题库 pack — 请先运行 <code>npm run sync-packs</code> 并确认 ../data/packs/ 下有 pack.json</div>
      <div class="pack-card" v-for="p in packs" :key="p.packId" @click="pick(p)">
        <div class="pack-title">{{ p.title }}</div>
        <div class="pack-meta">
          <span class="chip">{{ p.subject === 'math' ? '数学' : p.subject === 'rw' ? '阅读语法' : '全科' }}</span>
          <span>{{ (p.sections || []).length }} 个模块</span>
          <span>{{ (p.sections || []).reduce((n, s) => n + s.questions.length, 0) }} 题</span>
        </div>
        <div class="pack-src">{{ p.source || '' }}</div>
      </div>
    </div>

    <div class="setup" v-else>
      <button class="linkback" @click="selected = null">← 返回题库</button>
      <h2>{{ selected.title }}</h2>

      <div class="opt-group">
        <div class="opt-label">考试范围</div>
        <label class="radio" :class="{ on: mode === 'full' }">
          <input type="radio" value="full" v-model="mode" /> 全套（{{ secCount(selected, 'full') }} 模块 / {{ qCount(selected, 'full') }} 题）
        </label>
        <label class="radio" :class="{ on: mode === 'rw' }" v-if="secCount(selected, 'rw')">
          <input type="radio" value="rw" v-model="mode" /> 仅阅读语法（{{ secCount(selected, 'rw') }} 模块 / {{ qCount(selected, 'rw') }} 题）
        </label>
        <label class="radio" :class="{ on: mode === 'math' }" v-if="secCount(selected, 'math')">
          <input type="radio" value="math" v-model="mode" /> 仅数学（{{ secCount(selected, 'math') }} 模块 / {{ qCount(selected, 'math') }} 题）
        </label>
      </div>

      <div class="opt-group">
        <div class="opt-label">计时</div>
        <label class="radio" :class="{ on: timed }"><input type="checkbox" v-model="timed" /> 计时模式（每模块独立倒计时，到时自动收卷）</label>
      </div>

      <div class="btn-row">
        <button class="btn primary" @click="begin(false)">开始 / 继续作答</button>
        <button class="btn ghost" @click="begin(true)">重头开始（清空本题记录）</button>
      </div>
      <p class="hint">Bluebook 规则：模块提交后<b>不可返回</b>修改；本应用答案仅保存在本机浏览器。</p>
    </div>
  </div>
</template>

<style scoped>
.home { max-width: 980px; margin: 0 auto; padding: 28px 20px 60px; }
.hero h1 { margin: 8px 0 4px; font-size: 30px; }
.hero .sub { color: #67788c; margin: 0 0 28px; }
.pack-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 14px; }
.pack-card { background: #fff; border: 1px solid #dde3ea; border-radius: 14px; padding: 18px; cursor: pointer; transition: .15s; }
.pack-card:hover { border-color: #2456c4; box-shadow: 0 4px 18px rgba(36,86,196,.10); transform: translateY(-1px); }
.pack-title { font-weight: 650; font-size: 16px; margin-bottom: 8px; }
.pack-meta { display: flex; gap: 10px; align-items: center; color: #51617a; font-size: 13px; }
.chip { background: #e8eefb; color: #2456c4; border-radius: 20px; padding: 2px 10px; font-size: 12px; }
.pack-src { color: #8b98a9; font-size: 12px; margin-top: 10px; }
.setup { background: #fff; border: 1px solid #dde3ea; border-radius: 16px; padding: 26px; max-width: 560px; margin: 0 auto; }
.setup h2 { margin: 10px 0 22px; }
.opt-group { margin-bottom: 20px; }
.opt-label { font-weight: 600; margin-bottom: 8px; color: #37465c; }
.radio { display: block; padding: 9px 12px; border: 1px solid #dde3ea; border-radius: 10px; margin-bottom: 6px; cursor: pointer; }
.radio.on { border-color: #2456c4; background: #f4f8ff; }
.btn-row { display: flex; gap: 10px; margin-top: 24px; }
.btn { border: none; border-radius: 24px; padding: 11px 22px; font-size: 15px; cursor: pointer; }
.btn.primary { background: #2456c4; color: #fff; }
.btn.primary:hover { background: #1d47a6; }
.btn.ghost { background: #eef1f5; color: #37465c; }
.linkback { background: none; border: none; color: #2456c4; cursor: pointer; padding: 0; font-size: 14px; }
.hint { color: #8b98a9; font-size: 13px; margin-top: 16px; }
.err { color: #b3261e; }
code { background: #eef1f5; border-radius: 4px; padding: 1px 6px; }
</style>
