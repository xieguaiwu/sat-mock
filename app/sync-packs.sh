#!/usr/bin/env bash
# 把 ../data/packs 同步进 public/packs（vite 静态目录），并生成 index.json
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p public/packs
rsync -a --delete ../data/packs/ public/packs/ 2>/dev/null || { rm -rf public/packs; mkdir -p public/packs; cp -r ../data/packs/. public/packs/; }

python3 - <<'EOF'
import json, glob, os
idx = []
for pj in sorted(glob.glob('public/packs/*/pack.json')):
    try:
        p = json.load(open(pj))
        idx.append({
            'packId': p['packId'],
            'title': p.get('title', p['packId']),
            'titleEn': p.get('titleEn'),
            'subject': p.get('subject'),
            'source': p.get('source'),
            'sections': [{'name': s.get('name'), 'questions': len(s.get('questions', [])),
                          'timeLimitSec': s.get('timeLimitSec')} for s in p.get('sections', [])]
        })
    except Exception as e:
        print(f"SKIP {pj}: {e}")
json.dump(idx, open('public/packs/index.json', 'w'), ensure_ascii=False, indent=1)
print(f"index.json: {len(idx)} pack(s)")
EOF
echo "packs synced: $(find public/packs -name pack.json | wc -l) pack(s)"
