# HANDOFF — X-NF-001

Instance of `docs/templates/HANDOFF.md` (webfold-research). Link facts that have another
home; do not copy them (`PKG-041`). Controlled prose: short, exact, one action per
instruction (`LANG-005`, `LANG-007`).

*Controlled prose.*

## 1. Status and goal

- Goal, one line: measure whether stratified frozen judges catch what test-only judges
  pass, at what cost, and where extraction ends.
- Claim: `C-NF-001` in `CLAIMS-NF-001.yaml` (this package), riding claims
  `C-NF-002/004/006/007`
- Protocol: `evidence/X-NF-001/protocol.md`, tag `X-NF-001-protocol-v1` — **not yet
  applied**; awaiting the human G2 decision
- Primary model: `zai/glm-5.4` for every arm (owner decision `e825`, 2026-12-12); a
  model-version change is recheck trigger `M-6`
- Cost accounting: dual per owner decision `e825` — exact tokens (input, output, cached,
  total) + turns + wall time primary; nominal USD equivalent annotated "personal coding
  subscription — different variable cost" (see §7)
- Operately: project or task id not yet set (`PKG-050` requires it before the tag;
  open human decision)

## 2. State

- Latest counted run: none. The experiment has never launched.
- Its fingerprint: none (the baseline fingerprint field in `experiment.yaml` is empty
  until the first counted run record exists)
- Outcome so far: none — no PASS, FAIL, or INCONCLUSIVE exists; all claims are
  pre-registrations
- Reproducible now: no — nothing to reproduce yet
- Harness gates: `P3`, `P4`, `P5`, `P7`, `P8`, `P10` are implemented and verified in
  `webfold-ai/nanofold#1` (PRIVATE repository, commit `7e69281`, 2026-12-12) — 43/43
  pytest and 25/25 end-to-end PASS on the verification host under pinned Charon `0.1.254`
  (commit `b104e24`) and Aeneas `505b6ca3`. The `R-NF-3` harness-readiness blocker is
  cleared for these gates. Still open before any counted run: the remaining gates
  (`P1`, `P2`, `P6`, `P9`, `P11`, per `../../nanofold-rotel-plan.md` §4) and this
  package's own acceptance of that patch at the tag decision.

## 3. Reproduce one run

No counted run exists, so no run is named yet. After the first counted run, this section
names exactly one run for the cold-start tester, with its fingerprint, primary metric,
expected value, tolerance, and time limit, and commands from a fresh worktree to the
first result, each with its expected output.

Pre-registered smoke-run rule (`ROLE-010`, `ROLE-011`): the first run is a smoke run. It
persists state, scores a held-out family, writes a run record with commit, config, split
manifest, bytes processed, wall time, and hardware, and does not count.

## 4. Open questions and deviations

- Open questions:
  - Does nanolize measure held-out behavioral regressions? — **Answered 2026-12-12** by
    the literature full read: no (checks derive from the original repo; only downstream
    understand tasks see unseen inputs; no limitations section; no tokenizer named in the
    paper). See `../../G2-insight-and-ACH-A-ACH-NF-001.md` E-5 and
    `../../../literature-synthesis.md` (the literature review package).
  - Which Rotel cores extract at the pin after documented seams? — Suite 2 answers it
    (`C-NF-004`).
  - Does SoL-Pi preserve formal-task diagnostics? — its own full read shows ungated
    compaction costs score elsewhere (OCC −2.8 standalone); the Lean/Charon case is
    `X-NF-003` (`C-NF-008`).
  - Who signs the protocol for the tag? — the director (a person; `ROLE-004`).
- Deviations: `protocol.md` §11 (currently empty; the protocol is untagged).

## 5. Next three actions

Each action has an acceptance test a person or a check can run.

| # | Action | Acceptance test |
|---|---|---|
| 1 | DONE 2026-12-12 — harness gates `P3`, `P4`, `P5`, `P7`, `P8`, `P10` implemented and verified in `webfold-ai/nanofold#1` (PRIVATE, commit `7e69281`) | 43/43 pytest + 25/25 e2e PASS on the verification host with pinned Charon `0.1.254` + Aeneas `505b6ca3`; acceptance evidence to be attached to the tag record |
| 2 | Write and freeze the seed manifest; pass oracle calibration on all suites | Calibration report shows >= 90% mutant detection with originals green (`R-NF-1` clear) |
| 3 | Hold the human G2 decision; on PASS, apply tag `X-NF-001-protocol-v1` and log the smoke run | Tag exists at the protocol commit; smoke run record exists and is marked non-counted |

## 6. Decision rights

- Who may append a deviation: the experiment owner, with date, reason, and approver
  (`PKG-013`).
- Who may issue a new protocol version: the project lead, only via a decision record; a
  person holds that approval (`PKG-014`, `ROLE-004`).
- Who may stop the experiment: the director role (a person), on any `R-*` in
  `protocol.md` §9.
- Approver for the next gate: the owner (director). The approver is not the agent that
  ran the work (`PKG-031`).
- Role holders now (`ROLE-001`): director — owner (human, required);
  project lead — this agent drafts, human approves; experiment owner — unset;
  evaluation owner — unset, must be a different session from the executor (`ROLE-003`);
  reproducibility owner — unset, must be a fresh session (`PKG-044`); claims owner —
  this agent drafts wording, a human approves it; communications — unset.

## 7. Access and cost

- Where the secrets live: the owner's model-API credentials stay in the owner's own
  environment configuration; no secret is stored in this package. (A location, never a
  value.)
- Budget: `budget` in `experiment.yaml` (compute_usd 400, hours 80 — draft values until
  the director approves them; changes need a decision record, `PKG-015`). Cost
  accounting is dual (owner decision `e825`, 2026-12-12; `AUTO-011`, `MEAS-025`): the
  primary variable-cost metric is the exact token count — input, output, cached, total —
  plus model turns and wall-clock seconds; the USD figure is a nominal equivalent,
  annotated "personal coding subscription — different variable cost", never a metered
  invoice.
- Spent so far: USD 0.00 of record as of 2026-12-12 (no model runs made by this package).

## 8. Agent notes

- What an agent did without a person watching: this package's drafting; read-only GitHub
  API audits (`../nanofold-rotel-plan.md` by the feasibility worker; `research/design.md`
  read for the measured boundary).
- What a person verified, and how: nothing yet — every artifact here awaits human gate
  review (`PROC-007`, `ROLE-004`).
- Tool permissions and autonomy: `autonomy: sandbox-run` in `experiment.yaml`. Rewriting
  agents run sandboxed, never open PRs, never touch wifi or internet configuration
  (standing rule), and never see the frozen directory.
- Build-location rule: all builds and counted runs happen on the build box via
  `box-run --host box` (the named 71 GB host), never on the laptop and never via an
  unnamed box-run (which would pick the desktop; DESKTOP HOLD, 2026-12-12). The laptop
  only edits text and runs the Python gate.

### AI communication

For AI handoffs, read the complete pinned communication protocol at
`docs/agent-protocol/TELOS-COMM-001-v1.0.0.md` in webfold-research, with its binding and
integration notes (`docs/agent-protocol/README.md`). These prompts supplement the
existing handoff, not every chat message; link facts already recorded above.

- Loaded protocol version and digest: not loaded in this session (no AI-to-AI handoff
  has occurred yet); record version and digest at the first real handoff.
- Intent: INFORM (this handoff states a pre-registered, unlaunched experiment).
- Task, mandate and evidence: claims `C-NF-001..008` in `CLAIMS-NF-001.yaml`; evidence
  rules in `protocol.md`; negative findings and unresolved objections live in §4 here.
- Actual decision/action: none taken; every gate decision is reserved to a person.
- Disposition and residual responsibility: the owner retains the director role and all
  approvals; ending live discussion does not resolve an objection.
- Material reopen trigger: any recheck trigger M-1..M-5 in
  `../../G2-insight-and-ACH-A-ACH-NF-001.md`, or any `R-*` firing.

## Cold-start test (PKG-042 to PKG-045)

Fresh worktree, fresh agent session, only this file, `experiment.yaml` and the pinned
environment. Not run — there is no counted run to reproduce yet. The test happens after
the first counted run; the tester must be a session that did not write this file.

| Field | Value |
|---|---|
| Tester (a session that did not write this file) | unset |
| Date | unset |
| Commit | unset |
| Reproduced primary metric | unset |
| Tolerance and time limit met | not run |
| Decision record | unset (`D-*` to be created per `PKG-045`) |
