#!/usr/bin/env bash
set -euo pipefail
umask 077
scratch=$(mktemp)
trap 'rm -f "$scratch"' EXIT
npx --yes newman@6.2.1 run UC06_Postman_Collection.json \
  --env-var "demoToken=$(cat .demo-token)" --reporters cli,json --reporter-json-export "$scratch"
python3 - "$scratch" <<'PY'
import json
from pathlib import Path
import sys
r=json.loads(Path(sys.argv[1]).read_text())['run']
summary={'requests':r['stats']['requests']['total'], 'assertions':r['stats']['assertions']['total'],
         'failures':len(r['failures']),
         'checks':[(ex['item']['name'],ex['response']['code']) for ex in r['executions']]}
Path('evidence/newman-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
PY
