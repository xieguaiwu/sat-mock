import { reactive, watch } from 'vue'

const LS_PREFIX = 'sat-mock-session:'

// 会话状态：答题记录、旗标、模块进度、计时
export const session = reactive({
  pack: null,          // 当前 pack 对象
  mode: 'full',        // full | rw | math
  timed: true,
  // 队列：[ {sectionId, questionRefs...} ] 扁平化为 section 顺序数组
  sections: [],        // 本次会话要考的 section 顺序（引用 pack.sections 子集）
  secIdx: 0,
  answers: {},         // qid -> 'A'|'B'... | spr string
  flags: {},           // qid -> true
  startedAt: null,
  secDeadline: null,   // 当前模块截止时间戳 ms
  finished: false,
  packId: null
})

export function startSession(pack, mode, timed) {
  let secs = []
  if (mode === 'full') secs = [...pack.sections]
  else secs = pack.sections.filter(s => (mode === 'rw' ? s.name.toLowerCase().includes('reading') || s.name.includes('阅读') : s.name.toLowerCase().includes('math') || s.name.includes('数学')))
  if (!secs.length) secs = [...pack.sections]
  Object.assign(session, {
    pack, mode, timed, sections: secs, secIdx: 0,
    answers: {}, flags: {}, startedAt: Date.now(),
    secDeadline: timed ? Date.now() + (secs[0].timeLimitSec || 2100) * 1000 : null,
    finished: false, packId: pack.packId
  })
  persist()
}

export function persist() {
  if (!session.packId) return
  const slim = {
    packId: session.packId, mode: session.mode, timed: session.timed,
    secIdx: session.secIdx, answers: session.answers, flags: session.flags,
    startedAt: session.startedAt, secDeadline: session.secDeadline,
    finished: session.finished
  }
  localStorage.setItem(LS_PREFIX + session.packId + ':' + session.mode, JSON.stringify(slim))
}

export function restoreMeta(packId, mode) {
  try {
    return JSON.parse(localStorage.getItem(LS_PREFIX + packId + ':' + mode))
  } catch { return null }
}

export function clearSession(packId, mode) {
  localStorage.removeItem(LS_PREFIX + packId + ':' + mode)
}

export function currentSection() {
  return session.sections[session.secIdx] || null
}

export function sectionQuestion(section, qid) {
  return section.questions.find(q => q.qid === qid)
}

export function goToSection(idx) {
  session.secIdx = idx
  const s = currentSection()
  session.secDeadline = session.timed && s ? Date.now() + (s.timeLimitSec || 2100) * 1000 : null
  persist()
}
