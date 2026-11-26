#!/usr/bin/env bash
# Stage 1: fast checks. Runs on every push and takes seconds.
set -euo pipefail
cd "$(dirname "$0")/.."               # always run from the repo's top folder

echo "== helm lint"
helm lint chart/shop --strict         # --strict: warnings count as failures

echo "== render the chart with every customer's values"
for f in customers/*.yaml; do
  echo "-- $f"
  helm template shop chart/shop -f "$f" > /dev/null
done

echo "== unit tests"
python -m pytest -q
