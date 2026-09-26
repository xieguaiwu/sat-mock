#!/usr/bin/env python3
"""vision_transcribe.py — Transcribe SAT pages via qwen3.8-flash on 阿里云百炼.

Reads pages/*.png (28 pages), sends each through the qwen vision endpoint,
and writes raw.json with integer-string keys "1".."28" (matching
sat_parse_transcript.py's key=int sort). Incremental: each page is merged
back to raw.json on success; failed pages are retried with exponential
backoff, then recorded to failed_pages.json.

Usage:
    python tools/vision_transcribe.py [--pages-dir pages] [--out data/rw-2023-05/raw.json] [--workers 4]

Line protocol expected from the model (downstream parser depends on it):
    HEADER: <module/test name or blank>
    FOOTER: <page number or blank>
    PASSAGE: <full passage text, possibly multi-line>
    PASSAGE2: <second passage if present>
    Q<num>: <stem; multi-line allowed>
    OPTIONS:
    A) ...  B) ...  C) ...  D) ...
    TABLE: <markdown or NONE>
"""
import argparse, base64, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

# ── Endpoint ──────────────────────────────────────────────────────────────────
API_KEY = os.environ.get("QWEN_API_KEY", "")
ENDPOINT = "https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/chat/completions"
PRIMARY_MODEL = "qwen3.8-flash"
FALLBACK_MODEL = "qwen3.7-max"
# ⚠️ 通道决策（用户 2026-09-26 拍板）：OCR 视觉转写固定走 qwen（百炼 Token Plan）。
# 不要换 longcat/LongCat-2.0 —— 实测无视觉（image_tokens=0，模型自答看不到图，
# models.json 09-13 记录与本机 09-26 复测一致）。文本类任务才可用 LongCat。

PROMPT = """You are transcribing an SAT Reading & Writing test page from a scan/image.

Output MUST follow this exact line-based format. The downstream parser is strict — do not deviate.

HEADER: <module name, e.g. "Module 1" or "Module 2" or blank if unclear>
FOOTER: <page number if visible, else blank>

If the page contains a reading passage (possibly with a second paired passage):
PASSAGE: <full passage text; preserve paragraph breaks; keep all line breaks within the passage as-is>
PASSAGE2: <if there is a second passage, else omit this line>

For EACH question on the page:
Q<number>: <question stem text; if text is underlined in the original mark it as [UL]text[/UL]>
OPTIONS:
A) <option A text>
B) <option B text>
C) <option C text>
D) <option D text>

If the question references a table/chart in the image, add:
TABLE: <transcribe the table in markdown, or write NONE if no table>

Rules:
- Every question MUST have exactly A) B) C) D).
- Q numbers are the question numbers printed on the page (e.g. Q1:, Q2:, Q3: …).
- Preserve spelling, capitalization, and punctuation exactly.
- Do not add commentary, explanations, or markdown outside the format above.
- If the page is a cover/blank/answer key, output only HEADER:/FOOTER: and nothing else.
"""

MAX_TOKENS = 4000  # per-page budget; safe ceiling for dense SAT pages
TIMEOUT = 180       # seconds per HTTP call


def call_vision(model: str, b64: str, attempt: int = 0) -> str:
    """Send one image to the qwen vision endpoint. Returns raw text content."""
    payload = {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": PROMPT},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64}"},
                    },
                ],
            }
        ],
    }
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        resp = json.load(r)
    return resp["choices"][0]["message"]["content"]


def transcribe_page(png_path: str) -> str:
    """Transcribe one PNG with retry + model fallback. Raises on total failure."""
    b64 = base64.b64encode(open(png_path, "rb").read()).decode()
    last_err = None

    for attempt in range(3):
        # first attempt on primary model; if 400 on primary, fall back immediately
        model = PRIMARY_MODEL
        try:
            text = call_vision(model, b64, attempt)
            return text
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:300]
            last_err = f"HTTP {e.code}: {body}"
            if e.code == 400:
                # try fallback model once
                try:
                    text = call_vision(FALLBACK_MODEL, b64, attempt)
                    print(f"    ↳ fallback {FALLBACK_MODEL} succeeded for {png_path}")
                    return text
                except Exception as e2:
                    last_err = f"HTTP 400 then fallback failed: {e2}"
            elif e.code == 429:
                wait = 15 * (attempt + 1)
                print(f"    ↳ rate limited, sleeping {wait}s")
                time.sleep(wait)
                continue
            else:
                # 5xx etc — backoff and retry
                wait = 2 ** (attempt + 2)
                print(f"    ↳ attempt {attempt+1} failed ({last_err}), sleeping {wait}s")
                time.sleep(wait)
                continue
        except Exception as e:
            last_err = str(e)
            wait = 2 ** (attempt + 1)
            print(f"    ↳ attempt {attempt+1} error: {last_err}, sleeping {wait}s")
            time.sleep(wait)
            continue

    raise RuntimeError(f"All 3 attempts failed for {png_path}: {last_err}")


def load_json_safe(path: str) -> dict:
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {}


def save_json(path: str, data: dict):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages-dir", default="pages")
    ap.add_argument("--out", default="data/rw-2023-05/raw.json")
    ap.add_argument("--failed", default="data/rw-2023-05/failed_pages.json")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    if not API_KEY:
        sys.exit("ERROR: QWEN_API_KEY not set. Run: source ~/.pi/provider.env")

    # collect and sort pages; derive 1-based key from filename
    pngs = sorted(
        [
            os.path.join(args.pages_dir, f)
            for f in os.listdir(args.pages_dir)
            if f.endswith(".png")
        ]
    )
    if not pngs:
        sys.exit(f"No PNGs in {args.pages_dir}")

    # map: png_path -> page_key string ("1".."28")
    page_map = {}
    for p in pngs:
        base = os.path.basename(p)
        # page_000.png -> "1", page_001.png -> "2", etc.
        num = int(base.replace("page_", "").replace(".png", ""))
        page_map[p] = str(num + 1)

    # resume: load existing raw.json and failed_pages.json
    raw = load_json_safe(args.out)
    failed = load_json_safe(args.failed)

    # figure out which pages still need transcription
    pending = [p for p in pngs if page_map[p] not in raw and page_map[p] not in failed]
    done_already = len(raw)
    print(f"Total pages: {len(pngs)} | already done: {done_already} | pending: {len(pending)}")

    if not pending:
        print("Nothing to do.")
        return

    # process with thread pool
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        future_to_path = {ex.submit(transcribe_page, p): p for p in pending}
        for fut in as_completed(future_to_path):
            path = future_to_path[fut]
            key = page_map[path]
            try:
                text = fut.result()
                raw[key] = text
                save_json(args.out, raw)
                print(f"  ✓ page {key} ({os.path.basename(path)}) -> raw.json [{len(raw)}/{len(pngs)}]")
            except Exception as e:
                failed[key] = {"file": os.path.basename(path), "error": str(e)}
                save_json(args.failed, failed)
                print(f"  ✗ page {key} ({os.path.basename(path)}) FAILED: {e}")

    # final summary
    total_done = len(raw)
    total_failed = len(failed)
    print(f"\n=== DONE {total_done}/{len(pngs)} pages transcribed, {total_failed} failed ===")
    if total_failed:
        print(json.dumps(failed, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
