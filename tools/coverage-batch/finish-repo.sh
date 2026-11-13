#!/bin/sh
# Steps 2.7 to 2.10 of the cycle: save the result of one repository, regenerate the document,
# archive and clean up, and commit.   finish-repo.sh <slug>
set -eu
slug=$1
cd "$(dirname "$0")"
python3 save-results.py "$slug" --cleanup
python3 update-docs.py
status=$(python3 -c "import csv,sys; print(next(r['status'] for r in csv.DictReader(open('../../data/results/coverage/coverage-batch-repositories.csv')) if r['slug']=='$slug'))")
cd ../..
find tools/coverage-batch -name __pycache__ -prune -exec rm -rf {} \;
git add -A tools/coverage-batch data/results docs/methodology/coverage-batch-run-pt-br.md
git commit -q -F - <<MSG
feat: add coverage batch result for $slug ($status)

Result of the coverage flow on $slug, saved in data/results/coverage and in the batch document.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_0133apGK3SeWnaNFL7PPwDaQ
MSG
git log --oneline -1
