# SAT Mock — 本地 Bluebook 风格模考系统

离线复刻 SAT 机考（Bluebook）流程：本地真题 → 标准化 JSON 题库 → 网页模考 → 自动评分与错题导出。全部数据在本机，无外部依赖。

## 快速开始

```bash
cd ~/Desktop/sat-mock/app
npm install        # 首次
npm run dev        # 自动同步题库并启动 → http://127.0.0.1:5175
```

生产构建：`npm run build && npm run preview`。

## 当前题库（data/packs/）

| pack | 内容 | 题量 | 答案 | 来源 |
|------|------|------|------|------|
| `math-2026-06-set1` | 2026年6月 第1套 数学 | 44（22+22） | ✅ 全 | LaTeX |
| `math-2025-12-apac-b` | 2025年12月 亚太B 数学 | 44（22+22） | ✅ 全 | OCR+答案tex |
| `rw-2023-06-set1` | 2023年6月 Set1 阅读语法 | 54（27+27） | ✅ 全 | LaTeX |
| `rw-2023-06-set2` | 2023年6月 Set2 阅读语法 | 52（27+25） | ⚠️ 43/52（源答案卷 M1 仅至 Q19） | LaTeX |
| `rw-2023-06-set3` | 2023年6月 Set3 阅读语法 | 54（27+27） | ✅ 全 | LaTeX |
| `rw-2023-05` | 2023年5月 阅读语法（分享版节选） | 38（27+11） | ⚠️ 无答案键 | OCR |

**转换通道优先级（2026-09-26 用户纠偏后固化）**：① LaTeX 双卷（questions.tex + answers.tex）→ `rwtex2pack.py` ② 有文本层 PDF → `rwpdf2pack.py` ③ 扫描件 OCR → `vision_transcribe.py`（qwen）最后兜底。注意：0818hw 的 9 页「题目卷」是压缩重排版，**文本层页边截断不可用**，2023-05 必须走 28 页扫描件 OCR。

## 模考流程（对齐 Bluebook）

1. 首页选题库 → 选范围（全套/仅RW/仅数学）与计时
2. 模块内作答：左栏文章（RW）/ 右栏题目，选项点选、SPR 键盘输入、⚑ 标记、底部导航格
3. 模块收卷 → 确认 → **不可返回**（Bluebook 规则）→ 下一模块（重新计时）
4. 全部完成 → 报告页：对/错/空统计、知识域分布、分数估算（粗略线性，非官方等值）、逐题回顾
5. 「导出错题 JSON」→ 供后续错题本/重练流程使用；作答进度存浏览器 localStorage，可中断续答

## 添加新真题（三选一）

1. **已有结构化 tex**（如 `SAT_Math_..._questions.tex` + `_answers.tex`）：
   `python3 tools/tex2pack.py`（P2 产出的解析器，按注释调用）
2. **OCR raw.json**（glm/qwen 转写产物）：
   数学 → `tools/mathraw2pack.py <raw.json> <answers.tex> <outdir> <packId>`
   英文 → `tools/rwjson2pack.py <questions.json> <outdir> <packId>`
3. **手写 pack.json**：按 `docs/SCHEMA.md` 建目录 + pack.json 即可，app 自动发现

新 pack 落盘后 `npm run dev`（或 `bash sync-packs.sh`）自动入列。

## 答案回填（rw-2023-05 无键 / rw-2023-06-set2 缺9）

拿到答案后，把对应 pack.json 里各题 `"answer": null` 替换为选项字母，刷新即计分。建议用小脚本按 `qid` 映射批量回填。

## 工具链一览（tools/）

| 脚本 | 用途 |
|------|------|
| `vision_transcribe.py` | 扫描页 PNG → raw.json（qwen 百炼通道，增量落盘；**勿换 longcat——无视觉，实测确认**；仅作 LaTeX/文本层 PDF 均不可用时的兑底） |
| `sat_parse_transcript.py` | raw.json → questions.json（0818hw 协议） |
| `rwjson2pack.py` | questions.json → RW pack（模块前向填充 + passage 分组） |
| `rwpdf2pack.py` | 文本层 PDF → RW pack（block/行状态机；⚠️ 对截断型压缩重排版无效） |
| `rwtex2pack.py` | RW LaTeX 双卷 → pack（variant a: quote 体 / variant b: QID 锚点体） |
| `mathraw2pack.py` | 数学 raw.json（内联选项/GRID-IN 协议）→ pack |
| `tex2pack.py` | 结构化数学 LaTeX → pack |

## 源数据位置（原始素材，勿动）

- `~/高二/数学SAT/2026-06-1/` — 2026-06 数学 tex 双卷
- `~/高二/数学SAT/0816hw/` — 2025-12 亚太B 扫描 + 转写
- `~/高二/英语/0818hw/ocr_pipeline/` — 2023-05 RW 扫描页（28 页，全文权威源）
- `~/高二/英语/0818hw/SAT_机考真题_2023年5月_阅读语法_题目卷.pdf` — 压缩重排版，文本层截断，勿作提取源
- `~/高二/英语/0821hw/ 0819hw/ 0820hw/` — 2023-06 Set1/2/3 LaTeX 双卷（RW 的首选源）
