# Credits, distribution, and rollback

## Rights and credits

Before accepting or distributing a table, confirm that the contributor can provide the source and that every embedded or referenced asset may be redistributed in the intended form. Record the table author, asset authors and sources, license or written permission, required attribution, and restrictions in a maintained credits file. Do not infer permission from public availability, prior inclusion, or the table author's permission.

Do not commit or distribute ROMs, private settings, credentials, personal data, or assets with unknown rights. Git LFS stores content; it does not grant permission to use or redistribute that content. Document LFS patterns, storage ownership, retention and hydration instructions before enabling them.

## Candidate and release policy

The reusable workflow uploads sanitized review reports. Candidate upload is denied by default and requires explicit authorization through repository policy outside pull-request-controlled files. A permitted candidate is a short-lived review artifact, not a public release or proof of gameplay. Verify its checksums and rights, and record independent manual test results against the exact candidate digest.

Publishing requires a separate maintainer decision after reviewing the merged revision, license and credits, included dependencies, known issues, compatibility evidence and candidate digest. Routine CI does not launch tables, certify gameplay, or publish releases.

## Rollback

For each approved release, retain the previous known-good package, its source revision and checksums, and the release notes needed to identify it. If a release is withdrawn or regresses:

1. Stop further distribution and identify the affected revision and package digest.
2. Restore the previously approved package and point users to its recorded checksum; do not overwrite source history or replace files silently.
3. Notify affected users with the reason, known impact and recovery steps.
4. Fix the issue through a reviewed source change, rebuild from clean inputs, and repeat permission and manual-test checks before distributing a replacement.

If the prior package or its rights cannot be verified, do not redistribute it; escalate to the maintainers and provide a safe notice instead.
