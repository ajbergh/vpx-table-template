# VPX table template

Start one repository per table. This scaffold deliberately leaves `src/table` absent so the first extraction can create it. The [example repository](https://github.com/ajbergh/vpx-example-table) demonstrates the same workflow with generated source.

[Local roadmap](ROADMAP.md) · [Contribution guide](CONTRIBUTING.md) · [Shared plan](https://github.com/ajbergh/vpx-mcp/blob/f0164a9054da50a1fd993ff2a5dd9dfb438d8f65/docs/GITHUB_PIPELINE.md) · [VPX MCP](https://github.com/ajbergh/vpx-mcp)

## First build on Windows

Use Python 3.11+ and [VPXTool 0.40.6](https://github.com/francisdb/vpxtool/releases/tag/v0.40.6). Run from the checkout root. Adjust the absolute tool path for your machine.

Copy this scaffold into a new repository, update the project name, version and output filename in `vpx-project.toml`, and confirm redistribution rights before committing extracted content. Use an authorized local input outside the checkout. Alternatively use `vpx_project_extract` with a configured projects root and explicit project write permission.

```powershell
$tool = 'D:\VPinballX-10.9.0\vpxtool.exe'
python scripts/pipeline.py validate
python scripts/pipeline.py extract --vpxtool $tool --table 'D:\Tables\MyTable.vpx'
python scripts/pipeline.py build --vpxtool $tool
python scripts/pipeline.py check
```

The build writes a new candidate and `build/provenance.json`. Move the previous build directory outside the checkout before rebuilding. The check compares local fingerprints. For review, always build from a clean checkout. No table script is executed.

## Reading a pull request

A metadata-only result means there is no source to build. A source build must assemble and verify the candidate. Review changes against the exact base, inspect unexplained differences and record manual tests separately. A successful structural check alone cannot establish gameplay or permission to distribute.

Keep private builds, ROMs, personal settings and unauthorized assets out of Git. Decide on licensing, asset credits, LFS patterns and maintainer ownership before accepting community content. Never assume a table author's permission covers third-party assets.
