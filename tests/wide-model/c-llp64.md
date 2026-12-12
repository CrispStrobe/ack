# W4 LLP64: ACK C headers, pointer arithmetic and bounded execution

`c-llp64.c` tests ACK's real `<stddef.h>`, `<stdint.h>` and `<limits.h>` with
`int=4`, `long=4`, `long long=8`, pointer=8. It checks pointer typedef widths
and signedness, pointer difference width, and limits including `SIZE_MAX`,
`INTPTR_MAX` and `LLONG_MAX`. The test descriptor uses `-Vq8.8` for cemcom
and `_EM_LLSIZE=8` for ACK CPP; the stock driver does not infer one from
another. `long long` is disabled by default. LP64 and stock EM44 keep their
previous `pa_type` (`long` and `int` respectively); LLP64 selects signed
`long long` only when neither earlier type matches the pointer width. The
existing header branches already select the matching types and limits.

The decoded compact EM must say `mes 2,4,8`. A signed dynamic int/long index
is extended from 4 to 8 bytes with `cii` before `mli 8` and `ads 8`;
subtraction uses `ngi 8`. Positive and negative constant indices must push
`4294967300I8` and `-4294967300I8` respectively, not truncated offsets
with the same low word. Pointer difference uses `sbs 8`, `dvi 8` and
`ret 8`; the `intptr_t` casts also preserve 8-byte arguments and results.
Clang with `--target=x86_64-pc-windows-msvc -ffreestanding -fsyntax-only`
checks the same widths and signedness using builtin types, without an SDK.
It does not validate ACK's headers or emitted code.

## Local receipt

Base `ae45d5a66`, Apple Clang 17.0.0 on arm64 Darwin. Only the candidate
cemcom was rebuilt. The test's private stage overlay replaces that binary
and links to the rest of the read-only W3b stage. The artifact directory
printed by the probe contains `commands.log`, driver phase traces and EM.

```sh
stage=../ack-em44w-w3-preflight/.obj/w3b/staging
obj=.obj/c-llp64-build
cemcom=$obj/lang/cem/cemcom.ansi/+cemcom/cemcom

# RED before the compiler change: descriptor compile exits 1 with
# "pointer size incompatible with any integral size" even with -Vq8.8.
python3 tests/wide-model/c-llp64.py --staging "$stage"

mkdir -p "$obj/tmp"
UV_CACHE_DIR="$PWD/$obj/uv-cache" uv pip install --target "$obj/python" libconf==2.0.1
PYTHONPATH="$PWD/$obj/python" TMPDIR="$PWD/$obj/tmp" gmake OBJ="$obj" \
  PREFIX="$PWD/$obj/staging" LUA=lua NINJA='ninja -j4' AB_SANDBOX=no "$cemcom"

# GREEN; omitting -Vq8.8 still refuses the LLP64 model.
python3 tests/wide-model/c-llp64.py --staging "$stage" --cemcom "$cemcom"
# Replace the probe directory with the one printed by the GREEN run.
overlay=.obj/c-llp64/probe-7h1xr8l5/stage
python3 tests/wide-model/c-lp64.py --staging "$overlay" --workdir .obj/c-llp64/lp64-final
python3 tests/wide-model/run.py --staging "$overlay" --output .obj/c-llp64/em44-slice.json
python3 tests/wide-model/spec-check.py
```

GREEN passed with the Clang oracle. The LP64 gate got exits 44 (host and
both ACK LP64 routes) and 24 (stock 4/4); its mismatched driver/CPP control
was rejected. `narrow.k`, `manual.k` and `descr.k` were byte-identical to
those from the original staging compiler. The stock 4/4 exact-integer
slice passed its runtime oracle and default-long-long refusal; the spec
checker passed. Locally, single edits to decoded EM replacing the signed
extension, multiply width, either constant, pointer subtraction width or
return width all made the instruction checker fail.

## Remaining limits

The raw EM fixture is not linked or executed. The test descriptor is not a
Windows platform or a statement about the full Windows ABI. No runtime
library, native object output, Windows execution or formatted I/O is
qualified by this slice.

## Follow-up: `sizeof` and `offsetof`

At `f248dbb54` the extended fixture failed `sizeof(sizeof(int)) ==
sizeof(size_t)` and warned that `offsetof` converted a pointer through a
too-small `long`. Rebuild cemcom and run the same GREEN command above.
The fixture now checks both operand forms of `sizeof` and unsigned results.
It also compares the pointer-member offset against the Clang Windows oracle
and requires the ACK EM to return that constant as eight bytes, without a
pointer truncation diagnostic. Both wide front-end models match their
headers; narrow `sizeof` and `offsetof` retain their historical behavior.
These header and raw EM checks run without linking that fixture.

## Bounded execution witness

The same GREEN command also compiles `c-llp64-run.c` separately. It uses
`em_opt -m10` to drop unreachable return cleanup, checks that signed index
extension and the wide pointer return remain, and links with a test-only EM
entry via `em_ass --wide`. The entry passes a packed pointer and four-byte
`long` to ACK-compiled `indexed`, pointing into its initialized guest stack
above 4 GiB. Indices +1 and -1 select different words (silent exits 71 and
23). Clearing only the returned pointer's high word makes the guarded
load fail under `--wide-shared`; the default VM refuses the two valid wide
images outright. The entry is not ACK C startup or the Windows ABI.
