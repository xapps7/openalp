# OpenALP Interop Embedding v0.3

Status: active.

## 0. Position

OpenALP is not a transport. MCP and A2A already move payloads between agents, and the layer that competed with them was removed on 2026-11-03 (decision D4). What neither protocol has is any notion of a payload whose *meaning* and *result* a third party can check: an MCP tool result is content, an A2A artifact is parts with media types, and nothing in either says what the bytes compute.

This document specifies what OpenALP puts in that slot. The relationship is complementary by design: a protocol that makes the incumbents more useful does not have to beat them.

## 1. The capsule

The unit of exchange is a **capsule**: canonical JSON carrying an artifact, the profile it runs under, and optionally the intent it was compiled from and the result the sender obtained.

| Field | Required | Meaning |
| --- | --- | --- |
| `capsule_version` | yes | `"1"` |
| `media_type` | yes | `application/vnd.openalp.capsule+json` |
| `artifact_hex` | yes | the module bytes, lowercase hex |
| `profile` | yes | execution profile, per `CANONICAL_ENCODING.md` §3 |
| `intent` | no | the intent it was compiled from, per `intent-v0.3.md` |
| `expected_result` | no | the canonical result the sender obtained |
| `expected_hash` | no | the result hash the sender obtained |

Rules:

1. The profile MUST be present. An artifact without its profile is not reproducible, because the same artifact halts under one budget and traps under another.
2. Unknown fields MUST be rejected, not ignored.
3. `expected_result` and `expected_hash` are **claims, not evidence**. A recipient MUST recompute rather than trust them. Their value is that a mismatch becomes detectable instead of silent.
4. A capsule MUST NOT carry sender identity, timestamp or routing. Those belong to the host protocol, and including them would make an identical computation hash differently depending on who sent it.

## 2. What a recipient can establish, alone

Given a capsule and nothing else — no network, no registry, no trust in the sender:

1. the artifact is canonically encoded (`CANONICAL_ENCODING.md` §2);
2. executing it under the stated profile produces a particular result;
3. that result hashes to a particular value;
4. the sender's claimed result and hash either match or do not;
5. if an intent is present, the artifact genuinely realises it — checked by symbolic recovery, not by recompiling.

Point 5 is the one no other agent protocol can offer. It links *what was asked for* to *what was shipped* without trusting the compiler, the publisher or the runtime.

## 3. Embedding in MCP

A capsule goes into a tool result as an embedded resource with the OpenALP media type, and optionally in `structuredContent` under `openalp_capsule`.

A client that knows nothing about OpenALP still receives well-formed content. A client that does can verify everything in §2.

## 4. Embedding in A2A

A capsule goes into an artifact as a part carrying the OpenALP media type, base64-encoded.

A2A artifacts are explicitly generic containers with no executable semantics. This gives that slot a meaning without changing A2A.

## 5. Division of responsibility

**The capsule is OpenALP's contract.** Its fields, their canonical form, and what a recipient can conclude are specified here and will not change without a version bump.

**The wrapper is not.** The field names in §3 and §4 belong to MCP and A2A, whose specifications are theirs to revise. The helpers in `alp/interop.py` emit the conventional placement as of 2026-11-03 and are deliberately thin, so that a change on either side touches one function and not the protocol.

Implementations MUST NOT depend on a host wrapper shape for anything in §2. Every guarantee is derivable from the capsule alone.

## 6. What this does not do

1. No delivery. No ordering, retries, deadlines, acknowledgements or idempotency — that is the host protocol's job and was removed from this one.
2. No sender authentication. A2A agent cards and MCP authorization already do that comprehensively; a capsule says what the computation is, not who sent it. See `docs/SECURITY_MODEL.md`.
3. No discovery. A capsule is something you were handed, not something you look up.
4. The intent subset is narrow (`intent-v0.3.md` §6), so most capsules in practice will carry an artifact and a profile without an intent, and get guarantees 1 to 4 rather than all five.
