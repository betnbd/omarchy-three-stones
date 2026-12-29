#!/usr/bin/env bash
# Read-only preflight. Never ask the compositor to lock or unlock the session.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
stock="${OMARCHY_PATH:-/usr/share/omarchy}/shell/plugins/lock"
fail() { printf 'Three Stones: %s\n' "$*" >&2; exit 1; }
command -v omarchy >/dev/null || fail 'Omarchy is required.'
command -v jq >/dev/null || fail 'jq is required.'
omarchy plugin validate "$root"
jq -e '.id == "io.github.betnbd.three-stones" and .kinds == ["service"]
  and .entryPoints.service == "scene/ThreeStones.qml" and .keepLoaded
  and .omarchy.clonedFrom == "omarchy.lock"
  and .omarchy.capabilities == ["authentication"]' "$root/manifest.json" >/dev/null ||
  fail 'Unexpected service manifest.'
for file in Service.qml FingerprintModel.js poster.sh; do
  cmp -s "$root/scene/$file" "$stock/$file" ||
    fail "$file differs from the packaged lock or is missing. Use omarchy.lock until reviewed."
done
for asset in LockView.qml StoneGate.qml StonePalette.qml Arrival.qml stones.png passage.frag passage.frag.qsb; do
  [[ -s "$root/scene/$asset" ]] || fail "Missing scene/$asset."
done
[[ -r /etc/pam.d/omarchy-lock-password ]] || fail 'Omarchy password PAM configuration missing.'
if [[ -x /usr/lib/qt6/bin/qsb ]]; then
  /usr/lib/qt6/bin/qsb --dump "$root/scene/passage.frag.qsb" >/dev/null ||
    fail 'Qt could not read the bundled shader.'
fi
printf 'Three Stones files match the installed lock service. No session state was changed.\n'
