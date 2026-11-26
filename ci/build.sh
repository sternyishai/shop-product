#!/usr/bin/env bash
# Stage 2: build the offline bundle (chart + images + tools) as one file.
set -euo pipefail
cd "$(dirname "$0")/.."

# Version: a git tag like v1.2.0 gives "1.2.0". Anything else gets a dev version.
TAG=$(git describe --tags --exact-match 2>/dev/null || true)
if [[ -n "$TAG" ]]; then
  VERSION=${TAG#v}
else
  VERSION="0.0.0-g$(git rev-parse --short HEAD)"
fi

# The CPU type of the target servers. Here: the same as this machine.
case "$(uname -m)" in
  arm64|aarch64) PLATFORM=linux/arm64 ;;
  *)             PLATFORM=linux/amd64 ;;
esac

APP_VERSION=$(grep '^appVersion:' chart/shop/Chart.yaml | cut -d'"' -f2)
IMAGE="nginx:$APP_VERSION"
echo "== building shop $VERSION (image $IMAGE, $PLATFORM)"

rm -rf dist && mkdir -p dist/bundle
helm package chart/shop --version "$VERSION" -d dist/bundle
docker pull -q --platform "$PLATFORM" "$IMAGE"
docker save --platform "$PLATFORM" "$IMAGE" -o dist/bundle/images.tar
cp tools/healthcheck.py dist/bundle/
echo "$VERSION" > dist/bundle/VERSION

tar czf "dist/shop-bundle-$VERSION.tar.gz" -C dist bundle
ls -lh dist/*.tar.gz
