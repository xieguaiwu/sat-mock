# SAT Mock — 题库 Pack JSON Schema v1

## 目录约定

```
~/Desktop/sat-mock/
├── data/packs/          # 题库 pack（本 schema 的实例）
│   ├── math-2026-06-set1/
│   │   ├── pack.json
│   │   └── figures/     # 题目配图（若 OCR 未能转文字）
│   ├── math-2025-12-apac-b/
│   ├── rw-2023-05/      # 阅读语法（英文）
│   └── ...
├── app/                 # 模考 Web 应用（Vue3 + Vite）
├── tools/               # 转换器（tex→json、OCR→json）
└── docs/
```

**加新真题 = 新建一个 pack 目录 + pack.json，app 启动时自动发现加载。**

## pack.json 顶层结构

```jsonc
{
  "schema": 1,                        // schema 版本
  "packId": "math-2026-06-set1",      // 与目录名一致
  "title": "2026年6月 SAT 第1套 数学",
  "titleEn": "June 2026 SAT Set 1 — Math",
  "subject": "math",                  // "math" | "rw" | "full"
  "source": "用户提供扫描版 PDF 转录",  // 来源备注
  "sections": [ /* Section[] */ ]
}
```

## Section（对应 Bluebook 的 Module）

```jsonc
{
  "sectionId": "math-m1",             // pack 内唯一
  "name": "Math — Module 1",
  "module": 1,                        // 模块号（自适应第几阶段）
  "timeLimitSec": 2100,               // 35min
  "questions": [ /* Question[] */ ]
}
```

## Question

```jsonc
{
  "qid": "M1Q1",                      // 全 pack 唯一，{模块}Q{题号}
  "sort": 1,                          // 模块内顺序（1 起）
  "type": "mcq",                      // "mcq" | "spr"（student-produced response 填空）
  "stem": "题干（纯文本，数学可用 $...$ 行内公式）",
  "stemLines": ["若题目本身是多行结构（如表格上下文），可选拆行"],
  "options": [                        // mcq 必填；spr 为 []
    { "label": "A", "text": "$\\dfrac{33}{135}$" },
    { "label": "B", "text": "..." }
  ],
  "answer": "A",                      // mcq: 选项字母；spr: 标准答案字符串（可含多个可接受形式用 | 分隔）
  "answerAlt": [],                    // spr 可接受的其他形式
  "passage": null,                    // rw 用：共享文章全文（同 passageId 的题共享）
  "passageId": null,                  // rw 用：同一篇文章的题共用一个 id
  "table": null,                      // markdown/文本表格（如题干含数据表）
  "figure": null,                     // 图文件名（相对 pack 目录 figures/）
  "figureNote": null,                 // 无图片文件时：图的文字描述（OCR 产物常见，app 渲染为图注框）
  "domain": "Problem Solving and Data Analysis",  // 知识域（评分报告用）
  "skill": "条件概率",                 // 细分考点（错题本用）
  "difficulty": null                  // 预留
}
```

## 字段规则

1. **qid** 必须唯一且稳定 —— 是评分/错题本/断点续答的主键。
2. **math 行内公式**用 LaTeX `$...$`，app 端用 KaTeX 渲染；**不要**用 `\(` `\)`。
3. **rw passage**：同一篇文章的多道题共享 `passageId`，passage 全文只在第一题填（或存 pack 级 `passages` 池亦可，二选一，工具转换器负责归一）。
4. **answer 对 spr**：如 `3.5` 或 `31`；允许 `answerAlt` 列等价形式（`3.5|7/2`）。
5. 表格用紧凑 markdown（`|a|b|` 行），渲染器负责展示。
6. 图片放 `figures/`，`figure` 字段只填文件名。

## 转换器映射

| 源 | 工具 | 产物 |
|----|------|------|
| `SAT_Math_2026-06_Set1_questions.tex` + `_answers.tex` | `tools/tex2pack.py` | `math-2026-06-set1/pack.json` |
| `~/高二/数学SAT/0816hw/raw.json` | `tools/rawjson2pack.py`（复用 sat_parse_transcript 逻辑） | `math-2025-12-apac-b/pack.json` |
| `~/高二/英语/0818hw/ocr_pipeline/pages/*.png` | `tools/vision_transcribe.py`（qwen 通道）→ raw.json → 上行 | `rw-2023-05/pack.json` |
