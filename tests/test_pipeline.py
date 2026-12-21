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
