#!/usr/bin/env python3
"""Parse glm-4.5v transcription raw.json → structured questions JSON.

Input: raw.json (page -> text with PAGE/HEADER/PASSAGE/Q#/OPTIONS/TABLE/FOOTER)
Output: questions.json  [{page, module, qnum, qnum_global, stem, options, passage, passage2, table, footer}]
"""
import json, re, sys, os

def parse_page(text, page):
    """Return list of question dicts for one page."""
    lines = text.split('\n')
    header = ''
    footer = ''
    passages = []   # ordered passage list (fix: unlabeled PASSAGE2 blocks)
    cur_pass = None
    # find header
    for ln in lines:
        m = re.match(r'HEADER:\s*(.*)', ln)
        if m: header = m.group(1).strip()
        m = re.match(r'FOOTER:\s*(.*)', ln)
        if m: footer = m.group(1).strip()

    # collect passage blocks: PASSAGE[2,3...]: <text possibly multi-line>
    # and question blocks: Q<num>: stem ... OPTIONS: A)..D)
    # We'll walk line by line.
    qs = []  # list of (qnum, stem_lines, options, passages_used)
    i = 0
    cur_q = None
    cur_opts = []
    in_opts = False
    cur_pnum = None
    cur_pbuf = []
    pending_tbl = ''
    passage_claimed = False  # True once a Q# has consumed the current passage

    def flush_passage():
        nonlocal cur_pnum, cur_pbuf, passage_claimed
        if cur_pnum is not None:
            passages.append('\n'.join(cur_pbuf).strip())
        cur_pnum = None
        cur_pbuf = []
        passage_claimed = False

    def flush_q():
        nonlocal cur_q, in_opts, pending_tbl
        if cur_q is not None:
            qs.append((cur_q['qnum'], '\n'.join(cur_q['stem']).strip(), list(cur_q['opts']), cur_q['pass_used'], cur_q['tbl']))
            cur_q = None
        in_opts = False

    def _tbl_attach(qs, tbl):
        if qs:
            q = list(qs[-1])
            q[4] = tbl
            qs[-1] = tuple(q)

    for ln in lines:
        m = re.match(r'PASSAGE(\d*):\s*(.*)', ln)
        if m:
            flush_passage(); flush_q()
            cur_pnum = len(passages)  # index of the passage being built
            passage_claimed = False
            if m.group(2).strip():
                cur_pbuf.append(m.group(2))
            continue
        m = re.match(r'Q(\d+):\s*(.*)', ln)
        if m:
            flush_q()
            # In digital SAT format each PASSAGE feeds exactly ONE question.
            # Only assign the passage to the first Q# after it appears.
            pass_used = cur_pnum if (cur_pnum is not None and not passage_claimed) else None
            if pass_used is not None:
                passage_claimed = True
            cur_q = {'qnum': int(m.group(1)), 'stem': [m.group(2)], 'opts': [], 'pass_used': pass_used, 'tbl': pending_tbl}
            pending_tbl = ''
            in_opts = False
            continue
        m = re.match(r'OPTIONS:\s*$', ln)
        if m and cur_q is not None:
            in_opts = True
            continue
        if in_opts and cur_q is not None:
            m2 = re.match(r'([A-D])\)\s*(.*)', ln)
            if m2:
                cur_q['opts'].append([m2.group(1), m2.group(2).strip()])
                continue
            # keyword line ends the options block
            if re.match(r'(TABLE|FOOTER|PASSAGE\d*|Q\d+):', ln):
                if ln.startswith('TABLE:'):
                    tbl = ln.split(':', 1)[1].strip()
                    if tbl.upper() != 'NONE':
                        cur_q['tbl'] = tbl
                flush_q()
                continue
            # option lines may wrap; handle non-option line inside options
            if cur_q['opts']:
                cur_q['opts'][-1][1] += ' ' + ln.strip()
                continue
        # inside a passage block: continuation lines (bullets, prose, blank lines)
        if cur_pnum is not None:
            if re.match(r'(TABLE|FOOTER|PAGE|HEADER):', ln):
                if ln.startswith('TABLE:'):
                    tbl = ln.split(':', 1)[1].strip()
                    if tbl.upper() != 'NONE':
                        if cur_q is not None:
                            cur_q['tbl'] = tbl
                        elif qs:
                            _tbl_attach(qs, tbl)
                        else:
                            pending_tbl = tbl
                flush_q()
                flush_passage()
                continue
            cur_pbuf.append(ln)
            continue
        if cur_q is not None and not in_opts and ln.strip() and not re.match(r'(TABLE|FOOTER|PAGE|HEADER):', ln):
            cur_q['stem'].append(ln)
            continue
        if re.match(r'TABLE:', ln):
            tbl = ln.split(':', 1)[1].strip()
            if tbl.upper() != 'NONE':
                if cur_q is not None:
                    cur_q['tbl'] = tbl
                elif qs:
                    _tbl_attach(qs, tbl)
                else:
                    pending_tbl = tbl  # table before any question on the page
            flush_q()
            flush_passage()
            continue
        if re.match(r'FOOTER:', ln):
            flush_q()
            continue
    flush_passage(); flush_q()

    # Now build final questions: passage assignment
    # pass index used by question = passages.get(pass_used) if pass_used else None
    out = []
    for qnum, stem, opts, pnum, tbl in qs:
        psg = passages[pnum] if pnum is not None and pnum < len(passages) else None
        if psg and psg.strip().upper() == 'NONE':
            psg = None
        # strip trailing TABLE:/FOOTER: artifacts glued to last option by the model
        for o in opts:
            o[1] = re.sub(r'\s*TABLE:\s*NONE\s*$', '', o[1])
            o[1] = re.sub(r'\s*FOOTER:\s*[^\n]*$', '', o[1])
            o[1] = o[1].strip()
        out.append({
            'page': page,
            'module': header,
            'qnum_page': qnum,
            'stem': stem,
            'options': opts,
            'passage': psg,
            'table': tbl if tbl else None,
            'footer': footer,
        })
    return out

def main():
    if len(sys.argv) < 2:
        print('用法: sat_parse_transcript.py <raw.json> [out.json]')
        return 2
    raw_path = sys.argv[1]
    out_path = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1].replace('raw.json', 'questions.json')
    try:
        raw = json.load(open(raw_path, encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as e:
        print(f'ERROR: 无法读取 raw.json: {e}', file=sys.stderr)
        return 2
    all_q = []
    for p in sorted(raw.keys(), key=int):
        txt = raw[p]
        # skip answer-key pages / non-question pages (no Q lines)
        qs = parse_page(txt, int(p))
        all_q.extend(qs)
    json.dump(all_q, open(out_path, 'w'), ensure_ascii=False, indent=1)
    print(f"{len(all_q)} questions from {len(raw)} pages -> {out_path}")
    # quick stats
    no_opts = [q for q in all_q if len(q['options']) != 4]
    print("missing-4-options:", [(q['page'], q['qnum_page'], len(q['options'])) for q in no_opts][:10])
    return 0

if __name__ == '__main__':
    sys.exit(main())
