#!/usr/bin/env python3
"""0816hw raw.json (自定义协议: 内联选项 / GRID-IN / FIGURE_Qn 图注) + answers tex → math pack.json

该源的页协议与 0818hw 不同：
  Q1: <stem...>            题干（可多行，可含 $$...$$ 展示公式）
    A) x  B) y  C) z  D) w 选项内联单行（可跨行）
    GRID-IN:               或为填空题
    FIGURE_Qn: <文字图注>   图以文字描述（无图片文件）
  HEADER 前向填充模块号
"""
import json, re, sys, os

def parse_answers(tex):
    out = {'1': {}, '2': {}}
    mod = '1'
    for line in tex.split('\n'):
        m = re.match(r'\\section\{Module\s*(\d)\}', line)
        if m:
            mod = m.group(1)
            continue
        m = re.match(r'\\item\s+\\ans\{([^}]*)\}', line)
        if m:
            out[mod][len(out[mod]) + 1] = m.group(1).strip()
    return out

OPT_INLINE = re.compile(r'([A-D])\)\s*(.*?)(?=\s+[A-D]\)\s|\s*$)')

def parse_pages(raw):
    """→ [ {mod, qnum, stem, options, gridin, figureNote} ] 按页序"""
    questions = []
    cur_mod, cur = None, None
    state = 'stem'  # stem | opts

    def flush():
        nonlocal cur
        if cur:
            questions.append(cur)
        cur = None
        state = 'stem'

    for k in sorted(raw.keys(), key=lambda s: int(re.sub(r'\D', '', s))):
        txt = raw[k] if isinstance(raw[k], str) else raw[k].get('text', '')
        state = 'stem'
        for ln in txt.split('\n'):
            h = re.match(r'HEADER:\s*(.*)', ln)
            if h:
                mm = re.search(r'Module\s*(\d)', h.group(1))
                if mm:
                    cur_mod = mm.group(1)
                continue
            if re.match(r'PAGE:|FOOTER:', ln):
                continue
            if re.match(r'\d+\.\s+\.{3,}', ln):   # TOC 行
                continue
            mq = re.match(r'Q(\d+):\s*(.*)', ln)
            if mq:
                flush()
                cur = {'mod': cur_mod or '1', 'qnum': int(mq.group(1)),
                       'stem': [mq.group(2)], 'options': [], 'gridin': False, 'figureNote': None}
                state = 'stem'
                continue
            if cur is None:
                continue
            if re.match(r'\s*GRID-IN:', ln):
                cur['gridin'] = True
                state = 'stem'
                continue
            mf = re.match(r'\s*FIGURE_Q\d+:\s*(.*)', ln)
            if mf:
                cur['figureNote'] = (cur['figureNote'] + ' ' if cur['figureNote'] else '') + mf.group(1).strip()
                state = 'stem'
                continue
            # 选项行（内联 A) x B) y ...）
            if re.search(r'[A-D]\)\s', ln):
                pairs = OPT_INLINE.findall(ln)
                if pairs:
                    for lab, txt2 in pairs:
                        t = txt2.strip()
                        if t:
                            cur['options'].append([lab, t])
                    state = 'opts'
                    continue
            if state == 'opts':
                # 选项跨行续文（罕见）：接到最后一项
                if cur['options'] and ln.strip() and not re.match(r'(FOOTER|PAGE|HEADER):', ln):
                    cur['options'][-1][1] += ' ' + ln.strip()
                    continue
            if state == 'stem' and ln.strip():
                cur['stem'].append(ln)
    flush()
    return questions

def main():
    if len(sys.argv) < 5:
        print('用法: mathraw2pack.py <raw.json> <answers.tex> <out_dir> <pack_id>')
        return 2
    raw_path, ans_path, out_dir, pack_id = sys.argv[1:5]
    try:
        raw = json.load(open(raw_path, encoding='utf-8'))
        ans = parse_answers(open(ans_path, encoding='utf-8').read())
    except (OSError, json.JSONDecodeError) as e:
        print(f'ERROR: 无法读取输入: {e}', file=sys.stderr)
        return 2
    qs = parse_pages(raw)

    sections = {}
    counters = {}
    warn = []
    for q in qs:
        mnum = q['mod'] if q['mod'] in ('1', '2') else '1'
        key = f"math-m{mnum}"
        sec = sections.setdefault(key, {
            'sectionId': key, 'name': f"Math — Module {mnum}", 'module': int(mnum),
            'timeLimitSec': 2100, 'questions': []})
        counters[key] = counters.get(key, 0) + 1
        n = counters[key]
        a = ans.get(mnum, {}).get(q['qnum'])
        if a is None:
            warn.append(f"M{mnum} 原卷第{q['qnum']}题无答案")
        stem = '\n'.join(x for x in q['stem'] if x.strip())
        sec['questions'].append({
            'qid': f"M{mnum}Q{n}", 'sort': n,
            'type': 'spr' if (q['gridin'] or not q['options']) else 'mcq',
            'stem': stem,
            'options': [{'label': lab, 'text': t} for lab, t in q['options']],
            'answer': a, 'answerAlt': [],
            'passage': None, 'passageId': None,
            'table': None,
            'figureNote': q['figureNote'],
            'domain': None, 'skill': None,
            '_src_page': q['qnum'],
        })

    pack = {
        'schema': 1, 'packId': pack_id,
        'title': '2025年12月 SAT 亚太B套 数学',
        'titleEn': 'Dec 2025 SAT APac Set 2 — Math',
        'subject': 'math',
        'source': '好得分 机考SAT真题扫描版，glm-4.5v 转写 + 人工校订答案卷',
        'sections': list(sections.values()),
    }
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, 'pack.json')
    json.dump(pack, open(out, 'w'), ensure_ascii=False, indent=1)

    for s in pack['sections']:
        mcq = [q for q in s['questions'] if q['type'] == 'mcq']
        spr = [q for q in s['questions'] if q['type'] == 'spr']
        noans = [q['qid'] for q in s['questions'] if q.get('answer') in (None, '')]
        no4 = [q['qid'] for q in mcq if len(q['options']) != 4]
        figs = sum(1 for q in s['questions'] if q.get('figureNote'))
        print(f"{s['sectionId']}: {len(s['questions'])} 题 (mcq {len(mcq)}, spr {len(spr)}) 图注 {figs} 缺答案={noans} 非4选项={no4}")
    if warn:
        print("WARN:", warn)
    print(f"-> {out}")

if __name__ == '__main__':
    sys.exit(main())
