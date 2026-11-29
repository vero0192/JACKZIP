#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export JACKZIP_BASELINE_DIR="$PWD"
npm test
node --test regression-tests/*.mjs
node --test server/tests/security.test.mjs integration-tests/access-client.test.mjs audit-tests/security-extra.test.mjs motion-tests/engine.test.mjs visual-tests/experience.test.mjs cert-tests/lifecycle.test.mjs
