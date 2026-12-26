# ACK archive compatibility decision (ARCH-185)

Keep the existing archive format for both `ARMAG` and `AALMAG`.
The assembler, linker and packaging tools depend on fixed offsets.
Changing the interpretation of the high date bit would silently turn
pre-1970 timestamps into future dates.

## What fits on disk

The two-byte magic precedes a sequence of 26-byte member headers and
payloads. Each member starts at an even offset. The table gives offsets
relative to the start of a header. The host layout of
[`struct ar_hdr`](../h/arch.h) can include padding and wider integers.

| Offset | Bytes | Meaning and compatibility limit |
| --- | ---: | --- |
| 0 | 14 | Basename prefix in bytes. Short names have zero padding. Full-width names have no terminator. |
| 14 | 4 | Signed seconds since the Unix epoch. The archiver clamps writes and update comparisons to −2³¹ through 2³¹−1. |
| 18, 19 | 1 each | User and group IDs. The listing treats the stored bytes as unsigned. Larger host IDs lose information. |
| 20 | 2 | Mode bits in little-endian order. |
| 22 | 4 | Signed payload length excluding padding. Valid sizes range from zero to 2³¹−1, subject to consumer and host limits. |

Both four-byte fields store the high word first and each 16-bit word
little-endian. The [symbol index](../h/ranlib.h) uses its own encoding
and holds member offsets. A longer header would move the payloads and
invalidate existing indexes and fixed-offset readers.

## Reader inventory

| Code | Dependency |
| --- | --- |
| [Object reader](../modules/src/object/rd_arhdr.c) and [writer](../modules/src/object/wr_arhdr.c) | Copy the fixed-width name and owner bytes and decode or encode the two signed fields. |
| [Archiver](../util/arch/archiver.c) | Reads both magics. Matches basename prefixes, displays IDs and dates, compares dates for `ru`, copies retained headers and rebuilds the symbol index. |
| [Link editor](../util/led/scan.c), [library search](../util/led/archive.c) and [overlay reader](../util/led/ovl.c) | Require the initial `__.SYMDEF` member for indexed lookup. Use member names for diagnostics and positions for symbol resolution. [Second-pass storage](../util/led/save.c) keeps decoded headers in memory. |
| [Symbol lister](../util/amisc/anm.c) | Copies the name into a terminated buffer, skips the index and seeks over each padded member. |
| [EGO](../util/ego/ic/ic_lib.c) | Has its own header decoder, including a literal 14-byte copy, signed date decoding and single-byte IDs. |
| [EM assembler](../util/ass/ass00.c) | Reads the name, skips eight metadata bytes and reads the size. Its compact EM payload needs at least two bytes. |
| [Combined assembler/linker](../mach/proto/as/comm4.c) | Recognizes `ARMAG` in the ASLD path, reads a fixed header and uses the name and size at fixed offsets. |
| [Wasm packaging](../scripts/build-wasm.py) | Accepts `AALMAG` and normalizes bytes 14–21. Reproducibility checks depend on unchanged names, offsets, index and payloads. |

## If wider fields become necessary

An opt-in version with a distinct magic could use signed 64-bit seconds,
wider IDs and length-prefixed names. Old readers would need to refuse it
cleanly. Reusing the existing magic or inserting a special member would
leave legacy readers free to misinterpret the following bytes. A new
format would also need explicit index widths and a conversion tool that
reports collisions and unrepresentable values before overwriting files.

Require old and new readers to agree on legacy bytes, including negative
dates and full-width names. Check rejection of the new magic by old
tools and exact round trips of post-2038 dates, large IDs and distinct
long names by new tools. Check symbol resolution and member selection
separately. Two indexed members can share one visible name, and a single
name lookup finds the first. Keep legacy output as the default until
every supported consumer has a migration path.

Run the existing-format checks with a staged archiver.

```sh
python3 tests/archiver/padding.py --aal .obj/staging/bin/aal
```

[Member-list tests](../tests/archiver/member-list.py) additionally link
both colliding objects and check the effect of splitting an append across
multiple invocations.
