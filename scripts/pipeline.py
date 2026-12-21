"""Thin local wrappers around the pinned VPX MCP project pipeline.

Validates vpx-project.toml and workspace paths, detects unhydrated Git LFS
pointers, locates and verifies the trusted P1 engine and VPXTool binaries under
%LOCALAPPDATA%/VPXTableTools, and exposes five subcommands:
- validate: check manifest and extracted source inventory (safe before extract)
- extract: extract an authorized VPX file into src/table without overwriting
- build: assemble src/table with vpx-mcp --table-review build (no-clobber)
- check: verify canonical v2 provenance and reject legacy v1/stale receipts
- smoke: run an empty-starter blank-table bootstrap verification
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "vpx-project.toml"
LOCAL_PIN = ROOT / "scripts" / "trusted-pipeline.json"
LFS_POINTER = b"version https://git-lfs.github.com/spec/v1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular_path(path):
    if not os.path.lexists(path):
        return
    info = path.lstat()
    require(not stat.S_ISLNK(info.st_mode) and
            not getattr(info, "st_file_attributes", 0) & getattr(
                stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0),
            f"Links are unsupported: {path}")
    require(path.is_file() or path.is_dir(), f"Unexpected path type: {path}")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe_relative(raw, label):
    path = Path(raw)
    require(not path.is_absolute() and ".." not in path.parts,
            f"{label} must stay inside the project")
    result = ROOT / path
    current = ROOT
    for part in path.parts:
        current /= part
        regular_path(current)
    require(result.resolve().is_relative_to(ROOT.resolve()),
            f"{label} must stay inside the project")
    return result


def inspect_project():
    regular_path(MANIFEST)
    data = tomllib.loads(MANIFEST.read_text(encoding="utf-8"))
    local_pin = json.loads(LOCAL_PIN.read_bytes())
    require(data["project"]["schema_version"] == 1, "Unsupported project manifest")
    require(data["source"]["format"] == "vpxtool", "Source format must be vpxtool")
    require(data["toolchain"]["vpx_target"] == local_pin["target"],
            "Manifest target differs from the trusted CI target")
    require(data["safety"]["allow_source_overwrite"] is False and
            data["safety"]["require_backup"] is True, "Invalid project safety policy")
    filename = data["build"]["filename"]
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]*\.vpx", filename) is not None,
            "Build filename must be a simple .vpx filename")
    source = safe_relative(data["source"]["directory"], "Source directory")
    build = safe_relative(data["build"]["directory"], "Build directory")
    require(source != build and source not in build.parents and build not in source.parents,
            "Source and build directories must be distinct")
    return data, source, build, filename


def missing_lfs_payloads(path):
    missing = []
    for directory, folders, files in os.walk(path, onerror=raise_error):
        for name in folders:
            regular_path(Path(directory) / name)
        for name in files:
            entry = Path(directory) / name
            regular_path(entry)
            with entry.open("rb") as stream:
                if stream.read(160).startswith(LFS_POINTER):
                    missing.append(entry.relative_to(path).as_posix())
    return missing


def raise_error(error):
    raise error


def inventory(path):
    regular_path(path)
    require(path.is_dir(), "Source must be a directory")
    pointers = missing_lfs_payloads(path)
    require(not pointers, "Missing Git LFS payloads: " + ", ".join(pointers) +
            ". Install Git LFS and run git lfs pull.")
    rows = []
    for directory, folders, files in os.walk(path, onerror=raise_error):
        for name in folders:
            regular_path(Path(directory) / name)
        for name in files:
            entry = Path(directory) / name
            regular_path(entry)
            rows.append((entry.relative_to(path).as_posix(), digest(entry)))
    for name in ("gamedata.json", "gameitems.json", "info.json"):
        json.loads((path / name).read_bytes())
    require((path / "version.txt").is_file(), "Missing version.txt")
    encoded = json.dumps(sorted(rows), separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def trusted_paths():
    regular_path(LOCAL_PIN)
    local_pin = json.loads(LOCAL_PIN.read_bytes())
    require(local_pin["schema_version"] == 1 and
            local_pin["workflow_repository"] == "ajbergh/vpx-mcp",
            "Invalid trusted workflow pin")
    workflow_revision = local_pin["workflow_revision"]
    require(re.fullmatch(r"[0-9a-f]{40}", workflow_revision) is not None,
            "Trusted workflow revision must be a full commit SHA")
    local_app_data = os.environ.get("LOCALAPPDATA")
    require(local_app_data, "Run scripts/setup.ps1 before using build tools")
    tools_root = Path(local_app_data) / "VPXTableTools"
    workflow_root = tools_root / f"workflow-{workflow_revision}"
    regular_path(workflow_root)
    require(workflow_root.is_dir(), "Run scripts/setup.ps1 to install the trusted workflow")
    require_git_checkout(workflow_root, workflow_revision)
    pins_path = workflow_root / "scripts" / "vpx-table-ci-pins.json"
    pins = json.loads(pins_path.read_bytes())
    engine_revision = pins["engine"]["revision"]
    engine_root = tools_root / f"engine-{engine_revision}"
    require_git_checkout(engine_root, engine_revision)
    binary = engine_root / "target" / "release" / "vpx-mcp.exe"
    vpxtool = tools_root / f"vpxtool-v{pins['vpxtool']['version']}" / "vpxtool.exe"
    helper = workflow_root / "scripts" / "vpx_table_ci.py"
    for path in (engine_root, binary, vpxtool, helper):
        regular_path(path)
    require(engine_root.is_dir() and binary.is_file() and vpxtool.is_file() and helper.is_file(),
            "Trusted tools are incomplete; rerun scripts/setup.ps1")
    return workflow_root, engine_root, binary, vpxtool, helper


def require_git_checkout(path, revision):
    head = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "--verify", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
        stdin=subprocess.DEVNULL,
    ).stdout.strip()
    require(head == revision, f"Trusted checkout is stale: {path}")
    changes = subprocess.run(
        ["git", "-C", str(path), "status", "--porcelain", "--untracked-files=normal"],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
        stdin=subprocess.DEVNULL,
    ).stdout
    require(not changes, f"Trusted checkout has local changes: {path}")


def verify_trusted_tools(paths):
    workflow_root, engine_root, binary, vpxtool, helper = paths
    environment = os.environ.copy()
    environment.update(
        TRUSTED_WORKFLOW_ROOT=str(workflow_root),
        ENGINE_CHECKOUT=str(engine_root),
        ENGINE_BINARY=str(binary),
        VPXTOOL_PATH=str(vpxtool),
    )
    with tempfile.TemporaryDirectory(prefix="vpx-table-verify-") as directory:
        environment["GITHUB_OUTPUT"] = str(Path(directory) / "outputs.txt")
        result = subprocess.run(
            [sys.executable, str(helper), "verify-tools"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=180,
            stdin=subprocess.DEVNULL,
            env=environment,
        )
    if result.returncode:
        message = result.stderr.strip() or result.stdout.strip()
        raise ValueError(f"Trusted-tool verification failed: {message}")


def run_tool(tool, *args):
    result = subprocess.run(
        [str(tool), *(str(arg) for arg in args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=180,
        stdin=subprocess.DEVNULL,
    )
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    if result.returncode:
        raise subprocess.CalledProcessError(result.returncode, result.args)


def legacy_receipt_issue(report_path):
    if not report_path.is_file():
        return None
    try:
        report = json.loads(report_path.read_bytes())
        issues = report.get("check", {}).get("provenance", {}).get("issues", [])
    except (OSError, ValueError, AttributeError):
        return None
    messages = {
        "legacy_python_v1": "Legacy Python schema-v1 receipt is not accepted as proof; rebuild with the pinned engine.",
        "legacy_mcp_v1": "Legacy MCP schema-v1 receipt is not accepted as proof; rebuild with the pinned engine.",
        "provenance_ambiguous": "Ambiguous legacy receipt is rejected; inspect the build directory before rebuilding.",
    }
    return next((messages[issue] for issue in issues if issue in messages), None)


def report_failure_summary(report_path):
    if not report_path.is_file():
        return None
    try:
        report = json.loads(report_path.read_bytes())
        check = report["check"]
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return None
    lines = [
        "Pinned-engine review failed: "
        f"outcome={report.get('policy_outcome', 'unknown')}, "
        f"status={check.get('status', 'unknown')}, "
        f"build_state={check.get('build_state', 'unknown')}."
    ]
    for item in check.get("checks", []):
        if item.get("status") not in ("pass", "passed"):
            lines.append(f"- {item.get('code', 'check')}: {item.get('summary', 'failed')}")
    issues = check.get("provenance", {}).get("issues", [])
    if issues:
        lines.append("- provenance issues: " + ", ".join(issues))
    return "\n".join(lines)


def run_review(action, data, paths):
    _, _, binary, vpxtool, _ = paths
    with tempfile.TemporaryDirectory(prefix="vpx-table-report-") as directory:
        json_path = Path(directory) / "report.json"
        markdown_path = Path(directory) / "report.md"
        result = subprocess.run(
            [
                str(binary), "--table-review", action,
                "--project", str(ROOT),
                "--vpxtool", str(vpxtool),
                "--target", data["toolchain"]["vpx_target"],
                "--json", str(json_path),
                "--markdown", str(markdown_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=600,
            stdin=subprocess.DEVNULL,
        )
        if result.stdout:
            print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)
        if result.returncode:
            summary = report_failure_summary(json_path)
            print(summary or
                  f"Pinned-engine table-review {action} failed with exit code {result.returncode}.",
                  file=sys.stderr)
            legacy = legacy_receipt_issue(json_path) if action == "check" else None
            if legacy:
                print(legacy, file=sys.stderr)
            return result.returncode
        print("Pinned-engine build and structural verification passed." if action == "build"
              else "Pinned-engine receipt and current inputs verified.")
    return 0


def extract_table(table, source):
    require(table is not None and table.is_file(), "Supply an existing --table VPX file")
    regular_path(table)
    require(not os.path.lexists(source), "Refusing to overwrite an existing source destination")
    source.parent.mkdir(parents=True, exist_ok=True)
    _, _, _, vpxtool, _ = trusted_paths()
    with tempfile.TemporaryDirectory(dir=source.parent) as stage:
        pending = Path(stage) / "table"
        run_tool(vpxtool, "extract", "-o", pending, table.resolve())
        inventory(pending)
        require(not os.path.lexists(source), "Source appeared during extraction")
        pending.rename(source)
    print(f"Extracted into {source.relative_to(ROOT)}. Review rights and changes before committing.")


def run_action(action, table=None):
    data, source, build, _ = inspect_project()
    populated = os.path.lexists(source)

    if action == "validate":
        if populated:
            inventory(source)
        print("Source inventory validated" if populated else
              "Starter initialized; no source or build has been verified.")
        return 0

    if action == "extract":
        require(not populated, "Refusing to overwrite an existing source destination")
        paths = trusted_paths()
        verify_trusted_tools(paths)
        extract_table(table, source)
        return 0

    if action == "smoke":
        require(not populated, "Generated bootstrap smoke requires an absent source destination")
        require(not os.path.lexists(build), "Generated bootstrap smoke requires an absent build destination")
        paths = trusted_paths()
        verify_trusted_tools(paths)
        _, _, _, vpxtool, _ = paths
        with tempfile.TemporaryDirectory(prefix="vpx-table-fixture-") as directory:
            generated = Path(directory) / "generated.vpx"
            run_tool(vpxtool, "new", generated)
            extract_table(generated, source)
        data, source, build, _ = inspect_project()
        inventory(source)
        require(not os.path.lexists(build), "Generated smoke found an unexpected build destination")
        code = run_review("build", data, paths)
        if code:
            return code
        code = run_review("check", data, paths)
        if code:
            return code
        print("Generated bootstrap smoke passed; this is not a real table review.")
        return 0

    require(populated, "Missing source; extract an authorized table before building or checking")
    inventory(source)
    paths = trusted_paths()
    verify_trusted_tools(paths)
    if action == "build":
        require(not os.path.lexists(build), "Build destination already exists; move it before rebuilding")
    return run_review(action, data, paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["validate", "extract", "build", "check", "smoke"])
    parser.add_argument("--table", type=Path)
    args = parser.parse_args()
    return run_action(args.action, args.table)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Pipeline failed: {exc}")
