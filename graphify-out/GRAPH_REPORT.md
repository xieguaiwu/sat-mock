# Graph Report - sat-mock  (2026-09-27)

## Corpus Check
- 44 files · ~200,822 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 1 file(s) not represented in the graph (top: (none) 1)

## Summary
- 198 nodes · 274 edges · 15 communities (14 shown, 1 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 7 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `fc6e7078`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Test.vue
- Report.vue
- tex2pack.py
- package.json
- rwtex2pack.py
- vue
- SAT Mock — 本地 Bluebook 风格模考系统
- vision_transcribe.py
- CONTEXT_FOR_NEXT_AGENT — sat-mock
- SAT Mock — 题库 Pack JSON Schema v1
- parse_page
- mathraw2pack.py
- rwpdf2pack.py
- rwjson2pack.py
- sync-packs.sh

## God Nodes (most connected - your core abstractions)
1. `parse_questions()` - 10 edges
2. `vue` - 9 edges
3. `persist()` - 9 edges
4. `CONTEXT_FOR_NEXT_AGENT — sat-mock` - 8 edges
5. `SAT Mock — 本地 Bluebook 风格模考系统` - 8 edges
6. `parse_answers()` - 7 edges
7. `SAT Mock — 题库 Pack JSON Schema v1` - 7 edges
8. `parse_page()` - 6 edges
9. `main()` - 6 edges
10. `scripts` - 5 edges

## Surprising Connections (you probably didn't know these)
- `工程包袱（下一位必读）` --references--> `clean_latex()`  [INFERRED]
  CONTEXT_FOR_NEXT_AGENT.md → tools/rwtex2pack.py
- `工程包袱（下一位必读）` --references--> `split_env()`  [INFERRED]
  CONTEXT_FOR_NEXT_AGENT.md → tools/rwtex2pack.py
- `pick()` --calls--> `loadPack()`  [EXTRACTED]
  app/src/views/Home.vue → app/src/loader.js
- `choose()` --calls--> `persist()`  [EXTRACTED]
  app/src/views/Test.vue → app/src/store.js
- `exitHome()` --calls--> `persist()`  [EXTRACTED]
  app/src/views/Test.vue → app/src/store.js

## Import Cycles
- None detected.

## Communities (15 total, 1 thin omitted)

### Community 0 - "Test.vue"
Cohesion: 0.09
Nodes (30): currentSection(), goToSection(), persist(), session, answeredCount, askSubmit(), choose(), confirmSubmit (+22 more)

### Community 1 - "Report.vue"
Cohesion: 0.09
Nodes (24): listPacks(), loadPack(), clearSession(), restoreMeta(), startSession(), begin(), err, mode (+16 more)

### Community 2 - "tex2pack.py"
Cohesion: 0.15
Nodes (23): align_to_lines(), body_of(), clean_line(), enumerate_content(), extract_figures(), main(), normalize_answer(), parse_answers() (+15 more)

### Community 3 - "package.json"
Cohesion: 0.11
Nodes (17): dependencies, katex, vue, devDependencies, vite, @vitejs/plugin-vue, name, private (+9 more)

### Community 4 - "rwtex2pack.py"
Cohesion: 0.17
Nodes (15): 工程包袱（下一位必读）, build_pack(), clean_latex(), main(), parse_answers_variant_b(), parse_questions_variant_a(), parse_questions_variant_b(), Set2 → 以 % QID: M1-K 锚点切题（QID 在题块末尾，两锚点间即完整题， 不受不缩进的内层 \item 干扰） (+7 more)

### Community 5 - "vue"
Cohesion: 0.15
Nodes (8): route, parts, props, hasHeader, props, rows, katex, vue

### Community 6 - "SAT Mock — 本地 Bluebook 风格模考系统"
Cohesion: 0.22
Nodes (8): SAT Mock — 本地 Bluebook 风格模考系统, 工具链一览（tools/）, 当前题库（data/packs/）, 快速开始, 模考流程（对齐 Bluebook）, 添加新真题（三选一）, 源数据位置（原始素材，勿动）, 答案键可信度

### Community 7 - "vision_transcribe.py"
Cohesion: 0.33
Nodes (8): call_vision(), load_json_safe(), main(), Transcribe one PNG with retry + model fallback. Raises on total failure., vision_transcribe.py — Transcribe SAT pages via qwen3.8-flash on 阿里云百炼. Reads…, Send one image to the qwen vision endpoint. Returns raw text content., save_json(), transcribe_page()

### Community 8 - "CONTEXT_FOR_NEXT_AGENT — sat-mock"
Cohesion: 0.25
Nodes (7): CONTEXT_FOR_NEXT_AGENT — sat-mock, 数据流架构, 最后一次完成的工作, 知识图谱, 远程资源, 遗留问题 / 待办, 项目当前状态

### Community 9 - "SAT Mock — 题库 Pack JSON Schema v1"
Cohesion: 0.25
Nodes (7): pack.json 顶层结构, Question, SAT Mock — 题库 Pack JSON Schema v1, Section（对应 Bluebook 的 Module）, 字段规则, 目录约定, 转换器映射

### Community 10 - "parse_page"
Cohesion: 0.29
Nodes (4): main(), parse_page(), Return list of question dicts for one page., Parse glm-4.5v transcription raw.json → structured questions JSON. Input:…

### Community 11 - "mathraw2pack.py"
Cohesion: 0.38
Nodes (5): main(), parse_answers(), parse_pages(), 0816hw raw.json (自定义协议: 内联选项 / GRID-IN / FIGURE_Qn 图注) + answers tex → math…, → [ {mod, qnum, stem, options, gridin, figureNote} ] 按页序

### Community 12 - "rwpdf2pack.py"
Cohesion: 0.50
Nodes (3): extract(), main(), r"""2023-05 RW 题目卷 PDF（LaTeX 编译版，有文本层）→ pack.json v3 策略：全部页面文本按行扁平化成单一序列，状态机归类：…

### Community 13 - "rwjson2pack.py"
Cohesion: 0.67
Nodes (3): main(), norm_module(), questions.json (OCR parse 产物) → rw pack.json per docs/SCHEMA.md 处理三件事： 1.…

## Knowledge Gaps
- **63 isolated node(s):** `name`, `private`, `version`, `type`, `sync-packs` (+58 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 103 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **1 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `vue` connect `vue` to `Test.vue`, `Report.vue`, `package.json`?**
  _High betweenness centrality (0.089) - this node is a cross-community bridge._
- **What connects `name`, `private`, `version` to the rest of the system?**
  _63 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Test.vue` be split into smaller, more focused modules?**
  _Cohesion score 0.09090909090909091 - nodes in this community are weakly interconnected._
- **Should `Report.vue` be split into smaller, more focused modules?**
  _Cohesion score 0.09425287356321839 - nodes in this community are weakly interconnected._
- **Should `package.json` be split into smaller, more focused modules?**
  _Cohesion score 0.1111111111111111 - nodes in this community are weakly interconnected._