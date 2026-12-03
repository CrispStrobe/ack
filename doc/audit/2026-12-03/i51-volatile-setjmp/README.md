# i51 volatile setjmp execution evidence

Qualified repair source: `b215e92cc0cce317ff869a13d366da1a9bcb7e85`.
Original backend source: `86472a9116c6750db79524a144ba7e86c5a5f254`.
Runner source: `CrispStrobe/emu8051-stc` at
`df59238dbd557083b1270a1f8d615099431b722a`.

`qualification.json` records twenty original failures, twenty repaired
passes, forty nonvolatile-control passes and twenty identical control-image
pairs across five targets and four optimizer settings. `independent-audit.json`
checks exact failure/pass bytes and every archived image against its receipt;
all sixty original assertion failures are present. `hot-qualification.json`
records the three applicable existing larger-fixture passes. These are native
compiler / emulated application results, not physical hardware or hosted Wasm
qualification.

The comparison holds freshly built repair-source compiler stages and runtime
libraries constant and substitutes only the original backend. It verifies the
complete staging-file difference set before running. `before-backend.json`
records how that backend was rebuilt from the original source with the same
support libraries. `build-and-artifacts.json` records the successful clean
source identity and earlier environment/build-invocation failures.

`execution-artifacts.tar.xz` contains every retained test firmware image,
fixture source, both exact backend binaries, the exact runner binary and raw
comparison output. `artifact-inventory.json` gives the size and SHA-256 of
every member. `source-build-logs.tar.xz` preserves the initial frontend build,
the inode-exhausted platform build and the completed platform retry.

`qualify.py` is the runnable comparison harness used for the receipt. With a
fresh native staging tree built from the repair source, extract `before-be`
from the artifact archive into a new output directory, then run:

```sh
python3 qualify.py --repo /path/to/ack \
  --runner /path/to/emu8051-run --output /path/to/new-output
```

The retained host binaries are Linux x86-64 diagnostics. For a source rebuild,
recover the five `mach/i51/be` source files from the original commit and repeat
the recorded compile/link commands against the freshly built support libraries.
Build paths and debug information can change binary hashes; result and firmware
comparisons retain their own fresh identities. The harness refuses to replace
an existing before-stage directory.
