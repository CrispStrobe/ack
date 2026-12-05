# Full EM unsigned conversion qualification

These files retain the output of [PR #182](https://github.com/CrispStrobe/ack/pull/182)
at `067f507a49c13923408a27f1c9775380668adae8`. The predecessor interpreter
was built from `366bc16c4472c4d3ace4157cd4f17b7e3fbccb66`. The
[qualification guide](../../../EM64-UNSIGNED-CONVERSIONS.md) gives the commands
for building the tools and reproducing the images.

| Report | Observations |
| --- | --- |
| [Linux x86-64](linux-x86_64.json.gz) | 234 checks passed. The candidate ran 168 linked images, and the predecessor ran the 66 valid images for direct comparison. |
| [Linux i386](linux-i386.json.gz) and [tool identities](i386-summary.json) | All 234 checks passed using static i386 tools under QEMU 10.0.13. Each of the 168 linked images matched x86-64 byte for byte. |
| [Node and Chromium](wasm-summary.json) · [full report](wasm-public.json.gz) · [runner manifest](wasm-manifest.json) | Each executed 56 EM22 and 56 EM44 images, rejected 56 EM24 images at admission and passed four runner controls. Chromium made zero external requests. |
| [Local combination with PR #181](combined-summary.json) | The two PR heads produced tree `7aa1b46465111034fe271bdcc112672f63a77bbb` in a clean test checkout. All 234 CUU checks and 264 unsigned arithmetic and shift checks passed there on x86-64. |

The digest of the 168 lines `name + " " + imageSha256 + "\n"` in native
fixture order is
`2d8b4ec78e17cc1767b04cc57b4278cfa6239e614cd3fdea40eba497065c4063`
on both host widths. The Wasm results cover the public worker adapter and its
reduced interpreter package built from this same checkout. The full release
archive has a separate qualification workflow.

The [Node predecessor replay](wasm-predecessor.json) runs the same 39 valid
EM22/EM44 images against both interpreter revisions. The predecessor returned
the illegal-instruction diagnostic and an `int.core` file on all 24 wide
cases. The candidate returned zero on all 24. All 15 narrow controls returned
zero on both. The [replay script](replay-predecessor.mjs) accepts the
predecessor package directory, candidate cases JSON, candidate public
qualification JSON and output filename as its four positional arguments.
