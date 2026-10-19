#!/usr/bin/env python3
"""Convert a generated practice paper (.tex questions + _Answers.tex) to a sat-mock pack.json.

Usage:
  python3 tools/my_practice_to_pack.py \
     --questions <questions.tex> --answers <answers_tex> \
     --outdir data/packs/<packId> --pack-id <packId> \
     --title "..." --title-en "..." --subject rw|math|full --source "..."

The paper format is the one produced by the Exercise skill sat-mistake-variant-paper:
  \\section*{Question N \\quad Question ID xxxxxxxx}
  \\noindent\\textit{Assessment: SAT \\quad Test: ... \\quad Domain: X \\quad Skill: Y \\quad Difficulty: Hard}
  ... stimulus paragraphs, optional itemize notes, optional tabular table ...
  \\noindent\\textit{<prompt>}
  \\begin{enumerate}[label=\\Alph*),...]\\item ...\\end{enumerate}
"""
import argparse
import json
import os
import re

META_RE = re.compile(r"\\noindent\\textit\{Assessment:(.*?)\}\s*$", re.M)
SEC_RE = re.compile(r"\\section\*\{(?:Question (\d+) \\quad )?Question ID ([0-9a-f]{8})\}")
OPT_ENV_RE = re.compile(r"\\begin\{enumerate\}\[label=\\Alph\*\)[^\]]*\]")
ANS_RE = re.compile(r"Correct Answer:\s*([A-D]|[0-9.]+)")


def strip_tex(s: str) -> str:
    s = s.replace(r"\rule{2.6cm}{0.4pt}", "______")
    s = re.sub(r"\\(?:textit|textbf|emph|underline|uline|text)\{([^{}]*)\}", r"\1", s)
    s = s.replace(r"\noindent", "").replace(r"\quad", " ")
    s = re.sub(r"\\(?:begin|end)\{(?:center|small)\}", "", s)
    s = s.replace("{", "").replace("}", "")
    s = s.replace(r"\%", "%").replace(r"\&", "&").replace(r"\_", "_")
    s = s.replace("---", "\u2014").replace("--", "\u2014")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def tabular_to_markdown(block: str) -> str:
    body = re.search(r"\\begin\{tabular\}\{[^}]*\}(.*?)\\end\{tabular\}", block, re.S)
    if not body:
        return ""
    rows = [r.strip().strip("\\") for r in body.group(1).split(r"\\") if r.strip()]
    out = []
    for i, row in enumerate(rows):
        cells = [strip_tex(c) for c in row.split("&")]
        out.append("| " + " | ".join(cells) + " |")
        if i == 0:
            out.append("|" + "|".join(["---"] * len(cells)) + "|")
    return "\n".join(out)


def parse_questions(text):
    parts = SEC_RE.split(text)
    items = []
    for i in range(1, len(parts), 3):
        num, qid, body = (int(parts[i]) if parts[i] else 0), parts[i + 1], parts[i + 2]
        meta = META_RE.search(body)
        meta_raw = meta.group(1) if meta else ""
        domain = skill = ""
        m = re.search(r"Domain:\s*([^\\]+?)\s*(?:\\quad|$)", meta_raw)
        if m:
            domain = m.group(1).strip()
        m = re.search(r"Skill:\s*([^\\]+?)\s*(?:\\quad|$)", meta_raw)
        if m:
            skill = m.group(1).strip()
        body = META_RE.sub("", body, count=1)
        table = tabular_to_markdown(body)
        body_wo_table = re.sub(r"\\resizebox\{[^}]*\}\{[^{}]*\}\{?\\begin\{tabular\}.*?\\end\{tabular\}\}?",
                               "", body, flags=re.S)
        opt = OPT_ENV_RE.search(body_wo_table)
        prompt = ""
        options = []
        if opt:
            pre = body_wo_table[: opt.start()]
            opt_block = body_wo_table[opt.end():]
            opt_block = opt_block.split(r"\end{enumerate}")[0]
            options = [strip_tex(x) for x in re.findall(r"\\item\s+(.*?)(?=\\item|$)", opt_block, re.S)]
            options = [o for o in options if o]
            pre_paras = [p.strip() for p in re.split(r"\n\s*\n", pre) if p.strip()]
            if pre_paras and pre_paras[-1].startswith(r"\noindent\textit{"):
                prompt = strip_tex(pre_paras[-1])
                pre_paras = pre_paras[:-1]
            passage = strip_tex("\n\n".join(pre_paras))
        else:
            paras = [p.strip() for p in re.split(r"\n\s*\n", body_wo_table) if p.strip()]
            paras = [p for p in paras if "Student-produced response" not in p]
            passage = strip_tex("\n\n".join(paras))
            prompt = "Student-produced response"
        items.append({
            "num": num, "qid": qid, "domain": domain, "skill": skill,
            "passage": passage, "prompt": prompt, "options": options, "table": table or None,
        })
    return items


def parse_answers(text):
    parts = SEC_RE.split(text)
    out = {}
    for i in range(1, len(parts), 3):
        qid, body = parts[i + 1], parts[i + 2]
        m = ANS_RE.search(body)
        if m:
            out[qid] = m.group(1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", required=True)
    ap.add_argument("--answers", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--pack-id", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--title-en", default="")
    ap.add_argument("--subject", default="rw", choices=["rw", "math", "full"])
    ap.add_argument("--source", default="AI-generated variant rebuild")
    ap.add_argument("--rw-split", type=int, default=0,
                    help="if >0, split the first N questions into rw-m1 and the rest into rw-m2")
    a = ap.parse_args()

    qs = parse_questions(open(a.questions, encoding="utf-8").read())
    ans = parse_answers(open(a.answers, encoding="utf-8").read())

    # maths questions are the ones whose domain mentions Math or that have no options
    MATH_DOMAINS = ("Advanced Math", "Problem Solving", "Geometry", "Algebra", "Math")
    def is_math(q):
        dom = (q["domain"] or "").replace("-", " ").lower()
        return (not q["options"]) or any(k.lower() in dom for k in MATH_DOMAINS)

    rw = [q for q in qs if not is_math(q)]
    math = [q for q in qs if is_math(q)]

    sections = []
    if rw:
        if a.rw_split and len(rw) > a.rw_split:
            chunks = [(rw[: a.rw_split], "Reading & Writing --- Module 1", 1, 1920),
                      (rw[a.rw_split:], "Reading & Writing --- Module 2", 2, 1920)]
        else:
            chunks = [(rw, "Reading & Writing --- Module 1", 1, max(1920, 80 * len(rw)))]
        for chunk, name, mod, t in chunks:
            sections.append({"sectionId": f"rw-m{mod}", "name": name, "module": mod,
                             "timeLimitSec": t, "questions": []})
            for i, q in enumerate(chunk, 1):
                sections[-1]["questions"].append({
                    "qid": f"RWM{mod}Q{i}", "sort": i,
                    "type": "mcq" if q["options"] else "spr",
                    "stem": q["prompt"], "options": [{"label": chr(65 + j), "text": o}
                                                     for j, o in enumerate(q["options"])],
                    "answer": ans.get(q["qid"], ""), "answerAlt": [],
                    "passage": q["passage"] or None, "passageId": f"P{mod}{i:02d}",
                    "table": q["table"], "figureNote": None,
                    "domain": q["domain"] or None, "skill": q["skill"] or None, "difficulty": "Hard",
                })
    if math:
        sections.append({"sectionId": "math-m1", "name": "Math --- Module 1", "module": 1,
                         "timeLimitSec": max(600, 100 * len(math)), "questions": []})
        for i, q in enumerate(math, 1):
            sections[-1]["questions"].append({
                "qid": f"MM1Q{i}", "sort": i,
                "type": "mcq" if q["options"] else "spr",
                "stem": (q["passage"] + ("\n\n" + q["prompt"] if q["prompt"] and q["prompt"] != "Student-produced response" else "")).strip(),
                "options": [{"label": chr(65 + j), "text": o} for j, o in enumerate(q["options"])],
                "answer": ans.get(q["qid"], ""), "answerAlt": [],
                "passage": None, "passageId": None, "table": q["table"], "figureNote": None,
                "domain": q["domain"] or None, "skill": q["skill"] or None, "difficulty": "Hard",
            })

    pack = {"schema": 1, "packId": a.pack_id, "title": a.title, "titleEn": a.title_en or a.title,
            "subject": a.subject, "source": a.source, "sections": sections}
    os.makedirs(a.outdir, exist_ok=True)
    out = os.path.join(a.outdir, "pack.json")
    json.dump(pack, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n = sum(len(s["questions"]) for s in sections)
    print(f"wrote {out}: {len(sections)} section(s), {n} questions "
          f"(rw={len(rw)}, math={len(math)}), answers found={len(ans)}")


if __name__ == "__main__":
    main()
