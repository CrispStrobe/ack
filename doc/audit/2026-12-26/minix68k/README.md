# MINIX68K browser replay for v0.1.0-rc.3

The [replay script](replay.py) checks the published
[Wasm compiler ZIP](https://github.com/CrispStrobe/ack/releases/download/v0.1.0-rc.3/ack-v0.1.0-rc.3-wasm.zip)
against its release SHA-256. It uses the browser worker harness from
[the target matrix](../../../../scripts/test-wasm-targets.py) and the
[28 native reference images and outputs](../../2026-12-20/minix68k-rc3.json).
The native reference is pinned by file hash. The two compiler hosts and
the guest runner may run on separate machines.

## Results on 26 December 2026

Firefox 153.0 and WebKit 26.5 each compiled 28 images with Playwright
1.62.0 on macOS arm64. Every image matched both the reference hash and
the retained binary from the [packaged Linux replay](https://github.com/CrispStrobe/ack/actions/runs/50778677217).
Each browser used 28 workers with no external requests or page errors
on the completed run. The checker rejected missing, extra and single-byte
modified images and a changed archive digest for both bundles.

The [receipt](receipt.json) gives separate browser and guest report hashes.
Its 32 run records are shared because all fields, including instruction
counts, agreed across the two executions of each case. All 64 guest runs
passed. The Linux runner was built from the tagged sources on a private
Kaggle CPU worker. It has its own binary digest. The Wasm manifest records
a different runner build. This replay does not claim a reproduction of
the original release build environment.

The [first Firefox observation](firefox-initial-observation.json) records
a module load failure before any compiler worker started. On this Mac the
temporary directory under `/var` resolves under `/private/var`. The server
checked the resolved module path against the unresolved package directory
and rejected it. Resolving the package directory before starting the server
fixed the harness. The compiler ZIP and path containment check stayed
unchanged.

## Reproduction

From the repository root, select an existing Playwright installation
and set `ARCHIVE` to the downloaded ZIP. Use a fresh output directory for
each invocation. Each browser writes a raw compiler report, browser
observations and a bundle containing the exact emitted images.

```sh
audit=doc/audit/2026-12-26/minix68k
for host in firefox webkit; do
    python3 "$audit/replay.py" --timeout 120 --output ".obj/$host" \
        compile --archive "$ARCHIVE" --browser "$host"
done
```

On Linux, set `TAG_SOURCE` to a clean checkout of `v0.1.0-rc.3`.
Build the bounded native runner from the tagged graph with Ninja on
the executable search path.

```sh
(
    cd "$TAG_SOURCE" || exit 1
    mkdir -p .obj/minix-runner
    PYTHONPATH=scripts python3 - <<'PY'
from pathlib import Path
import runpy, subprocess, sys
source = runpy.run_path('scripts/check-minix68k-pilot.py')['GENERATE_RUNNER_GRAPH']
subprocess.run([sys.executable, '-c', source, str(Path('.obj/minix-runner').resolve())], check=True)
PY
    nice -n 10 ninja -j2 -f .obj/minix-runner/build.ninja plat/minix68k/emu/+emu
)
```

Run from the checkout containing this audit with both browser bundles
available. Each invocation checks all 28 image hashes before starting
the first guest. A mismatched image or missing result fails the run.

```sh
runner="$TAG_SOURCE/.obj/minix-runner/plat/minix68k/emu/+emu/emu"
for host in firefox webkit; do
    python3 "$audit/replay.py" --output ".obj/$host-guest" execute \
        --bundle ".obj/$host/bundle.json" --runner "$runner"
done
```

The runner checks exact stdout, empty stderr, host and guest exit status,
and an instruction budget of 10 million per execution. Algol 68 uses
`m68000-soft-float-v1`, a 16 KiB stack and heap reservation and load
addresses 0x10000 and 0x30000. The browser hosts compile the images.
The native runner executes them using the bounded MINIX application ABI.
