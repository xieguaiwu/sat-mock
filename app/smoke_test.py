#!/usr/bin/env python3
"""End-to-end smoke test for the sat-mock Bluebook-style app with the two new packs.

Answers every question from pack.json (correct key) and expects 100% on the report page.
Usage: python3 smoke_test.py <base_url> <pack_title_substring> <pack_json_path> <outdir>
"""
import json
import sys
import time

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4174"
TITLE = sys.argv[2] if len(sys.argv) > 2 else "语法陷阱阶梯"
PACK = sys.argv[3] if len(sys.argv) > 3 else "/root/Desktop/sat-mock/data/packs/practice-grammar-elite-set1/pack.json"
OUT = sys.argv[4] if len(sys.argv) > 4 else "/root/Desktop/sat-mock/app/smoke"

pack = json.load(open(PACK, encoding="utf-8"))
sections = pack["sections"]


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 950})
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".pack-card", timeout=30000)
        cards = page.locator(".pack-card").all_inner_texts()
        print(f"[home] {len(cards)} pack cards")
        for c in cards:
            print("   -", c.split("\n")[0])
        page.screenshot(path=f"{OUT}/01-home.png", full_page=True)

        page.locator(".pack-card", has_text=TITLE).first.click()
        page.wait_for_selector(".setup", timeout=15000)
        print("[setup]", page.locator(".setup h2").inner_text(),
              "|", page.locator(".setup").inner_text().replace("\n", " ")[:150])
        page.screenshot(path=f"{OUT}/02-setup.png", full_page=True)

        page.get_by_role("button", name="重头开始（清空本题记录）").click()
        page.wait_for_selector(".test-wrap", timeout=20000)

        for si, sec in enumerate(sections):
            page.wait_for_selector(".q-pos", timeout=20000)
            print(f"[section {si+1}] {page.locator('.sec-name').inner_text()} "
                  f"({len(sec['questions'])} questions)")
            for qi, q in enumerate(sec["questions"]):
                if qi % 10 == 0 or qi == len(sec["questions"]) - 1:
                    print("   ", page.locator(".q-pos").inner_text())
                if q["type"] == "spr":
                    page.locator(".spr-input").fill(str(q["answer"]))
                else:
                    opts = page.locator(".opt")
                    n = opts.count()
                    done = False
                    for k in range(n):
                        bubble = opts.nth(k).locator(".opt-bubble").inner_text().strip()
                        if bubble == q["answer"]:
                            opts.nth(k).click()
                            done = True
                            break
                    if not done:
                        raise RuntimeError(f"option {q['answer']} not found for {q['qid']} (n={n})")
                if qi == 0 and si == 0:
                    page.screenshot(path=f"{OUT}/03-first-answer.png", full_page=True)
                # advance: last question's button opens the submit dialog
                page.locator(".q-actions .btn.primary").click()
                if qi == len(sec["questions"]) - 1:
                    page.wait_for_selector(".modal", timeout=10000)
                    page.get_by_role("button", name="确认提交").click()
            page.screenshot(path=f"{OUT}/04-section{si+1}-done.png", full_page=True)
            if si < len(sections) - 1:
                page.get_by_role("button", name="开始下一模块").click()
                time.sleep(0.5)

        page.wait_for_selector(".report", timeout=20000)
        page.wait_for_selector(".total-card .big", timeout=15000)
        big = page.locator(".total-card .big").inner_text().strip()
        lab = page.locator(".total-card .mini").inner_text().strip()
        print(f"[report] {big}   ({lab})")
        page.screenshot(path=f"{OUT}/05-report.png", full_page=True)
        print("[console errors]", len(errors))
        for e in errors[:5]:
            print("   !", e)
        browser.close()
        return big


if __name__ == "__main__":
    big = main()
    total = sum(len(s["questions"]) for s in sections)
    ok = big.replace(" ", "").startswith(f"{total}/{total}")
    print("SMOKE:", "PASS" if ok else f"FAIL (expected {total}/{total}, got {big})")
    sys.exit(0 if ok else 1)
