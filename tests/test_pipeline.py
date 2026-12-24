"""Unit tests for the template pipeline wrapper and validation workflow.

Verifies detection of unhydrated Git LFS pointer files, producer-specific
error reporting for legacy Python and MCP schema-v1 receipts, stale-build
failure summaries from vpx-mcp --table-review reports, and alignment between
.github/workflows/validate.yml and the pinned workflow SHA/target in
scripts/trusted-pipeline.json.
"""

import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from scripts import pipeline


class PipelineTests(unittest.TestCase):
    def test_detects_unhydrated_lfs_pointer(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            (source / "image.png").write_bytes(
                b"version https://git-lfs.github.com/spec/v1\n"
                b"oid sha256:" + b"0" * 64 + b"\nsize 12\n"
            )
            self.assertEqual(pipeline.missing_lfs_payloads(source), ["image.png"])

    def test_distinguishes_legacy_receipt_producers(self):
        cases = (
            ("legacy_python_v1", "Legacy Python schema-v1 receipt"),
            ("legacy_mcp_v1", "Legacy MCP schema-v1 receipt"),
            ("provenance_ambiguous", "Ambiguous legacy receipt"),
        )
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "report.json"
            for issue, message in cases:
                with self.subTest(issue=issue):
                    report_path.write_text(json.dumps({
                        "check": {"provenance": {"issues": [issue]}}
                    }), encoding="utf-8")
                    self.assertIn(message, pipeline.legacy_receipt_issue(report_path))

    def test_check_failure_explains_stale_build(self):
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "report.json"
            report_path.write_text(json.dumps({
                "policy_outcome": "integrity_failure",
                "check": {
                    "status": "failed",
                    "build_state": "stale_build",
                    "checks": [{"code": "build_provenance", "status": "failed",
                                "summary": "Source changed after assembly"}],
                    "provenance": {"issues": ["source_changed"]},
                },
            }), encoding="utf-8")
            summary = pipeline.report_failure_summary(report_path)
            self.assertIn("build_state=stale_build", summary)
            self.assertIn("Source changed after assembly", summary)

    def test_editor_prepare_requires_a_working_copy_outside_project(self):
        with tempfile.TemporaryDirectory() as directory:
            outside = Path(directory) / "working-copy"
            result = pipeline.outside_project_path(outside, pipeline.ROOT, "Working copy")
            self.assertEqual(result, outside.resolve())
            inside = pipeline.ROOT / "working-copy"
            with self.assertRaisesRegex(ValueError, "outside the project root"):
                pipeline.outside_project_path(inside, pipeline.ROOT, "Working copy")

    def test_editor_profile_and_lighting_scope_are_explicit(self):
        args = SimpleNamespace(
            profile_id="windows-7328",
            player_build=7328,
            platform="windows",
            app_root=None,
            prefs_root=None,
        )
        self.assertEqual(
            pipeline.editor_profile_args(args),
            ["--profile-id", "windows-7328", "--player-build", "7328", "--platform", "windows"],
        )

    def test_editor_apply_requires_explicit_write_opt_in(self):
        args = SimpleNamespace(
            project=pipeline.ROOT,
            working_copy=Path(pipeline.ROOT).parent / "working-copy",
            changeset=Path(pipeline.ROOT).parent / "changeset.json",
            expected_import_id="a" * 64,
            output_vpx=Path(pipeline.ROOT).parent / "candidate.vpx",
            candidate_source=None,
            state_dir=Path(pipeline.ROOT).parent / "state",
            ttl_seconds=600,
            json=Path(pipeline.ROOT).parent / "apply.json",
            profile_id="windows-7328",
            player_build=7328,
            platform="windows",
            app_root=None,
            prefs_root=None,
        )
        with mock.patch.dict("os.environ", {}, clear=True):
            with mock.patch.object(pipeline, "trusted_paths", return_value=(None, None, Path("engine"), None)):
                with mock.patch.object(pipeline, "verify_trusted_tools"):
                    with self.assertRaisesRegex(ValueError, "VPX_ENABLE_WRITES=1"):
                        pipeline.run_editor_action("apply-editor", args)

    def test_editor_native_exit_and_lighting_selection_are_preserved(self):
        completed = SimpleNamespace(returncode=3, stdout="", stderr="stale base")
        with mock.patch.object(pipeline.subprocess, "run", return_value=completed) as run:
            self.assertEqual(
                pipeline.run_editor_import(
                    Path("engine"), "plan-import",
                    ["--project", "Lab", "--scope", "subsystem:lighting",
                     "--profile-id", "windows-7328", "--player-build", "7328",
                     "--platform", "windows"],
                ),
                3,
            )
        command = run.call_args.args[0]
        self.assertIn("--editor-import", command)
        self.assertIn("plan-import", command)
        self.assertIn("subsystem:lighting", command)
        self.assertNotIn("--internal-vpxtool", command)
        self.assertNotIn("--vpxtool", command)

    def test_editor_wrapper_does_not_pass_a_separate_vpxtool(self):
        args = SimpleNamespace(
            project=pipeline.ROOT,
            target="10.9",
            working_copy=Path(pipeline.ROOT).parent / "working-copy",
            json=Path(pipeline.ROOT).parent / "working-copy.json",
            profile_id=None,
            player_build=7328,
            platform="windows",
            app_root=None,
            prefs_root=None,
        )
        captured = {}

        def capture(binary, subcommand, values, env=None):
            captured["subcommand"] = subcommand
            captured["values"] = values
            return 0

        with mock.patch.object(pipeline, "trusted_paths", return_value=(None, None, Path("engine"), None)):
            with mock.patch.object(pipeline, "verify_trusted_tools"):
                with mock.patch.object(pipeline, "run_editor_import", side_effect=capture):
                    self.assertEqual(pipeline.run_editor_action("prepare-editor", args), 0)
        self.assertEqual(captured["subcommand"], "create-working-copy")
        self.assertNotIn("--vpxtool", captured["values"])

    def test_reusable_workflow_uses_the_local_immutable_pin(self):
        settings = json.loads(pipeline.LOCAL_PIN.read_bytes())
        workflow = (pipeline.ROOT / ".github" / "workflows" / "validate.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            f"ajbergh/vpx-mcp/.github/workflows/vpx-table-ci.yml@{settings['workflow_revision']}",
            workflow,
        )
        self.assertIn(f'target: "{settings["target"]}"', workflow)


if __name__ == "__main__":
    unittest.main()
