# OpenALP Intent Compilation v0.3 (spike)

Status: **spike**. Deliberately narrow, built to be thrown away or rewritten. Read §6 before relying on anything here.

## 0. What this is for

OpenALP's founding claim is that an agent should not have to translate a computation through human language to get it executed. Today the path is: agent writes English, a model writes code, something runs the code, and nothing connects the three.

Intent compilation closes that loop with two operations:

1. **Lower** a machine-declared intent to an executable artifact, deterministically.
2. **Verify** that an artifact realises an intent, *without re-running the compiler*.

The second is the one that matters, and the reason this is a pillar rather than a feature. Neither MCP nor A2A has any notion of what a payload was supposed to do that a third party can check. Re-compiling and comparing bytes would only prove the compiler is a function — it says nothing if the compiler is wrong.

## 1. What an intent is

A declaration of a computation over 64-bit integers, in canonical JSON:

```json
{
  "intent_version": "1",
  "emit": [72, 105, 33],
  "compute": { "op": "mul", "left": 6, "right": 7 }
}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `intent_version` | yes | `"1"` |
| `compute` | one of | an expression whose value is left on the stack |
| `emit` | one of | expressions whose low bytes are emitted, in order |

At least one of `compute` and `emit` MUST be present. Unknown fields MUST be rejected, not ignored.

An expression is either an integer literal in `-128…127`, or:

```json
{ "op": "add" | "sub" | "mul" | "div", "left": <expr>, "right": <expr> }
```

## 2. What an intent is not

1. **Not a program.** There are no variables, no control flow, no loops, no functions and no sequencing beyond `emit` then `compute`.
2. **Not a prompt.** There is no natural-language field anywhere, and there never will be. A free-text field would reintroduce exactly the translation step this exists to remove.
3. **Not a schema for tool calls.** It describes a computation, not an invocation. MCP already describes invocations.
4. **Not a source language.** It is a declaration of *what*, with lowering deciding *how*. A source language would make the artifact the authority; here the intent is.

## 3. Lowering

1. The lowering MUST be deterministic: the same intent MUST produce byte-identical module bytes.
2. Lowering order MUST be: every `emit` expression in declaration order, each followed by `PRINT_CHAR`; then `compute`, left on the stack; then `HALT`. Without a fixed order the same intent could lower two ways and the determinism invariant would not hold.
3. Expressions MUST lower post-order, left operand before right. This is load-bearing: `DETERMINISTIC_SEMANTICS.md` §2.3 makes the top of stack the right-hand operand, so reversing it silently inverts every subtraction and division.
4. A literal outside `-128…127` MUST be rejected rather than silently truncated. `PUSH_CONST` carries a signed byte; a wider constant has to be composed from arithmetic.

## 4. Verification

Verification MUST NOT call the compiler.

The procedure is symbolic recovery:

1. Walk the artifact's instruction stream over expression trees rather than integers.
2. `PUSH_CONST` pushes a literal; an arithmetic opcode pops two expressions and pushes the corresponding node; `PRINT_CHAR` moves the top expression to the emitted list; `HALT` stops.
3. The recovered intent is the emitted list plus at most one remaining stack expression.
4. An artifact verifies against an intent when the recovered intent is **structurally equal** to the declared one.

Why structural rather than behavioural: two different computations can produce the same number. `7 + 5` and `6 + 6` both yield 12, and a check that merely ran the artifact and compared results would accept either for either intent. Structural comparison distinguishes them, which is what makes the link between declaration and artifact meaningful.

An artifact containing an opcode outside the recoverable subset MUST be reported as unrecoverable rather than as unverified. The two are different: one means the artifact does not match, the other means this tool cannot tell.

## 5. What this buys

An agent can publish a pair — the intent hash and the artifact hash — and any third party can check, independently and offline, that the artifact realises the intent and that executing it yields a particular result. No trust in the compiler, the publisher, or the runtime is required at any step.

That chain is the thing no other agent protocol offers.

## 6. Limits, stated plainly

This is a spike. It is honest about being one.

1. **Straight-line code only.** `JMP`, `JZ`, `DUP` and `POP` are not recoverable, so any artifact using them cannot be verified — including every interesting program. Recovering control flow means symbolic execution with path conditions, which is a different and much larger piece of work.
2. **No input.** Modules are closed computations (decision D2), so an intent cannot be parameterised. This is the biggest limit on usefulness: the compiler produces constants, not functions.
3. **Four operators.** No comparison, no bitwise operations, no modulo.
4. **Literals are 8-bit.** A consequence of the instruction format, not a design choice.
5. **The compiler and the verifier share an author**, so a misreading in both would go unnoticed — the same caveat as the second implementation in `impl/c/`.

Limits 1 and 2 together mean this cannot yet express a computation anyone would pay for. The spike's purpose was to find out whether the declaration-to-artifact-to-verification chain works at all, not to be useful. It does work, and §5 is now demonstrable rather than aspirational.

The question it leaves open — and the one worth answering before building further — is whether intent compilation is valuable *without* input parameters. If it is not, an input model has to come before anything else, and decision D2 needs revisiting.
