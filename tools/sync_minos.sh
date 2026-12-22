#!/usr/bin/env bash
# Pin a copy of minos (https://github.com/rj2910/minos), the typed-contracts repo, into Daedalus.
#
#   tools/sync_minos.sh v0.1.0     copy minos at that tag into spec/ and portal/src/data/minos/
#   tools/sync_minos.sh --check    fail if the committed copy differs from the tag in spec/MINOS_VERSION
#
# Copied: spec/*.schema.json, spec/motor_limits.json, spec/validate.py, spec/sim2real.py -> spec/
#         types/*.d.ts                                         -> portal/src/data/minos/
# spec/examples/, actuators/ and imports/ stay Daedalus's own. Edit the copied files in minos, never here.
set -euo pipefail

REPO_URL="${MINOS_URL:-https://github.com/rj2910/minos}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SPEC_FILES=(robot-spec.schema.json actuator.schema.json corrections.schema.json sim2real.schema.json motor_limits.json validate.py sim2real.py)
TYPES_DIR="portal/src/data/minos"

check=0
if [[ "${1:-}" == "--check" ]]; then
  check=1
  tag="$(sed -n 's/^tag: *//p' "$ROOT/spec/MINOS_VERSION")"
elif [[ -n "${1:-}" ]]; then
  tag="$1"
else
  echo "usage: $0 <minos tag> | --check" >&2
  exit 2
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
git -c advice.detachedHead=false clone -q --depth 1 --branch "$tag" "$REPO_URL" "$tmp/minos" 2>/dev/null \
  || { echo "could not clone $REPO_URL at $tag" >&2; exit 1; }
commit="$(git -C "$tmp/minos" rev-parse HEAD)"

if (( check )); then
  pinned="$(sed -n 's/^commit: *//p' "$ROOT/spec/MINOS_VERSION")"
  status=0
  if [[ "$pinned" != "$commit" ]]; then
    echo "spec/MINOS_VERSION says $tag is $pinned, but minos has $tag at $commit" >&2
    status=1
  fi
  for f in "${SPEC_FILES[@]}"; do
    cmp -s "$tmp/minos/spec/$f" "$ROOT/spec/$f" || { echo "spec/$f differs from minos $tag: edit it in minos" >&2; status=1; }
  done
  for f in "$tmp/minos/types/"*.d.ts; do
    b="$(basename "$f")"
    cmp -s "$f" "$ROOT/$TYPES_DIR/$b" || { echo "$TYPES_DIR/$b differs from minos $tag" >&2; status=1; }
  done
  for f in "$ROOT/$TYPES_DIR/"*.d.ts; do
    [[ -e "$tmp/minos/types/$(basename "$f")" ]] || { echo "$TYPES_DIR/$(basename "$f") is not in minos $tag" >&2; status=1; }
  done
  (( status == 0 )) && echo "pinned copy matches minos $tag ($commit)"
  exit $status
fi

for f in "${SPEC_FILES[@]}"; do
  cp "$tmp/minos/spec/$f" "$ROOT/spec/$f"
done
mkdir -p "$ROOT/$TYPES_DIR"
rm -f "$ROOT/$TYPES_DIR/"*.d.ts
cp "$tmp/minos/types/"*.d.ts "$ROOT/$TYPES_DIR/"
cat > "$ROOT/spec/MINOS_VERSION" <<EOF
# These files are a pinned copy of minos (typed contracts); edit them there, then run tools/sync_minos.sh <tag>.
# spec/{robot-spec,actuator,corrections,sim2real}.schema.json, spec/motor_limits.json, spec/validate.py, spec/sim2real.py, $TYPES_DIR/*.d.ts
repo: $REPO_URL
tag: $tag
commit: $commit
EOF
echo "pinned minos $tag ($commit)"
