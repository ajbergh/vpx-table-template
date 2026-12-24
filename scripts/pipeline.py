"""Thin local wrappers around the pinned VPX MCP project pipeline.

Validates vpx-project.toml and workspace paths, detects unhydrated Git LFS
pointers, locates and verifies the trusted P1 engine with embedded VPXTool under
%LOCALAPPDATA%/VPXTableTools, and exposes project/build plus editor-import subcommands:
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
    helper = workflow_root / "scripts" / "vpx_table_ci.py"
    for path in (engine_root, binary, helper):
        regular_path(path)
    require(engine_root.is_dir() and binary.is_file() and helper.is_file(),
            "Trusted tools are incomplete; rerun scripts/setup.ps1")
    return workflow_root, engine_root, binary, helper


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
    workflow_root, engine_root, binary, helper = paths
    environment = os.environ.copy()
    environment.update(
        TRUSTED_WORKFLOW_ROOT=str(workflow_root),
        ENGINE_CHECKOUT=str(engine_root),
        ENGINE_BINARY=str(binary),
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


def run_vpxtool(binary, *args):
    result = subprocess.run(
        [str(binary), "--internal-vpxtool", *(str(arg) for arg in args)],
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


def run_editor_import(binary, subcommand, args, env=None):
    command = [str(binary), "--editor-import", subcommand, *[str(arg) for arg in args]]
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=600,
        stdin=subprocess.DEVNULL,
        env=env,
    )
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode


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
    _, _, binary, _ = paths
    with tempfile.TemporaryDirectory(prefix="vpx-table-report-") as directory:
        json_path = Path(directory) / "report.json"
        markdown_path = Path(directory) / "report.md"
        result = subprocess.run(
            [
                str(binary), "--table-review", action,
                "--project", str(ROOT),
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


def extract_table(binary, table, source):
    require(table is not None and table.is_file(), "Supply an existing --table VPX file")
    regular_path(table)
    require(not os.path.lexists(source), "Refusing to overwrite an existing source destination")
    source.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=source.parent) as stage:
        pending = Path(stage) / "table"
        run_vpxtool(binary, "extract", "-o", pending, table.resolve())
        inventory(pending)
        require(not os.path.lexists(source), "Source appeared during extraction")
        pending.rename(source)
    print(f"Extracted into {source.relative_to(ROOT)}. Review rights and changes before committing.")


def outside_project_path(path, project_root, label):
    resolved = path.resolve()
    root = project_root.resolve()
    require(resolved != root and not resolved.is_relative_to(root),
            f"{label} must be outside the project root")
    return resolved


def editor_profile_args(args):
    values = []
    if args.profile_id:
        values += [
            "--profile-id", args.profile_id,
            "--player-build", str(args.player_build),
            "--platform", args.platform,
        ]
    if args.app_root:
        values += ["--app-root", str(args.app_root)]
    if args.prefs_root:
        values += ["--prefs-root", str(args.prefs_root)]
    return values


def run_editor_action(action, args):
    action_aliases = {
        "prepare-working-copy": "prepare-editor",
        "plan-import": "plan-editor",
        "export-changeset": "export-editor",
        "apply-import": "apply-editor",
        "verify-import": "verify-editor",
        "status-import": "status-editor",
        "discard-import": "discard-editor",
    }
    action = action_aliases.get(action, action)
    paths = trusted_paths()
    verify_trusted_tools(paths)
    _, _, binary, _ = paths
    project_root = args.project.resolve()
    regular_path(project_root)
    require(project_root.is_dir(), "Project must be an existing directory")
    profile = editor_profile_args(args)

    if action == "prepare-editor":
        working_copy = outside_project_path(args.working_copy, project_root, "Working copy")
        regular_path(args.json)
        return run_editor_import(binary, "create-working-copy", [
            "--project", project_root,
            "--target", args.target,
            "--working-copy", working_copy,
            "--json", args.json.resolve(),
            *profile,
        ])

    if action == "plan-editor":
        require(args.scope, "At least one --scope is required")
        values = [
            "--project", project_root,
            "--working-copy", args.working_copy.resolve(),
            "--edited", args.edited.resolve(),
            "--json", args.json.resolve(),
            *profile,
        ]
        for scope in args.scope:
            values += ["--scope", scope]
        return run_editor_import(binary, "plan-import", values)

    if action == "export-editor":
        require(args.scope, "At least one --scope is required")
        values = [
            "--project", project_root,
            "--working-copy", args.working_copy.resolve(),
            "--edited", args.edited.resolve(),
            "--description", args.description,
            "--out", args.out.resolve(),
            *profile,
        ]
        if args.json:
            values += ["--json", args.json.resolve()]
        for scope in args.scope:
            values += ["--scope", scope]
        for selected in args.select:
            values += ["--select", selected]
        for excluded in args.exclude:
            values += ["--exclude", excluded]
        if args.acknowledge_unresolved_native:
            values += ["--acknowledge-unresolved-native"]
        return run_editor_import(binary, "export-changeset", values)

    if action == "apply-editor":
        require(os.environ.get("VPX_ENABLE_WRITES") == "1",
                "Set VPX_ENABLE_WRITES=1 only after explicit review; apply is denied otherwise")
        output = args.output_vpx.resolve()
        require(not os.path.lexists(output), "Output VPX already exists")
        values = [
            "--project", project_root,
            "--working-copy", args.working_copy.resolve(),
            "--changeset", args.changeset.resolve(),
            "--expected-import-id", args.expected_import_id,
            "--confirm-apply",
            "--ttl-seconds", str(args.ttl_seconds),
            "--output-vpx", output,
            "--state-dir", args.state_dir.resolve(),
            "--json", args.json.resolve(),
            *profile,
        ]
        if args.candidate_source:
            values += ["--candidate-source", args.candidate_source.resolve()]
        return run_editor_import(binary, "apply", values, env=os.environ.copy())

    if action == "verify-editor":
        values = [
            "--project", project_root,
            "--working-copy", args.working_copy.resolve(),
            "--changeset", args.changeset.resolve(),
            "--candidate-vpx", args.candidate_vpx.resolve(),
            "--json", args.json.resolve(),
            *profile,
        ]
        if args.candidate_source:
            values += ["--candidate-source", args.candidate_source.resolve()]
        return run_editor_import(binary, "verify", values)

    if action in ("status-editor", "discard-editor"):
        subcommand = "status" if action == "status-editor" else "discard"
        values = [
            "--state-dir", args.state_dir.resolve(),
            "--transaction-id", args.transaction_id,
            "--json", args.json.resolve(),
        ]
        env = os.environ.copy()
        if subcommand == "discard" and os.environ.get("VPX_ENABLE_WRITES") != "1":
            raise ValueError("Set VPX_ENABLE_WRITES=1 only after explicit discard approval")
        return run_editor_import(binary, subcommand, values, env=env)

    raise ValueError(f"Unsupported editor action: {action}")


def run_action(action, table=None):
    if action == "review":
        action = "check"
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
        _, _, binary, _ = paths
        extract_table(binary, table, source)
        return 0

    if action == "smoke":
        require(not populated, "Generated bootstrap smoke requires an absent source destination")
        require(not os.path.lexists(build), "Generated bootstrap smoke requires an absent build destination")
        paths = trusted_paths()
        verify_trusted_tools(paths)
        _, _, binary, _ = paths
        with tempfile.TemporaryDirectory(prefix="vpx-table-fixture-") as directory:
            generated = Path(directory) / "generated.vpx"
            run_vpxtool(binary, "new", generated)
            extract_table(binary, generated, source)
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
    subparsers = parser.add_subparsers(dest="action", required=True)

    for name in ("validate", "extract", "build", "check", "review", "smoke"):
        sub = subparsers.add_parser(name)
        if name == "extract":
            sub.add_argument("--table", type=Path, required=True)

    prepare = subparsers.add_parser("prepare-editor")
    prepare.add_argument("--project", type=Path, default=ROOT)
    prepare.add_argument("--target", default="10.9")
    prepare.add_argument("--working-copy", type=Path, required=True)
    prepare.add_argument("--json", type=Path, required=True)

    plan = subparsers.add_parser("plan-editor")
    plan.add_argument("--project", type=Path, default=ROOT)
    plan.add_argument("--working-copy", type=Path, required=True)
    plan.add_argument("--edited", type=Path, required=True)
    plan.add_argument("--scope", action="append", required=True)
    plan.add_argument("--json", type=Path, required=True)

    export = subparsers.add_parser("export-editor")
    export.add_argument("--project", type=Path, default=ROOT)
    export.add_argument("--working-copy", type=Path, required=True)
    export.add_argument("--edited", type=Path, required=True)
    export.add_argument("--scope", action="append", required=True)
    export.add_argument("--select", action="append", default=[])
    export.add_argument("--exclude", action="append", default=[])
    export.add_argument("--acknowledge-unresolved-native", action="store_true")
    export.add_argument("--description", required=True)
    export.add_argument("--out", type=Path, required=True)
    export.add_argument("--json", type=Path)

    apply = subparsers.add_parser("apply-editor")
    apply.add_argument("--project", type=Path, default=ROOT)
    apply.add_argument("--working-copy", type=Path, required=True)
    apply.add_argument("--changeset", type=Path, required=True)
    apply.add_argument("--expected-import-id", required=True)
    apply.add_argument("--output-vpx", type=Path, required=True)
    apply.add_argument("--candidate-source", type=Path)
    apply.add_argument("--state-dir", type=Path, required=True)
    apply.add_argument("--ttl-seconds", type=int, default=600)
    apply.add_argument("--json", type=Path, required=True)

    verify = subparsers.add_parser("verify-editor")
    verify.add_argument("--project", type=Path, default=ROOT)
    verify.add_argument("--working-copy", type=Path, required=True)
    verify.add_argument("--changeset", type=Path, required=True)
    verify.add_argument("--candidate-vpx", type=Path, required=True)
    verify.add_argument("--candidate-source", type=Path)
    verify.add_argument("--json", type=Path, required=True)

    for sub in (prepare, plan, export, apply, verify):
        sub.add_argument("--profile-id")
        sub.add_argument("--player-build", type=int, default=7328)
        sub.add_argument("--platform", choices=["windows", "linux", "macos"], default="windows")
        sub.add_argument("--app-root", type=Path)
        sub.add_argument("--prefs-root", type=Path)

    status = subparsers.add_parser("status-editor")
    status.add_argument("--state-dir", type=Path, required=True)
    status.add_argument("--transaction-id", required=True)
    status.add_argument("--json", type=Path, required=True)

    discard = subparsers.add_parser("discard-editor")
    discard.add_argument("--state-dir", type=Path, required=True)
    discard.add_argument("--transaction-id", required=True)
    discard.add_argument("--json", type=Path, required=True)

    prepare_alias = subparsers.add_parser("prepare-working-copy")
    prepare_alias.add_argument("--project", type=Path, default=ROOT)
    prepare_alias.add_argument("--target", default="10.9")
    prepare_alias.add_argument("--working-copy", type=Path, required=True)
    prepare_alias.add_argument("--json", type=Path, required=True)

    plan_alias = subparsers.add_parser("plan-import")
    plan_alias.add_argument("--project", type=Path, default=ROOT)
    plan_alias.add_argument("--working-copy", type=Path, required=True)
    plan_alias.add_argument("--edited", type=Path, required=True)
    plan_alias.add_argument("--scope", action="append", required=True)
    plan_alias.add_argument("--json", type=Path, required=True)

    export_alias = subparsers.add_parser("export-changeset")
    export_alias.add_argument("--project", type=Path, default=ROOT)
    export_alias.add_argument("--working-copy", type=Path, required=True)
    export_alias.add_argument("--edited", type=Path, required=True)
    export_alias.add_argument("--scope", action="append", required=True)
    export_alias.add_argument("--select", action="append", default=[])
    export_alias.add_argument("--exclude", action="append", default=[])
    export_alias.add_argument("--acknowledge-unresolved-native", action="store_true")
    export_alias.add_argument("--description", required=True)
    export_alias.add_argument("--out", type=Path, required=True)
    export_alias.add_argument("--json", type=Path)

    apply_alias = subparsers.add_parser("apply-import")
    apply_alias.add_argument("--project", type=Path, default=ROOT)
    apply_alias.add_argument("--working-copy", type=Path, required=True)
    apply_alias.add_argument("--changeset", type=Path, required=True)
    apply_alias.add_argument("--expected-import-id", required=True)
    apply_alias.add_argument("--output-vpx", type=Path, required=True)
    apply_alias.add_argument("--candidate-source", type=Path)
    apply_alias.add_argument("--state-dir", type=Path, required=True)
    apply_alias.add_argument("--ttl-seconds", type=int, default=600)
    apply_alias.add_argument("--json", type=Path, required=True)

    verify_alias = subparsers.add_parser("verify-import")
    verify_alias.add_argument("--project", type=Path, default=ROOT)
    verify_alias.add_argument("--working-copy", type=Path, required=True)
    verify_alias.add_argument("--changeset", type=Path, required=True)
    verify_alias.add_argument("--candidate-vpx", type=Path, required=True)
    verify_alias.add_argument("--candidate-source", type=Path)
    verify_alias.add_argument("--json", type=Path, required=True)

    for sub in (prepare_alias, plan_alias, export_alias, apply_alias, verify_alias):
        sub.add_argument("--profile-id")
        sub.add_argument("--player-build", type=int, default=7328)
        sub.add_argument("--platform", choices=["windows", "linux", "macos"], default="windows")
        sub.add_argument("--app-root", type=Path)
        sub.add_argument("--prefs-root", type=Path)

    status_alias = subparsers.add_parser("status-import")
    status_alias.add_argument("--state-dir", type=Path, required=True)
    status_alias.add_argument("--transaction-id", required=True)
    status_alias.add_argument("--json", type=Path, required=True)

    discard_alias = subparsers.add_parser("discard-import")
    discard_alias.add_argument("--state-dir", type=Path, required=True)
    discard_alias.add_argument("--transaction-id", required=True)
    discard_alias.add_argument("--json", type=Path, required=True)

    args = parser.parse_args()
    if args.action in (
        "prepare-editor", "plan-editor", "export-editor",
        "apply-editor", "verify-editor", "status-editor", "discard-editor",
        "prepare-working-copy", "plan-import", "export-changeset",
        "apply-import", "verify-import", "status-import", "discard-import",
    ):
        return run_editor_action(args.action, args)
    table = getattr(args, "table", None)
    return run_action(args.action, table)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Pipeline failed: {exc}")
