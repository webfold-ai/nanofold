# nanofold

Frozen-check judges that let a coding agent shrink a Lean proof corpus or a Rust crate without changing what it does.

[Nanolize](https://github.com/NVlabs/nanolize) (Apache-2.0, [arXiv 2612.10354](https://arxiv.org/abs/2612.10354)) rewrites a repository into a smaller one and judges the rewrite against checks frozen before the rewrite: the agent rewrites, plain code decides, and the agent never sees the checks it is judged by. Nanolize rewrote 23 public repositories into nano ones that pass 1,318 of 1,318 frozen checks, with source-token reductions averaging −45.3% on the full-repo Python benchmarks and −58.8% on the multi-language set.

Nanofold implements that architecture for two targets nanolize does not yet cover.

## lean-nanolizer — Lean 4 corpora

Target: Lean 4 libraries and proof developments — Aeneas proof files, Mathlib-dependent projects, any corpus where the kernel, not a test suite, is the oracle.

The frozen checks:

- The set of public theorem and definition statements with their types pinned. Kernel-checked statements are a stronger oracle than tests: the freeze emits a checker file of `#check` and `#print axioms` lines for every public declaration, and the elaborator itself rejects a rewrite that changed a type.
- A green `lake build`.
- A `#print axioms` diff per public declaration — the one behavioural oracle, and it is total: the kernel names every axiom a proof leans on, so a new `sorry` (sorryAx), a `native_decide` (Lean.ofReduceBool), and any other new axiom dependence all surface in the diff, by name. There is no text-pattern gate between the author and the kernel.

Allowed rewrites: shorter proofs, merged lemmas, tactic golfing, removal of dead private lemmas. Public statements stay fixed.

## rust-nanolizer — Rust crates through Charon and Aeneas

Target: safe, sequential Rust crates, the subset [Aeneas](https://github.com/AeneasVerif/aeneas) supports today.

The pipeline extracts the crate with [Charon](https://github.com/AeneasVerif/charon) (`charon cargo --preset=aeneas`) and translates the resulting LLBC to Lean (`aeneas -backend lean`), as in the lean-squad workflow. The frozen artifacts are the original's LLBC and generated Lean encoding, its test-suite file inventory, and scan baselines. A rewrite must:

- extract cleanly through the same pipeline (a `Charon.toml` with exclusions is respected, and narrowed scope is the model for code Charon cannot process);
- keep every public function's generated signature;
- keep the carried test suite byte-identical and green — the judge hashes the test files, so a weakened test is a RED;
- add no `unsafe` or `extern` blocks unless the original carried them;
- keep any pre-existing Aeneas proofs valid — those proofs are the strongest oracle in the pipeline.

Unsupported code (unsafe blocks, concurrency) is carried over unchanged, following nanolize's `carry` and `untested=keep` options. The cheap equivalence path is differential testing; the strong path is proofs over the generated Lean encoding. The Microsoft post-quantum crypto effort (16.7 KLOC of Rust verified with 237 KLOC of Lean) is the scale reference for the strong path.

## Author/judge separation

- `freeze` runs against the original and writes `frozen/`: the checker file, the axiom map, the scan baselines, the token counts, and a manifest that hashes every frozen file. The judge recomputes that hash at check time and fails closed on a tampered frozen directory.
- `check` runs against the rewrite, reads `frozen/` read-only, and decides from elaborator output and scan counts — never from the author's report.
- The author works on its own branch and never edits `frozen/`.

## Quick start

```bash
pip install -e .

# Lean corpus:
lean-nanolizer freeze path/to/original --root-module MyLib --out frozen/
lean-nanolizer check path/to/rewrite --frozen frozen/ --report report.json

# Rust crate (charon and aeneas on PATH, or the team's pinned install):
rust-nanolizer freeze path/to/crate --out frozen/
rust-nanolizer check path/to/rewrite --frozen frozen/
```

Exit code 0 is GREEN, 1 is RED. Every run writes a JSON report listing the findings that fired. Work lands in `nanolize-runs/`, never inside the checkouts, following nanolize's convention.

The token metric is the house basis: the count comes from the house token counter (`nanofold/tools/tokencount`, a thin bin over webfold-ai/tokenizer, which itself stands on apeiron v0.1.0 and wirefold v0.1.1 by tag), with the vocabulary learned from the original's source. Both freeze and check re-derive the vocabulary from the same frozen training file, so a rewrite is measured in the original's units. There is no third-party tokenizer in the metric and no fallback: a missing binary is a loud judge fault. Rows compare within nanofold; nanolize's published numbers use its own tokenizer and are not directly comparable.

## Status

v0: judge CLIs, shared scanners, fixtures, unit tests, CI, and docs are in place. End-to-end verification on real corpora (fixture round-trip GREEN, `sorry` mutation RED, a real corpus frozen) is tracked on the project record and lands here as receipts. The Rust judge's full round-trip runs where Charon and Aeneas are installed — hosted runners do not install the OCaml side in this budget, so that gate runs on the team's pinned install or a self-hosted runner.

## Docs

The docs site lives in `docs-site/` — the [blume](https://github.com/haydenbleasel/blume) framework with the JSON report contracts rendered as an API reference. `npm run dev` and `npm run build` inside `docs-site/`; Node 22.19+.

## Related work

See `research/relative-work.md` for the measured survey: nanolize itself, apeiron (which already carries Aeneas/Charon extractions), everystate, Antithesis, Hegel, and bombadil — each with what it is and what nanofold takes from it.

## License

Apache-2.0, Copyright 2026 Webfold contributors. The architecture follows NVlabs/nanolize (Apache-2.0); see `NOTICE.md` and `UPSTREAM.md`.
