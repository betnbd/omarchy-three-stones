#!/usr/bin/env bash
# Offline change detection and static preview checks. Never load the plugin.
set -euo pipefail
export LC_ALL=C
cd -- "$(dirname -- "$0")/.."
fail() { printf 'Three Stones: %s\n' "$*" >&2; exit 1; }

# Recompute the entire list to catch additions and omissions. Review changes
# before refreshing tests/scene.sha256. A digest in this repo cannot prove origin.
unset GLOBIGNORE
shopt -s dotglob nullglob
[[ -d scene && ! -L scene ]] || fail 'Expected a regular scene directory.'
files=(scene/*)
(( ${#files[@]} > 0 )) || fail 'Empty scene directory.'
for file in "${files[@]}"; do
  [[ -f $file && ! -L $file && -s $file ]] || fail "Invalid scene file: $file"
done
sha256sum "${files[@]}" | diff -u tests/scene.sha256 - ||
  fail 'The scene differs from the reviewed file list. Review the changes before enabling.'

# Pin the safety invariants independently of the release hashes so a digest
# refresh alone cannot remove the preview warning or enable credential entry.
require_lines() {
  local section=$1 line
  shift
  for line; do
    grep -Fxq -- "$line" <<< "$section" || fail "Missing preview safeguard: $line"
  done
}
require_lines "$(sed -n '/^    id: previewWindow$/,/^  }$/p' scene/Service.qml)" \
  '      inputEnabled: false' '      passwordText: ""' '      onClicked: root.previewVisible = false'
require_lines "$(<scene/LockView.qml)" \
  '    preview = !inputEnabled' '      visible: root.preview' \
  '      text: qsTr("PREVIEW · SESSION UNLOCKED\nClick to dismiss")' \
  '      visible: root.inputEnabled' \
  '        enabled: root.inputEnabled && !root.authenticatingPassword' \
  '      visible: root.inputEnabled && root.fingerprintConfigured && root.fingerprintUnavailable'
require_lines "$(sed -n '/^  Connections {$/,/^  }$/p' scene/ThreeStones.qml)" \
  '    target: service' \
  '    function onSessionLockedChanged() {' \
  '      if (service.sessionLocked) service.previewVisible = false' \
  '    function onPreviewVisibleChanged() {' \
  '      if (service.previewVisible && service.sessionLocked) service.previewVisible = false'
require_lines "$(sed -n '/^    PanelWindow {$/,/^    }$/p' scene/ThreeStones.qml)" \
  '      WlrLayershell.keyboardFocus: WlrKeyboardFocus.None' '      mask: Region {}'
if grep -qi password scene/{ThreeStones,Arrival,StoneGate,StonePalette}.qml; then
  fail 'Review unexpected password references in the presentation layer.'
fi
echo 'Scene checksums and static preview checks passed.'
