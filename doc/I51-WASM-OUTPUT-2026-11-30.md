# Portable i51 register-allocator output — 30 November 2026

The first combined build containing PR #71 failed in Emscripten: its peephole
pass assigned a temporary `FILE *` to `stdout`, which the SDK declares const.
The original compiler diagnostic is retained in the audit directory.

The backend now sends assembly through a real variadic output function. Normal
emission uses `vfprintf`; procedure emission uses a checked, growing buffer for
the existing peephole pass. This removes stdout assignment and the dependency
on `open_memstream`, while preserving register allocation and peephole rules.
Sizing and formatting use separate `va_list` instances, checked lengths, and
explicit allocation/write failures.

The [component receipt](audit/2026-11-30/i51-wasm-output/index.json) records
**69 successful controls** against three actual implementations: the retained
PR #71 native backend, the rebuilt native backend, and the actual Emscripten
backend. Ten canonical C, Pascal, Modula-2, BASIC and Fortran fixtures plus a
512-call procedure are compiled at O0/O1 in default, no-peephole and legacy
modes. All emitted assembly is byte-identical. The large procedure exceeds
32 KiB and exercises buffer growth. Three malformed-EM controls require the
same normal nonzero exit and diagnostic bytes.

The commands, source files, stage hashes and support-archive hashes are preserved.
The component comparison uses native support archives from the 65415d8b build
and retained Wasm support archives from 86b67feb. This is a mixed-stage input
boundary, not a claim that the earlier failed package succeeded.
The final package must rebuild the stage and pass its complete matrix. CI also
runs `scripts/test-i51-output.py` against the extracted package.
