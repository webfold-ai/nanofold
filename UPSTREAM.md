# Upstream provenance

House pattern: one row per thing taken from upstream, with the exact commit it was read at and what changed here.

| Where in nanofold | Upstream | Commit read | What changed |
|---|---|---|---|
| Whole architecture, `nanofold/common.py` conventions (run dirs, token metric, judge exit codes) | [NVlabs/nanolize](https://github.com/NVlabs/nanolize) (Apache-2.0) | `09e3648feb51d93447f33d1d2f8e1bf89e7324bb` (main, 2026-12-10) | Architecture followed and credited; no code copied — the judge types (Lean corpus, Rust-through-Charon/Aeneas) are new. Token metric kept identical (tiktoken cl100k_base) so rows compare. |
| Rust pipeline shape | [githubnext/agentics](https://github.com/githubnext/agentics) `workflows/lean-squad.md` | `139fa09ef17cde4135e696ff8e7af09bc5ddfa6e` (main, 2026-12-10) | The `charon cargo --preset=aeneas` + `aeneas -backend lean` pipeline and the carried-exclusion model; layout simplified to `frozen/` + report JSON instead of the full formal-verification directory tree. |
| Extraction invocation order | [AeneasVerif/charon](https://github.com/AeneasVerif/charon), [AeneasVerif/aeneas](https://github.com/AeneasVerif/aeneas) (Apache-2.0/MIT per upstream) | documented pipeline, not vendored | `scripts/charon_extract.sh` wraps the two calls with timeouts; artifact names may need adjusting per the pinned install's versions. |

If a lane later vendors actual upstream code (rather than following a design), that code goes in its own directory with the upstream `LICENSE` file kept unchanged, and this table gains a row naming the exact files and commit.
