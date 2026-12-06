# Pascal feature probes

Original fixtures copied from the private `pascal-basic-corpus` repository
(`probes/`), where they were written for this project; they carry no third
party licence. Each probe is `NAME.pas` with the expected standard output in
`NAME.expect` and, where the program reads input, `NAME.stdin`.

The probes were written without field widths, so their expected output is
compared token by token (runs of whitespace collapse), exactly as the corpus
harness compares them. The kit's own programs in `../` do specify widths and
are compared byte exactly.

Five probes use Turbo Pascal extensions that ISO 7185 does not have (string
type, `Inc`/`Exit`, case-`else`, hex constants, case ranges). Since PR #190
`em_pc` accepts four of them (`32`–`35` pass on em22 and em44; strict ISO is
`-s`); only the Turbo string type, `31_tp_string`, is still refused.
`runners.json` lists that one under `refusals` so its expected outcome is a
refusal, not a pass or a silent skip.
