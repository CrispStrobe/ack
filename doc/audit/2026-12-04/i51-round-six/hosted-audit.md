# Published i51 receipts and Modula-2 source paths

The Linux job at `6a41c1831e5ef7e131631cef1f0bfed50eb09b43` produced a
2,273,129-byte ZIP. Its downloaded SHA-256 matches the digest published by
GitHub, `5e450a9e8487ec3933bc60a929a1c9bd041eb8d6f5937e8c5e27931f4c7ca3de`.
The archive has 1,431 distinct members under the five board suite directories
and the RAM-boundary directory. All six contain a qualification report.
[Linux job](https://github.com/CrispStrobe/ack/actions/runs/47350831054/job/145102715843) · [Suite artifact](https://github.com/CrispStrobe/ack/actions/runs/47350831054/artifacts/15852766181)

All 425 suite classifications agree with the local run on this commit. There
were 402 passes, 21 expected capacity outcomes, and two configured skips.
The archive contains 407 firmware images, including five associated with
expected capacity outcomes. Every firmware file passed the per-case SHA-256
check and Intel HEX decoding. All 407 local/hosted pairs match on emulator
exit, stdout, and stderr. Of the five board startup contracts and the 45
driver/converter RAM-boundary cases, all passed. The archive contains all
45 expected linked objects and all 60 expected accepted driver/converter
outputs. In the 15 above-limit cases both tools refused the image.

## Why 27 firmware digests differ

Across the 407 local/hosted images, 380 were byte identical. The remaining 27
come from seven Modula-2 fixtures. The hosted and local commands pass different
absolute names for the same source. The hosted binary contains its command's
full source name as a NUL-terminated string in ROM. The Modula-2 frontend
assigns the input name to `FileName`. When it emits source location
information, `DoFilename` writes that name including its NUL terminator as
an EM ROM constant and emits a `FIL` operation referring to it. This
supports source location reporting. [Frontend input](https://github.com/CrispStrobe/ack/blob/6a41c1831e5ef7e131631cef1f0bfed50eb09b43/lang/m2/comp/main.c#L102) · [ROM string and FIL](https://github.com/CrispStrobe/ack/blob/6a41c1831e5ef7e131631cef1f0bfed50eb09b43/lang/m2/comp/walk.c#L157)

A second experiment used the Linux SDK from this same workflow. The downloaded
SDK ZIP digest and inner package checksums verified. For each of the 27
original pairs, the experiment held the SDK, source bytes, test support
object, include directory, working directory, output path and other command
arguments constant. It compiled and executed the program twice, varying
only the absolute source filename between the two recorded spellings. All
54 firmware SHA-256 digests reproduced their respective originals. All 54
executions also reproduced the original exit, UART stdout and stderr.
[SDK artifact](https://github.com/CrispStrobe/ack/actions/runs/47350831054/artifacts/15852300990)

`hosted-artifact-audit.json` records the member counts, classifications,
image comparisons, boundary checks and the byte offset of each embedded
hosted path. `modula-source-paths.json.gz` records both input paths, source
and support-object digests, expected and observed firmware digests and
execution observations. The path sensitivity applies to the measured
Modula-2 fixtures and options.
