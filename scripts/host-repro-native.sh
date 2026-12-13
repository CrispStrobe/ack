#!/usr/bin/env bash
# Replay each Linux reference even if a different language fails.
set -eu
if [ ! -s .obj/reference/host-repro/audit.json ]; then
  echo 'Expected the Linux audit in the reference artifact' >&2
  exit 1
fi
python3 -m zipfile -e .obj/reference/wasm/ack-wasm.zip .obj/package
status=0
for lang in c pascal modula2; do
  python3 scripts/test-host-repro.py --language "$lang" --native-ego --expect-host "$1" \
    --staging .obj/staging --package .obj/package --require-ci-reference \
    --reference ".obj/reference/host-repro/$lang" --output ".obj/host-repro/$lang" || status=1
done
if [ "$status" -ne 0 ]; then
  exit "$status"
fi
receipt=.obj/host-repro/audit.json
trap 'rm -f "$receipt.tmp"' EXIT
python3 scripts/check-host-replay.py .obj/host-repro --host "$1" --revision "$(git rev-parse HEAD)" \
  --reference .obj/reference/host-repro --package .obj/package --rerun > "$receipt.tmp"
mv "$receipt.tmp" "$receipt"
cat "$receipt"
