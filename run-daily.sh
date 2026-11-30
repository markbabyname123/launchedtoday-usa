#!/bin/bash
# Daily LaunchedToday refresh: fetch, build, check, deploy to Cloudflare Pages.
set -euo pipefail
cd /workspace/launchedtoday-repo
mkdir -p node_modules logs
LOG=logs/$(date +%F).log
{
python3 pipeline/fetch.py
python3 pipeline/build.py
python3 pipeline/check.py
npx -y wrangler@4 pages deploy _site --project-name=launchedtoday-usa --branch=main
date -u +%FT%TZ > data/last-run.txt
git add -A data && git commit -qm "daily data $(date +%F)" || true
} >> "$LOG" 2>&1
echo "OK $(tail -3 $LOG)"
