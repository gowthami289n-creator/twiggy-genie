#!/bin/zsh
set -eu
cd "${0:A:h}"
source .venv/bin/activate
export BASE=http://127.0.0.1:8766
curl -fsS --max-time 5 "$BASE/" >/dev/null || { echo 'Start the local app on port 8766 first.'; exit 1; }
echo 'Checking all six supplied files'
shasum -a 256 -c SHA256SUMS
python validate.py
echo 'Running local checks with simulated users and orders'
python -m pytest -q
echo 'Testing all 40 supplied requests. Read the failed list even if the tests above passed.'
python evaluate.py "$BASE"
