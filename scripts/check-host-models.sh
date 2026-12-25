#!/bin/sh
# check-host-models.sh MODEL CC [--sanitize]: check the host tools with a
# compiler whose "long" and pointers have the sizes of MODEL (lp64, wasm32).
# The reports are .obj/*.json.
set -e
cd "$(dirname "$0")/.."
model=$1
cc=$2
shift 2

python3 scripts/test-ego-archive.py --model "$model" --cc "$cc" "$@"
python3 -B tests/archiver/positions.py --model "$model" --cc "$cc" "$@"
python3 scripts/test-host-symbols.py --model "$model" --cc "$cc" "$@"
python3 scripts/test-astrip.py --model "$model" --cc "$cc" "$@"
python3 scripts/test-asize.py --model "$model" --cc "$cc" "$@"
python3 scripts/test-host-images.py --model "$model" --cc "$cc" "$@"
python3 scripts/test-aslod.py --model "$model" --cc "$cc" "$@"
python3 scripts/test-aelflod.py --model "$model" --cc "$cc" "$@"
python3 scripts/test-aihexlod.py --model "$model" --cc "$cc" "$@"
python3 scripts/test-apelod.py --model "$model" --cc "$cc" "$@"
python3 scripts/test-host-linker.py --model "$model" --cc "$cc" "$@"
python3 scripts/test-host-widths.py --model "$model" --cc "$cc" "$@" --output .obj/host-widths.json
