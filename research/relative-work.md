# Related work — measured 2026-12-10

Identification is from repository metadata and READMEs fetched through the GitHub API on 2026-12-10. Mechanism-level review per project is follow-up work; each row says what is verified and what is a plan.

## The base design

| Project | What it is (measured) | What nanofold takes |
|---|---|---|
| [NVlabs/nanolize](https://github.com/NVlabs/nanolize) | "Nanolize any repository into a nano one." Apache-2.0, Python 3.11+, arXiv 2612.10354. Agent rewrites, plain code judges against checks frozen before the rewrite. Runs as a plugin or MCP server for Claude Code, Codex, and Gemini; ships a pi extension. 23 published nano repositories, 1,318/1,318 frozen checks, source-token reductions averaging −45.3% (Python) and −58.8% (multi-language). Options: `scope`, `parallel`, `pair`, `carry`, `untested`, `performance`. | The whole architecture: author/judge separation, frozen checks, the run-directory convention (nanolize counts tokens with tiktoken cl100k; nanofold's house counter diverges deliberately — see UPSTREAM.md). Nanofold adds the two judge types below. |

## The survey set

| Project | What it is (measured) | Relationship to nanofold |
|---|---|---|
| [mattzcarey/everystate](https://github.com/mattzcarey/everystate) | "Lightning fast, formal verification engine" — 1,248★, active 2026-12-09. | The closest published artifact to the Lean judge's problem space (a fast formal-verification oracle). To review: what its engine checks, and whether its speed techniques apply to the freeze/check loop. |
| [antithesishq](https://github.com/antithesishq) | Antithesis — the deterministic software-testing platform; SDKs for Go and Rust; hands-on tutorials and test composers. | The runtime-verification complement: nanofold judges statically (kernel, elaborator, extraction), Antithesis judges executions deterministically. Their determinism property is also what makes differential testing trustworthy. |
| [antithesishq/bombadil](https://github.com/antithesishq/bombadil) | "Property-based testing for web and terminal UIs" — 3,699★, active 2026-12-10; bombadil-zoo fuzzes everything with it. | The differential-testing oracle for the Rust judge's cheap path: properties over shared inputs, run against both original and rewrite. |
| [hegeldev/hegel-rust](https://github.com/hegeldev/hegel-rust) | "Property-based testing for Rust, built on Hypothesis" — 403★, active 2026-12-05; hegel-core is a "universal property-based testing protocol, built on Hypothesis". | The same slot from the Hypothesis tradition: property generators for the Rust judge's differential path, with a protocol (hegel-core) worth reading for how properties are shared between tools. |
| [webfold-ai/apeiron](https://github.com/webfold-ai/apeiron) | Our core. Already carries Aeneas/Charon usage (the DeltaNet chunk-monoid extraction), and webfold itself carries Lean proofs (`proof/ScanProofs.lean`, `proof/bigint/*.lean`) over its Rust sources. | The first real target family. Any crate with existing Aeneas proofs gets the strong oracle for free: a rewrite that invalidates its proofs is RED before the cheap checks even matter. |

## What each row does NOT establish

- everystate's "formal verification engine" claim is verified only as the project's own description; what it actually checks is unreviewed.
- Antithesis's platform is closed-source; only the SDKs and examples are public.
- bombadil and hegel-rust are UI/property testers, not equivalence oracles — they supply the differential-testing half of the Rust judge, not the extraction half.
- The token-reduction numbers quoted from nanolize's README are nanolize's published results on its benchmark set, not nanofold results.
