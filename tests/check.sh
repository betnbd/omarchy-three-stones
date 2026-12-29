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
# Only the reviewed wallpaper changes may differ from the packaged service.
# Compare the complete patch, including the removed lines and hunk positions.
delta=$(diff -u --suppress-blank-empty --label stock/Service.qml --label scene/Service.qml \
  "$stock/Service.qml" "$root/scene/Service.qml") || [[ $? -eq 1 ]] || fail 'Cannot read the stock lock.'
printf '%s\n' "$delta" | cmp -s - "$root/tests/wallpaper.diff" ||
  fail 'The service differs from the reviewed wallpaper patch. Use omarchy.lock until reviewed.'
for file in FingerprintModel.js poster.sh; do
  cmp -s "$root/scene/$file" "$stock/$file" ||
    fail "$file differs from the packaged lock or is missing. Use omarchy.lock until reviewed."
done
for asset in LockView.qml StoneGate.qml StonePalette.qml Arrival.qml stones.png passage.frag passage.frag.qsb; do
  [[ -s "$root/scene/$asset" ]] || fail "Missing scene/$asset."
done
[[ -r /etc/pam.d/omarchy-lock-password ]] || fail 'Omarchy password PAM configuration missing.'
bash "$root/tests/verify-shader.sh" --if-available
if [[ -x /usr/lib/qt6/bin/qsb ]]; then
  /usr/lib/qt6/bin/qsb --dump "$root/scene/passage.frag.qsb" >/dev/null ||
    fail 'Qt could not read the bundled shader.'
fi
printf 'Three Stones matches the installed service plus the reviewed wallpaper patch. No session state was changed.\n'
