# JACKZIP — GitHub-first candidate / HOLD

**DROP THE MESS. JAX HUNTS THE ZIPs.** This consolidated, locally verified candidate is based on the pinned November 22 commit `2828410f3f776b868ebac3b6a1da0f58bab28506` and the full 006B source. It is NOT a production release. Do not publish the repository as Pages, mark the release manifest certified, enable production flags, or deploy the preview. No production credentials or configuration belong in the repository.

- Start with `docs/GITHUB_FIRST.md` for the branch and iPad/Codespaces workflow.
- `python3 ci/verify-source.py` verifies the immutable candidate source manifest.
- `bash ci/run-node.sh` runs original and supplemental Node regressions.
- `bash ci/build-verify.sh /absolute/new-output-directory` builds and verifies two matching UNCERTIFIED packages, production HTTPS fixtures and private preview tests. The output contains real original assets from your existing checkout; it is not deployed.
- `python3 ci/run-browser.py /absolute/new-evidence --suite offline` runs 291 established offline browser assertions. With `--suite native --release /absolute/uncertified-release`, the actual loopback HTTPS suite must pass; blocked is a failure of the gate.
- The dependency-review and dependency-certification workflows require separate reviewed branch pushes. See `docs/GITHUB_FIRST.md` and `server/production/README-LOCAL.md`.

Historical `BUILD_INFO.json`, `FILE_MANIFEST.txt`, `SHA256SUMS.txt`, `inventory.json`, deployment documents and reports describe older checkpoints. Current source integrity is `ci/source-inventory.json`. The generated `RELEASE_MANIFEST.json` and `RELEASE_SHA256SUMS.txt` verify the current build. The old `pack:repo` and `build:pages` commands exit with guidance to the local test build. GitHub Pages serves the earlier static app. This authenticated build requires a backend. The original SQLite implementation serves regression fixtures, and the production server remains fail-closed.
