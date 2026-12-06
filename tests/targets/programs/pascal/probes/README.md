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
type, `Inc`/`Exit`, case-`else`, hex constants, case ranges). `em_pc` refuses
them; `runners.json` lists them under `refusals` so the expected outcome is a
refusal, not a pass or a silent skip.
