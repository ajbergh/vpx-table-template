# Digest-bound tester sign-off

Every manual test sign-off applies **only** to the exact merged commit, candidate VPX SHA-256 (or proven extracted-tree equivalence), and deployment profile recorded below. Rebuilding or editing source invalidates prior sign-offs.

## Test record template

- **Tester role**: `<Desktop / Cabinet / VR / Secondary tester>`
- **Reviewed commit SHA (`main`)**: `<40-character lowercase SHA>`
- **Candidate VPX SHA-256**: `<64-character lowercase SHA-256>`
- **Extracted tree SHA-256**: `<64-character lowercase SHA-256>`
- **Deployment SHA-256** (if external sidecar roots apply): `<64-character lowercase SHA-256 or "embedded-only">`
- **Player build & platform**: `<e.g. 10.9 build 7328, windows>`
- **Result**: `<pass | partial | fail>`
- **Observations**:
  - Ball travel, flippers, bumpers, ramps, lighting, audio, and script behavior observed manually: `<details>`
- **Unresolved limitations / untested environments**:
  - `<e.g. VR and cabinet DOF not tested>`

Record structured sign-off entries in `release/table-release.json` under `manual_evidence` only after verifying checksums (`SHA256SUMS.txt`).
