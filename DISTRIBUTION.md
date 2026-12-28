# Credits, distribution, and rollback

## Rights and credits

Before accepting or distributing a table, confirm that the contributor can provide the source and that every embedded or referenced asset may be redistributed in the intended form. Record the table author, asset authors and sources, license or written permission, required attribution, and restrictions in a maintained credits file. Do not infer permission from public availability, prior inclusion, or the table author's permission.

Do not commit or distribute ROMs, private settings, credentials, personal data, or assets with unknown rights. Git LFS stores content; it does not grant permission to use or redistribute that content. Document LFS patterns, storage ownership, retention and hydration instructions before enabling them.

## Candidate and release policy

The reusable validation workflow uploads sanitized review reports. Candidate upload is denied by default and requires explicit authorization through repository policy outside pull-request-controlled files. A permitted candidate is a short-lived review artifact, not a public release or proof of gameplay. Verify its checksums and rights, and record independent manual test results against the exact candidate digest in [PLAYTEST.md](PLAYTEST.md).

Publishing requires an opt-in run of [the release workflow](.github/workflows/release.yml) (pinned to the release revision in [vpx-table-template's pipeline pin](scripts/trusted-pipeline.json)). Distribution is disabled by default (`publish: false`, dry-run validation only). Publishing (`publish: true`) requires:

1. A merged commit on `main` (never a fork or `pull_request` event) and an unused version tag `v<version>`.
2. Complete rights, credits, dependencies, known limitations, and passing digest-bound `manual_evidence` in `release/table-release.json` (plus [CREDITS.md](CREDITS.md), [CHANGELOG.md](CHANGELOG.md), [PLAYTEST.md](PLAYTEST.md), and [the release notes template](release/RELEASE_NOTES_TEMPLATE.md)).
3. External maintainer approval outside PR-controlled files: `VPX_TABLE_RELEASE_POLICY=allow` and `VPX_TABLE_RELEASE_APPROVAL` JSON bound to the exact `release_version`, `commit_sha`, `source_sha256`, `manifest_sha256`, `embedded_script_sha256`, and `output_sha256` (or explicitly authorized `approved_extracted_tree_sha256` equivalence).

## GitHub environment protections and release privileges

Configure the following in GitHub repository settings (outside YAML):

- **Branch protection / rulesets on `main`**: require pull requests, require CODEOWNERS approval for `.github/`, `scripts/`, `release/`, `CREDITS.md`, `DISTRIBUTION.md`, `PLAYTEST.md`, and `CHANGELOG.md`, and require `table-review` (plus `generated-bootstrap-smoke` in the starter).
- **Tag protection ruleset on `v*`**: block creation, updates, and deletion of release tags by non-maintainers.
- **Repository variables & environment access**: restrict repository administrator/maintainer access to `VPX_TABLE_CANDIDATE_ARTIFACT_POLICY`, `VPX_TABLE_RELEASE_POLICY`, and `VPX_TABLE_RELEASE_APPROVAL`; optionally require manual reviewer approval via a protected GitHub Environment for release publication runs. A fork or PR-controlled file cannot grant publication access.

## Rollback

For a tool-bundle rollback, review a change restoring both workflow callers and both pins in `scripts/trusted-pipeline.json` to the previous bundle revision `ddba48a059b09336c5a588f29fffa92f0684d6bc` (bundle v6). Re-run generated and applicable project checks before adopting it; do not bypass candidate or release authorization.

For each approved release, retain the previous known-good package, its source revision and checksums (`SHA256SUMS.txt`), and the release notes (`RELEASE_NOTES.md` / `release-manifest.json`) needed to identify it. If a release is withdrawn or regresses:

1. Stop further distribution and identify the affected revision, tag, and package digest. Never force-push or reuse an existing tag or GitHub release name.
2. Restore users to the previously approved package and point them to its recorded `SHA256SUMS.txt`; do not overwrite source history or replace release assets silently.
3. Notify affected users with the reason, known impact, and recovery steps.
4. Fix or revert the defective commit on `main`, rebuild from clean inputs, repeat rights, checksum, and digest-bound manual-test sign-off, and publish a new patch version (`v<next>`).

If the prior package or its rights cannot be verified, do not redistribute it; escalate to the maintainers and provide a safe notice instead.
