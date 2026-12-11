# Agent conventions for this repository

For coding agents working here. The design of record is `research/design.md`; new information does not change the goal unless the owner or coordinator says so.

## Judge/author separation

- `frozen/` is written only by `freeze`, once, against the original. The author never edits it: the manifest digest recomputes at check time and any mismatch exits 2.
- The judge decides from its own measurements. Do not add code paths where the judge reads the author's report.

## Commits and pushes

- Commit messages reference the Operately task id for the work.
- Run the exposure scan over every added file's text before pushing: no internal addresses, hostnames, guest ids, or internal paths in any tracked file.
- `.github/workflows/*` pushes go over SSH (`git@github.com:...`) in one foreground session; a scoped HTTPS token is refused for workflow files by design.
- Git runs on the verification host, not the workstation.

## Verification runs

- The token metric needs the house token counter on PATH: build `nanofold/tools/tokencount` (cargo build --release) on the verification host and keep the binary on PATH, or point WEBFOLD_TOKENCOUNT at it. There is no third-party fallback by design.
- The Charon/Aeneas pipeline runs where it is installed (the team's pinned install or a self-hosted runner). Builds there run through the resource gateway, capped, with three free-memory readings before starting; a resource cap is never raised, and a death at the cap is reported as peak plus cap.
- Leave a pick-up note (command, output path, state) before any long step, so a resumed session continues instead of restarting.
- Private repository note: GitHub Actions for this repo sit behind the minutes gate while it is private; CI runs start when the repo publishes.

## What this repo is

Two frozen-check judges implementing NVlabs/nanolize's architecture: `lean-nanolizer` (Lean 4 corpora) and `rust-nanolizer` (Rust crates through Charon/Aeneas). The design of record is `research/design.md`; related work is `research/relative-work.md`; the publication gate is `research/publication-checklist.md`.
