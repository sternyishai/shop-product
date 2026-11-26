#!/usr/bin/env bash
# Stage 3: install the bundle on a real cluster, the way a customer would.
set -euo pipefail
cd "$(dirname "$0")/.."

CLUSTER=${1:-practice}                # kind cluster name: first argument, or "practice"
NS=ci-test

BUNDLE=$(ls dist/shop-bundle-*.tar.gz)
rm -rf dist/unpacked && mkdir -p dist/unpacked
tar xzf "$BUNDLE" -C dist/unpacked
B=dist/unpacked/bundle

echo "== load images into cluster '$CLUSTER' (no internet needed)"
kind load image-archive "$B/images.tar" --name "$CLUSTER"

echo "== install from the bundle"
helm upgrade --install shop "$B"/shop-*.tgz \
  --namespace "$NS" --create-namespace \
  -f customers/customer-a.yaml \
  --set image.pullPolicy=Never \
  --rollback-on-failure --timeout 3m

echo "== verify with the health check that ships in the bundle"
python "$B/healthcheck.py" -n "$NS" --wait 60

echo "== clean up (only reached if everything passed)"
helm uninstall shop -n "$NS"
kubectl delete namespace "$NS"
