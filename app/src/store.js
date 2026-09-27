import { reactive, watch } from 'vue'

const LS_PREFIX = 'sat-mock-session:'

// 会话状态：作答记录、旗标、模块进度、计时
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

// 统一的模式过滤：startSession / 恢复 / Home 计数共用，避免两条路径口径不一致
export function filterSections(pack, mode) {
  const secs = (pack && pack.sections) || []
  if (mode === 'full') return [...secs]
  const re = mode === 'rw' ? /reading|阅读|rw/i : /math|数学/i
  const hit = secs.filter(s => re.test(s.name || ''))
  // 无匹配时退回全量（保持旧语义，避免空会话白屏）
  return hit.length ? hit : [...secs]
}

export function startSession(pack, mode, timed) {
  const secs = filterSections(pack, mode)
  Object.assign(session, {
    pack, mode, timed, sections: secs, secIdx: 0,
    answers: {}, flags: {}, startedAt: Date.now(),
    secDeadline: timed && secs.length
      ? Date.now() + (secs[0].timeLimitSec || 2100) * 1000
      : null,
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
  try {
    localStorage.setItem(LS_PREFIX + session.packId + ':' + session.mode, JSON.stringify(slim))
  } catch (e) {
    // 隐私模式 / 配额满：内存态继续可用，仅落盘失败
    console.warn('sat-mock: 进度保存到 localStorage 失败', e)
  }
}

export function restoreMeta(packId, mode) {
  try {
    return JSON.parse(localStorage.getItem(LS_PREFIX + packId + ':' + mode))
  } catch { return null }
}

export function clearSession(packId, mode) {
  try { localStorage.removeItem(LS_PREFIX + packId + ':' + mode) } catch { /* 忽略 */ }
}

// 统一恢复入口：校验存档字段、钳制越界 secIdx；
// 返回 null = 无有效存档；{ expired } = 恢复成功（expired 表示模块计时已耗尽）
// opts.allowFinished=false 时，已完成的存档视为无效（Test 路由用，防止已完成会话被复活重做）
export function restoreSession(pack, mode, opts = {}) {
  const meta = restoreMeta(pack.packId || packId(pack), mode)
  if (!meta || typeof meta !== 'object') return null
  if (meta.finished && opts.allowFinished === false) return null
  const restoredMode = meta.mode || mode
  const sections = filterSections(pack, restoredMode)
  if (!sections.length) return null
  let secIdx = Number.isInteger(meta.secIdx) ? meta.secIdx : 0
  secIdx = Math.min(Math.max(secIdx, 0), sections.length - 1) // 题库更新后防越界
  const answers = meta.answers && typeof meta.answers === 'object' ? meta.answers : {}
  const flags = meta.flags && typeof meta.flags === 'object' ? meta.flags : {}
  Object.assign(session, {
    pack, sections, packId: pack.packId,
    mode: restoredMode, timed: meta.timed !== false,
    secIdx, answers, flags,
    startedAt: meta.startedAt || Date.now(),
    secDeadline: meta.secDeadline ?? null, finished: false
  })
  const expired = !!(session.timed && session.secDeadline && session.secDeadline <= Date.now())
  return { expired }
}

function packId(pack) { return pack && pack.packId ? pack.packId : '' }

export function currentSection() {
  return session.sections[session.secIdx] || null
}

export function sectionQuestion(section, qid) {
  return section.questions.find(q => q.qid === qid)
}

export function goToSection(idx) {
  const max = Math.max(session.sections.length - 1, 0)
  session.secIdx = Math.min(Math.max(idx, 0), max) // 越界钳制
  const s = currentSection()
  session.secDeadline = session.timed && s ? Date.now() + (s.timeLimitSec || 2100) * 1000 : null
  persist()
}
