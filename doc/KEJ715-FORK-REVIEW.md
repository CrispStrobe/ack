# kej715/ack review

Reviewed [kej715/ack at 03b8233dc](https://github.com/kej715/ack/tree/03b8233dc439747f7a0f422ecb230ebe5b46296d), 52 commits after its shared ancestor `6aa3fef91`. This is a source review, not a reproduced COS build.

| Changes | Disposition |
| --- | --- |
| Cray codegen (`b1c73b768`, `9c362375d`, `3466a84ae`, `3ab52ee88`) and COS file modes, compression and dataset handling (`421ed288b`, `32f447c3c`, `adf863b41`) | Preserve for a separate Cray/COS port; the fixes operate on Cray instructions or COS services, not Darwin or Windows. |
| `ecvt` rounding carry (`03b8233dc`) | Cray-only converter. Keep the crossing-1.0 example as an IEEE formatter test idea, not a patch. Our converter uses the shared extended-format code. |
| `top` forward declarations (`537dcd4be`) | For functions referenced by the Cray table, absent from the existing targets. No fix to import today. |
| Shared `isatty.c` include move (`a64d3ba90`) and `flushbuf.c` rewrite (`d0cedb536`) | Do not import: the include supplies configuration before the termios guard in our tree, and the replacement write loop doesn't stop on zero progress. |
| Wide compact EM changes in the Cray port | Useful reference for EM 8/8, but not a substitute for our EM44W 4/8 gates. The fork's host `long` shifts are not a portable LLP64 implementation. |
| `strcasecmp`/`strncasecmp` (`237567739`, `d0cedb536`) | Useful missing APIs, not bug fixes. Implemented independently in our common libc and `osxarm64`, using unsigned bytes and ACK `tolower`, with declarations in `<strings.h>`. |

The fork retains the upstream ACK [Copyright](https://github.com/kej715/ack/blob/03b8233dc439747f7a0f422ecb230ebe5b46296d/Copyright), byte-for-byte unchanged since the shared ancestor. Its three-clause BSD terms permit source and binary redistribution with notices and no endorsement. Preserve our own notices as well and verify provenance of newly added components if porting the complete Cray BSP. [COS-Tools](https://github.com/kej715/COS-Tools/blob/main/LICENSE) has a separate Apache-2.0 license; neither that license nor ACK's covers a COS OS image or an emulator. No third-party source was copied for the case-comparison increment.
