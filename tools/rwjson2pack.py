#!/usr/bin/env python3
"""questions.json (OCR parse 产物) → rw pack.json per docs/SCHEMA.md

处理三件事：
1. 模块前向填充：续页 HEADER 为空时沿用最近一次出现的模块名（如 Reading Module One）
2. passageId 分组：同一段文章的多题共享 passageId，全文挂在组内第一题
3. 答案缺失兜底：源无答案键时 answer=null，app 端显示"未配答案"
"""
import json, re, sys, hashlib, os

MOD_MAP = {  # 模块名 → (sectionId, 展示名)；R/W 同段归并为一个 Bluebook section
    'reading module one':   ('rw-m1', 'Reading & Writing — Module 1'),
    'writing module one':   ('rw-m1', 'Reading & Writing — Module 1'),
    'reading module two':   ('rw-m2', 'Reading & Writing — Module 2'),
    'writing module two':   ('rw-m2', 'Reading & Writing — Module 2'),
}

def norm_module(name):
    return MOD_MAP.get(name.strip().lower(), (None, None))

def main():
    if len(sys.argv) < 3:
        print('用法: rwjson2pack.py <questions.json> <out_dir> [pack_id]')
        return 2
    src = sys.argv[1]
    out_dir = sys.argv[2]
    pack_id = sys.argv[3] if len(sys.argv) > 3 else os.path.basename(out_dir)
    try:
        qs = json.load(open(src, encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as e:
        print(f'ERROR: 无法读取输入 JSON: {e}', file=sys.stderr)
        return 2

    # 1) 前向填充模块
    cur_mod = ''
    for q in qs:
        m = (q.get('module') or '').strip()
        if m and m.lower() != 'footer:':
            cur_mod = m
        q['_module'] = cur_mod

    # 2) 排序：页序为主（页面本就按模块推进）
    qs.sort(key=lambda q: (int(q['page']), q.get('qnum_page') or 0))

    # 3) 分 section + passage 分组 + qid
    sections = {}   # key -> section dict
    qid_counters = {}
    pass_groups = {}  # passage hash -> passageId
    for q in qs:
        key, disp = norm_module(q['_module'])
        if key is None:
            key, disp = 'rw-misc', q['_module'] or 'Unnamed Module'
        sec = sections.setdefault(key, {
            'sectionId': key, 'name': disp,
            'module': 1 if 'm1' in key else 2,
            'timeLimitSec': 1920, 'questions': []
        })
        qid_counters[key] = qid_counters.get(key, 0) + 1
        qid = f"{key.upper().replace('-','')}Q{qid_counters[key]}"

        psg = (q.get('passage') or '').strip() or None
        passage_id = None
        if psg:
            h = hashlib.sha1(re.sub(r'\s+', '', psg).encode()).hexdigest()[:8]
            passage_id = pass_groups.setdefault(h, f"P{len(pass_groups)+1}-{h[:4]}")

        opts = [{'label': a, 'text': b} for a, b in (q.get('options') or [])]
        sec['questions'].append({
            'qid': qid, 'sort': qid_counters[key],
            'type': 'mcq',
            'stem': q.get('stem') or '',
            'options': opts,
            'answer': None,          # 源无答案键；拿到答案后回填
            'passage': psg,
            'passageId': passage_id,
            'table': q.get('table'),
            'domain': None, 'skill': None,
            '_src_page': q['page'], '_src_qnum': q.get('qnum_page'),
        })

    pack = {
        'schema': 1,
        'packId': pack_id,
        'title': '2023年5月 机考SAT 阅读语法（分享版节选）',
        'titleEn': 'May 2023 SAT — Reading & Writing (shared excerpt)',
        'subject': 'rw',
        'source': '用户提供扫描版 PDF，qwen3.8-flash 视觉转写',
        'sections': list(sections.values()),
    }
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, 'pack.json')
    json.dump(pack, open(out, 'w'), ensure_ascii=False, indent=1)
    # 统计
    for s in pack['sections']:
        n_opt = sum(1 for q in s['questions'] if len(q['options']) == 4)
        psgs = len({q['passageId'] for q in s['questions'] if q['passageId']})
        print(f"{s['sectionId']}: {len(s['questions'])} 题 (4选项 {n_opt}, 文章组 {psgs})")
    print(f"-> {out}")
    return 0

if __name__ == '__main__':
    sys.exit(main())
