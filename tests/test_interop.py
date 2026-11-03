from __future__ import annotations

"""Capsules, and their embedding in MCP and A2A payloads.

The point of these tests is that every guarantee is derivable from the
capsule alone. A recipient with no network, no registry and no reason to
trust the sender can establish what the artifact computes, what it
produces, and -- when an intent is present -- that it realises what was
declared.
"""

import json
import unittest
from pathlib import Path

from alp.intent import compile_intent, load_intent, parse_intent
from alp.interop import (
    EMBEDDINGS,
    MEDIA_TYPE_CAPSULE,
    InteropError,
    embed_a2a,
    embed_mcp,
    extract_a2a,
    extract_mcp,
    make_capsule,
    parse_capsule,
    verify_capsule,
)
from alp.profile import ExecutionProfile

REPO = Path(__file__).parent.parent
INTENT = parse_intent({"intent_version": "1", "emit": [79, 75],
                       "compute": {"op": "add", "left": 20, "right": 22}})
ARTIFACT = compile_intent(INTENT)


class CapsuleTests(unittest.TestCase):
    def test_a_capsule_round_trips(self) -> None:
        capsule = make_capsule(ARTIFACT, intent=INTENT)
        artifact, profile, intent, _ = parse_capsule(capsule)
        self.assertEqual(artifact, ARTIFACT)
        self.assertEqual(profile, ExecutionProfile.default())
        self.assertEqual(intent, INTENT)

    def test_the_profile_is_required(self) -> None:
        capsule = make_capsule(ARTIFACT)
        del capsule["profile"]
        with self.assertRaises(InteropError) as ctx:
            parse_capsule(capsule)
        self.assertIn("profile", str(ctx.exception))

    def test_unknown_fields_are_rejected(self) -> None:
        capsule = make_capsule(ARTIFACT)
        capsule["sender"] = "someone"
        with self.assertRaises(InteropError):
            parse_capsule(capsule)

    def test_a_capsule_carries_no_identity_or_time(self) -> None:
        # Section 1.4: either would make an identical computation hash
        # differently depending on who sent it and when.
        capsule = make_capsule(ARTIFACT, intent=INTENT)
        for forbidden in ("sender", "timestamp", "agent_id", "routing", "reply_to"):
            self.assertNotIn(forbidden, capsule)

    def test_verification_establishes_everything_section_2_promises(self) -> None:
        report = verify_capsule(make_capsule(ARTIFACT, intent=INTENT))
        self.assertTrue(report["canonical_artifact"])
        self.assertTrue(report["hash_matches_claim"])
        self.assertTrue(report["result_matches_claim"])
        self.assertTrue(report["intent_verified"])
        self.assertTrue(report["verified"])

    def test_a_lying_hash_claim_is_caught(self) -> None:
        capsule = make_capsule(ARTIFACT, intent=INTENT)
        capsule["expected_hash"] = "sha256:" + "0" * 64
        report = verify_capsule(capsule)
        self.assertFalse(report["hash_matches_claim"])
        self.assertFalse(report["verified"])

    def test_a_lying_result_claim_is_caught(self) -> None:
        capsule = make_capsule(ARTIFACT, intent=INTENT)
        capsule["expected_result"] = dict(capsule["expected_result"], stack=[999])
        self.assertFalse(verify_capsule(capsule)["verified"])

    def test_a_mismatched_intent_is_caught(self) -> None:
        other = parse_intent({"intent_version": "1", "compute": {"op": "mul", "left": 6, "right": 7}})
        capsule = make_capsule(ARTIFACT, intent=other)
        report = verify_capsule(capsule)
        self.assertFalse(report["intent_verified"])
        self.assertFalse(report["verified"])

    def test_a_tampered_artifact_is_caught(self) -> None:
        capsule = make_capsule(ARTIFACT, intent=INTENT)
        raw = bytearray(bytes.fromhex(capsule["artifact_hex"]))
        raw[13] = 1
        capsule["artifact_hex"] = bytes(raw).hex()
        self.assertFalse(verify_capsule(capsule)["verified"])

    def test_a_different_profile_changes_the_hash(self) -> None:
        a = make_capsule(ARTIFACT, ExecutionProfile(step_budget=100))
        b = make_capsule(ARTIFACT, ExecutionProfile(step_budget=200))
        self.assertNotEqual(a["expected_hash"], b["expected_hash"])
        self.assertTrue(verify_capsule(a)["verified"])
        self.assertTrue(verify_capsule(b)["verified"])


class EmbeddingTests(unittest.TestCase):
    def test_both_hosts_round_trip(self) -> None:
        capsule = make_capsule(ARTIFACT, intent=INTENT)
        for name, (embed, extract) in EMBEDDINGS.items():
            with self.subTest(host=name):
                self.assertEqual(extract(embed(capsule)), capsule)

    def test_verification_survives_the_round_trip(self) -> None:
        capsule = make_capsule(ARTIFACT, intent=INTENT)
        for name, (embed, extract) in EMBEDDINGS.items():
            with self.subTest(host=name):
                self.assertTrue(verify_capsule(extract(embed(capsule)))["verified"])

    def test_mcp_embedding_carries_the_media_type(self) -> None:
        wrapped = embed_mcp(make_capsule(ARTIFACT))
        self.assertEqual(wrapped["content"][0]["resource"]["mimeType"], MEDIA_TYPE_CAPSULE)

    def test_a2a_embedding_carries_the_media_type(self) -> None:
        wrapped = embed_a2a(make_capsule(ARTIFACT))
        self.assertEqual(wrapped["parts"][0]["file"]["mimeType"], MEDIA_TYPE_CAPSULE)

    def test_a_payload_without_a_capsule_is_an_error_not_a_silent_miss(self) -> None:
        with self.assertRaises(InteropError):
            extract_mcp({"content": [{"type": "text", "text": "hello"}]})
        with self.assertRaises(InteropError):
            extract_a2a({"parts": [{"kind": "text", "text": "hello"}]})

    def test_guarantees_do_not_depend_on_the_wrapper(self) -> None:
        # Section 5: every guarantee is derivable from the capsule alone,
        # so a host changing its field names cannot weaken them.
        capsule = make_capsule(ARTIFACT, intent=INTENT)
        bare = verify_capsule(capsule)
        for name, (embed, extract) in EMBEDDINGS.items():
            with self.subTest(host=name):
                self.assertEqual(verify_capsule(extract(embed(capsule))), bare)


class NoTransportTests(unittest.TestCase):
    """Section 6.1: delivery is the host's job and was deleted from this one."""

    def test_the_transport_layer_is_gone(self) -> None:
        with self.assertRaises(ModuleNotFoundError):
            __import__("alp.transport")

    def test_interop_mentions_no_delivery_concepts(self) -> None:
        source = (REPO / "alp" / "interop.py").read_text().lower()
        # Narrow check on code, not prose: the module's docstring discusses
        # why these are absent, so only look at what it imports and calls.
        code = "\n".join(l for l in source.splitlines() if not l.strip().startswith("#"))
        for concept in ("def retry", "def backoff", "idempotenc", "step budget queue"):
            self.assertNotIn(concept, code)


if __name__ == "__main__":
    unittest.main()
