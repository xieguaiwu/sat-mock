<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { loadPack } from '../loader.js'
import {
  session, persist, restoreSession, startSession, currentSection, goToSection
} from '../store.js'
import KatexText from '../components/KatexText.vue'
import MarkdownTable from '../components/MarkdownTable.vue'

const props = defineProps({ packId: String, mode: String })
const err = ref('')
const ready = ref(false)
const qIdx = ref(0)            // 当前模块内题号 0-based
const now = ref(Date.now())
const interstitial = ref(false) // 模块间隙页
const autoSubmitted = ref(false) // 间隙页是否因“计时到点”自动收卷
const confirmSubmit = ref(false)
let timer = null
let submitting = false          // 收卷/跳模块防重入（双击、计时与手动竞态）

const sec = computed(() => currentSection())
const q = computed(() => sec.value?.questions[qIdx.value] || null)

// 模块切换后题号防越界（题库更新/存档与新 pack 长度不一致）
watch(sec, (s) => {
  if (s && qIdx.value >= s.questions.length) {
    qIdx.value = Math.max(s.questions.length - 1, 0)
  }
})

// —— 恢复/初始化会话 ——
onMounted(async () => {
  try {
    if (session.packId !== props.packId || session.mode !== props.mode) {
      const pack = await loadPack(props.packId)
      const restored = restoreSession(pack, props.mode, { allowFinished: false })
      if (!restored) {
        // 无有效存档但直接进入 test 路由 → 用默认配置开卷
        startSession(pack, props.mode, true)
      } else if (restored.expired) {
        // 恢复时该模块计时已耗尽：按时间到处理（自动收卷进间隙页）
        ready.value = true
        timeUp()
        return
      }
    }
    ready.value = true
    timer = setInterval(() => {
      now.value = Date.now()
      if (session.timed && session.secDeadline && now.value >= session.secDeadline && !interstitial.value) {
        timeUp()
      }
    }, 500)
  } catch (e) { err.value = String(e) }
})
onUnmounted(() => { if (timer) clearInterval(timer) })

const remainMs = computed(() =>
  session.timed && session.secDeadline ? Math.max(0, session.secDeadline - now.value) : null)
const remainText = computed(() => {
  if (remainMs.value == null) return '不计时'
  const s = Math.ceil(remainMs.value / 1000)
  const m = Math.floor(s / 60), r = s % 60
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`
})

// —— passage 共享：同 passageId 组内第一题携带全文 ——
const passageInfo = computed(() => {
  if (!q.value || !q.value.passageId) return null
  const grp = sec.value.questions.filter(x => x.passageId === q.value.passageId)
  const carrier = grp.find(x => x.passage) || q.value
  const pos = grp.findIndex(x => x.qid === q.value.qid) + 1
  return { text: carrier.passage || '', pos, total: grp.length }
})

const figureUrl = computed(() =>
  q.value?.figure ? `./packs/${props.packId}/figures/${q.value.figure}` : null)

// —— 作答 ——
function choose(label) {
  session.answers[q.value.qid] = label
  persist()
}
function onSprInput(e) {
  session.answers[q.value.qid] = e.target.value.trim()
  persist()
}
const isAnswered = (qq) => {
  const a = session.answers[qq.qid]
  return a !== undefined && a !== null && a !== ''
}
function toggleFlag() {
  session.flags[q.value.qid] = !session.flags[q.value.qid]
  if (!session.flags[q.value.qid]) delete session.flags[q.value.qid]
  persist()
}

// —— 导航 ——
function prev() { if (qIdx.value > 0) qIdx.value-- }
function next() {
  if (qIdx.value < sec.value.questions.length - 1) qIdx.value++
  else askSubmit()
}
function askSubmit() { confirmSubmit.value = true }
const unansweredInSec = computed(() =>
  sec.value ? sec.value.questions.filter(x => !isAnswered(x)).length : 0)

function submitSection() {
  if (submitting || session.finished || interstitial.value) return // 防重入
  submitting = true
  confirmSubmit.value = false
  if (session.secIdx < session.sections.length - 1) {
    autoSubmitted.value = false
    interstitial.value = true
  } else {
    finishAll()
  }
}
function timeUp() {
  if (submitting || session.finished || interstitial.value) return
  autoSubmitted.value = true // 计时到点：不经确认直接收卷
  submitSection()
}

function proceedNext() {
  if (!interstitial.value) return // 双击守卫：防止跳过一个模块
  submitting = false
  interstitial.value = false
  autoSubmitted.value = false
  goToSection(session.secIdx + 1)
  qIdx.value = 0
}
function finishAll() {
  if (submitting && session.finished) return
  session.finished = true
  persist()
  submitting = false
  location.hash = `#/report/${props.packId}/${props.mode}`
}
function exitHome() {
  if (window.confirm('退出考试？作答进度已保存在本机，可稍后继续。')) {
    persist()
    location.hash = '#/'
  }
}

const answeredCount = computed(() =>
  sec.value ? sec.value.questions.filter(isAnswered).length : 0)
</script>

<template>
  <div class="test-wrap" v-if="ready && sec && q">
    <!-- 顶栏 -->
    <header class="topbar">
      <button class="exit" @click="exitHome">✕ 退出</button>
      <div class="top-mid">
        <span class="sec-name">{{ sec.name }}</span>
        <span class="q-pos">Question {{ qIdx + 1 }} of {{ sec.questions.length }}</span>
      </div>
      <div class="timer" :class="{ low: remainMs != null && remainMs < 60000 }">{{ remainText }}</div>
    </header>

    <div class="split" :class="{ 'single': !passageInfo }">
      <!-- 左：文章（rw） -->
      <aside class="passage-pane" v-if="passageInfo">
        <div class="passage-scroll">
          <KatexText :text="passageInfo.text || ''" />
        </div>
        <div class="passage-tag" v-if="passageInfo.total > 1">
          共享文章 · 本文章第 {{ passageInfo.pos }}/{{ passageInfo.total }} 题
        </div>
      </aside>

      <!-- 右：题目 -->
      <main class="q-pane">
        <div class="q-scroll">
          <div class="q-stem"><KatexText :text="q.stem" /></div>
          <div class="fig-note" v-if="q.figureNote">📐 {{ q.figureNote }}</div>
          <MarkdownTable v-if="q.table" :table="q.table" class="q-table" />
          <img v-if="figureUrl" :src="figureUrl" class="q-fig" alt="题目配图" />

          <!-- 选项 -->
          <div class="opts" v-if="q.type !== 'spr' && q.options?.length">
            <div v-for="opt in q.options" :key="opt.label"
                 class="opt" :class="{ sel: session.answers[q.qid] === opt.label }"
                 @click="choose(opt.label)">
              <span class="opt-bubble">{{ opt.label }}</span>
              <span class="opt-text"><KatexText :text="opt.text" /></span>
            </div>
          </div>
          <!-- SPR -->
          <div class="spr" v-else-if="q.type === 'spr'">
            <div class="spr-hint">Your answer（可输入分数如 3/7、小数或负号，回车跳下一题）</div>
            <input class="spr-input" :value="session.answers[q.qid] || ''"
                   @input="onSprInput" @keydown.enter.prevent="next" placeholder="答案" inputmode="text" />
          </div>
        </div>

        <!-- 题内操作条 -->
        <div class="q-actions">
          <button class="btn ghost" @click="prev" :disabled="qIdx === 0">‹ 上一题</button>
          <button class="btn ghost flag" :class="{ on: session.flags[q.qid] }" @click="toggleFlag">
            ⚑ {{ session.flags[q.qid] ? '已标记' : '标记复查' }}
          </button>
          <button class="btn primary" @click="next">
            {{ qIdx === sec.questions.length - 1 ? '完成本模块' : '下一题 ›' }}
          </button>
        </div>
      </main>
    </div>

    <!-- 底部导航格 -->
    <footer class="navbar">
      <div class="navgrid">
        <button v-for="(qq, i) in sec.questions" :key="qq.qid"
                class="navcell"
                :class="{ cur: i === qIdx, ans: isAnswered(qq), flag: session.flags[qq.qid] }"
                @click="qIdx = i">{{ i + 1 }}</button>
      </div>
      <div class="nav-status">已答 {{ answeredCount }} / {{ sec.questions.length }} · 未答 {{ unansweredInSec }}</div>
      <button class="btn submit" @click="askSubmit">收卷并{{ session.secIdx < session.sections.length - 1 ? '进入下一模块' : '查看成绩' }}</button>
    </footer>

    <!-- 收卷确认 -->
    <div class="modal-mask" v-if="confirmSubmit">
      <div class="modal">
        <h3>提交本模块？</h3>
        <p>本模块还有 <b>{{ unansweredInSec }}</b> 题未作答。</p>
        <p class="warn">提交后<b>不能返回</b>本模块修改。</p>
        <div class="btn-row">
          <button class="btn ghost" @click="confirmSubmit = false">继续作答</button>
          <button class="btn primary" @click="submitSection">确认提交</button>
        </div>
      </div>
    </div>

    <!-- 模块间隙 -->
    <div class="modal-mask" v-if="interstitial">
      <div class="modal">
        <h3>{{ autoSubmitted ? '时间到，本模块已自动收卷' : '模块 ' + (session.secIdx + 1) + ' 完成' }}</h3>
        <p v-if="autoSubmitted" class="warn">上一模块计时已耗尽，作答已保存并提交。</p>
        <p>接下来：<b>{{ session.sections[session.secIdx + 1]?.name }}</b>
          （{{ session.sections[session.secIdx + 1]?.questions.length }} 题，
          计时 {{ Math.round((session.sections[session.secIdx + 1]?.timeLimitSec || 2100) / 60) }} 分钟）</p>
        <p class="warn">进入后不可返回之前的模块。</p>
        <div class="btn-row">
          <button class="btn primary" @click="proceedNext">开始下一模块</button>
        </div>
      </div>
    </div>
  </div>

  <div v-else-if="err" class="center-note">加载失败：{{ err }} — <a href="#/">返回</a></div>
  <div v-else-if="ready && sec && !q" class="center-note">题目缺失（存档与当前题库不一致）— <a href="#/">返回</a></div>
  <div v-else class="center-note">加载中…</div>
</template>

<style scoped>
.test-wrap { display: flex; flex-direction: column; height: 100vh; }
.topbar { display: flex; align-items: center; gap: 16px; background: #fff; border-bottom: 1px solid #dde3ea; padding: 10px 18px; }
.exit { background: none; border: 1px solid #dde3ea; border-radius: 8px; padding: 6px 12px; cursor: pointer; color: #51617a; }
.top-mid { flex: 1; display: flex; gap: 14px; align-items: baseline; }
.sec-name { font-weight: 650; }
.q-pos { color: #67788c; font-size: 14px; }
.timer { font-variant-numeric: tabular-nums; font-weight: 700; font-size: 18px; background: #eef1f5; padding: 4px 14px; border-radius: 10px; }
.timer.low { background: #fdecec; color: #b3261e; animation: blink 1s infinite; }
@keyframes blink { 50% { opacity: .55; } }

.split { flex: 1; display: flex; min-height: 0; }
.passage-pane { width: 44%; min-width: 360px; border-right: 1px solid #dde3ea; background: #fff; display: flex; flex-direction: column; }
.passage-scroll { flex: 1; overflow-y: auto; padding: 24px 28px; font-size: 15.5px; }
.passage-tag { padding: 8px 28px; color: #8b98a9; font-size: 12px; border-top: 1px dashed #e4e9ef; }
.q-pane { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.q-scroll { flex: 1; overflow-y: auto; padding: 24px 32px; }
.q-stem { font-size: 15.5px; margin-bottom: 8px; }
.fig-note { color: #8b6d1a; background: #fdf9ec; border: 1px dashed #e3d19a; border-radius: 8px; padding: 8px 12px; font-size: 13.5px; margin: 8px 0; max-width: 640px; }
.q-fig { max-width: 60%; display: block; margin: 10px 0; }
.opts { margin-top: 16px; display: flex; flex-direction: column; gap: 8px; max-width: 640px; }
.opt { display: flex; gap: 12px; padding: 11px 14px; border: 1.5px solid #dde3ea; border-radius: 10px; cursor: pointer; background: #fff; transition: .12s; }
.opt:hover { border-color: #9db4e0; }
.opt.sel { border-color: #2456c4; background: #f0f5ff; }
.opt-bubble { flex: 0 0 auto; width: 26px; height: 26px; border-radius: 50%; border: 1.5px solid #b8c2cf; display: flex; align-items: center; justify-content: center; font-size: 13px; font-weight: 600; }
.opt.sel .opt-bubble { background: #2456c4; border-color: #2456c4; color: #fff; }
.opt-text { min-width: 0; overflow-x: auto; }
.spr { margin-top: 16px; }
.spr-hint { color: #67788c; font-size: 13px; margin-bottom: 8px; }
.spr-input { font-size: 18px; padding: 10px 14px; border: 1.5px solid #dde3ea; border-radius: 10px; width: 240px; }
.spr-input:focus { outline: none; border-color: #2456c4; }
.q-actions { display: flex; gap: 10px; padding: 12px 32px; border-top: 1px solid #e4e9ef; background: #fbfcfe; }
.q-actions .flag.on { color: #b45309; border-color: #d97706; background: #fffbeb; }

.navbar { display: flex; align-items: center; gap: 16px; background: #fff; border-top: 1px solid #dde3ea; padding: 10px 18px; }
.navgrid { display: flex; flex-wrap: wrap; gap: 6px; flex: 1; }
.navcell { width: 32px; height: 32px; border-radius: 8px; border: 1.5px solid #cfd7e1; background: #fff; cursor: pointer; font-size: 13px; font-weight: 600; color: #51617a; }
.navcell.ans { background: #dcead9; border-color: #7fae77; color: #2f5e2a; }
.navcell.flag { border-color: #d97706; box-shadow: 0 0 0 2px #fde68a; }
.navcell.cur { background: #2456c4; border-color: #2456c4; color: #fff; }
.nav-status { color: #67788c; font-size: 13px; white-space: nowrap; }
.btn.submit { background: #1f7a3f; color: #fff; }
.btn { border: none; border-radius: 22px; padding: 9px 18px; font-size: 14px; cursor: pointer; }
.btn.primary { background: #2456c4; color: #fff; }
.btn.ghost { background: #eef1f5; color: #37465c; }
.btn:disabled { opacity: .45; cursor: default; }

.modal-mask { position: fixed; inset: 0; background: rgba(15, 25, 40, .45); display: flex; align-items: center; justify-content: center; z-index: 50; }
.modal { background: #fff; border-radius: 16px; padding: 26px 30px; max-width: 460px; box-shadow: 0 12px 40px rgba(0,0,0,.22); }
.modal h3 { margin-top: 0; }
.modal .warn { color: #b3261e; font-size: 14px; }
.btn-row { display: flex; gap: 10px; justify-content: flex-end; margin-top: 20px; }

/* 窄屏：文章栏与题目栏纵向堆叠 */
@media (max-width: 860px) {
  .split { flex-direction: column; }
  .passage-pane { width: 100%; min-width: 0; max-height: 38vh; border-right: none; border-bottom: 1px solid #dde3ea; }
  .top-mid { flex-direction: column; gap: 2px; }
  .q-actions { flex-wrap: wrap; }
}
</style>
