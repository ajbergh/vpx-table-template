# Template adoption roadmap

Use the [shared GT backlog](https://github.com/ajbergh/vpx-mcp/blob/main/docs/GITHUB_PIPELINE.md) for definitions. [MCP PR #11](https://github.com/ajbergh/vpx-mcp/pull/11) records the initial decisions. Track local acceptance here with commit IDs, workflow URLs and fixture versions. A checked item means a file or local behavior exists. Hosted checks and playtests need separate evidence.

## Starter and integrity

- [x] GT-01, GT-08 — Separate starter with an absent source destination. Initial validation can run before extraction.
- [x] GT-02–03, GT-10 — Local build/check wrappers delegate to the P1 `--table-review` CLI, use P2-verified engine/tool pins, reject stale evidence and name both legacy v1 producers explicitly. Local verification is tracked below.
- [ ] GT-05–07 — Run both negative and positive suites against the pinned example. Test Windows fresh checkout behavior and record supported versions.
- [x] GT-09, GT-11–13 — Add one prerequisite/setup command, GitHub Desktop and optional AI guidance, CODEOWNERS, missing-LFS detection, and credits/distribution/rollback policy. Fresh-copy and hosted evidence are tracked below.
- [ ] GT-14 — Sync versioned starter changes into the [reference project](https://github.com/ajbergh/vpx-example-table) by review.

### P3 adoption evidence

- **RC-07–09 v5 adoption (downstream promotion merged; RC-09/10 remain open):** MCP PR [#41](https://github.com/ajbergh/vpx-mcp/pull/41) merged at `65a9e9804b384527a2b4fc32fe86e9f47f884702`; template PR [#6](https://github.com/ajbergh/vpx-table-template/pull/6) merged at `8986221b5378387c4f82d75d189f970dccd0caf1`; template docs PR [#7](https://github.com/ajbergh/vpx-table-template/pull/7) and example PR [#8](https://github.com/ajbergh/vpx-example-table/pull/8) later merged at `dae736271d18e77c1f191bfa66dc1e29624fe0d1` and `5f6298cb37c25eec219bd4638e448f2ec06100ba`. The template pins both reusable workflow callers and `scripts/trusted-pipeline.json` to workflow source `ed521f7`; engine `474fa58` and embedded VPXTool `0.40.6` remain separately identified. Hosted template runs [51642462238](https://github.com/ajbergh/vpx-table-template/actions/runs/51642462238), [51642468826](https://github.com/ajbergh/vpx-table-template/actions/runs/51642468826) and [51652909941](https://github.com/ajbergh/vpx-table-template/actions/runs/51652909941) passed generated-bootstrap smoke; `table-review` was skipped by design for the empty starter. Local bootstrap and all seven template tests passed. The example shared and Lab-only promoted-caller runs passed and produced source-context sanitized evidence only. CI compatibility/binary uploads were smoke artifacts; no real table candidate was uploaded or released. No deployment authorization or human verification is claimed, so RC-09 and RC-10 remain open.

- **RC-07–09 bundle promotion (pending merge):** MCP PR [#31](https://github.com/ajbergh/vpx-mcp/pull/31) merged at `767cec3`, approving bundle v2 with validation and release workflows at `d964c7e`. Template PR [#3](https://github.com/ajbergh/vpx-table-template/pull/3) updates both callers and setup pins to that revision. Hosted [PR run 50983419033](https://github.com/ajbergh/vpx-table-template/actions/runs/50983419033) and [push run 50983412654](https://github.com/ajbergh/vpx-table-template/actions/runs/50983412654) passed generated bootstrap and all seven tests, including the generated release-policy dry run; `table-review` was skipped by design for the empty template. Local Python tests passed with that tool-dependent test skipped; workflow lint and clean-checkout bundle promotion verification passed. The previous `8113841` bundle remains the documented rollback, and publication remains denied by default.

- P2 prerequisite: PR #21 merged to `vpx-mcp/main` at `0a12ab0352c8eb27b233997a117214da40af8977`; [P2 main CI passed](https://github.com/ajbergh/vpx-mcp/actions/runs/50674271724). Its reusable workflow and trusted pin file are checked out by the local setup command.
- The caller pins `.github/workflows/vpx-table-ci.yml` to that full P2 commit. P4 engine pins: P1 source `e0ff076e54c899fc4c819fd2a02f6cd3fdf1a3f3`; Cargo.lock SHA-256 `8826ef209252468863050a0adbe93bc53470c4c75fa6c26e4706bee4cf049628`; Rust/Cargo `1.100.1`; catalog SHA-256 `bbd74b87053a297984c95e9b4432ed5c78368d96ec14d7d6ba34cf45d1f4d303`; VPXTool `0.40.6`, source revision `9718210dfa1af799f3f9a1e633b13fa99775f32d`, Windows x64 archive SHA-256 `558a7ac4148199efe7fa5bed7b0eb25e616dc6b7b7d4a578c61b6873b89395e9`, executable SHA-256 `3ea7abe28f0e67063387ff19efe4fe6ad7fce20b0fd437ee4fdb9e3b9642e6d2`.
- `starter-smoke` tests only a generated blank table. Consumer repositories call the immutable workflow for exact base/head builds; require `table-review` through repository protection. The workflow never runs table scripts or hooks.
- Local Windows setup built the trusted P1 source and the pinned P2 verifier accepted the engine and VPXTool. Fresh copies exercised empty validation, generated smoke, first extraction, collision refusal, populated build/check, stale-source rejection and explicit rejection of Python-v1 and MCP-v1 receipts. Four focused Python tests and actionlint passed.
- **Administrator work pending:** GitHub reports this repository is not designated as a template (`is_template: false`); `main` has no branch protection and no rulesets were returned. An owner must enable the template setting, establish an authorized initial project baseline in each new repository, then configure branch rules, required checks and external artifact policy. No permissions were changed.
- Hosted P3 generated-bootstrap smoke passed on both [PR run 50676007112](https://github.com/ajbergh/vpx-table-template/actions/runs/50676007112) and [push run 50675993153](https://github.com/ajbergh/vpx-table-template/actions/runs/50675993153). The `table-review` job was skipped on this template repository by design; a populated consumer's actual two-root call remains to be verified after its initial source baseline.

## From first build to community releases

1. **GT-15–19** — P1/P2 provide the headless MCP checks, exact base comparison, unknowns and machine-readable PR summaries. P3 adopts the immutable P2 workflow; administrators still need to enforce `table-review`.
2. **GT-20–21** — Candidate upload remains denied by default. Review distribution policy before enabling artifacts; package approved merged revisions with checksums, notes, credits and recovery instructions.
3. **GT-22–27** — Wrap the MCP editor import sequence in a contributor-friendly command. Reject extra changes after independent assembly.
4. **GT-28–34** — Add external-base policy, dependency order, manual conflicts and candidate-specific playtest sign-off. Never fetch private base files in public CI.

## Compatibility work and remaining gaps

[CI-01–24 engineering contract](https://github.com/ajbergh/vpx-mcp/blob/main/docs/COMPATIBILITY.md) · [Integration matrix](https://github.com/ajbergh/vpx-mcp/blob/main/docs/GITHUB_PIPELINE.md). P1/P2 implement the pinned static-review contracts; they do not certify runtime behavior or gameplay.

- [x] **GT-02–03 / CI-01–04** — P1 emits canonical v2 build evidence and distinguishes/rejects the old Python and MCP v1 producers. Template local build/check wrappers use that engine; legacy receipts are not accepted as current verification.
- [x] **GT-07 / CI-05–06** — P1/P2 pin the engine, detector catalog, Rust/Cargo and VPXTool. P3 adopts the immutable P2 workflow; maintainers still need to protect its required check.
- [x] **GT-15–19 / CI-07–08, CI-14** — P1/P2 rebuild exact base and candidate revisions with one trusted engine and produce sanitized JSON/Markdown policy reports. P3's hosted caller evidence remains pending.
- [x] **GT-20** — Candidate upload and table release publication are denied by default and require external repository authorization; this template does not enable either.
- [x] **GT-21, GT-33–34 (P6a caller & policy templates)** — Opt-in `.github/workflows/release.yml` pins the release revision in [vpx-table-template's pipeline pin](scripts/trusted-pipeline.json) with `publish: false` dry-run default. Starter provides fail-closed `release/table-release.json`, `CREDITS.md`, `PLAYTEST.md`, `CHANGELOG.md`, `release/RELEASE_NOTES_TEMPLATE.md`, `DISTRIBUTION.md` environment/privilege and rollback guidance, and `tests/test_release_policy.py` (generated dry-run package list, `SHA256SUMS.txt`, target/profile, candidate digest, `provenance.json`, `deployment.json`, plus missing authorization, private dependency, mismatched approval, and duplicate version denials). No repository settings were changed and no release was published.
- [ ] **GT-22–27 / CI-09–13, CI-24** — Complete editor review, shadowed-edit detection, independent replay, permitted companion packaging and typed approval.
- [ ] **GT-28–34 / CI-22–23** — Pin the example revision in integration tests. Record actual desktop, cabinet and VR test results per deployment. Keep private CI-15–21 catalog data optional and outside Git.

## Maintenance

Keep build scripts and workflow edits synchronized by reviewed commits across both repositories. Do not copy example content into a new table by default. Treat unexplained round-trip differences as open findings.
