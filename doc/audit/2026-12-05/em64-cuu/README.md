# Full EM unsigned conversion qualification

These files retain the output of [PR #182](https://github.com/CrispStrobe/ack/pull/182)
at `067f507a49c13923408a27f1c9775380668adae8`. The predecessor interpreter
was built from `366bc16c4472c4d3ace4157cd4f17b7e3fbccb66`. The
[qualification guide](../../../EM64-UNSIGNED-CONVERSIONS.md) gives the commands
for building the tools and reproducing the images.

| Report | Observations |
| --- | --- |
| [Linux x86-64](linux-x86_64.json.gz) | 234 checks passed. The candidate ran 168 linked images, and the predecessor ran the 66 valid images for direct comparison. |
