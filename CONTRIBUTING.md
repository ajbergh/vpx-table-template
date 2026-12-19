# Contributing

1. Clone or fork, create a short branch from current main and record the base commit. In GitHub Desktop use Current Branch → New Branch.
2. Follow the [build guide](README.md). Keep working VPX copies outside the checkout. Change a single subsystem at a time.
3. Review the changed files. For VPX Editor work, extract the saved copy into separate staging and compare against the precise original. Do not bulk-replace the source. MCP review currently previews changes. Escalate unexplained differences.
4. Build in a clean checkout. Run the receipt check. Record the tool version, candidate hash and checks performed. Never commit build outputs, ROMs, private settings, or unauthorized assets.
5. Push the branch, open a PR, identify asset permissions and request relevant specialist review. Rebuild after conflict resolution. Report runtime tests separately with the exact build digest. Never run untrusted scripts on a cabinet.

Maintainers should protect main, review workflow changes, choose a license and define release permissions before distribution. CI has no release credentials. The local receipt checks drift and cannot authenticate an untrusted PR. Review helpers before running them. Use trusted, clean builds for final decisions.
