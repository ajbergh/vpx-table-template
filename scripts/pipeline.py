"""Build an extracted VPX project without executing table code. Python 3.11+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "vpx-project.toml"
SOURCE = ROOT / "src" / "table"
BUILD = ROOT / "build"
PIN = "0.40.6"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular_path(path):
    info = path.lstat()
    require(not stat.S_ISLNK(info.st_mode) and
            not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f"Links are unsupported: {path}")
    require(path.is_file() or path.is_dir(), f"Unexpected path type: {path}")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(path):
    regular_path(path)
    require(path.is_dir(), "Source must be a directory")
    rows = []
    for directory, folders, files in os.walk(path, onerror=raise_error):
        for name in folders + files:
            entry = Path(directory) / name
            regular_path(entry)
            if entry.is_file():
                rows.append((entry.relative_to(path).as_posix(), digest(entry)))
    for name in ("gamedata.json", "gameitems.json", "info.json"):
        json.loads((path / name).read_bytes())
    require((path / "version.txt").is_file(), "Missing version.txt")
    return hashlib.sha256(json.dumps(sorted(rows), separators=(",", ":")).encode()).hexdigest()


def raise_error(error):
    raise error


def inspect_project():
    for path in (MANIFEST, SOURCE.parent, SOURCE, BUILD):
        if os.path.lexists(path):
            regular_path(path)
    data = tomllib.loads(MANIFEST.read_text(encoding="utf-8"))
    require(data["project"]["schema_version"] == 1, "Unsupported manifest")
    require(data["source"] == {"directory": "src/table", "format": "vpxtool"},
            "This starter requires src/table")
    require(data["toolchain"]["vpxtool"] == PIN, "Unexpected VPXTool pin")
    require(data["safety"]["allow_source_overwrite"] is False and
            data["safety"]["require_backup"] is True, "Invalid safety policy")
    filename = data["build"]["filename"]
    require(data["build"]["directory"] == "build" and
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]*\.vpx", filename),
            "Expected a simple .vpx filename under build")
    return filename, {"manifest_sha256": digest(MANIFEST),
                      "source_tree_sha256": inventory(SOURCE) if SOURCE.exists() else None}


def run(*args):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          check=True, timeout=180, stdin=subprocess.DEVNULL).stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["validate", "extract", "build", "check"])
    parser.add_argument("--vpxtool", type=Path)
    parser.add_argument("--table", type=Path)
    args = parser.parse_args()
    filename, inputs = inspect_project()
    populated = inputs["source_tree_sha256"] is not None
    if args.action == "validate":
        print("Source inventory validated" if populated else "Initialized only. No source or build verified.")
        return
    if args.action == "check":
        require(populated, "Missing source")
        receipt = BUILD / "provenance.json"
        output = BUILD / filename
        for path in (receipt, output):
            regular_path(path)
        record = json.loads(receipt.read_bytes())
        require(record["schema_version"] == 1 and record["verified"] is True and
                record["vpxtool_version"] == PIN and record["inputs"] == inputs and
                record["output_sha256"] == digest(output), "Stale or mismatched build")
        print("Local receipt matches current inputs and candidate")
        return
    tool = args.vpxtool
    require(tool and tool.is_absolute() and tool.is_file(), "Specify absolute --vpxtool")
    require(run(tool, "--version") == "vpxtool git:v" + PIN, "Expected VPXTool " + PIN)
    if args.action == "extract":
        require(not populated and args.table and args.table.is_file(),
                "Supply --table and an absent source destination")
        SOURCE.parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=SOURCE.parent) as stage:
            pending = Path(stage) / "table"
            run(tool, "extract", "-o", pending, args.table.resolve())
            inventory(pending)
            require(not os.path.lexists(SOURCE), "Source appeared during extraction")
            pending.rename(SOURCE)
        print("Extracted into src/table. Review rights and differences before committing.")
        return
    require(populated, "Missing source")
    require(not os.path.lexists(BUILD), "Move the previous build directory before building")
    with tempfile.TemporaryDirectory(dir=ROOT) as stage:
        pending = Path(stage)
        candidate = pending / filename
        run(tool, "assemble", SOURCE, candidate)
        result = json.loads(run(tool, "verify", "--json", candidate))
        output_hash = digest(candidate)
        require(len(result) == 1 and result[0]["valid"] is True and
                result[0]["sha256"] == output_hash, "VPX verification failed")
        require(inspect_project() == (filename, inputs), "Inputs changed during build")
        revision = os.environ.get("GITHUB_SHA")
        if not revision and (ROOT / ".git").exists() and shutil.which("git"):
            revision = run("git", "-C", ROOT, "rev-parse", "HEAD")
        record = dict(schema_version=1, inputs=inputs, git_commit=revision,
                      vpxtool_version=PIN, vpxtool_sha256=digest(tool),
                      output_sha256=output_hash, verified=True, runtime_tested=False)
        (pending / "provenance.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        BUILD.mkdir()
        try:
            for name in (filename, "provenance.json"):
                os.link(pending / name, BUILD / name)
        except OSError as error:
            raise ValueError("Incomplete publication. Inspect build/ before retrying.") from error
        print("Verified", filename, output_hash)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Pipeline failed: {exc}")
