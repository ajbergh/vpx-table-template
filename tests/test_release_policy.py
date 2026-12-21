"""Tests for opt-in table release policy, dry-run packaging, and failure gates.

Validates that .github/workflows/release.yml pins the reviewed P6 reusable
workflow SHA with publish disabled by default, verifies the starter release
manifest (release/table-release.json) fails closed until authorized, and—when
trusted tools are installed via scripts/setup.ps1—runs an end-to-end generated
1072 dry-run release build/package/extract verification plus negative checks for
missing authorization, private dependencies (.rom), mismatched approvals,
stale digest-bound manual sign-offs, and duplicate version tags.
"""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from scripts import pipeline


ROOT = Path(__file__).resolve().parents[1]


def load_trusted_release_module():
    settings = json.loads(pipeline.LOCAL_PIN.read_bytes())
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return None
    tools_root = Path(local_app_data) / "VPXTableTools"
    release_wf = tools_root / f"workflow-{settings['release_workflow_revision']}"
    ci_wf = tools_root / f"workflow-{settings['workflow_revision']}"
    rel_script = release_wf / "scripts" / "vpx_table_release.py"
    ci_script = ci_wf / "scripts" / "vpx_table_ci.py"
    pins_file = ci_wf / "scripts" / "vpx-table-ci-pins.json"
    if not (rel_script.is_file() and ci_script.is_file() and pins_file.is_file()):
        return None
    pins = json.loads(pins_file.read_bytes())
    engine_bin = tools_root / f"engine-{pins['engine']['revision']}" / "target" / "release" / "vpx-mcp.exe"
    vpxtool = tools_root / f"vpxtool-v{pins['vpxtool']['version']}" / "vpxtool.exe"
    if not (engine_bin.is_file() and vpxtool.is_file()):
        return None
    scripts_dir = str(release_wf / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    spec_ci = importlib.util.spec_from_file_location("vpx_table_ci", ci_script)
    ci_mod = importlib.util.module_from_spec(spec_ci)
    sys.modules["vpx_table_ci"] = ci_mod
    spec_ci.loader.exec_module(ci_mod)

    spec_rel = importlib.util.spec_from_file_location("vpx_table_release", rel_script)
    rel_mod = importlib.util.module_from_spec(spec_rel)
    sys.modules["vpx_table_release"] = rel_mod
    spec_rel.loader.exec_module(rel_mod)
    return rel_mod, ci_mod, pins, engine_bin, vpxtool


class ReleasePolicyTests(unittest.TestCase):
    def test_release_workflow_uses_pinned_p6_revision_and_dry_run_default(self):
        settings = json.loads(pipeline.LOCAL_PIN.read_bytes())
        workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn(
            f"ajbergh/vpx-mcp/.github/workflows/vpx-table-release.yml@{settings['release_workflow_revision']}",
            workflow,
        )
        self.assertIn("default: false", workflow)
        self.assertIn("contents: read", workflow)
        self.assertNotIn("pull_request:", workflow)
        self.assertIn("inputs.publish == true", workflow)

    def test_template_release_manifest_fails_closed_by_default(self):
        manifest = json.loads((ROOT / "release" / "table-release.json").read_bytes())
        self.assertEqual(manifest["schema_version"], 1)
        self.assertFalse(manifest["rights"]["redistribution_authorized"])
        self.assertFalse(manifest["rights"]["third_party_cleared"])
        self.assertTrue(manifest["rights"]["roms_excluded"])
        for doc in ("CREDITS.md", "DISTRIBUTION.md", "CHANGELOG.md", "PLAYTEST.md"):
            self.assertTrue((ROOT / doc).is_file(), doc)
        self.assertTrue((ROOT / "release" / "RELEASE_NOTES_TEMPLATE.md").is_file())

    def test_generated_dry_run_and_denial_gates_with_trusted_tools(self):
        loaded = load_trusted_release_module()
        if loaded is None:
            self.skipTest("Run scripts/setup.ps1 first to install trusted P1/P6 workflow tools")
        table_release, table_ci, pins, engine_bin, vpxtool = loaded
        engine_sha = table_ci.file_digest(engine_bin)

        with tempfile.TemporaryDirectory(prefix="vpx-template-release-dryrun-") as temp:
            tmp = Path(temp)
            remote = tmp / "origin.git"
            subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)

            repo = tmp / "table-project"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "ci@example.invalid"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Template Fixture"], check=True)
            subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", str(remote)], check=True)

            shutil.copyfile(ROOT / "vpx-project.toml", repo / "vpx-project.toml")
            for doc in ("CREDITS.md", "DISTRIBUTION.md", "CHANGELOG.md", "PLAYTEST.md"):
                shutil.copyfile(ROOT / doc, repo / doc)
            (repo / "private.rom").write_bytes(b"PRIVATE_ROM_DATA")
            (repo / "cabinet.nvram").write_bytes(b"PRIVATE_NVRAM")

            # Generate blank 1072 table cleanly via VPXTool.
            (repo / "src").mkdir()
            blank = tmp / "blank.vpx"
            subprocess.run([str(vpxtool), "new", str(blank)], check=True, capture_output=True, timeout=120)
            subprocess.run(
                [str(vpxtool), "extract", "-o", str(repo / "src" / "table"), str(blank)],
                check=True, capture_output=True, timeout=120,
            )
            (repo / "src" / "table" / "version.txt").write_bytes(b"1072")
            (repo / "src" / "table" / "script.vbs").write_bytes(b"Option Explicit\r\n")

            # Default template release manifest must be refused (missing authorization).
            (repo / "release").mkdir()
            shutil.copyfile(ROOT / "release" / "table-release.json", repo / "release" / "table-release.json")
            with self.assertRaisesRegex(table_release.ReleaseError, "missing rights"):
                table_release.load_release_metadata(
                    repo, "release/table-release.json", "0.1.0", "10.9", "a" * 40
                )

            # Private dependencies in allowlisted_docs must be refused.
            private_dep = json.loads((ROOT / "release" / "table-release.json").read_bytes())
            private_dep["rights"]["redistribution_authorized"] = True
            private_dep["rights"]["third_party_cleared"] = True
            private_dep["allowlisted_docs"] = ["private.rom"]
            (repo / "release" / "table-release.json").write_text(json.dumps(private_dep), encoding="utf-8")
            with self.assertRaisesRegex(table_release.ReleaseError, "unauthorized"):
                table_release.load_release_metadata(
                    repo, "release/table-release.json", "0.1.0", "10.9", "a" * 40
                )

            # Authorized generated dry-run metadata (manual_evidence empty for initial dry run).
            authorized = json.loads((ROOT / "release" / "table-release.json").read_bytes())
            authorized["rights"]["redistribution_authorized"] = True
            authorized["rights"]["third_party_cleared"] = True
            authorized["credits"] = [
                {"name": "Template Fixture", "role": "Author", "attribution": "Generated blank table"}
            ]
            authorized["known_limitations"] = [
                "Generated blank fixture only; no scripts executed and no gameplay tested."
            ]
            (repo / "release" / "table-release.json").write_text(
                json.dumps(authorized, indent=2) + "\n", encoding="utf-8"
            )
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "Authorized generated fixture"], check=True)
            subprocess.run(["git", "-C", str(repo), "push", "-q", "-u", "origin", "main"], check=True)
            commit_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

            # Build cleanly with pinned P1 engine.
            build_json = tmp / "build.json"
            build_md = tmp / "build.md"
            build_res = subprocess.run(
                [
                    str(engine_bin), "--table-review", "build",
                    "--project", str(repo),
                    "--vpxtool", str(vpxtool),
                    "--target", "10.9",
                    "--json", str(build_json),
                    "--markdown", str(build_md),
                ],
                capture_output=True, text=True, timeout=300,
            )
            self.assertEqual(build_res.returncode, 0, build_res.stderr)
            provenance_path = repo / "build" / "provenance.json"
            provenance = json.loads(provenance_path.read_bytes())
            evidence = provenance["evidence"]
            candidate_vpx = repo / evidence["output_path"]
            output_sha = evidence["output"]["sha256"]

            extracted_dir = tmp / "extracted-candidate"
            subprocess.run(
                [str(vpxtool), "extract", "-o", str(extracted_dir), str(candidate_vpx)],
                check=True, capture_output=True, timeout=120,
            )
            extracted_tree_sha = table_release.hash_extracted_tree(extracted_dir)

            loaded_meta, meta_sha, docs = table_release.load_release_metadata(
                repo, "release/table-release.json", "0.1.0", "10.9", commit_sha
            )
            compat_res = subprocess.run(
                [str(engine_bin), "--analyze-compatibility"],
                input=json.dumps({
                    "schema_version": 1,
                    "path": candidate_vpx.name,
                    "profiles": [{
                        "id": "windows-7328",
                        "player_build": 7328,
                        "platform": "windows",
                        "application_root": None,
                        "preferences_root": None,
                    }],
                    "detectors": [],
                    "limit": 40,
                }).encode("utf-8"),
                env={**os.environ, "VPX_TABLES_ROOT": str(candidate_vpx.parent)},
                capture_output=True, timeout=120,
            )
            self.assertIn(compat_res.returncode, {0, 3})
            compat_raw = json.loads(compat_res.stdout)
            prof = compat_raw["profiles"][0]

            # Mismatched approval must be refused.
            bad_approval = {
                "schema_version": 1,
                "release_version": "0.1.0",
                "commit_sha": commit_sha,
                "source_sha256": evidence["source"]["sha256"],
                "manifest_sha256": evidence["manifest_sha256"],
                "embedded_script_sha256": evidence["embedded_script_sha256"],
                "output_sha256": "f" * 64,
                "approved_by": "maintainer",
            }
            with self.assertRaisesRegex(table_release.ReleaseError, "changed rebuild hash"):
                table_release.evaluate_publication_approval(
                    "allow", json.dumps(bad_approval), True, "0.1.0", commit_sha,
                    evidence["source"]["sha256"], evidence["manifest_sha256"],
                    evidence["embedded_script_sha256"], output_sha, extracted_tree_sha,
                )

            # Policy deny blocks publication even with exact digest approval.
            exact_approval = {**bad_approval, "output_sha256": output_sha}
            with self.assertRaisesRegex(table_release.ReleaseError, "VPX_TABLE_RELEASE_POLICY"):
                table_release.evaluate_publication_approval(
                    "deny", json.dumps(exact_approval), True, "0.1.0", commit_sha,
                    evidence["source"]["sha256"], evidence["manifest_sha256"],
                    evidence["embedded_script_sha256"], output_sha, extracted_tree_sha,
                )

            dry_approval = table_release.evaluate_publication_approval(
                "deny", "", False, "0.1.0", commit_sha,
                evidence["source"]["sha256"], evidence["manifest_sha256"],
                evidence["embedded_script_sha256"], output_sha, extracted_tree_sha,
            )
            self.assertEqual(dry_approval["mode"], "dry_run")
            self.assertFalse(dry_approval["authorized"])

            manifest = {
                "schema_version": 1,
                "release_version": "0.1.0",
                "tag": "v0.1.0",
                "commit": {"sha": commit_sha, "default_branch": "main", "merged_on_default_branch": True},
                "project": {"name": evidence["project_name"], "version": "0.1.0", "target": "10.9", "path": "."},
                "inputs": {
                    "manifest_sha256": evidence["manifest_sha256"],
                    "source_sha256": evidence["source"]["sha256"],
                    "source_file_count": evidence["source"]["file_count"],
                    "source_total_bytes": evidence["source"]["total_bytes"],
                    "embedded_script_sha256": evidence["embedded_script_sha256"],
                    "release_metadata_sha256": meta_sha,
                },
                "output": {
                    "filename": candidate_vpx.name,
                    "sha256": output_sha,
                    "bytes": evidence["output"]["bytes"],
                    "extracted_tree_sha256": extracted_tree_sha,
                    "build_receipt_sha256": table_ci.file_digest(provenance_path),
                },
                "toolchain": {
                    "engine_repository": pins["engine"]["repository"],
                    "engine_revision": pins["engine"]["revision"],
                    "engine_sha256": engine_sha,
                    "vpxtool_version": pins["vpxtool"]["version"],
                    "vpxtool_revision": pins["vpxtool"]["revision"],
                    "vpxtool_sha256": pins["vpxtool"]["windows_x64_executable_sha256"],
                    "rust_toolchain": pins["engine"]["rust_toolchain"],
                },
                "rules": {"catalog_sha256": pins["catalog_sha256"], "ruleset": prof["scripts"]["ruleset"]},
                "effective_script": {
                    "profile": {"id": "windows-7328", "player_build": 7328, "platform": "windows"},
                    "embedded_sha256": prof["scripts"]["embedded"]["sha256"],
                    "selected_sha256": None,
                    "origin": None,
                    "search_policy_sha256": prof["scripts"]["search_policy_sha256"],
                    "inventory_sha256": prof["scripts"]["inventory_sha256"],
                    "coverage_complete": prof["scripts"]["coverage_complete"],
                },
                "credits": loaded_meta["credits"],
                "rights": loaded_meta["rights"],
                "dependencies": loaded_meta["dependencies"],
                "compatibility": {
                    "counts": {"new": 0, "existing": len(prof["snapshot"]["findings"]), "resolved": 0, "unassessed": 0},
                    "rules_catalog_sha256": pins["catalog_sha256"],
                    "checks_with_gaps": sum(1 for c in prof["snapshot"]["checks"] if c["status"] != "complete"),
                    "complete": compat_raw["complete"],
                },
                "manual_evidence": loaded_meta["manual_evidence"],
                "known_limitations": loaded_meta["known_limitations"],
                "approval": dry_approval,
                "packaged_files": [],
            }
            deployment_record = {
                "schema_version": 1,
                "commit_sha": commit_sha,
                "output_sha256": output_sha,
                "effective_script": manifest["effective_script"],
            }

            dist_dir = tmp / "dist"
            archive, checksum = table_release.package_and_verify_release(
                dist_dir,
                "example-table",
                candidate_vpx,
                provenance_path,
                {"schema_version": 1, "counts": manifest["compatibility"]["counts"]},
                deployment_record,
                manifest,
                docs,
                vpxtool,
            )
            self.assertTrue(archive.is_file() and checksum.is_file())

            # Inspect extracted package file list, checksums, player target, candidate digest, and build/deployment records.
            extracted_pkg = tmp / "verify-pkg"
            with zipfile.ZipFile(archive, "r") as zf:
                zf.extractall(extracted_pkg)
            expected_files = {
                "candidate.vpx",
                "compatibility.json",
                "deployment.json",
                "provenance.json",
                "release-manifest.json",
                "RELEASE_NOTES.md",
                "CREDITS.md",
                "DISTRIBUTION.md",
                "CHANGELOG.md",
                "PLAYTEST.md",
                "SHA256SUMS.txt",
            }
            self.assertEqual({p.name for p in extracted_pkg.iterdir() if p.is_file()}, expected_files)
            self.assertFalse((extracted_pkg / "private.rom").exists())
            self.assertFalse((extracted_pkg / "cabinet.nvram").exists())

            for line in (extracted_pkg / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines():
                h, fname = line.split("  ", 1)
                self.assertEqual(hashlib.sha256((extracted_pkg / fname).read_bytes()).hexdigest(), h)

            pkg_manifest = json.loads((extracted_pkg / "release-manifest.json").read_bytes())
            pkg_prov = json.loads((extracted_pkg / "provenance.json").read_bytes())
            pkg_deploy = json.loads((extracted_pkg / "deployment.json").read_bytes())
            self.assertEqual(pkg_manifest["project"]["target"], "10.9")
            self.assertEqual(pkg_manifest["effective_script"]["profile"]["player_build"], 7328)
            self.assertEqual(pkg_manifest["output"]["sha256"], output_sha)
            self.assertEqual(pkg_prov["schema_version"], 2)
            self.assertEqual(pkg_prov["producer"], "vpx-mcp")
            self.assertEqual(pkg_prov["evidence"]["output"]["sha256"], output_sha)
            self.assertEqual(pkg_deploy["output_sha256"], output_sha)
            self.assertEqual(pkg_deploy["commit_sha"], commit_sha)

            # Stale manual_evidence sign-off (wrong commit or wrong output digest) must be refused.
            stale_commit_meta = json.loads(json.dumps(authorized))
            stale_commit_meta["manual_evidence"] = [{
                "tester_role": "Secondary tester",
                "environment": "Windows desktop",
                "player_build": 7328,
                "platform": "windows",
                "reviewed_commit_sha": "b" * 40,
                "reviewed_output_sha256": output_sha,
                "reviewed_extracted_tree_sha256": extracted_tree_sha,
                "result": "pass",
                "notes": "Old commit",
            }]
            (repo / "release" / "table-release.json").write_text(json.dumps(stale_commit_meta), encoding="utf-8")
            with self.assertRaisesRegex(table_release.ReleaseError, "stale sign-off"):
                table_release.load_release_metadata(
                    repo, "release/table-release.json", "0.1.0", "10.9", commit_sha
                )

            stale_out_meta = json.loads(json.dumps(stale_commit_meta))
            stale_out_meta["manual_evidence"][0]["reviewed_commit_sha"] = commit_sha
            stale_out_meta["manual_evidence"][0]["reviewed_output_sha256"] = "e" * 64
            (repo / "release" / "table-release.json").write_text(json.dumps(stale_out_meta), encoding="utf-8")
            loaded_stale, _, _ = table_release.load_release_metadata(
                repo, "release/table-release.json", "0.1.0", "10.9", commit_sha
            )
            with self.assertRaisesRegex(table_release.ReleaseError, "stale sign-off"):
                table_release.verify_manual_signoff_against_artifact(
                    loaded_stale["manual_evidence"], output_sha, extracted_tree_sha, True, False
                )

            # Matching digest-bound manual_evidence sign-off passes.
            valid_signoff_meta = json.loads(json.dumps(stale_commit_meta))
            valid_signoff_meta["manual_evidence"][0]["reviewed_commit_sha"] = commit_sha
            valid_signoff_meta["manual_evidence"][0]["reviewed_output_sha256"] = output_sha
            (repo / "release" / "table-release.json").write_text(json.dumps(valid_signoff_meta), encoding="utf-8")
            loaded_valid, _, _ = table_release.load_release_metadata(
                repo, "release/table-release.json", "0.1.0", "10.9", commit_sha
            )
            table_release.verify_manual_signoff_against_artifact(
                loaded_valid["manual_evidence"], output_sha, extracted_tree_sha, True, False
            )

            # Restore dry-run metadata for packaging test.
            (repo / "release" / "table-release.json").write_text(
                json.dumps(authorized, indent=2) + "\n", encoding="utf-8"
            )

            # Duplicate version tag on origin must be refused.
            shutil.rmtree(repo / "build")
            subprocess.run(["git", "-C", str(repo), "tag", "v0.1.0", commit_sha], check=True)
            subprocess.run(["git", "-C", str(repo), "push", "-q", "origin", "refs/tags/v0.1.0"], check=True)
            with self.assertRaisesRegex(table_release.ReleaseError, "reused tag"):
                table_release.verify_merged_and_unused_tag(
                    repo, commit_sha, "main", "v0.1.0", event_name="workflow_dispatch", check_remote=True
                )


if __name__ == "__main__":
    unittest.main()
