from __future__ import annotations

"""Intent compilation: declaration -> artifact -> independent verification.

The test that carries the weight is
`test_two_intents_with_the_same_answer_do_not_verify_against_each_other`.
7 + 5 and 6 + 6 both yield 12, so any check that merely ran the artifact
and compared results would accept either intent for either artifact.
Structural recovery distinguishes them, and that is the whole reason the
verification step is worth anything.
"""

import json
import unittest
from pathlib import Path

from alp.format import Instruction, Module, VERSION, encode_module
from alp.hashing import execute_and_hash
from alp.intent import (
    BinOp,
    Const,
    Intent,
    IntentError,
    compile_intent,
    load_intent,
    parse_intent,
    recover_intent,
    verify,
)
from alp.profile import ExecutionProfile

REPO = Path(__file__).parent.parent
ADD = {"intent_version": "1", "compute": {"op": "add", "left": 7, "right": 5}}
SAME_ANSWER = {"intent_version": "1", "compute": {"op": "add", "left": 6, "right": 6}}
GREET = {"intent_version": "1", "emit": [72, 105, 33],
         "compute": {"op": "mul", "left": 6, "right": 7}}


class ParsingTests(unittest.TestCase):
    def test_a_literal_is_an_expression(self) -> None:
        self.assertEqual(parse_intent({"intent_version": "1", "compute": 5}).compute, Const(5))

    def test_nested_expressions(self) -> None:
        intent = parse_intent({"intent_version": "1", "compute":
                               {"op": "mul", "left": {"op": "add", "left": 1, "right": 2}, "right": 3}})
        self.assertEqual(intent.compute, BinOp("mul", BinOp("add", Const(1), Const(2)), Const(3)))

    def test_an_intent_must_declare_something(self) -> None:
        with self.assertRaises(IntentError):
            parse_intent({"intent_version": "1"})

    def test_unknown_fields_are_rejected(self) -> None:
        with self.assertRaises(IntentError) as ctx:
            parse_intent({"intent_version": "1", "compute": 1, "prompt": "add two numbers"})
        self.assertIn("prompt", str(ctx.exception))

    def test_there_is_no_natural_language_field(self) -> None:
        # Section 2.2: a free-text field would reintroduce the translation
        # step intent compilation exists to remove.
        for field in ("prompt", "description", "goal", "instruction"):
            with self.subTest(field=field), self.assertRaises(IntentError):
                parse_intent({"intent_version": "1", "compute": 1, field: "whatever"})

    def test_unsupported_op_is_rejected(self) -> None:
        with self.assertRaises(IntentError):
            parse_intent({"intent_version": "1", "compute": {"op": "pow", "left": 2, "right": 8}})

    def test_out_of_range_literal_is_rejected_not_truncated(self) -> None:
        with self.assertRaises(IntentError) as ctx:
            parse_intent({"intent_version": "1", "compute": 300})
        self.assertIn("300", str(ctx.exception))

    def test_booleans_are_not_integers(self) -> None:
        with self.assertRaises(IntentError):
            parse_intent({"intent_version": "1", "compute": True})

    def test_unsupported_version_is_rejected(self) -> None:
        with self.assertRaises(IntentError):
            parse_intent({"intent_version": "9", "compute": 1})


class LoweringTests(unittest.TestCase):
    def test_lowering_is_deterministic(self) -> None:
        a = compile_intent(parse_intent(GREET))
        b = compile_intent(parse_intent(GREET))
        self.assertEqual(a, b)

    def test_the_artifact_computes_what_was_declared(self) -> None:
        result, _ = execute_and_hash(compile_intent(parse_intent(ADD)), ExecutionProfile.default())
        self.assertEqual(result.stack, (12,))

    def test_emit_and_compute_together(self) -> None:
        result, _ = execute_and_hash(compile_intent(parse_intent(GREET)), ExecutionProfile.default())
        self.assertEqual(bytes.fromhex(result.to_dict()["output_hex"]), b"Hi!")
        self.assertEqual(result.stack, (42,))

    def test_operand_order_is_not_inverted(self) -> None:
        # Section 3.3. If left and right were lowered the other way round,
        # this would be -7 and every division would be wrong too.
        intent = parse_intent({"intent_version": "1", "compute": {"op": "sub", "left": 10, "right": 3}})
        result, _ = execute_and_hash(compile_intent(intent), ExecutionProfile.default())
        self.assertEqual(result.stack, (7,))

    def test_division_follows_the_runtime_rules(self) -> None:
        intent = parse_intent({"intent_version": "1", "compute": {"op": "div", "left": -7, "right": 2}})
        result, _ = execute_and_hash(compile_intent(intent), ExecutionProfile.default())
        self.assertEqual(result.stack, (-3,))


class VerificationTests(unittest.TestCase):
    def test_an_artifact_verifies_against_its_own_intent(self) -> None:
        intent = parse_intent(GREET)
        self.assertTrue(verify(compile_intent(intent), intent)["verified"])

    def test_two_intents_with_the_same_answer_do_not_verify_against_each_other(self) -> None:
        # The test that justifies structural comparison. Both compute 12.
        a, b = parse_intent(ADD), parse_intent(SAME_ANSWER)
        art_a, art_b = compile_intent(a), compile_intent(b)

        result_a, _ = execute_and_hash(art_a, ExecutionProfile.default())
        result_b, _ = execute_and_hash(art_b, ExecutionProfile.default())
        self.assertEqual(result_a.stack, result_b.stack, "precondition: both must yield 12")

        self.assertTrue(verify(art_a, a)["verified"])
        self.assertTrue(verify(art_b, b)["verified"])
        self.assertFalse(verify(art_a, b)["verified"])
        self.assertFalse(verify(art_b, a)["verified"])

    def test_a_tampered_artifact_fails(self) -> None:
        intent = parse_intent(ADD)
        artifact = bytearray(compile_intent(intent))
        artifact[13] = 9  # change the first literal
        self.assertFalse(verify(bytes(artifact), intent)["verified"])

    def test_verification_does_not_call_the_compiler(self) -> None:
        # Section 4: re-compiling would only prove the compiler is a
        # function. Patch it to explode and verification must still work.
        import alp.intent as mod

        intent = parse_intent(GREET)
        artifact = compile_intent(intent)
        original = mod.compile_intent
        mod.compile_intent = lambda *a, **k: (_ for _ in ()).throw(
            AssertionError("verification must not recompile"))
        try:
            self.assertTrue(verify(artifact, intent)["verified"])
        finally:
            mod.compile_intent = original

    def test_recovery_round_trips(self) -> None:
        intent = parse_intent(GREET)
        self.assertEqual(recover_intent(compile_intent(intent)), intent)

    def test_unrecoverable_is_distinguished_from_unverified(self) -> None:
        # Section 4: "cannot tell" is not the same answer as "does not match".
        with_jump = encode_module(Module(
            version=VERSION, flags=0, entry=0,
            instructions=(Instruction(0x01, 1, 0, 0), Instruction(0x06, 2, 0, 0),
                          Instruction(0x08, 0, 0, 0))))
        with self.assertRaises(IntentError) as ctx:
            recover_intent(with_jump)
        self.assertIn("outside the subset", str(ctx.exception))

    def test_too_many_stack_values_is_rejected(self) -> None:
        two_left = encode_module(Module(
            version=VERSION, flags=0, entry=0,
            instructions=(Instruction(0x01, 1, 0, 0), Instruction(0x01, 2, 0, 0),
                          Instruction(0x08, 0, 0, 0))))
        with self.assertRaises(IntentError):
            recover_intent(two_left)


class ChainTests(unittest.TestCase):
    """Intent hash + artifact hash + result hash, checkable by a third party."""

    def test_the_whole_chain_is_reproducible(self) -> None:
        intent = parse_intent(GREET)
        artifact = compile_intent(intent)
        result, digest = execute_and_hash(artifact, ExecutionProfile.default())

        self.assertTrue(verify(artifact, intent)["verified"])
        # Nothing in the chain depends on trusting the compiler or runtime:
        # the intent is canonical, the artifact is bytes, the hash is over
        # a specified preimage.
        self.assertEqual(intent.canonical_json(), parse_intent(json.loads(intent.canonical_json())).canonical_json())
        self.assertTrue(digest.startswith("sha256:"))
        _, again = execute_and_hash(artifact, ExecutionProfile.default())
        self.assertEqual(digest, again)


class ShippedSamplesTests(unittest.TestCase):
    def test_the_sample_intents_compile_and_verify(self) -> None:
        for path in sorted((REPO / "samples" / "intents").glob("*.intent.json")):
            with self.subTest(intent=path.name):
                intent = load_intent(path)
                self.assertTrue(verify(compile_intent(intent), intent)["verified"])


if __name__ == "__main__":
    unittest.main()
