# X-NF-001 protocol — stratified frozen judges vs test-only judging vs harness savings

- Experiment ID: `X-NF-001`
- Target claims: `C-NF-001` (primary), `C-NF-002`, `C-NF-004`, `C-NF-006`, `C-NF-007`
- Linked exams: `X-NF-002` (Lean), `X-NF-003` (SoL-Pi) get their own packages before
  their counted runs (`PKG-001`); they inherit this protocol's oracle, seed, and freeze
  rules.
- Status: draft. **No tag exists.** The tag `X-NF-001-protocol-v1` is applied only after
  the human G2 decision (`PKG-010`).
- The pre-registered pass threshold lives in `experiment.yaml` under `target`. This file
  points to it and does not restate it (`PKG-007`).
- Register: controlled prose throughout (`LANG-005`–`LANG-008`).

*Controlled prose.*

## 1. Test question

Do stratified frozen judges (kernel, property, test, runtime tiers) catch semantic
regressions that test-only frozen judges pass, at what token cost, and where does formal
extraction end?

## 2. Arms

Six arms after revision 2. Same model — `zai/glm-5.4` for every arm (owner decision
`e825`, 2026-12-12; a model-version change is recheck trigger `M-6`) — same base
commits, same budgets, same
RED-feedback policy (per-tier finding visibility fixed in the manifest before the tag;
identical across arms; findings-shown-per-turn logged in telemetry).

1. `nanofold` — rewriting agent under the stratified frozen judge.
2. `nanolize-incumbent` — the full deployed incumbent judge: adapted checks + knock-out
   validation + test-designer gap-fill checks on public interfaces + hidden sentinels +
   content-hash binding, as published (`arXiv:2612.10354v1`, read in full). The primary
   comparator. No strawman.
3. `nanolize-carried-tests` — ablation of arm 2: byte-identical carried original tests
   only. Isolates the detection contribution of the incumbent's designed-check stages.
4. `SoL-Pi` — nanolize-incumbent with SoL-Pi mechanisms enabled (all four).
5. `nanofold+SoL-Pi` — stratified judge with SoL-Pi mechanisms enabled. **Gated:** joins
   `X-NF-001` only after the standalone composition ablation (exam `X-NF-003`, cluster E)
   passes; on its fail branch the programme proceeds on arms 1–4 and the negative result
   is published (`G3-003`).
6. `raw-agent` — control. Same agent, no frozen judge.

SoL-Pi mechanisms: Action Fusion, ObservationPack, Evidence-Preserving Reducer, Online
Context Compact. Enabled means all four, validated by the config checker.

Guard symmetry: both composition arms (4 and 5) run exactly one guard. Arm 4's Pi
extension re-injection is disabled (or every guard firing from both sources is logged
per turn), so cross-arm deltas measure harness efficiency, not guard robustness.

Composition guard: the driver restates the freeze/check contract at every turn boundary.
Nanofold has no built-in re-injection; nanolize's Pi extension does.

## 3. Suites

Three benchmark families. Suite order is fixed before the tag.

- **Suite 1 — Nanolize Rust parity.** `seanmonstar/httparse` (nanolize's benchmark
  repository), `telos-window` (the verified Charon/Aeneas anchor: 52 lines, extracts
  fully at the pin), and 1–2 nanolize Python/small-repo tasks for harness calibration.
- **Suite 2 — Rotel.** `Tasmanian-Cloud/rotel`. Two tracks:
  - carved pure safe cores: `offset_tracker`, `batch`, `retry`, `grpc_codec`;
  - full-repo and selective-scope arms: `scope=all` versus `scope=selected` (OTLP-only).
- **Suite 3 — Lean 4 proof shrinkage.** apeiron corpus — the programme's centerpiece
  empirical target (owner decision `e825`, 2026-12-12): 826 real `.lean` files, and real
  Rust sources carrying Charon/Aeneas extractions at the pin (apeiron's extractable
  Rust joins the Suite 1/2 extractable-set arms). The earlier draft figure (832 files,
  40,305,612 bytes) predates this decision; the freeze manifest recorded at corpus
  freeze is authoritative. iotadb corpus (4 files) smoke. The Nanolize parity anchor
  stays `httparse-nano` (pilot `X-A`); the Rotel pure cores stay the secondary
  systems-transfer target. Rotel Aeneas proofs when they exist (none in the Rotel tree
  today). Runs under `lean-nanolizer` with and without SoL-Pi. This suite's scored runs
  belong to `X-NF-002`/`X-NF-003`.

## 4. Sequestered evaluation oracle

*Controlled prose.* The oracle is unseen by every rewriting agent. Calibrated before use.

1. Held-out `proptest` and `hegeltest` property families, mutation-verified. Calibration
   requires BOTH, reported side by side in the calibration report:
   - **Sensitivity:** detection power at or above 90% on injected mutants, with the
     original green. Mutant sets are machine-generated and authorship-separated:
     `cargo-mutants` output for Rust cores (hashes recorded); a statement-mutation
     harness for Lean (drop conjunct, swap ≤/≥, generalize hypothesis — every mutant
     must kernel-RED, at N > 1 per operator). A different session authors the property
     families than runs the mutant generators; the authorship rule is recorded in the
     manifest. Mutant families are pre-stratified by tier visibility (boundary-condition,
     runtime-class, extraction-only), so per-stratum lift is reportable.
   - **Specificity (false-RED floor):** the oracle must run green over at least 20
     semantics-preserving transformations (definitional/structural edits, the
     RefactorProof T1/T2 classes) of one carved core. False-RED rate above 5% fails
     calibration and fires `R-NF-1`.
   - **Independence audit:** the predicate/generator inventory of the judge's property
     tier is diffed against the oracle families; overlap above a recorded threshold is
     a calibration failure.
   Any failure fires `R-NF-1` and stops the experiment.
1a. Runtime-tier calibration: 3–5 injected performance mutants (per-byte copy, extra
   allocation, removed fast path) against the frozen workload manifest on one carved
   core; detection bar pre-registered before the tag; workload size histogram published
   with the calibration report.
2. Lean kernel tier: `#check` statements byte-diffed against frozen `types.json`;
   `#print axioms` diff; `lake build` green; `sorry` scan; declaration counts equal.
   Requires fixes `P3` and `P4` landed first. Pin-coverage report required before any
   apeiron-scale counted run: unpinned `structure`/`inductive`/`example` counts and
   public defs with no pinned theorem referencing them.
3. Runtime tier: `spbench` latency/throughput check. Tolerance is frozen in the manifest
   before the tag. Regression beyond tolerance is a finding.
4. Token metrics, dual: house basis `nanofold/tools/tokencount` (frozen vocabulary,
   source files only — requires `P5`) and `tiktoken cl100k_base` side-band — the basis
   the nanolize repository's tooling reports (the nanolize paper itself names no
   tokenizer). The side-band never changes a verdict (`P1`). Artifact-axis columns ride
   every run: LLBC bytes per core, `.text` bytes per core, `lake build` wall time per
   leaf.
5. Agent efficiency metrics per run (`AUTO-011`), dual cost accounting per owner
   decision `e825` (2026-12-12; `MEAS-025`): the primary variable-cost metric is the
   exact token count — input, output, cached, and total tokens — with model turns and
   wall-clock seconds. Beside it, a nominal USD equivalent, annotated "personal coding
   subscription — different variable cost": a nominal reference only, never a metered
   invoice. Model ID — pinned `zai/glm-5.4` — and prompt hash recorded per run
   (`PKG-022`).
6. The frozen directory is sealed. Manifest hashes every file. `check` recomputes hashes
   and exits 2 on mismatch. Empty encodings are a RED finding (`P8`), never a pass.
7. Delivered-artifact scoring: every delivered artifact of every arm (GREEN or not) is
   scored on the full sequestered oracle end to end; findings per delivered artifact are
   a registered read (`C-NF-009`), not an optional extra.

## 5. Sequencing, clusters, and pre-tag runs

*Controlled prose.* Cluster structure and ordering per the package's three reviews
(2026-12-12). Nothing here changes a frozen key; the tag comes after the human gate.

- **Clusters (Review 1):** one counted `X-NF-001` run serves `C-NF-001`, `C-NF-002`,
  `C-NF-004`, `C-NF-006`, `C-NF-007` (cluster fold A/C/D); the Lean lane serves
  `C-NF-005` (`X-NF-002`); the composition ablation serves `C-NF-003` + `C-NF-008`
  (`X-NF-003`, cluster E); `C-NF-009` reads delivered artifacts of all arms — no new runs.
- **Gate order:** D (extraction boundary; run now, no agent) → B (kernel-tier gate after
  `P3`+`P4`) → E (composition ablation) → A (detection arms; calibration authored in
  week 1 regardless) → C (carve shrink rides A's Suite-2 legs). Arm 5 joins only after E
  passes.
- **Parked (Review 1 cluster F):** nanolize-at-scale on full Rotel OTLP scope with
  designed contract files. Unclaimed by any register row and priced above the envelope;
  only the carved-core incumbent baseline arms remain.
- **Run-now pre-tag pilots (Review 3), all smoke-grade, none counted (`ROLE-011`):**
  - `X-A`: run the stratified judge on nanolize's published `httparse-nano` artifact;
    the runtime tier must flag the documented 0.50× worst case or the tolerance design
    is a judge fault (`R-NF-3` class).
  - `X-B`: re-measure the extraction boundary at Charon/Aeneas HEAD beside the pin,
    free-function fixture control in-session. If wider, `C-NF-004` re-registers at the
    new pin (`M-2`) via a decision record and a new tag — never a silent re-pin.
  - `X-C`: build the post-hoc per-tier ablation scorer (the judge is sealed and
    non-agentic, so one set of counted rewrites is scored by every tier subset after the
    fact) plus the property-tier thinness curve (detection at 1/2, 1/4, 1/8 family
    budgets). Pre-registered as a post-hoc analysis of counted runs.
- **Programme-level stop (Review 3 final exam), enforced alongside the §10 stop
  conditions:** stop and
  return to G0 when BOTH hold — `C-NF-006` lands in its fail branch (test judge ≥ 70%)
  AND the harvested real-bug audit (`X-F`) finds at most 1 of 25 real raw-agent
  behavior-changing edits that the test tier misses but property/kernel tiers catch.

## 6. Environment

*Controlled prose.* Pins recorded per run; drift is a judge fault (`P4`).

- Charon 0.1.254 (commit `b104e24`), Aeneas `505b6ca3` (2026-09-08 builds). Matches the
  2026-12-12 boundary measurement. Upgrade is a recheck trigger (M-2), not a mid-run act.
- Lean toolchain digest recorded; `lean --version` output recorded.
- `rustc -vV` commit and `cargo --version` recorded per Rust run.
- Model pinned to `zai/glm-5.4` for every arm (owner decision `e825`, 2026-12-12);
  model ID, effort, and prompt hash recorded per run (`PKG-022`); config stored as a run
  artifact. A model-version change is recheck trigger `M-6`.
- Before each counted run, the executor checks `experiment_record already-ran` for the
  fingerprint (`PKG-023`).

## 7. Seeds and repeats

*Controlled prose.* Seed discipline per `MEAS-021`, `MEAS-022`, `ROLE-007`.

1. Development tuning seeds are disjoint from scoring seeds. The seed manifest is written
   before the tag.
2. Primary results use 5 held-out scoring seeds.
3. Timing-bearing comparisons use at least 3 repeats (`ROLE-007`).
4. Deterministic tasks still run 5 repeats; one discarded warm-up precedes them.
5. Arm order is randomized within each suite (`SPD-028` analogue).
6. Any overlap between dev and scoring seed sets voids the affected runs (`R-NF-4`).

## 8. Runs and records

*Controlled prose.* One home per run fact (`PKG-020`–`PKG-027`).

1. The first run is a smoke run (`ROLE-010`). It does not count (`PKG-011`, `ROLE-011`).
2. Each counted run is an `iotadb.experiment/1` record. No loose `metrics.json` counts.
3. No counted run carries `unknown` in model, config digest, or dataset digest.
4. Failed and excluded runs stay listed, with reasons (`RUN-002`, `RUN-003`).
5. `RESULTS.md` is generated from the records. Nobody edits a number in it (`PKG-024`);
   the compiler is `tools/compile_results.py`, reading the E1/E2 receipt files under
   `../experiments/` and printing `PENDING` for any receipt not yet present.

## 9. Pass threshold

The single threshold home is `experiment.yaml` under `target`. Full pass/fail wording,
including the inconclusive band, lives in `CLAIMS-NF-001.yaml` (`C-NF-001`).

## 10. Stop conditions (`R-*`) (`G2-007`)

*Controlled prose.* Any firing stop condition ends or redirects the experiment.

- `R-NF-1` Oracle calibration fails (power below 90%, or original scores red).
  Action: stop; redesign the oracle; re-calibrate before any arm comparison.
- `R-NF-2` All four Rotel cores unextractable after documented seams.
  Action: narrow `C-NF-004` to the boundary result; do not force extraction.
- `R-NF-3` Any false GREEN observed (statement drift, empty encoding, hash mismatch,
  toolchain drift passed silently).
  Action: void the arm; fix the judge; frozen-key change means a new tag
  (`X-NF-001-protocol-v2`) with a decision record.
- `R-NF-4` Seed overlap or frozen-directory read by an author agent.
  Action: void the affected runs; record exclusions with reasons.
- `R-NF-5` Budget cap (`experiment.yaml` `budget`) reached.
  Action: stop; report; director decides next investment (`ROLE-004`: a person decides).
- `R-NF-6` SoL-Pi composition drops formal-task success by more than 10 percentage points.
  Action: stop the composition arm; record the negative result (`G3-003`).
- `R-NF-7` Runtime regression beyond tolerance passes green.
  Action: judge fault (`R-NF-3` class); void the affected verdicts.

## 11. Roles (`ROLE-001`)

Named in `HANDOFF.md` section 6. The executor never holds the evaluation-owner role
(`ROLE-003`). The approver is a person and not the running agent (`PKG-031`, `ROLE-004`).

## 12. Deviations

*Controlled prose.* Deviations append here after the tag. Never edit history
(`PKG-012`, `PKG-013`).

## Deviations

- (none — protocol not yet tagged)
