# Release notes template (`v<version>`)

> Replace placeholders with verified values from `release-manifest.json`, `provenance.json`, and `SHA256SUMS.txt`. Never reuse tags or publish without verified rights and digest-bound tester sign-off.

## Release identity
- Version / Tag: `<version>` / `v<version>`
- Merged `main` commit: `<40-char commit SHA>`
- Player target / profile: `<target>` / `<profile-id>` (build `<player-build>`, `<platform>`)
- Candidate VPX SHA-256: `<output_sha256>`
- Extracted tree SHA-256: `<extracted_tree_sha256>`
- Build receipt SHA-256: `<build_receipt_sha256>`

## Summary of changes
- `<Summarize reviewed source PRs merged since the prior release>`

## Credits and rights
- License / Authorization: `<license>` (`<authorization_reference>`)
- See [CREDITS.md](../CREDITS.md) and [DISTRIBUTION.md](../DISTRIBUTION.md).

## Dependencies
- `<List required and optional external components (player version, B2S/DOF/PUP/ROMs kept external)>`

## Static compatibility and manual test sign-off
- Static compatibility counts: `<new=0, existing=..., resolved=..., unassessed=...>`
- Digest-bound manual sign-off: see [PLAYTEST.md](../PLAYTEST.md) (must match the exact commit and output/equivalence SHA-256).

## Known limitations
- `<List untested environments, unsupported features, or open compatibility gaps>`

## Checksums and rollback
- Verify `SHA256SUMS.txt` after extracting the release archive.
- To roll back, restore users to the prior verified release archive and its `SHA256SUMS.txt`, revert the defective commit on `main`, and publish a new patch tag (`v<next>`) rather than mutating or reusing `v<version>`.
