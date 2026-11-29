#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out="${1:?new evidence directory required}"
mkdir "$out"; out="$(cd "$out" && pwd)"
work="$(mktemp -d)"; trap 'rm -rf -- "$work"' EXIT
mkdir "$work/home"; cp server/production/package.json "$work/package.json"
(cd "$work" && env -i PATH="$PATH" HOME="$work/home" npm_config_registry=https://registry.npmjs.org/ npm_config_userconfig=/dev/null npm install --package-lock-only --ignore-scripts --no-fund --no-audit)
cp "$work/package.json" "$work/package-lock.json" "$out/"
(cd "$out" && sha256sum package-lock.json > LOCK_SHA256.txt)
printf '%s\n' 'PROPOSAL ONLY. No dependency lifecycle scripts executed. Review all resolved packages, advisories and scripts before approval.' > "$out/STATUS.txt"
