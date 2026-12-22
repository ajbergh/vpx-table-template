# VPX table template

Start one repository per table. This scaffold deliberately leaves the source directory absent so a first extraction can create it without replacing existing work. The [example repository](https://github.com/ajbergh/vpx-example-table) is a separate generated project.

[Contribution guide](CONTRIBUTING.md) · [Distribution policy](DISTRIBUTION.md) · [Local roadmap](ROADMAP.md) · [VPX MCP](https://github.com/ajbergh/vpx-mcp)

## Windows setup

Install Git, Python 3.11 or newer, and Rust/Cargo 1.100.1 for your user. The setup command checks these prerequisites, clones the pinned MCP workflow and engine into `%LOCALAPPDATA%\VPXTableTools`, builds the trusted engine, and installs the pinned VPXTool there. It does not change global settings or use a binary supplied by the table project.

Run once from the checkout root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

The local wrappers invoke the same pinned P1 source, compatibility rules, Rust toolchain, and VPXTool as CI. `validate` is safe before extraction. `smoke` is only for the empty template and creates a generated blank table; it is not evidence for a real project or gameplay.

## Extract, build, and check

Keep authorized source inputs outside the checkout. Check rights before extraction or committing any source. The extraction command refuses to overwrite an existing destination:

```powershell
python scripts/pipeline.py validate
python scripts/pipeline.py extract --table 'D:\Tables\AuthorizedTable.vpx'
python scripts/pipeline.py build
python scripts/pipeline.py check
```

Move an existing `build` directory outside the checkout before rebuilding. `check` uses the pinned MCP engine to compare the current manifest, source, revision, toolchain, output and receipt; changed inputs or output fail as stale. Historical Python and MCP schema-v1 receipts are recognized as legacy evidence and rejected, not upgraded or treated as a successful check. Rebuild with the current pinned engine.

The real-project `table-review` workflow rebuilds exact pull-request base and head revisions with one trusted P1 binary and emits sanitized reports. It does not run table scripts or hooks. A generated starter smoke is a separate job and must never replace a real project's required `table-review` check.

For a manual `workflow_dispatch` in a real table repository, supply both `base-sha` and `head-sha`; the head must equal the selected run revision. Dispatch has no merge-ref revision, and the workflow rejects missing or substituted SHAs.

Git LFS pointer files are detected as missing payloads. Install Git LFS and hydrate authorized files with `git lfs pull` before validation; do not commit a pointer in place of a required asset. See [contribution guidance](CONTRIBUTING.md) and the [distribution policy](DISTRIBUTION.md) before adding media or enabling distribution.

## Opt-in table releases

The repository includes an opt-in caller workflow ([`.github/workflows/release.yml`](.github/workflows/release.yml)) pinned to `ajbergh/vpx-mcp/.github/workflows/vpx-table-release.yml@d964c7e9680fbbde46d28e7ae149760256609f4d`. It defaults to read-only dry-run packaging (`publish: false`), checks merged `main` ancestry and unused tags, requires complete `rights`, `credits`, `dependencies`, `known_limitations`, and digest-bound `manual_evidence` in [`release/table-release.json`](release/table-release.json), and packages only allowlisted files plus `SHA256SUMS.txt`. Publication (`publish: true`) is disabled by default and requires external maintainer authorization (`VPX_TABLE_RELEASE_POLICY=allow` and exact `VPX_TABLE_RELEASE_APPROVAL`) alongside repository branch/tag/environment protections documented in [DISTRIBUTION.md](DISTRIBUTION.md).
