#!/usr/bin/env python3
"""tex2pack.py — SAT 数学 LaTeX 题目卷 + 答案卷 → pack.json（SCHEMA.md v1）

源（2026年6月 Set 1）:
  SAT_Math_2026-06_Set1_questions.tex  — \\section{Module N} 分节；外层 enumerate 每条
    \\item 为一题；嵌套 enumerate[label=(\\Alph*)] = (A)-(D) 选项；tabular = 数据表；
    includegraphics = 配图；条目尾部 "% QID: MxQy" 注释 = qid；无选项枚举 = SPR。
  SAT_Math_2026-06_Set1_answers.tex    — 同构分节；"\\item \\textbf{答案}" + 尾部 QID 注释；
    grid-in 答案为数值（可含 $..$ / \\dfrac）。
  questions.pdf                        — 配图从 PDF 嵌入图按文档顺序提取（pdfimages），
    映射到 tex 中 \\figpath/fig-NN.png 引用名，拷入 <pack>/figures/。

用法:
  python3 tex2pack.py <questions.tex> <answers.tex> <questions.pdf> <pack_out_dir>
      [--pack-id ID] [--title T] [--title-en TE]

LaTeX 保持原样存入 stem/options（$...$ 行内公式、\\$ 货币、\\% 转义均不动）；
domain/skill 源文件未提供 → null。
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

# ---- 已核验的 SPR 多答案补充（答案卷只给其一，另一形式数学上等价可接受） ----
ANSWER_ALT = {
    # 43/3≈14.33：官方 md 卷（2026-June-1-answers.md）给 14.3（grid-in 截断形式）
    'M1Q9': ['14.3'],
    # "one of the solutions"（M1Q15）：方程两根 5.5 与 1.5，任一均可
    'M1Q15': ['1.5', '3/2'],
}


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def body_of(tex):
    m = re.search(r'\\begin\{document\}(.*?)\\end\{document\}', tex, re.S)
    if not m:
        raise ValueError('no \\begin{document} found')
    return m.group(1)


def split_modules(body):
    """\\section{Module N} → {N: text}"""
    parts = re.split(r'\\section\{Module\s+(\d)\}', body)
    out = {}
    for i in range(1, len(parts), 2):
        out[int(parts[i])] = parts[i + 1]
    return out


def enumerate_content(text):
    """第一个（最外层）enumerate 环境的内容，深度感知（跳过嵌套 enumerate）。"""
    begin = re.search(r'\\begin\{enumerate\}', text)
    if not begin:
        return None
    depth = 0
    for m in re.finditer(r'\\(begin|end)\{enumerate\}', text):
        if m.start() < begin.start():
            continue
        depth += 1 if m.group(1) == 'begin' else -1
        if depth == 0:
            return text[begin.end():m.start()]
    return None


def split_items(enum_content):
    """按深度 0 的 \\item 切条（嵌套 enumerate 里的 \\item 不切）。"""
    items, depth, start = [], 0, None
    for m in re.finditer(r'\\(begin|end)\{enumerate\}|\\item(?![a-zA-Z])', enum_content):
        tok = m.group(0)
        if tok.startswith('\\begin'):
            depth += 1
        elif tok.startswith('\\end'):
            depth -= 1
        elif depth == 0:
            if start is not None:
                items.append(enum_content[start:m.start()])
            start = m.end()
    if start is not None:
        items.append(enum_content[start:])
    return items


def clean_line(s):
    return re.sub(r'[ \t]+', ' ', s).strip()


def align_to_lines(content):
    """align* 内容 → 若干 $...$ 行（按 \\\\ 分行、去 &）。"""
    lines = []
    for row in re.split(r'\\\\', content):
        row = clean_line(row.replace('&', ''))
        if row:
            lines.append('$' + row + '$')
    return lines


def tabular_to_markdown(content):
    rows = []
    for line in content.split('\n'):
        line = re.sub(r'\\hline', '', line).strip()
        line = re.sub(r'\\\\\s*$', '', line).strip()
        if not line:
            continue
        cells = [clean_line(c) for c in line.split('&')]
        rows.append('| ' + ' | '.join(cells) + ' |')
    if not rows:
        return None
    ncol = rows[0].count('|') - 1
    return '\n'.join([rows[0], '|' + '---|' * ncol] + rows[1:])


def parse_questions(tex):
    """→ (questions: {qid: dict}, fig_names: 按文档顺序的配图文件名)"""
    body = body_of(tex)
    questions, fig_names = {}, []
    for mod, sec in sorted(split_modules(body).items()):
        enum = enumerate_content(sec)
        if enum is None:
            raise ValueError(f'Module {mod}: no enumerate found')
        for idx, item in enumerate(split_items(enum), 1):
            qid_m = re.search(r'%\s*QID:\s*(M\d+Q\d+)', item)
            qid = qid_m.group(1) if qid_m else f'M{mod}Q{idx}'

            # 选项：嵌套 enumerate[label=(\Alph*)]
            opts = []
            opt_m = re.search(
                r'\\begin\{enumerate\}\[label=\(\\Alph\*\)\](.*?)\\end\{enumerate\}',
                item, re.S)
            if opt_m:
                for part in re.split(r'\\item(?![a-zA-Z])', opt_m.group(1))[1:]:
                    txt = re.sub(r'\s*\\\\\s*', '\n', part.strip())
                    txt = '\n'.join(clean_line(ln) for ln in txt.split('\n'))
                    opts.append(txt)

            # 数据表
            table = None
            tbl_m = re.search(r'\\begin\{tabular\}\{[^}]*\}(.*?)\\end\{tabular\}',
                              item, re.S)
            if tbl_m:
                table = tabular_to_markdown(tbl_m.group(1))

            # 配图
            fig = None
            fig_m = re.search(r'\\includegraphics\[[^\]]*\]\{([^}]*)\}', item)
            if fig_m:
                fig = os.path.basename(fig_m.group(1))
                fig_names.append(fig)

            # 题干 = 余量（去 QID 注释/选项/表/图/环境包装）
            rest = re.sub(r'(?<!\\)%[^\n]*', '', item)  # 保留 \%
            if opt_m:
                rest = rest.replace(opt_m.group(0), '')
            rest = re.sub(
                r'\\begin\{center\}\s*\\begin\{tabular\}.*?\\end\{tabular\}\s*\\end\{center\}',
                '', rest, flags=re.S)
            rest = re.sub(r'\\begin\{tabular\}\{[^}]*\}.*?\\end\{tabular\}',
                          '', rest, flags=re.S)
            rest = re.sub(
                r'\\begin\{center\}\s*\\includegraphics\[[^\]]*\]\{[^}]*\}\s*\\end\{center\}',
                '', rest)
            rest = re.sub(r'\\includegraphics\[[^\]]*\]\{[^}]*\}', '', rest)

            lines = []

            def _align_repl(m):
                lines.extend(align_to_lines(m.group(1)))
                return ''

            rest = re.sub(r'\\begin\{align\*?\}(.*?)\\end\{align\*?\}',
                          _align_repl, rest, flags=re.S)
            rest = re.sub(r'\s*\\\\\s*', '\n', rest)
            for ln in rest.split('\n'):
                ln = clean_line(ln)
                if ln:
                    lines.append(ln)
            if not lines:
                raise ValueError(f'{qid}: empty stem')

            questions[qid] = {
                'qid': qid,
                'sort': idx,
                'type': 'mcq' if opts else 'spr',
                'stem': '\n'.join(lines),
                'stemLines': lines,
                'options': [{'label': L, 'text': t}
                            for L, t in zip('ABCD', opts)],
                'answer': None,
                'answerAlt': list(ANSWER_ALT.get(qid, [])),
                'passage': None,
                'passageId': None,
                'table': table,
                'figure': fig,
                'domain': None,
                'skill': None,
                'difficulty': None,
            }
    return questions, fig_names


def normalize_answer(raw):
    """答案卷 \\textbf{...} 内容 → 标准答案字符串。"""
    raw = raw.strip()
    if raw.startswith('$') and raw.endswith('$'):
        raw = raw[1:-1]
    raw = re.sub(r'\\dfrac\{([^{}]*)\}\{([^{}]*)\}', r'\1/\2', raw)
    raw = raw.strip()
    m = re.fullmatch(r'(\d+)\s*-\s*(\d+)', raw)  # "27-29" → 多可接受值
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if 0 < b - a <= 20:
            return '|'.join(str(v) for v in range(a, b + 1))
    return raw


def parse_answers(tex):
    body = body_of(tex)
    answers = {}
    for mod, sec in sorted(split_modules(body).items()):
        enum = enumerate_content(sec)
        if enum is None:
            raise ValueError(f'answers Module {mod}: no enumerate found')
        for idx, item in enumerate(split_items(enum), 1):
            qid_m = re.search(r'%\s*QID:\s*(M\d+Q\d+)', item)
            qid = qid_m.group(1) if qid_m else f'M{mod}Q{idx}'
            # \textbf{...} 内可含一层嵌套花括号（如 $\dfrac{43}{3}$）
            ans_m = re.search(
                r'^\s*\\textbf\{((?:[^{}]|\{[^{}]*\})*)\}', item)
            if not ans_m:
                raise ValueError(f'{qid}: no answer found in answers tex')
            answers[qid] = normalize_answer(ans_m.group(1))
    return answers


def extract_figures(pdf_path, fig_names, out_dir):
    """按文档顺序把 PDF 嵌入图提取为 figures/<fig_names>。"""
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(['pdfimages', '-png', pdf_path, os.path.join(td, 'fig')],
                       check=True, capture_output=True)
        files = sorted(f for f in os.listdir(td) if f.endswith('.png'))
        if len(files) != len(fig_names):
            print(f'WARN: pdfimages got {len(files)} images, '
                  f'tex references {len(fig_names)}; figures NOT copied',
                  file=sys.stderr)
            return False
        figdir = os.path.join(out_dir, 'figures')
        os.makedirs(figdir, exist_ok=True)
        for src, dst in zip(files, fig_names):
            shutil.copy(os.path.join(td, src), os.path.join(figdir, dst))
        return True


def validate(pack):
    errors, qids = [], set()
    for sec in pack['sections']:
        for q in sec['questions']:
            qid = q['qid']
            if qid in qids:
                errors.append(f'{qid}: duplicate qid')
            qids.add(qid)
            if q['type'] == 'mcq':
                if len(q['options']) != 4:
                    errors.append(f'{qid}: mcq has {len(q["options"])} options')
                labels = [o['label'] for o in q['options']]
                if labels != ['A', 'B', 'C', 'D']:
                    errors.append(f'{qid}: bad labels {labels}')
                if q['answer'] not in labels:
                    errors.append(f'{qid}: mcq answer {q["answer"]!r} not a label')
            elif q['type'] == 'spr':
                if q['options']:
                    errors.append(f'{qid}: spr has options')
                if not q['answer']:
                    errors.append(f'{qid}: spr missing answer')
                if q['answer'] in ('A', 'B', 'C', 'D'):
                    errors.append(f'{qid}: spr answer is a letter')
            else:
                errors.append(f'{qid}: unknown type {q["type"]}')
            if not q['stem']:
                errors.append(f'{qid}: empty stem')
    return errors


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    opts = {}
    for a in argv[1:]:
        if a.startswith('--'):
            kv = a[2:].split('=', 1)
            if len(kv) != 2:
                print(f'ERROR: 选项 {a} 需要 --key=value 形式', file=sys.stderr)
                return 2
            opts[kv[0]] = kv[1]
    if len(args) != 4:
        print(__doc__)
        return 2
    q_tex, a_tex, pdf, out_dir = args
    pack_id = opts.get('pack-id', 'math-2026-06-set1')
    title = opts.get('title', '2026年6月 SAT 第1套 数学')
    title_en = opts.get('title-en', 'June 2026 SAT Set 1 — Math')

    questions, fig_names = parse_questions(read(q_tex))
    answers = parse_answers(read(a_tex))

    missing = set(questions) - set(answers)
    extra = set(answers) - set(questions)
    if missing or extra:
        raise SystemExit(f'QID mismatch: questions-only={sorted(missing)} '
                         f'answers-only={sorted(extra)}')
    for qid, q in questions.items():
        q['answer'] = answers[qid]

    ok_figs = extract_figures(pdf, fig_names, out_dir)
    if not ok_figs:
        for q in questions.values():
            q['figure'] = None

    sections = []
    for mod in (1, 2):
        qs = [q for q in questions.values() if q['qid'].startswith(f'M{mod}Q')]
        qs.sort(key=lambda q: q['sort'])
        sections.append({
            'sectionId': f'math-m{mod}',
            'name': f'Math — Module {mod}',
            'module': mod,
            'timeLimitSec': 2100,
            'questions': qs,
        })

    pack = {
        'schema': 1,
        'packId': pack_id,
        'title': title,
        'titleEn': title_en,
        'subject': 'math',
        'source': ('LaTeX 转录：SAT_Math_2026-06_Set1_questions.tex + '
                   '_answers.tex；配图按文档顺序提取自 questions.pdf 嵌入图'),
        'sections': sections,
    }

    errors = validate(pack)
    if errors:
        for e in errors:
            print('ERROR:', e, file=sys.stderr)
        return 1

    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, 'pack.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(pack, f, ensure_ascii=False, indent=2)

    # 统计
    for sec in sections:
        qs = sec['questions']
        mcq = [q for q in qs if q['type'] == 'mcq']
        spr = [q for q in qs if q['type'] == 'spr']
        print(f"{sec['sectionId']}: {len(qs)} questions "
              f"(mcq={len(mcq)}, spr={len(spr)}, "
              f"table={sum(1 for q in qs if q['table'])}, "
              f"figure={sum(1 for q in qs if q['figure'])})")
    print(f'figures extracted: {len(fig_names) if ok_figs else 0}/{len(fig_names)}')
    print(f'OK -> {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
