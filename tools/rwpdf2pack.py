#!/usr/bin/env python3
r"""2023-05 RW 题目卷 PDF（LaTeX 编译版，有文本层）→ pack.json  v3

策略：全部页面文本按行扁平化成单一序列，状态机归类：
  标记行   : "Reading/Writing Module One/Two" 模块切换 | "N. " 新题 | "(A) " 选项
  in_q     : <4 选项时非标记行 = 题干续行；≥4 选项后 = 悬挂处理
  悬挂行   : 小写开头且末选项无句末标点 → 选项续行；否则 → passage 缓冲
  idle     : 非标记行 → passage 缓冲（归属下一题）
题干内 prompt 行前缀 → 拆为 passage（Bluebook 左栏）。
"""
import json, re, sys, os
import pymupdf

MOD_RE = re.compile(r'^(Reading|Writing)\s+Module\s+(One|Two)\s*$', re.I)
Q_RE = re.compile(r'^(\d{1,2})\.\s+(.+)$')
OPT_RE = re.compile(r'^\(([A-D])\)\s*(.*)$')
PAGENO_RE = re.compile(r'^\d{1,2}$')
NOISE_RE = re.compile(r'^(SAT Practice Test|May \d{4})\b', re.I)
PROMPT_RE = re.compile(
    r'^(Which|As used in the text|According to the text|Based on the text|The student|'
    r'It can|The author|What is the most)', re.I)

def extract(pdf_path):
    doc = pymupdf.open(pdf_path)
    lines = []
    for page in doc:
        lines.extend(l for l in page.get_text().split('\n'))
    qs, cur = [], None
    passage_buf, mod, state = [], None, 'idle'   # state: idle | in_q

    def take_passage():
        nonlocal passage_buf
        t = '\n'.join(passage_buf).strip()
        passage_buf = []
        return t or None

    for raw in lines:
        s = raw.strip()
        if not s or PAGENO_RE.match(s) or NOISE_RE.match(s):
            continue
        mm = MOD_RE.match(s)
        if mm:
            mod = 1 if mm.group(2).lower() == 'one' else 2
            cur, state, passage_buf = None, 'idle', []
            continue
        mq = Q_RE.match(s)
        if mq:
            psg = take_passage()
            cur = {'module': mod or 1, 'qnum': int(mq.group(1)),
                   'stem': [mq.group(2).strip()], 'options': [], 'passage': psg}
            state = 'in_q'
            continue
        mo = OPT_RE.match(s)
        if mo and state == 'in_q' and cur:
            cur['options'].append([mo.group(1), mo.group(2).strip()])
            continue
        # 非标记行
        if state == 'in_q' and cur:
            if len(cur['options']) < 4:
                if cur['options']:
                    cur['options'][-1][1] += ' ' + s   # 选项续行（选项区内无标记行）
                else:
                    cur['stem'].append(s)              # 题干续行
            else:
                # 4 选项已齐：悬挂续行 vs 新文章
                last = cur['options'][-1][1]
                if s[0].islower() and not re.search(r'[.?!:”"]$', last):
                    cur['options'][-1][1] += ' ' + s
                else:
                    qs.append(cur); cur = None; state = 'idle'
                    passage_buf.append(s)
        else:
            passage_buf.append(s)
    if cur:
        qs.append(cur)
    # prompt 拆分：题干内首个 prompt 行之前 → passage
    for q in qs:
        lines2 = [l for l in q['stem'] if l.strip()]
        cut = next((k for k, l in enumerate(lines2) if k > 0 and PROMPT_RE.match(l.strip())), None)
        if cut:
            q['passage'] = q['passage'] or '\n'.join(lines2[:cut])
            if not q['passage'].startswith('\n'.join(lines2[:cut])[:20]):
                pass
            q['stem'] = lines2[cut:]
        else:
            q['stem'] = lines2
    return qs

def main():
    if len(sys.argv) < 4:
        print('用法: rwpdf2pack.py <题目卷.pdf> <out_dir> <pack_id>')
        return 2
    pdf_path, out_dir, pack_id = sys.argv[1:4]
    try:
        qs = extract(pdf_path)
    except Exception as e:
        print(f'ERROR: PDF 解析失败: {e}', file=sys.stderr)
        return 1
    sections, counters = {}, {}
    for q in qs:
        key = f"rw-m{q['module']}"
        sec = sections.setdefault(key, {
            'sectionId': key, 'name': f"Reading & Writing — Module {q['module']}",
            'module': q['module'], 'timeLimitSec': 1920, 'questions': []})
        counters[key] = counters.get(key, 0) + 1
        n = counters[key]
        sec['questions'].append({
            'qid': f"{key.upper().replace('-', '')}Q{n}", 'sort': n, 'type': 'mcq',
            'stem': '\n'.join(q['stem']).strip(),
            'options': [{'label': a, 'text': re.sub(r'\s+', ' ', b).strip()} for a, b in q['options']],
            'answer': None, 'answerAlt': [],
            'passage': q['passage'], 'passageId': f"P{n:02d}" if q['passage'] else None,
            'table': None, 'figureNote': None, 'domain': None, 'skill': None,
            '_src_qnum': q['qnum'],
        })
    pack = {
        'schema': 1, 'packId': pack_id,
        'title': '2023年5月 机考SAT 阅读语法（分享版节选）',
        'titleEn': 'May 2023 SAT — Reading & Writing (shared excerpt)',
        'subject': 'rw',
        'source': 'LaTeX 编译版题目卷 PDF 文本层直接提取（零转录误差）',
        'sections': list(sections.values()),
    }
    os.makedirs(out_dir, exist_ok=True)
    json.dump(pack, open(os.path.join(out_dir, 'pack.json'), 'w'), ensure_ascii=False, indent=1)
    for s in pack['sections']:
        mcq4 = sum(1 for q in s['questions'] if len(q['options']) == 4)
        psg = sum(1 for q in s['questions'] if q['passage'])
        print(f"{s['sectionId']}: {len(s['questions'])} 题 (4选项 {mcq4}, 带文章 {psg})")
    bad = [q['qid'] for s in pack['sections'] for q in s['questions'] if len(q['options']) != 4]
    print("非4选项:", bad or "无")
    print("->", os.path.join(out_dir, 'pack.json'))

if __name__ == '__main__':
    sys.exit(main())
