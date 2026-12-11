# Upstream provenance

House pattern: one row per thing taken from upstream, with the exact commit it was read at and what changed here.

| Where in nanofold | Upstream | Commit read | What changed |
|---|---|---|---|
| Whole architecture, `nanofold/common.py` conventions (run dirs, judge exit codes) | [NVlabs/nanolize](https://github.com/NVlabs/nanolize) (Apache-2.0) | `09e3648feb51d93447f33d1d2f8e1bf89e7324bb` (main, 2026-12-10) | Architecture followed and credited; no code copied — the judge types (Lean corpus, Rust-through-Charon/Aeneas) are new. The token metric is NOT nanolize's tiktoken: it is the house counter below, so rows compare within nanofold, not across the two harnesses. |
| Token metric | [webfold-ai/tokenizer](https://github.com/webfold-ai/tokenizer) (Apache-2.0; itself on apeiron v0.1.0 + wirefold v0.1.1 by tag) | `b607338750834e76d7512ab30ec49eb6636e262e` (main, 2026-12-11) | `nanofold/tools/tokencount` is a thin count-only bin over its API; the vocabulary is learned from the original's source and frozen with the manifest. The tokenizer crate has no release tag yet, so the bin pins the rev — the pin moves to a tag when the tokenizer chain (items 341/335) cuts one. |
| Rust pipeline shape | [githubnext/agentics](https://github.com/githubnext/agentics) `workflows/lean-squad.md` | `139fa09ef17cde4135e696ff8e7af09bc5ddfa6e` (main, 2026-12-10) | The `charon cargo --preset=aeneas` + `aeneas -backend lean` pipeline and the carried-exclusion model; layout simplified to `frozen/` + report JSON instead of the full formal-verification directory tree. |
| Extraction invocation order | [AeneasVerif/charon](https://github.com/AeneasVerif/charon), [AeneasVerif/aeneas](https://github.com/AeneasVerif/aeneas) (Apache-2.0/MIT per upstream) | documented pipeline, not vendored | `scripts/charon_extract.sh` wraps the two calls with timeouts; artifact names may need adjusting per the pinned install's versions. |

If a lane later vendors actual upstream code (rather than following a design), that code goes in its own directory with the upstream `LICENSE` file kept unchanged, and this table gains a row naming the exact files and commit.
