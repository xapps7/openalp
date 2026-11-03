# OpenALP Worklog

## Logging Rules

1. Log only actual implementation, testing, debugging, or spec-writing time.
2. Group work into focused blocks with concrete outputs.
3. Record total hours at the end of each day.
4. Keep all work local until explicit release approval.

## 2026-03-18

### Block 1

- Duration: `1.4h`
- Focus: Binary bundle path follow-up
- Output:
  - added `.alppb` compact bundle support
  - added bundle auto-detect runtime path
  - added binary bundle tests

### Block 2

- Duration: `1.8h`
- Focus: Protocol governance and runtime validation
- Output:
  - added [alp/protocol.py](alp/protocol.py)
  - added protocol lifecycle enforcement
  - added `alp runtime validate`
  - wired handshake and bundle checks into governance path

### Block 3

- Duration: `1.3h`
- Focus: Specs, manifests, and validation
- Output:
  - added [alp-governance-v0.2.md](spec/alp-governance-v0.2.md)
  - added [runtime-semantics-v0.2.md](spec/runtime-semantics-v0.2.md)
  - added [index.json](spec/index.json)
  - updated launch checks
  - ran full local test suite and launch check

### Block 3

- Duration: `2.5h`
- Focus: `p1-result-hash`, `p1-golden-vectors`, `p1-conformance-tests` — phase 1 closed
- Output:
  - `alp/hashing.py`: the invariant stated formally with its quantification, `H(A,P) = sha256(canonical_preimage_json(...))`, plus `alp hash`
  - a trap hashes like a halt; two runs with identical results but different budgets hash differently, which is the profile earning its place in the preimage
  - `spec/golden/vectors.json`: 19 vectors at the edges languages disagree on — wraparound, INT64_MIN, all four division sign cases, operand order, budget boundary both sides, all 256 output bytes
  - `trap.invalid_opcode` found unreachable by a valid artifact (the parser rejects first); recorded as unreachable with the reason rather than quietly missing
  - `spec/conformance-map.json` + `tests/test_normative_coverage.py`: all 28 normative sections mapped, built as a ratchet so gaps carry reasons and can only fall
  - the ratchet immediately caught my own rewrite of semantics §10 for containing an unmapped normative token
  - suite `156` -> `185`; phase 1 complete

### Block 4

- Duration: `2.0h`
- Focus: a second implementation, to test whether the specs are implementable from the text
- Output:
  - `impl/c/alpvm.c` — independent C implementation written from the two spec documents, no dependencies, SHA-256 inline
  - C chosen because signed overflow is undefined there, so §4.2's "modulo 2^64, reinterpret as signed" had to be taken literally
  - first run: 18 of 19 golden vectors agreed, 1 diverged, **and Python was the wrong one**
  - bug: the stack guard raised without the execution frame, so `trap.stack_underflow` reported `steps: 0` instead of 1, and output produced before the trap was discarded entirely
  - the second half was exposed by no vector and would have corrupted the hash of any program printing before it underflowed
  - vector corrected with the old value, new value and deciding clauses recorded in `spec/golden/vectors.json`
  - after the fix: 19 of 19 agree on both result and hash
  - §6.6 cross-implementation agreement is now enforced, not approximated
  - new finding F9: Python rejects unknown opcodes at parse, C traps at runtime, and the spec does not say which is right

### Block 5

- Duration: `0.5h`
- Focus: `D3` — resolving F9 myself, on delegation
- Output:
  - §1.9 rewritten: an unknown opcode is a parse-time rejection, so such a module has no result and no hash
  - reportable trap set shrinks from six codes to five; `trap.invalid_opcode` removed
  - C implementation gains `validate_opcodes()` and now rejects at parse like Python
  - rationale and the rejected alternative recorded in `status.json`

### Block 6

- Duration: `1.5h`
- Focus: `D4` and `D5` — clearing the decisions that had been open nine weeks
- Output:
  - deleted the transport abstraction layer: `alp/transport/`, `tests/test_transport.py`, three CLI commands, `samples/add.alpe.json` — 1,274 lines
  - transport specs withdrawn rather than deleted: files kept, moved to `spec/index.json` `withdrawn`, headers say why
  - nothing pillar-strengthening lost: content-derived identity now lives in `canonical_preimage()`, which states it more strongly than a delivery wrapper did
  - removed `install.release_tarball` from the manifest — the published archive was a 2026-03-17 snapshot with no manifest, no queue and no runbook, and it passed its own older checks so nothing failed loudly
  - `release_mvp.sh` now reads its version from `agent-manifest.json` instead of a hardcoded `v0.1.0-mvp`, and ships the manifest and `impl/`
  - fixed the four-week-old reviewer findings: runbook absolute Mac paths, `cd alp_mvp` in README, version mismatch
  - suite `194` -> `156`; all seven advertised commands verified against a clean run

### Block 7

- Duration: `2.0h`
- Focus: phase 2 opened — `intent-compilation-spike`, the pillar with nothing built
- Output:
  - `spec/intent-v0.3.md` defines an intent and, explicitly, what it is not: no natural-language field, ever
  - `alp/intent.py`: parse, deterministic lowering, verification by symbolic recovery
  - verification never calls the compiler — a test patches `compile_intent` to raise and it still passes
  - the test that justifies the design: `7+5` and `6+6` both yield 12, and each artifact fails against the other's intent
  - full chain demonstrated: intent → artifact → hash, each independently checkable
  - CLI `alp intent compile|verify`, samples in `samples/intents/`
  - the coverage ratchet caught two requirements in my own spec written as observations rather than rules; both now normative
  - suite `156` -> `179`

### Block 8

- Duration: `1.5h`
- Focus: `mcp-a2a-adapters` — the last pillar, phase 2 closed
- Output:
  - `spec/interop-embedding-v0.3.md` + `alp/interop.py`: the capsule — artifact plus profile, optionally intent and the sender's claimed result
  - claimed results are claims, not evidence; the recipient recomputes, and a lying claim is caught
  - five things a recipient establishes from the capsule alone, offline, trusting nobody
  - capsule is OpenALP's contract; MCP and A2A wrapper shapes are theirs. A test asserts the guarantees are byte-identical with and without a wrapper
  - CLI `alp interop embed|verify`, both host formats
  - the ratchet again caught a prohibition in my own spec written as an observation
  - suite `179` -> `197`; all four pillars now have something built against them

### Total

- `14.5h`

## 2026-08-27

### Block 1

- Duration: `0.4h`
- Focus: Resume and verification
- Output:
  - verified repo state against [HANDOFF_2026-08-27.md](docs/HANDOFF_2026-08-27.md)
  - ran full suite (26 passing) and `launch_check.sh`
  - committed the Phase 2C governance/runtime work locally (`070568a`, `a2284e1`), no push

### Block 2

- Duration: `2.6h`
- Focus: Transport abstraction layer
- Output:
  - added [transport-envelope-v0.2.json](spec/transport-envelope-v0.2.json)
  - added [transport-semantics-v0.2.md](spec/transport-semantics-v0.2.md)
  - added `alp/transport/`: status model, envelope, transport interface, local reference transport
  - content-derived envelope identity, logical clock, deterministic backoff
  - idempotency via receipt store, per-stream contiguous ordering with pending-buffer flush
  - added CLI: `transport envelope create`, `transport envelope validate`, `transport send`
  - registered both specs in `spec/index.json`, extended `launch_check.sh`

### Block 3

- Duration: `1.0h`
- Focus: Tests and docs
- Output:
  - added [test_transport.py](tests/test_transport.py) (34 cases)
  - coverage: identity derivation, tamper and forgery rejection, retry classification, attempt bounds, deadline expiry, idempotent replay, ordering flush, stale rejection, CLI paths
  - suite now `60` tests passing, `launch_check.sh` ok
  - updated `agent-manifest.json` and `PHASE2_PROGRESS.md`

### Block 4

- Duration: `2.0h`
- Focus: Roadmap reconciliation and gap closure
- Output:
  - added [status.json](docs/status.json) as the single machine-readable work queue
  - audited `NEXT_ACTIONS.md`: four of five items already shipped, one partial; retired it to a pointer
  - added Clock Policy section to transport semantics (`step` vs `observed`, quantization rule, determinism downgrade)
  - added `quantize_ms` and `Transport.describe()` conformance statement
  - extended adversarial corpus to bundles, manifests and hello payloads (`test_malformed.py`: 4 -> 21 cases)
  - added [SECURITY_MODEL.md](docs/SECURITY_MODEL.md); flagged 24-bit demo RSA as non-security in `agent-manifest.json`
  - suite now `80` tests passing

### Block 5

- Duration: `1.5h`
- Focus: Conformance corpus and a build hazard
- Output:
  - froze `tests/fixtures/v0.2.0/` with recorded digests and expected execution results
  - added `tests/test_conformance.py` (11 cases); verified by simulating a format-version bump, which fails the corpus as intended
  - found and fixed a stale-bytecode hazard: source and `.pyc` shared mtime `1787817261` on the fuse mount, so the suite ran code no longer on disk
  - gate scripts now export `PYTHONPYCACHEPREFIX`; hazard documented in the runbook
  - suite now `91` tests passing

### Block 6

- Duration: `1.5h`
- Focus: Mandate change — prevent OpenALP from becoming unnecessary
- Output:
  - verified overlap against MCP spec `2026-07-28` and the current A2A specification rather than from memory
  - added four-pillar admission test to [status.json](docs/status.json) and [AGENT_RUNBOOK.md](docs/AGENT_RUNBOOK.md); both agents now reject before they build
  - audited 14 features: 4 keep, 6 remove, 3 reject, 1 add
  - cancelled `identity-spec-draft` — fully duplicated by A2A security schemes and MCP authorization, and it was the task the daily agent would have started on 28 August
  - cancelled `trace-export`, `package registry`, `economic hooks`
  - queued `intent-compilation-spike` and `mcp-a2a-adapters` as the only pillar-strengthening work
  - queued `deprecate-transport-surface` pending approval: 783 lines of transport against a 441-line deterministic core

### Block 7

- Duration: `1.0h`
- Focus: Phase 1 — specification phase opened
- Output:
  - tested the target invariant against the reference VM and found it does not hold across implementations
  - eight findings recorded in `status.json`, each reproduced by running code; three fatal
  - `F1` arbitrary-precision arithmetic: 127^16 yields a 112-bit value, no defined width
  - `F2` floor division: -7/2 = -4 where C, Rust, Go and WASM give -3
  - `F4` step budget changes the outcome of an identical artifact and lives in neither module nor profile
  - queued six ordered phase-1 tasks; phase discipline added to the runbook
  - deferred intent compilation and interop adapters to phase 2

### Block 8

- Duration: `0.5h`
- Focus: Unblock phase 1
- Output:
  - forbade agents from settling permanent decisions (wire formats, numeric semantics, hash preimages, protocol versions)
  - `D1` numeric model decided: i64 two's complement, wrapping add/sub/mul, division truncating toward zero, traps on div-by-zero and `-2^63 / -1`, `PRINT_CHAR` total over the low 8 bits
  - `D2` modules are closed computations; invariant drops "canonical input"; `step_budget` becomes a required profile field, resolving `F4`
  - six of eight findings now resolved by decision rather than deferred
  - all six phase-1 tasks unblocked

### Block 9

- Duration: `1.0h`
- Focus: `p1-numeric-model` implemented; agent execution failure diagnosed
- Output:
  - implemented D1 in `alp/vm.py`: `wrap_i64`, `div_i64`, `VMTrap` with canonical codes
  - ADD/SUB/MUL now compute modulo 2^64 and never trap; DIV truncates toward zero
  - `trap.div_by_zero` and `trap.div_overflow` are the first canonical trap codes
  - `PRINT_CHAR` total over the i64 range, emitting low 8 bits — all 256 byte values now reachable
  - added `tests/test_numeric.py` (18 cases), including a differential check that division matches C semantics
  - suite `91` -> `109`; frozen corpus v0.2.0 verified unchanged, so no migration needed
  - diagnosed why no agent work landed: both scheduled tasks run with `FOLDERS_STATE_NONE`

### Total

- `11.5h`

## 2026-11-03

### Block 1

- Duration: `2.0h`
- Focus: `p1-execution-semantics` — the phase-1 deliverable, plus the code it depends on
- Output:
  - added `alp/profile.py`: `ExecutionProfile` with required `step_budget`, canonical serialization, shipped as `samples/profile.default.json`
  - `run_module(module, profile)` — no budget argument, no default anywhere in the library; `run_bundle` and the transport executor take a profile too
  - every CLI command that executes now echoes the profile it used
  - closed trap taxonomy of six codes; budget exhaustion is a trap, not a bare `VMError`
  - added `tests/test_profile.py` (20 cases); suite `109` -> `129`
  - wrote [DETERMINISTIC_SEMANTICS.md](docs/DETERMINISTIC_SEMANTICS.md) v0.3 — all seven areas, superseding `runtime-semantics-v0.2`
  - split `decided` / `specified` / `implemented` / `enforced` in `status.json`; F4 had been reading as done since August while the code ignored it
  - 66 days of no commits diagnosed: the build agent never had folder access and never worked

### Block 2

- Duration: `2.5h`
- Focus: `p1-canonical-encoding` — the second phase-1 deliverable
- Output:
  - `VMResult.output` is now `bytes`; `PRINT_CHAR` appends one byte (F7)
  - rewrote the assertions in `test_numeric.py` that had made output-as-text normative
  - `VMTrap` carries the steps, stack and output built before it, so a trap has a result
  - added `alp/canonical.py`: canonical JSON, `require_canonical_module`, `canonical_result`, `canonical_preimage`
  - wrote [CANONICAL_ENCODING.md](docs/CANONICAL_ENCODING.md) v0.3
  - new corpus `tests/fixtures/v0.3.0/` recording exact canonical JSON; v0.2.0 kept byte-identical and superseded, not re-frozen
  - added `tests/test_canonical.py` (21 cases) incl. injectivity and totality; suite `129` -> `156`
  - all eight determinism findings now closed

### Total

- `4.5h`
