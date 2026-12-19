# Template adoption roadmap

Use the [shared GT backlog](https://github.com/ajbergh/vpx-mcp/blob/7cb56a745f0fe8da338ddbe8dd270fdab03e4446/docs/GITHUB_PIPELINE.md) for definitions. [MCP PR #11](https://github.com/ajbergh/vpx-mcp/pull/11) records the initial decisions. Track local acceptance here with commit IDs, workflow URLs and fixture versions. A checked item means a file or local behavior exists. Hosted checks and playtests need separate evidence.

## Starter and integrity

- [x] GT-01, GT-08 — Separate starter with an absent source destination. Initial validation can run before extraction.
- [x] GT-02–03, GT-10 — Local build, structural verification, input/output receipt and stale detection. This does not change the MCP checker.
- [ ] GT-05–07 — Run both negative and positive suites against the pinned example. Test Windows fresh checkout behavior and record supported versions.
- [ ] GT-09, GT-11–13 — Add prerequisite checks, GitHub Desktop walkthrough, license and LFS decision guide, maintainer policy and setup testing. Confirm GitHub template settings separately.
- [ ] GT-14 — Sync versioned starter changes into the [reference project](https://github.com/ajbergh/vpx-example-table) by review.

## From first build to community releases

1. **GT-15–19** — Replace bootstrap-only tests with required source gates when adopting. Add headless MCP checks, base comparison, unknowns and machine-readable PR summaries.
2. **GT-20–21** — Review distribution policy before enabling artifacts. Package approved merged revisions with checksums, notes, credits and recovery instructions.
3. **GT-22–27** — Wrap the MCP editor import sequence in a contributor-friendly command. Reject extra changes after independent assembly.
4. **GT-28–34** — Add external-base policy, dependency order, manual conflicts and candidate-specific playtest sign-off. Never fetch private base files in public CI.

## Planned compatibility work

[CI-01–24 engineering contract](https://github.com/ajbergh/vpx-mcp/blob/7cb56a745f0fe8da338ddbe8dd270fdab03e4446/docs/COMPATIBILITY.md) · [Integration matrix](https://github.com/ajbergh/vpx-mcp/blob/7cb56a745f0fe8da338ddbe8dd270fdab03e4446/docs/GITHUB_PIPELINE.md). These are pending targets. The current Python receipt verifies local build inputs and output only.

- [ ] **GT-02–03 / CI-01–04** — Keep the build receipt immutable. Generate a linked deployment record for each explicitly supplied player search profile. Show embedded versus selected script hashes and relative origins. Never upload private paths or script bodies.
- [ ] **GT-07 / CI-05–06** — Pin engine, detector rules and target matrix. Document approved optional profile configuration separately until the manifest schema supports it. Test absent, inaccessible and ambiguous external scripts.
- [ ] **GT-15–19 / CI-07–08, CI-14** — Rebuild base and candidate in clean workspaces. Produce JSON and Markdown with new, existing, resolved and unassessed counts, evidence, issue links and playtests. Compare using the same trusted rules. Start advisory, then gate confirmed regressions and mandatory coverage gaps after fixture review.
- [ ] **GT-20–27 / CI-09–13, CI-24** — Show shadowed edits during editor review. Re-resolve after packaging. Include only permitted companions and require explicit approval for all changes.
- [ ] **GT-28–34 / CI-22–23** — Pin the example revision in integration tests. Record actual desktop, cabinet and VR test results per deployment. Keep private CI-15–21 catalog data optional and outside Git.

## Maintenance

Keep build scripts and workflow edits synchronized by reviewed commits across both repositories. Do not copy example content into a new table by default. Treat unexplained round-trip differences as open findings.
