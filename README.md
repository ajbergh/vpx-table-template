# VPX table template

Start one repository per table. This scaffold deliberately leaves the source directory absent so a first extraction can create it without replacing existing work. The [example repository](https://github.com/ajbergh/vpx-example-table) is a separate generated project.

[Contribution guide](CONTRIBUTING.md) · [Distribution policy](DISTRIBUTION.md) · [Local roadmap](ROADMAP.md) · [VPX MCP](https://github.com/ajbergh/vpx-mcp)

## Windows setup

Install Git, Python 3.11 or newer, and Rust/Cargo 1.100.1 for your user. The setup command checks these prerequisites, clones the pinned MCP workflow and engine into `%LOCALAPPDATA%\VPXTableTools`, builds and verifies the trusted engine with VPXTool embedded. It does not change global settings or use a binary supplied by the table project.

Run once from the checkout root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

The local wrappers invoke the same pinned P1 source, compatibility rules, Rust toolchain, and embedded VPXTool as CI. `validate` is safe before extraction. `smoke` is only for the empty template and creates a generated blank table; it is not evidence for a real project or gameplay.

## Extract, build, and check

Keep authorized source inputs outside the checkout. Check rights before extraction or committing any source. The extraction command refuses to overwrite an existing destination:

```powershell
python scripts/pipeline.py validate
python scripts/pipeline.py extract --table 'D:\Tables\AuthorizedTable.vpx'
python scripts/pipeline.py build
python scripts/pipeline.py check
```

Move an existing `build` directory outside the checkout before rebuilding. `check` uses the pinned MCP engine to compare the current manifest, source, revision, toolchain, output and receipt; changed inputs or output fail as stale. Historical Python and MCP schema-v1 receipts are recognized as legacy evidence and rejected, not upgraded or treated as a successful check. Rebuild with the current pinned engine.

## Reviewed Windows editor save

The editor workflow is a thin wrapper around the pinned engine's embedded
`--editor-import` services. Setup does not install a separate VPXTool. Keep the
working copy outside the checkout and never commit private working VPX files.

```powershell
python scripts/pipeline.py prepare-editor `
  --project $PWD `
  --working-copy "$env:TEMP\vpx-editor-$([guid]::NewGuid())" `
  --target 10.9 --profile-id windows-7328 --player-build 7328 --platform windows `
  --json "$env:TEMP\working-copy.json"
```

Open the reported `editor-copy.vpx` separately in VPX Editor, save a copy, close
the editor, then preview the save:

```powershell
python scripts/pipeline.py plan-editor `
  --project $PWD --working-copy <working-copy-dir> `
  --edited <saved-editor-copy.vpx> --scope subsystem:lighting `
  --profile-id windows-7328 --player-build 7328 --platform windows `
  --json <plan-report.json>
python scripts/pipeline.py export-editor `
  --project $PWD --working-copy <working-copy-dir> `
  --edited <saved-editor-copy.vpx> --scope subsystem:lighting `
  --description "Reviewed lighting import" `
  --out <changeset.json> --json <selection-report.json>
```

Applying a change set requires explicit `VPX_ENABLE_WRITES=1` in the operator
shell and `--confirm-apply` is enforced by the native service. The wrapper
publishes only to a fresh no-clobber output:

```powershell
$env:VPX_ENABLE_WRITES='1'
python scripts/pipeline.py apply-editor `
  --project $PWD --working-copy <working-copy-dir> `
  --changeset <changeset.json> --expected-import-id <import-id> `
  --output-vpx <fresh-candidate.vpx> --candidate-source <fresh-source-dir> `
  --state-dir <transaction-dir> --json <apply-report.json>
Remove-Item Env:\VPX_ENABLE_WRITES
python scripts/pipeline.py verify-editor `
  --project $PWD --working-copy <working-copy-dir> `
  --changeset <changeset.json> --candidate-vpx <fresh-candidate.vpx> `
  --candidate-source <fresh-source-dir> --json <verify-report.json>
python scripts/pipeline.py review
```

The real-project `table-review` workflow rebuilds exact pull-request base and head revisions with one trusted P1 binary and emits sanitized reports. It does not run table scripts or hooks. A generated starter smoke is a separate job and must never replace a real project's required `table-review` check.

For a manual `workflow_dispatch` in a real table repository, supply both `base-sha` and `head-sha`; the head must equal the selected run revision. Dispatch has no merge-ref revision, and the workflow rejects missing or substituted SHAs.

Git LFS pointer files are detected as missing payloads. Install Git LFS and hydrate authorized files with `git lfs pull` before validation; do not commit a pointer in place of a required asset. See [contribution guidance](CONTRIBUTING.md) and the [distribution policy](DISTRIBUTION.md) before adding media or enabling distribution.

## Opt-in table releases

The repository includes an opt-in caller workflow ([`.github/workflows/release.yml`](.github/workflows/release.yml)) pinned to the release revision in [vpx-table-template's pipeline pin](scripts/trusted-pipeline.json). It defaults to read-only dry-run packaging (`publish: false`), checks merged `main` ancestry and unused tags, requires complete `rights`, `credits`, `dependencies`, `known_limitations`, and digest-bound `manual_evidence` in [`release/table-release.json`](release/table-release.json), and packages only allowlisted files plus `SHA256SUMS.txt`. Publication (`publish: true`) is disabled by default and requires external maintainer authorization (`VPX_TABLE_RELEASE_POLICY=allow` and exact `VPX_TABLE_RELEASE_APPROVAL`) alongside repository branch/tag/environment protections documented in [DISTRIBUTION.md](DISTRIBUTION.md).
