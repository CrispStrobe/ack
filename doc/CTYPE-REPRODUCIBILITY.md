# Reproducible source records for generated ctype members

A native SDK build writes generated C under `.obj`. The native build used by
the Wasm packager writes it under `.obj/wasm/native`. The closing EM source
record (`ms_src`) kept the longer path in each of the twelve ctype wrappers
and the character table. This added 156 bytes to EM44 `libc.a`, even after
[archive header normalization](../scripts/build-wasm.py).

The [wrapper generator](../lang/cem/libcc.ansi/core/ctype/genfiles) and
[table template](../lang/cem/libcc.ansi/core/ctype/char.tab) now emit a
trailing `#line` pointing to the corresponding repository template. Keep its
number equal to the template line containing that directive. The last C
token precedes the marker, so preprocessing of expressions, `__FILE__` and
source locations in the body retain the original generated filename.
The compiler and archiver are unchanged.

After a POSIX build with the full EM interpreter, run

```sh
python3 scripts/test-ctype-reproducibility.py --staging .obj/staging
```

The [test](../scripts/test-ctype-reproducibility.py) compares all 13 rebuilt
members under both paths with each other and with staged `libc.a` on EM22,
EM24, EM44 and EMVM. It checks the final source record and linked image bytes.
On the three checked EM models it executes both images, calls all twelve
functions and checks the caller's `__FILE__`. EMVM is link-only in this test.
Use `--baseline` with an older SDK to check that each decoded member differs
only in its final source record.

In a local replay with the [native SDK](https://github.com/CrispStrobe/ack/commit/a596a18c8a483fdfc9b9d90c1961c4ab307bf09d)
and [Wasm package](https://github.com/CrispStrobe/ack/commit/3b5b821f78ff217cce0980e5e7879cd4d16c3951),
replacing just these 13 members per archive with `aal r` made all four pairs
equal after header normalization. Both EM44 archives then measured 92,244
bytes with SHA-256 `e32ed58d70c9992600a39be97a065ea2d9b77eba9c1c7f65b05a7229429e3f89`.
The replay used copies from different revisions and a single native compiler.
Full same-revision compiler comparisons are tracked in the
[host portability plan](HOST-PORTABILITY-PLAN.md).
