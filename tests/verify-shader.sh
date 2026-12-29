#!/usr/bin/env bash
# Offline review of the exact shader loaded by StoneGate.qml.
set -euo pipefail
export LC_ALL=C
cd -- "$(dirname -- "$0")/.."

if (( $# > 1 )) || [[ $# == 1 && $1 != --if-available ]]; then
  echo 'Usage: bash tests/verify-shader.sh [--if-available]' >&2
  exit 2
fi

# Compare the full two-entry list so a missing checksum cannot silently pass.
sha256sum scene/passage.frag scene/passage.frag.qsb | diff -u tests/shader.sha256 -
echo 'Both shader SHA-256 checksums match.'

qsb=/usr/lib/qt6/bin/qsb
expected='qsb 6.12.1'
actual='not installed'
if [[ -x $qsb ]]; then
  actual=$("$qsb" --version)
fi
if [[ $actual != "$expected" ]]; then
  printf 'Rebuild requires %s. Found %s.\n' "$expected" "$actual" >&2
  if [[ ${1:-} == --if-available ]]; then
    echo 'Skipped the rebuild. Source-to-binary match is unverified.' >&2
    exit 0
  fi
  exit 1
fi

rebuilt=$(mktemp --suffix=.qsb)
trap 'rm -f -- "$rebuilt"' EXIT
"$qsb" --qt6 -o "$rebuilt" scene/passage.frag
if ! cmp -s -- "$rebuilt" scene/passage.frag.qsb; then
  echo 'The rebuilt shader differs from the bundled shader.' >&2
  sha256sum "$rebuilt" scene/passage.frag.qsb >&2
  exit 1
fi
printf '%s rebuilt scene/passage.frag.qsb byte for byte.\n' "$expected"
