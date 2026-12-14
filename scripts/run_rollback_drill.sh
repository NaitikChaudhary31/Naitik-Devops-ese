#!/usr/bin/env bash
set -euo pipefail
export AWS_DEFAULT_REGION=ap-south-1 AWS_REGION=ap-south-1 AWS_PAGER=''
app=uc06-feedback-ese
git status --porcelain
python3 - <<'PY'
from pathlib import Path
p=Path('src/app.py')
s=p.read_text()
assert 'RELEASE = "v2"' in s
s=s.replace('RELEASE = "v2"', 'RELEASE = "v3-drill"')
s=s.replace('    try:\n        status, body = route(event)', '''    if event.get("resource") == "/health" and headers.get("x-uc06-drill") == "true":
        LOG.error("UC06 rollback drill request_id=%s", context.aws_request_id)
        raise RuntimeError("Controlled UC06 rollback drill")
    try:
        status, body = route(event)''')
p.write_text(s)
PY
git add src/app.py
git commit -m "Exercise automatic canary rollback with authenticated health probe"
candidate=$(git rev-parse HEAD)
nohup python3 scripts/verify_live.py rollback --out evidence/rollback.json --window-size 25 > rollback-monitor.log 2>&1 < /dev/null &
git push origin main
for _ in $(seq 1 90); do
  result=$(aws codepipeline list-pipeline-executions --pipeline-name "$app" --max-results 10 \
    --query "pipelineExecutionSummaries[?sourceRevisions[0].revisionId=='$candidate'] | [0].status" --output text)
  case "$result" in
    Failed|Succeeded|Stopped) break;;
  esac
  sleep 7
done
printf 'DRILL_PIPELINE_STATUS=%s\n' "$result"
git revert --no-edit "$candidate"
git push origin main
