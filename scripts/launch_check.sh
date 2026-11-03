#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPYCACHEPREFIX="${TMPDIR:-/tmp}/alp-pycache"  # keep bytecode off network/fuse mounts; see docs/AGENT_RUNBOOK.md

"$ROOT/scripts/quality_gate.sh"

test -f "$ROOT/docs/LAUNCH_PLAN_MAR5_2026.md"
test -f "$ROOT/docs/ONBOARDING.md"
test -f "$ROOT/docs/AGENT_CONTEXT.md"
test -f "$ROOT/docs/GIT_PUBLICATION.md"
test -f "$ROOT/docs/INTEROP_PACK.md"
test -f "$ROOT/docs/RELEASE_NOTES_V0_1_0_MVP.md"
test -f "$ROOT/INSTALL.md"
test -f "$ROOT/agent-manifest.json"
test -f "$ROOT/web/index.html"
test -f "$ROOT/web/landing.html"
test -f "$ROOT/web/alp_site.html"
test -f "$ROOT/web/agent.html"
test -f "$ROOT/LICENSE"
test -f "$ROOT/CHANGELOG.md"
test -f "$ROOT/docs/SECURITY_MODEL.md"
test -f "$ROOT/docs/AGENT_RUNBOOK.md"
test -f "$ROOT/tests/fixtures/v0.2.0/conformance.json"
test -f "$ROOT/tests/fixtures/v0.3.0/conformance.json"
test -f "$ROOT/docs/DETERMINISTIC_SEMANTICS.md"
test -f "$ROOT/docs/CANONICAL_ENCODING.md"
test -f "$ROOT/spec/golden/vectors.json"
test -f "$ROOT/spec/conformance-map.json"
PYTHONPATH="$ROOT" python3 -m unittest tests.test_canonical tests.test_profile tests.test_golden tests.test_hashing tests.test_normative_coverage -q
PYTHONPATH="$ROOT" python3 -m alp.cli hash "$ROOT/samples/add.alp" >/tmp/openalp-hash.out
PYTHONPATH="$ROOT" python3 -m alp.cli intent compile "$ROOT/samples/intents/greet.intent.json" --out /tmp/openalp-greet.alp >/tmp/openalp-intent-compile.out
PYTHONPATH="$ROOT" python3 -m alp.cli intent verify /tmp/openalp-greet.alp --intent "$ROOT/samples/intents/greet.intent.json" >/tmp/openalp-intent-verify.out
test -f "$ROOT/spec/intent-v0.3.md"
test -f "$ROOT/spec/interop-embedding-v0.3.md"
PYTHONPATH="$ROOT" python3 -m alp.cli interop embed /tmp/openalp-greet.alp --intent "$ROOT/samples/intents/greet.intent.json" --format mcp --out /tmp/openalp-capsule.json >/dev/null
PYTHONPATH="$ROOT" python3 -m alp.cli interop verify /tmp/openalp-capsule.json --format mcp >/tmp/openalp-interop-verify.out
PYTHONPATH="$ROOT" python3 -m unittest tests.test_conformance -q
test -f "$ROOT/docs/status.json"
PYTHONPATH="$ROOT" python3 -c "import json,sys; d=json.load(open('$ROOT/docs/status.json')); sys.exit(0 if d.get('week',{}).get('tasks') else 1)"
"$ROOT/scripts/setup.sh" >/tmp/openalp-setup.out
PYTHONPATH="$ROOT" python3 -m alp.cli bundle run --bundle "$ROOT/samples/add.alpp.json" --key "$ROOT/samples/dev_hmac.key" >/tmp/openalp-bundle-run.out
PYTHONPATH="$ROOT" python3 -m alp.cli bundle run --bundle "$ROOT/samples/add.alppb" --key "$ROOT/samples/dev_hmac.key" >/tmp/openalp-bundle-run-bin.out
PYTHONPATH="$ROOT" python3 -m alp.cli runtime validate "$ROOT/samples/add.alp" --hello "$ROOT/samples/hello_ref_vm.json" >/tmp/openalp-runtime-validate.out

echo "launch_check=ok"
