# Design of record

Agreed 2026-12-10. Both tools implement Nanolize's architecture — an agent rewrites, and plain code judges the result against checks frozen before the rewrite ([NVlabs/nanolize](https://github.com/NVlabs/nanolize), Apache-2.0, [arXiv 2612.10354](https://arxiv.org/abs/2612.10354)) — for two targets nanolize does not yet cover.

## 1. Lean corpus nanolizer

**Target:** Lean 4 libraries and proof developments, such as Aeneas proof files or a Mathlib-dependent project.

**Frozen checks** (replacing nanolize's tests and baseline outputs):

- The set of public theorem and definition statements, with their types pinned. Kernel-checked statements are a stronger oracle than tests.
- A `lake build` that must pass.
- A scan that rejects `sorry`, new `axiom` declarations, and `native_decide` unless the original already used it.
- A comparison of `#print axioms` output, so the rewrite cannot depend on more axioms than the original.

**Allowed rewrites:** shorter proofs, merged lemmas, tactic golfing, and removal of dead or unused lemmas. Public statements stay fixed.

**Anti-hacking:** the author agent never edits the frozen statement file. The judge is plain code that reads the elaborated environment, not the author's report — mirroring nanolize's rule that the author never sees the tests.

**Metric:** token count of the proof files — the same measure nanolize uses.

## 2. Rust crate nanolizer using Charon/Aeneas

**Target:** safe, sequential Rust crates, the only subset Aeneas currently supports ([Aeneas projects page](https://aeneasverif.github.io/projects/)).

**Frozen checks:** run Charon on the original crate to get the LLBC; run Aeneas to get the generated Lean. Then freeze two things:

- the existing test suite, as nanolize does now;
- equivalence between the original and rewritten crates. The generated Lean encodings are compared per public function — ideally with proofs; the cheap version is differential testing on the same inputs.

**Pipeline:** the rewrite must compile through `charon cargo --preset=aeneas` and `aeneas -backend lean`, as in the [lean-squad workflow](https://github.com/githubnext/agentics/blob/main/workflows/lean-squad.md). The workflow's `Charon.toml` exclusions and narrowed scope are the model for handling code Charon cannot process.

**Handling unsupported code:** nanolize's `carry=` and `untested=keep` options already cover code that cannot be verified. Unsafe blocks and concurrency are carried over unchanged.

**Bonus:** if the original crate already has Aeneas proofs, the rewrite must keep them valid. That makes the proofs a free, very strong oracle. The Microsoft post-quantum crypto work (16.7 KLOC of Rust, 237 KLOC of Lean — [MSR publication](https://www.microsoft.com/en-us/research/publication/scaling-verification-of-cryptographic-software-with-aeneas-rust-and-lean/)) is the scale benchmark for this.

## Build order

1. Start with the Lean corpus tool. The oracle is simple and the kernel does the judging — the quicker proof of concept.
2. Add the Rust tool afterwards. Aeneas extraction then serves as an extra equivalence check on top of nanolize's existing Rust support.

## Implementation notes

- The frozen directory is sealed: the manifest hashes every frozen file at freeze time, and `check` recomputes the hash and fails closed on mismatch (exit 2). The author edits its branch; the judge reads `frozen/` read-only.
- New public declarations are allowed in the Lean judge (reported as info, never blocking) — the design freezes the original's public surface, it does not forbid growth.
- The token metric comes from the house basis, owner-directed 2026-12-11: `nanofold/tools/tokencount` (a thin bin over webfold-ai/tokenizer, which stands on apeiron v0.1.0 + wirefold v0.1.1 by tag), with the vocabulary learned from the original's source and frozen with the manifest. No third-party tokenizer, no fallback. Rows compare within nanofold; nanolize's published numbers use tiktoken cl100k_base and are not directly comparable.
- Measured Aeneas/Charon boundary, 2026-12-12 (pinned Charon 0.1.254, commit b104e24, and Aeneas 505b6ca3, both 2026-09-08 builds): the supported subset is a dependency-free crate over primitive types. `telos-window` (52 lines of Rust, one public function, one test file) extracts fully - LLBC 229,442 bytes, one Lean definition (`compaction_threshold`) - and freezes and checks GREEN through rust-nanolizer (4,794 tokens, 0 findings). Larger type graphs still fail in Aeneas `SymbolicToPureTypes.translate_fwd_ty` with `CFailure` (`webfold-cli-examples`, `webfold-wcxb`, `webfold-cdp-latency`, `seed-format`) or with `Unreachable` (`iotadb-bm25`); for `seed-format` the last signature logged before the failure is apeiron's GAT-returning `KeyReadout::key -> Self::Key<'_>`, which matches upstream Aeneas issue #1112 (GAT support, still open). Narrowing works only through `[package.metadata.charon]` in `Cargo.toml` - Charon 0.1.254 does not read a standalone `Charon.toml`: `start_from` on one leaf shrinks `seed-format`'s LLBC from 2,146,856 to 113,472 bytes and Aeneas exits 0, but an inherent-impl method root is emitted opaque and dropped from the Lean file (upstream #1505), so that slice freezes GREEN with an empty encoding, while a free-function root translates transparently (verified on a two-function fixture). Upstream is 141 Aeneas commits and 1,109 Charon commits ahead of the pin, with Charon associated-type and dyn-binder fixes landed since; the pinned install was not upgraded.
