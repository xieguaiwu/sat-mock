#!/usr/bin/env python3
r"""RW LaTeX questions+answers → pack.json（优先于 OCR 的正规通道）

variant A (2023-06 Set1/Set3):
  \section{Module 1/2} + \item \begin{quote}passage\end{quote} + prompt + (A)-(D) enumerate
  answers: \item \textbf{D} \quad (\textsc{Module 1, Q1})
variant B (2023-06 Set2):
  \section*{Module One/Two} + \item (inline passage) + % QID: M1-K
  answers: Module tabular (Q & Ans 对)

LaTeX 轻量清洗：\textit/\emph/\textbf/\textsc 剥壳，\uline/\rule → 下划线空格，
`` '' → 引号，--- → 破折号。数学 $...$ 保留（app KaTeX 渲染）。
"""
import json, re, sys, os

PROMPT_RE = re.compile(
    r'^(Which|As used in the text|According to the text|Based on the text|The student|'
    r'It can|The author|Which finding|Which quotation|Which choice|Which observation|'
    r'Which result|Which transition|Which sentence|What is the most)', re.I)

_CMD_OPEN = re.compile(r'\\(?:textit|emph|textbf|textsc|texttt)\s*\{')

def _strip_cmds_balanced(s, max_iter=60):
    """括号配平地剥 \textit{...} 等命令壳；每轮消一个 \name{，保证终止"""
    for _ in range(max_iter):
        m = _CMD_OPEN.search(s)
        if not m:
            break
        depth, end = 1, len(s)
        for j in range(m.end(), len(s)):
            if s[j] == '{':
                depth += 1
            elif s[j] == '}':
                depth -= 1
                if depth == 0:
                    end = j
                    break
        s = s[:m.start()] + s[m.end():end] + s[end + 1:]
    return s

def clean_latex(s):
    s = _strip_cmds_balanced(s)
    s = re.sub(r'\\uline\{[^{}]*\}', '______', s)
    s = re.sub(r'\\rule\{[^}]*\}\{[^}]*\}', '______', s)
    s = re.sub(r'(\\hspace\{[^}]*\}|\\allowbreak|\\\\)+', '', s)
    s = s.replace('``', '"').replace("''", '"')
    s = s.replace('---', '—').replace('--', '–')
    s = re.sub(r'\\([_%&$#])', r'\1', s)
    s = re.sub(r'\\[a-zA-Z]+(?:\[[^\]]*\])?(?:\{[^{}]*\})?', '', s)  # 残余命令
    s = s.replace('{', '').replace('}', '')
    s = re.sub(r'[ \t]+', ' ', s)
    s = re.sub(r' *\n *', '\n', s)
    return s.strip()

def split_env(text, env):
    """→ [外片段, 内片段, 外片段, ...]；外层悬挂的 \\end 忽略（chunk 自身位于外层 env 内）"""
    open_t = '\\begin{' + env + '}'
    close_t = '\\end{' + env + '}'
    tokens, depth, i = [], 0, 0
    while True:
        b = text.find(open_t, i)
        e = text.find(close_t, i)
        if b == -1 and e == -1:
            break
        if b != -1 and (e == -1 or b < e):
            if depth == 0:
                tokens.append((b, b + len(open_t)))
            depth += 1
            i = b + len(open_t)
        else:
            depth -= 1
            if depth == 0:
                tokens.append((e, e + len(close_t)))
            elif depth < 0:
                depth = 0  # 外层 env 的 \\end 漂进 chunk —— 忽略
            i = e + len(close_t)
    segs, pos = [], 0
    for k in range(0, len(tokens) - 1, 2):
        o, c = tokens[k], tokens[k + 1]
        segs.append(text[pos:o[0]])
        segs.append(text[o[1]:c[0]])
        pos = c[1]
    segs.append(text[pos:])
    return segs

def parse_questions_variant_a(tex):
    """Set1/Set3 → [ {module, passage, stem, options} ]"""
    qs = []
    mod = 1
    # 以顶层 \item 切分（\item 在行首）
    body_by_mod = re.split(r'\\section\*?\{Module\s*(\d)\}', tex)
    # body_by_mod: [pre, '1', body1, '2', body2...]
    for i in range(1, len(body_by_mod), 2):
        mod = int(body_by_mod[i])
        body = body_by_mod[i + 1]
        # 顶层 item 分段：\item 出现在行首（嵌套 enumerate 的 \item 有缩进）
        parts = re.split(r'(?m)^\\item ', body)
        for chunk in parts[1:]:
            q = {'module': mod, 'passage': None, 'stem': '', 'options': []}
            quotes = split_env(chunk, 'quote')
            if len(quotes) >= 2:
                q['passage'] = clean_latex(quotes[1])
                rest = (quotes[0] + ' ' + ' '.join(quotes[2:])).strip()
            else:
                rest = chunk
            # 选项：最后一个 (A)(B)(C)(D) enumerate（嵌套 \item 有缩进）；题干 = 选项 enumerate 之前的段落
            encl = split_env(rest, 'enumerate')
            opt_body = None
            for seg in reversed(encl[:-1] if len(encl) > 1 else []):
                if re.search(r'(?m)^\s*\\item ', seg):
                    opt_body = seg
                    break
            if opt_body:
                opts = re.split(r'(?m)^\s*\\item ', opt_body)[1:]
                for j, o in enumerate(opts):
                    o = o.split('%')[0]
                    q['options'].append({'label': 'ABCD'[j] if j < 4 else chr(65 + j), 'text': clean_latex(o)})
                # stem = 选项 env 前的全部内容（prompt 所在）
            stem_src = encl[0] if (opt_body and len(encl) >= 2) else rest
            q['stem'] = clean_latex(re.sub(r'%[^\n]*', '', stem_src))
            qs.append(q)
    return qs

def parse_questions_variant_b(tex):
    """Set2 → 以 % QID: M1-K 锚点切题（QID 在题块末尾，两锚点间即完整题，
    不受不缩进的内层 \item 干扰）"""
    marks = list(re.finditer(r'(?m)^% QID:\s*(M[12])-(\d+)\s*$', tex))
    qs = []
    for i, mk in enumerate(marks):
        start = marks[i - 1].end() if i > 0 else 0
        chunk = tex[start:mk.start()]
        if i == 0:  # 首题块带 \section* 与序言
            chunk = re.sub(r'(?s)^.*?\\section\*\{[^}]*\}', '', chunk, count=1)
        body = re.split(r'(?m)^\\item\s', chunk, maxsplit=1)[-1]
        q = {'module': int(mk.group(1)[1]), 'passage': None, 'stem': '', 'options': []}
        encl = split_env(body, 'enumerate')
        opt_body = next((seg for idx, seg in enumerate(encl) if idx % 2 == 1), None)
        stem_part = encl[0] if encl else body
        if opt_body:
            opts = re.split(r'(?m)^\\item\s', opt_body)[1:]
            for j, o in enumerate(opts):
                o = o.split('%')[0]
                q['options'].append({'label': 'ABCD'[j] if j < 4 else chr(65 + j), 'text': clean_latex(o)})
        stem_full = clean_latex(re.sub(r'%[^\n]*', '', stem_part))
        lines = [l for l in stem_full.split('\n') if l.strip()]
        cut = next((k for k, l in enumerate(lines) if k > 0 and PROMPT_RE.match(l.strip())), None)
        if cut:
            q['passage'] = '\n'.join(lines[:cut])
            q['stem'] = '\n'.join(lines[cut:])
        else:
            q['stem'] = stem_full
        qs.append(q)
    return qs

def parse_answers_variant_a(tex):
    """→ {(mod, qnum): 'D'}"""
    out = {}
    for m in re.finditer(r'(?m)^\\item\s+\\textbf\{([A-D])\}.*?\(\\textsc\{Module\s*(\d),\s*Q(\d+)\}\)', tex):
        out[(int(m.group(2)), int(m.group(3)))] = m.group(1)
    return out

def parse_answers_variant_b(tex):
    """→ {(mod, qnum): 'C'}；tabular 为主，justifications 经顺序验证后补全"""
    out = {}
    for mmod, name in [(1, 'Module One'), (2, 'Module Two')]:
        m = re.search(r'\\section\*\{' + name + r'\}(.*?)\\section\*', tex, re.S)
        if not m:
            continue
        for row in re.finditer(r'(?m)^(\d+)\s*&\s*\(?([A-D])\)?[^&\\]*&\s*(\d+)\s*&\s*\(?([A-D])\)?', m.group(1)):
            out[(mmod, int(row.group(1)))] = row.group(2)
            out[(mmod, int(row.group(3)))] = row.group(4)
    # justifications 补全：与 tabular 已知答案顺序一致率 ≥90% 才按序扩展
    jsec = re.findall(r'\\section\*\{([^}]*Justification[^}]*)\}(.*?)(?=\\section\*|\\end\{document\}|$)', tex, re.S | re.I)
    for mmod in (1, 2):
        body = ''.join(b for t, b in jsec if f'module {"one" if mmod==1 else "two"}' in t.lower())
        items = re.findall(r'(?m)^\\item\s+\\textbf\{\(?([A-D])\)?', body)
        if not items:
            continue
        known = [(n, out[(mmod, n)]) for n in range(1, len(items) + 1) if (mmod, n) in out]
        if known:
            agree = sum(1 for n, a in known if items[n - 1] == a)
            if agree / len(known) < 0.9:
                continue  # 顺序不可信，放弃扩展        for n, a in enumerate(items, 1):
            out.setdefault((mmod, n), a)
    return out

def build_pack(pack_id, title, source, questions, answers, time_limit=1920):
    sections = {}
    counters = {}
    missing_ans = []
    for q in questions:
        key = f"rw-m{q['module']}"
        sec = sections.setdefault(key, {
            'sectionId': key, 'name': f"Reading & Writing — Module {q['module']}",
            'module': q['module'], 'timeLimitSec': time_limit, 'questions': []})
        counters[key] = counters.get(key, 0) + 1
        n = counters[key]
        a = answers.get((q['module'], n))
        if a is None:
            missing_ans.append(f"{key}Q{n}")
        sec['questions'].append({
            'qid': f"{key.upper().replace('-', '')}Q{n}", 'sort': n, 'type': 'mcq',
            'stem': q['stem'], 'options': q['options'],
            'answer': a, 'answerAlt': [],
            'passage': q['passage'], 'passageId': f"P{n:02d}" if q['passage'] else None,
            'table': None, 'figureNote': None,
            'domain': None, 'skill': None,
        })
    return {
        'schema': 1, 'packId': pack_id, 'title': title, 'titleEn': title,
        'subject': 'rw', 'source': source, 'sections': list(sections.values()),
    }, missing_ans

def main():
    argv = sys.argv[1:]
    if len(argv) < 6 or argv[0] not in ('a', 'b'):
        print(__doc__)
        print(f'用法: rwtex2pack.py <variant a|b> <questions.tex> <answers.tex> <out_dir> <pack_id> <title>')
        return 2
    variant, qtex, atex, out_dir, pack_id, title = argv[:6]
    try:
        tex = open(qtex, encoding='utf-8').read()
        atex_s = open(atex, encoding='utf-8').read()
    except OSError as e:
        print(f'ERROR: 无法读取输入文件: {e}', file=sys.stderr)
        return 2
    qs = (parse_questions_variant_a if variant == 'a' else parse_questions_variant_b)(tex)
    ans = (parse_answers_variant_a if variant == 'a' else parse_answers_variant_b)(atex_s)
    pack, missing = build_pack(pack_id, title, f'LaTeX 转录版（{qtex}）', qs, ans)
    os.makedirs(out_dir, exist_ok=True)
    json.dump(pack, open(os.path.join(out_dir, 'pack.json'), 'w'), ensure_ascii=False, indent=1)
    for s in pack['sections']:
        mcq4 = sum(1 for q in s['questions'] if len(q['options']) == 4)
        psg = sum(1 for q in s['questions'] if q['passage'])
        print(f"{s['sectionId']}: {len(s['questions'])} 题 (4选项 {mcq4}, 带文章 {psg})")
    print("缺答案:", missing[:8] or "无", f"共{len(missing)}")
    print("->", os.path.join(out_dir, 'pack.json'))

if __name__ == '__main__':
    sys.exit(main())
