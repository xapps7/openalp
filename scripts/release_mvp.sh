#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST="$ROOT/dist"
# Single source of truth: agent-manifest.json. The hardcoded v0.1.0-mvp here
# disagreed with every doc advertising v0.1.1 for eight months.
VERSION="v$(python3 -c 'import json;print(json.load(open("'"$ROOT"'/agent-manifest.json"))["version"])')"
PKG="openalp-${VERSION}.tar.gz"

mkdir -p "$DIST"
"$ROOT/scripts/quality_gate.sh"

TMPDIR=$(mktemp -d)
trap 'rm -rf "$TMPDIR"' EXIT

mkdir -p "$TMPDIR/openalp"
cp -R "$ROOT/alp" "$TMPDIR/openalp/"
cp -R "$ROOT/spec" "$TMPDIR/openalp/"
cp -R "$ROOT/samples" "$TMPDIR/openalp/"
cp -R "$ROOT/docs" "$TMPDIR/openalp/"
cp -R "$ROOT/scripts" "$TMPDIR/openalp/"
cp -R "$ROOT/tests" "$TMPDIR/openalp/"
cp -R "$ROOT/web" "$TMPDIR/openalp/"
cp -R "$ROOT/impl" "$TMPDIR/openalp/"
cp "$ROOT/README.md" "$ROOT/INSTALL.md" "$ROOT/pyproject.toml" "$ROOT/LICENSE" "$ROOT/CHANGELOG.md" "$ROOT/.gitignore" "$ROOT/agent-manifest.json" "$TMPDIR/openalp/"
# agent-manifest.json was absent from every previous archive, so an agent that
# installed from a tarball could not find the manifest the manifest told it to read.
find "$TMPDIR/openalp" -depth -type d -name "__pycache__" -exec rm -rf {} \;

cat > "$TMPDIR/openalp/RELEASE.txt" <<REL
OpenALP ${VERSION}
Build date: $(date -u +"%Y-%m-%dT%H:%M:%SZ")
Contents: runtime, CLI, web demos, samples, specs, golden vectors, second implementation, agent manifest
REL

tar -czf "$DIST/$PKG" -C "$TMPDIR" openalp

echo "created=$DIST/$PKG"
