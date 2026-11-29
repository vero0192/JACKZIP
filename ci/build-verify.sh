#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out="${1:?Specify a NEW output directory}"
mkdir "$out"
out="$(cd "$out" && pwd)"
node scripts/build-production.mjs "$out/release-a"
node scripts/build-production.mjs "$out/release-b"
diff -qr "$out/release-a" "$out/release-b"
(cd "$out/release-a" && sha256sum -c RELEASE_SHA256SUMS.txt)
node --input-type=module - "$out/release-a/RELEASE_MANIFEST.json" <<'JS'
import assert from 'node:assert/strict';import fs from 'node:fs';const j=JSON.parse(fs.readFileSync(process.argv[2]));assert.equal(j.status,'UNCERTIFIED');assert.equal(j.runtime.length,44);assert.ok([18,19].includes(j.server.length));assert.ok(j.runtime.every(r=>!r.path.startsWith('server/')&&!r.path.includes('tests')));console.log('UNCERTIFIED artifact; runtime/server allowlist verified');
JS
JZ_TEST_RELEASE="$out/release-a" node --test tests-production/local.test.mjs tests-production/https.test.mjs
JZ_TEST_RELEASE="$out/release-a" node --test preview/private-preview.test.mjs
python3 ci/package-release.py "$out/release-a" "$out/uncertified-a.zip"
python3 ci/package-release.py "$out/release-b" "$out/uncertified-b.zip"
cmp "$out/uncertified-a.zip" "$out/uncertified-b.zip"
sha256sum "$out/uncertified-a.zip" > "$out/UNCERTIFIED_ARCHIVE_SHA256.txt"
