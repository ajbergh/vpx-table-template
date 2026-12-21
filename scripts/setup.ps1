<#
.SYNOPSIS
Windows prerequisite check and trusted toolchain setup for VPX table projects.

.DESCRIPTION
Reads pinned P2 and P6 workflow commit SHAs from scripts/trusted-pipeline.json,
verifies Git, Python 3.11+, Cargo, and Rustc are installed for the current user,
clones the exact pinned ajbergh/vpx-mcp workflow and P1 engine checkouts into
%LOCALAPPDATA%\VPXTableTools, verifies Cargo.lock and catalog digests, builds
the locked release vpx-mcp.exe binary, installs and verifies the pinned VPXTool
0.40.6 executable, and never alters global system settings or trusts table-repo
binaries.
#>

$ErrorActionPreference = 'Stop'

$settingsPath = Join-Path $PSScriptRoot 'trusted-pipeline.json'
$settings = Get-Content -LiteralPath $settingsPath -Raw | ConvertFrom-Json
if ($settings.schema_version -ne 1 -or
    $settings.workflow_repository -ne 'ajbergh/vpx-mcp' -or
    $settings.workflow_revision -notmatch '^[0-9a-f]{40}$' -or
    $settings.release_workflow_revision -notmatch '^[0-9a-f]{40}$') {
  throw 'The trusted reusable-workflow pin is missing or malformed.'
}

foreach ($command in @('git', 'cargo', 'rustc', 'python')) {
  if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
    throw "Missing prerequisite '$command'. Install it for your user, then rerun this command."
  }
}
& python -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'
if ($LASTEXITCODE -ne 0) {
  throw 'Python 3.11 or newer is required. Select it for this shell; setup does not change global settings.'
}
if (-not $env:LOCALAPPDATA) {
  throw 'LOCALAPPDATA is unavailable; run this command from a normal Windows user session.'
}

$toolsRoot = Join-Path $env:LOCALAPPDATA 'VPXTableTools'
New-Item -ItemType Directory -Path $toolsRoot -Force | Out-Null
$workflowRoot = Join-Path $toolsRoot "workflow-$($settings.workflow_revision)"

function Invoke-Checked {
  param(
    [Parameter(Mandatory = $true)][string]$FilePath,
    [Parameter(Mandatory = $true)][string[]]$Arguments
  )
  & $FilePath @Arguments
  if ($LASTEXITCODE -ne 0) {
    throw "'$FilePath $($Arguments -join ' ')' failed with exit code $LASTEXITCODE."
  }
}

function Get-TrustedCheckout {
  param(
    [Parameter(Mandatory = $true)][string]$Repository,
    [Parameter(Mandatory = $true)][string]$Revision,
    [Parameter(Mandatory = $true)][string]$Destination
  )
  if (-not (Test-Path -LiteralPath $Destination)) {
    Invoke-Checked -FilePath 'git' -Arguments @(
      'clone', '--filter=blob:none', '--no-checkout',
      "https://github.com/$Repository.git", $Destination
    )
    Invoke-Checked -FilePath 'git' -Arguments @(
      '-C', $Destination, 'fetch', '--depth', '1', 'origin', $Revision
    )
    Invoke-Checked -FilePath 'git' -Arguments @(
      '-C', $Destination, 'checkout', '--detach', $Revision
    )
  }

  $head = (& git -C $Destination rev-parse --verify HEAD).Trim()
  if ($LASTEXITCODE -ne 0 -or $head -ne $Revision) {
    throw "Cached checkout '$Destination' is not at trusted revision $Revision."
  }
  $changes = & git -C $Destination status --porcelain --untracked-files=normal
  if ($LASTEXITCODE -ne 0 -or $changes) {
    throw "Cached checkout '$Destination' is modified. Inspect it before retrying setup."
  }
}

Get-TrustedCheckout -Repository $settings.workflow_repository `
  -Revision $settings.workflow_revision -Destination $workflowRoot
$releaseWorkflowRoot = Join-Path $toolsRoot "workflow-$($settings.release_workflow_revision)"
Get-TrustedCheckout -Repository $settings.workflow_repository `
  -Revision $settings.release_workflow_revision -Destination $releaseWorkflowRoot
$pinsPath = Join-Path $workflowRoot 'scripts\vpx-table-ci-pins.json'
$pins = Get-Content -LiteralPath $pinsPath -Raw | ConvertFrom-Json
if ($pins.schema_version -ne 1) {
  throw 'The pinned workflow contains an unsupported engine-pin schema.'
}

$engine = $pins.engine
$engineRoot = Join-Path $toolsRoot "engine-$($engine.revision)"
Get-TrustedCheckout -Repository $engine.repository `
  -Revision $engine.revision -Destination $engineRoot

$env:TRUSTED_WORKFLOW_ROOT = $workflowRoot
$env:ENGINE_CHECKOUT = $engineRoot
$env:GITHUB_OUTPUT = Join-Path $toolsRoot 'local-setup-output.txt'
$helper = Join-Path $workflowRoot 'scripts\vpx_table_ci.py'
Invoke-Checked -FilePath 'python' -Arguments @($helper, 'verify-source')
Invoke-Checked -FilePath 'python' -Arguments @($helper, 'verify-toolchain')

Push-Location $engineRoot
try {
  Invoke-Checked -FilePath 'cargo' -Arguments @('clean', '--release')
  Invoke-Checked -FilePath 'cargo' -Arguments @('build', '--release', '--locked')
}
finally {
  Pop-Location
}

$env:RUNNER_TEMP = $toolsRoot
$env:GITHUB_ENV = Join-Path $toolsRoot 'local-vpxtool-env.txt'
$installer = Join-Path $engineRoot 'scripts\install-vpxtool.ps1'
& $installer
if ($LASTEXITCODE -ne 0) {
  throw "The pinned VPXTool installer failed with exit code $LASTEXITCODE."
}
$vpxtoolPath = Join-Path $toolsRoot "vpxtool-v$($pins.vpxtool.version)\vpxtool.exe"
$env:VPXTOOL_PATH = $vpxtoolPath
$env:ENGINE_BINARY = Join-Path $engineRoot 'target\release\vpx-mcp.exe'
Invoke-Checked -FilePath 'python' -Arguments @($helper, 'verify-tools')

Remove-Item -LiteralPath $env:GITHUB_OUTPUT, $env:GITHUB_ENV,
  (Join-Path $toolsRoot "vpxtool-windows-x86_64-v$($pins.vpxtool.version).zip") `
  -Force -ErrorAction SilentlyContinue

Write-Output 'Trusted P1 engine and VPXTool are ready. Run:'
Write-Output '  python scripts/pipeline.py validate'
Write-Output '  python scripts/pipeline.py build'
Write-Output '  python scripts/pipeline.py check'
