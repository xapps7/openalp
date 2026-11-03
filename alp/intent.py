from __future__ import annotations

"""Intent compilation: a declared computation, lowered to a verifiable artifact.

This is the pillar nothing else addresses. MCP and A2A carry opaque
payloads; neither has a notion of *what a payload was supposed to do*
that anything can check independently.

The claim OpenALP makes is that an agent should not have to translate
through human language to get a computation executed. So an intent is
machine-declared, lowered deterministically, and — the part that matters
— the resulting artifact can be checked against the intent **without
re-running the compiler**.

That last property is the whole point. Re-compiling and comparing bytes
only proves the compiler is a function; it tells you nothing if the
compiler is wrong. Verification here walks the artifact symbolically,
reconstructs what it computes, and compares that to what was declared.
A compiler bug shows up as a mismatch.

Status: spike. Deliberately narrow, and documented as such in
spec/intent-v0.3.md: straight-line integer expressions and byte output.
No control flow, no persistence, no registry, no transport.
"""

import json
from dataclasses import dataclass

from .canonical import canonical_json
from .format import Instruction, Module, VERSION, encode_module, parse_module

INTENT_VERSION = "1"
OPS = {"add": 0x02, "sub": 0x03, "mul": 0x04, "div": 0x05}
PUSH_CONST, HALT, PRINT_CHAR = 0x01, 0x08, 0x0B
CONST_MIN, CONST_MAX = -128, 127


class IntentError(ValueError):
    pass


# -- the declared form ------------------------------------------------------


@dataclass(frozen=True)
class Const:
    value: int

    def to_dict(self) -> object:
        return self.value


@dataclass(frozen=True)
class BinOp:
    op: str
    left: "Expr"
    right: "Expr"

    def to_dict(self) -> object:
        return {"op": self.op, "left": self.left.to_dict(), "right": self.right.to_dict()}


Expr = Const | BinOp


@dataclass(frozen=True)
class Intent:
    compute: Expr | None
    emit: tuple[Expr, ...]

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {"intent_version": INTENT_VERSION}
        if self.compute is not None:
            payload["compute"] = self.compute.to_dict()
        if self.emit:
            payload["emit"] = [e.to_dict() for e in self.emit]
        return payload

    def canonical_json(self) -> str:
        return canonical_json(self.to_dict())


def parse_expr(payload: object) -> Expr:
    if isinstance(payload, bool):
        raise IntentError("a boolean is not an integer expression")
    if isinstance(payload, int):
        if not CONST_MIN <= payload <= CONST_MAX:
            raise IntentError(
                f"literal {payload} is outside the {CONST_MIN}..{CONST_MAX} range PUSH_CONST can "
                "encode; compose it from arithmetic instead"
            )
        return Const(payload)
    if not isinstance(payload, dict):
        raise IntentError(f"expression must be an integer or an object, got {type(payload).__name__}")
    unknown = set(payload) - {"op", "left", "right"}
    if unknown:
        raise IntentError(f"unknown expression fields: {sorted(unknown)}")
    op = payload.get("op")
    if op not in OPS:
        raise IntentError(f"unsupported op {op!r}; this spike supports {sorted(OPS)}")
    if "left" not in payload or "right" not in payload:
        raise IntentError(f"op {op} needs both left and right")
    return BinOp(op, parse_expr(payload["left"]), parse_expr(payload["right"]))


def parse_intent(payload: object) -> Intent:
    if not isinstance(payload, dict):
        raise IntentError("intent must be a JSON object")
    if payload.get("intent_version") != INTENT_VERSION:
        raise IntentError(f"unsupported intent_version {payload.get('intent_version')!r}")
    unknown = set(payload) - {"intent_version", "compute", "emit"}
    if unknown:
        raise IntentError(f"unknown intent fields: {sorted(unknown)}")

    compute = parse_expr(payload["compute"]) if "compute" in payload else None
    raw_emit = payload.get("emit", [])
    if not isinstance(raw_emit, list):
        raise IntentError("emit must be a list")
    emit = tuple(parse_expr(e) for e in raw_emit)

    if compute is None and not emit:
        raise IntentError("an intent must declare compute, emit, or both")
    return Intent(compute=compute, emit=emit)


# -- lowering ---------------------------------------------------------------


def _lower_expr(expr: Expr, out: list[Instruction]) -> None:
    """Post-order, so operands are on the stack before the operator.

    Left is lowered before right, which puts right on top — and
    DETERMINISTIC_SEMANTICS.md section 2.3 says the top of stack is the
    right-hand operand. Getting this backwards would silently invert
    every subtraction and division.
    """
    if isinstance(expr, Const):
        out.append(Instruction(PUSH_CONST, expr.value & 0xFF, 0, 0))
        return
    _lower_expr(expr.left, out)
    _lower_expr(expr.right, out)
    out.append(Instruction(OPS[expr.op], 0, 0, 0))


def compile_intent(intent: Intent) -> bytes:
    """Lower an intent to module bytes. Deterministic: same intent, same bytes.

    Order is fixed by the specification, not by convenience: every emit in
    declaration order, then compute left on the stack, then HALT. Without
    a fixed order the same intent could lower two ways and the invariant
    would not hold.
    """
    instrs: list[Instruction] = []
    for expr in intent.emit:
        _lower_expr(expr, instrs)
        instrs.append(Instruction(PRINT_CHAR, 0, 0, 0))
    if intent.compute is not None:
        _lower_expr(intent.compute, instrs)
    instrs.append(Instruction(HALT, 0, 0, 0))
    return encode_module(Module(version=VERSION, flags=0, entry=0, instructions=tuple(instrs)))


# -- verification, without recompiling --------------------------------------


def recover_intent(artifact: bytes) -> Intent:
    """Reconstruct what an artifact computes, by walking it symbolically.

    This never calls compile_intent. It interprets the instruction stream
    over expression trees instead of integers, so the result is what the
    artifact *means* rather than what it yields. That is what makes the
    check independent of the compiler: a compiler that lowered the wrong
    expression produces an artifact whose recovered intent differs.
    """
    module = parse_module(artifact)
    stack: list[Expr] = []
    emitted: list[Expr] = []

    for index, inst in enumerate(module.instructions):
        op = inst.opcode
        if op == PUSH_CONST:
            value = inst.a - 256 if inst.a > 127 else inst.a
            stack.append(Const(value))
        elif op in OPS.values():
            if len(stack) < 2:
                raise IntentError(f"instruction {index}: not enough operands to recover an expression")
            right = stack.pop()
            left = stack.pop()
            name = next(k for k, v in OPS.items() if v == op)
            stack.append(BinOp(name, left, right))
        elif op == PRINT_CHAR:
            if not stack:
                raise IntentError(f"instruction {index}: PRINT_CHAR with nothing to emit")
            emitted.append(stack.pop())
        elif op == HALT:
            break
        else:
            raise IntentError(
                f"instruction {index}: opcode {op:#04x} is outside the subset this spike can "
                "recover. Control flow and stack shuffling are not supported — see "
                "spec/intent-v0.3.md."
            )

    if len(stack) > 1:
        raise IntentError(f"{len(stack)} values left on the stack; an intent declares at most one compute")
    return Intent(compute=stack[0] if stack else None, emit=tuple(emitted))


def verify(artifact: bytes, intent: Intent) -> dict[str, object]:
    """Does this artifact realise this intent?

    Structural comparison of the declared expression tree against the one
    recovered from the bytes. No recompilation anywhere in this path.
    """
    recovered = recover_intent(artifact)
    matches = recovered == intent
    return {
        "verified": matches,
        "declared": intent.to_dict(),
        "recovered": recovered.to_dict(),
        "method": "symbolic recovery from the artifact; the compiler is not consulted",
    }


def load_intent(path) -> Intent:
    try:
        return parse_intent(json.loads(path.read_text()))
    except json.JSONDecodeError as exc:
        raise IntentError(f"invalid intent JSON: {exc}") from exc
