from __future__ import annotations

"""Carrying a verifiable OpenALP computation inside someone else's protocol.

OpenALP is not a transport. MCP and A2A already move payloads, and the
audit on 2026-08-27 removed the layer that competed with them. What they
do not have is any notion of a payload whose meaning and result a third
party can check. Their payload slots are opaque: an MCP tool result is
content, an A2A artifact is parts with media types, and neither says
anything about what the bytes compute.

This module fills that slot. The unit is a **capsule**: an artifact, the
profile it should run under, and optionally the intent it was compiled
from and the result it should produce. A recipient can verify all of it
offline, without trusting the sender, the compiler or the runtime.

Deliberate separation of concerns: the capsule is OpenALP's contract and
is specified exactly. The wrapper that puts a capsule into an MCP result
or an A2A artifact belongs to those protocols, whose field names are
theirs to change. The helpers here emit the conventional shape and are
explicit that the inner capsule is the part OpenALP guarantees.

No transport, no delivery semantics, no ordering, no retries. Those are
the host protocol's job and were deleted from this one.
"""

import base64
import json
from pathlib import Path

from .canonical import canonical_json, canonical_result, require_canonical_module
from .hashing import execute_and_hash
from .intent import Intent, IntentError, parse_intent
from .intent import verify as verify_intent
from .profile import ExecutionProfile, parse_profile
from .vm import VMTrap

CAPSULE_VERSION = "1"
MEDIA_TYPE_MODULE = "application/vnd.openalp.module"
MEDIA_TYPE_CAPSULE = "application/vnd.openalp.capsule+json"


class InteropError(ValueError):
    pass


# -- the capsule ------------------------------------------------------------


def make_capsule(
    artifact: bytes,
    profile: ExecutionProfile | None = None,
    intent: Intent | None = None,
    include_expected: bool = True,
) -> dict[str, object]:
    """Build a capsule around an artifact.

    `include_expected` records the result and hash the sender got. That is
    a claim, not evidence -- the recipient recomputes it. Its value is
    that a mismatch is detectable rather than silent.
    """
    profile = profile or ExecutionProfile.default()
    require_canonical_module(artifact)

    capsule: dict[str, object] = {
        "capsule_version": CAPSULE_VERSION,
        "media_type": MEDIA_TYPE_CAPSULE,
        "artifact_hex": artifact.hex(),
        "profile": profile.to_dict(),
    }
    if intent is not None:
        capsule["intent"] = intent.to_dict()
    if include_expected:
        result, digest = execute_and_hash(artifact, profile)
        capsule["expected_result"] = result.to_dict()
        capsule["expected_hash"] = digest
    return capsule


def parse_capsule(payload: object) -> tuple[bytes, ExecutionProfile, Intent | None, dict[str, object]]:
    if not isinstance(payload, dict):
        raise InteropError("capsule must be a JSON object")
    if payload.get("capsule_version") != CAPSULE_VERSION:
        raise InteropError(f"unsupported capsule_version {payload.get('capsule_version')!r}")

    known = {"capsule_version", "media_type", "artifact_hex", "profile", "intent",
             "expected_result", "expected_hash"}
    unknown = set(payload) - known
    if unknown:
        raise InteropError(f"unknown capsule fields: {sorted(unknown)}")

    hex_bytes = payload.get("artifact_hex")
    if not isinstance(hex_bytes, str) or not hex_bytes:
        raise InteropError("artifact_hex must be a non-empty string")
    try:
        artifact = bytes.fromhex(hex_bytes)
    except ValueError as exc:
        raise InteropError(f"artifact_hex is not valid hex: {exc}") from exc

    if "profile" not in payload:
        raise InteropError("capsule must carry the profile its artifact runs under")
    profile = parse_profile(payload["profile"])

    intent = None
    if "intent" in payload:
        try:
            intent = parse_intent(payload["intent"])
        except IntentError as exc:
            raise InteropError(f"capsule intent is invalid: {exc}") from exc

    return artifact, profile, intent, payload


def verify_capsule(payload: object) -> dict[str, object]:
    """Check everything a capsule claims, from the capsule alone.

    Nothing here trusts the sender. The artifact is re-parsed, re-executed
    and re-hashed; the intent, if present, is checked by symbolic recovery
    rather than by recompiling.
    """
    artifact, profile, intent, raw = parse_capsule(payload)

    report: dict[str, object] = {
        "capsule_version": CAPSULE_VERSION,
        "artifact_bytes": len(artifact),
        "canonical_artifact": True,
        "profile": profile.to_dict(),
    }

    try:
        result, digest = execute_and_hash(artifact, profile)
    except VMTrap as trap:  # pragma: no cover - execute_and_hash absorbs traps
        result, digest = canonical_result(trap), None

    report["result"] = result.to_dict()
    report["hash"] = digest

    if "expected_hash" in raw:
        report["hash_matches_claim"] = raw["expected_hash"] == digest
    if "expected_result" in raw:
        report["result_matches_claim"] = raw["expected_result"] == result.to_dict()
    if intent is not None:
        report["intent_verified"] = verify_intent(artifact, intent)["verified"]

    checks = [v for k, v in report.items() if k.endswith(("_matches_claim", "_verified"))]
    report["verified"] = bool(checks) and all(checks)
    report["checked"] = sorted(
        k for k in report if k.endswith(("_matches_claim", "_verified"))
    )
    return report


def capsule_json(capsule: dict[str, object]) -> str:
    return canonical_json(capsule)


# -- host embeddings --------------------------------------------------------
#
# The outer shapes below belong to MCP and A2A. Their field names are
# defined by those protocols and may change with their versions; the
# capsule inside is what OpenALP specifies and guarantees. Treat these as
# the conventional placement, and the capsule as the contract.


def embed_mcp(capsule: dict[str, object]) -> dict[str, object]:
    """Place a capsule in an MCP tool result as an embedded resource.

    MCP results carry content blocks. A capsule goes in as a resource with
    the OpenALP media type, so a client that knows nothing about OpenALP
    still sees well-formed content, and one that does can verify it.
    """
    text = capsule_json(capsule)
    return {
        "content": [{
            "type": "resource",
            "resource": {
                "uri": f"openalp:capsule/{capsule.get('expected_hash', 'unhashed')}",
                "mimeType": MEDIA_TYPE_CAPSULE,
                "text": text,
            },
        }],
        "structuredContent": {"openalp_capsule": capsule},
    }


def extract_mcp(payload: object) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise InteropError("MCP result must be a JSON object")
    structured = payload.get("structuredContent")
    if isinstance(structured, dict) and "openalp_capsule" in structured:
        return structured["openalp_capsule"]
    for block in payload.get("content") or []:
        if not isinstance(block, dict):
            continue
        resource = block.get("resource")
        if isinstance(resource, dict) and resource.get("mimeType") == MEDIA_TYPE_CAPSULE:
            try:
                return json.loads(resource["text"])
            except (KeyError, json.JSONDecodeError) as exc:
                raise InteropError(f"MCP resource does not carry a readable capsule: {exc}") from exc
    raise InteropError("no OpenALP capsule found in this MCP result")


def embed_a2a(capsule: dict[str, object], name: str = "openalp-capsule") -> dict[str, object]:
    """Place a capsule in an A2A artifact as a part.

    A2A artifacts are composed of parts carrying media types, with no
    notion of executable content. This gives that slot a meaning.
    """
    return {
        "name": name,
        "parts": [{
            "kind": "file",
            "file": {
                "name": "capsule.json",
                "mimeType": MEDIA_TYPE_CAPSULE,
                "bytes": base64.b64encode(capsule_json(capsule).encode("utf-8")).decode("ascii"),
            },
        }],
    }


def extract_a2a(payload: object) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise InteropError("A2A artifact must be a JSON object")
    for part in payload.get("parts") or []:
        if not isinstance(part, dict):
            continue
        file_part = part.get("file")
        if isinstance(file_part, dict) and file_part.get("mimeType") == MEDIA_TYPE_CAPSULE:
            try:
                return json.loads(base64.b64decode(file_part["bytes"]).decode("utf-8"))
            except Exception as exc:
                raise InteropError(f"A2A part does not carry a readable capsule: {exc}") from exc
    raise InteropError("no OpenALP capsule found in this A2A artifact")


EMBEDDINGS = {"mcp": (embed_mcp, extract_mcp), "a2a": (embed_a2a, extract_a2a)}


def load_capsule(path: Path) -> dict[str, object]:
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise InteropError(f"invalid capsule JSON: {exc}") from exc
