# Contributing

## GitHub Desktop workflow

1. Once the owner enables GitHub template designation, choose **Use this template** to create a repository. Until then, clone or fork the starter directly. Use **File → Clone Repository** in GitHub Desktop to clone the new repository.
2. Select **Branch → New Branch**, create a short feature branch from `main`, and keep `main` untouched.
3. Open the repository in a terminal and run the [Windows setup command](README.md#windows-setup). Keep working VPX copies and authorized input files outside the checkout.
4. Make a focused change. For an initial source import, use `pipeline.py extract`; for editor work, extract a separately saved copy to staging and review the exact source diff. The pipeline never launches VPX or executes table code.
5. Run `python scripts/pipeline.py validate`, then `build` and `check` when source is present. Review the complete Git diff and the CI JSON/Markdown report.
6. In GitHub Desktop, commit only intended source and documentation, publish the branch, and choose **Create Pull Request**. State the base revision, intended scope, permissions and credits, build evidence, manual tests, untested areas, and rollback plan.
7. Resolve conflicts in source, rebuild from a clean working tree, and re-check. Report runtime tests separately with the exact candidate digest; structural CI is not gameplay certification.

## Optional AI assistance

AI tools are optional. Use them only with source and assets you are authorized to share with that service. Do not upload private table files, ROMs, credentials, personal settings, or third-party assets without explicit permission. Review every proposed diff yourself, run the same checks, and do not let an agent launch a table, execute project scripts, approve permissions, or publish a release.

## Source, LFS, and ownership

- Keep generated builds, reports, ROMs, private settings and unauthorized files out of Git. The starter ignores build outputs and local reports.
- `.gitattributes` prevents text normalization under `src/table`. Do not add Git LFS patterns until repository storage, retention and asset rights are agreed. If LFS is used, document each pattern and verify that clones hydrate the payload; validation fails on pointer-only files.
- Keep original inputs outside the checkout and preserve them. Do not use a pointer, placeholder, or generated blank table as a substitute for missing authorized project content.
- Maintain `.github/CODEOWNERS`: replace the template owner's entries with maintainers who can review the relevant source, workflow and policy paths. Enable code-owner review in repository settings.
- Record each asset's author/source, license or written permission, required attribution, and any restrictions in the project credits. A table author's permission does not automatically cover third-party content.

## Maintainer checks

The reusable workflow has read-only contents permission, no secrets and no persisted checkout credentials. It treats project revisions as data; only the pinned workflow and engine run. Keep `table-review` required for real table repositories, protect workflow and policy changes, and do not let a pull request remove or weaken its own check. The starter repository itself has no table source, so its generated bootstrap smoke is not a substitute for the real-project check.

The template's candidate artifact and release policies remain denied by default (`VPX_TABLE_CANDIDATE_ARTIFACT_POLICY` and `VPX_TABLE_RELEASE_POLICY` unset/deny). Change external repository variables only after confirming distribution rights, environment protections, tag rules (`v*`), and repository rulesets. Review [DISTRIBUTION.md](DISTRIBUTION.md), [CREDITS.md](CREDITS.md), and [PLAYTEST.md](PLAYTEST.md) before any package or release. A fork or PR-controlled file cannot grant publication access. Do not change repository permissions as part of routine contribution work; record administrative requests for an owner.

P2 compares two populated project roots. A new copy has no source baseline, so its first authorized source import cannot pass that comparison. The owner must use the pinned local setup/extract/build/check flow to review and establish the initial project baseline before making `table-review` required. Do not substitute the generated blank smoke for that baseline.

The checked repository settings currently report `is_template: false`; the `main` branch protection endpoint reports no protection, and no rulesets were returned. An owner must enable template designation, protect `main`, require the generated smoke for this starter, and configure each table repository to require `table-review` (plus any additional integrity checks) after its initial baseline. Require review of workflow, CODEOWNERS and policy changes, and restrict candidate-artifact authorization outside PR-controlled files. No repository permissions or settings were changed for this work.
