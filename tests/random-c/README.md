# Reproduce a compiler mismatch

Use a Linux host with GCC, the selected ACK target and its QEMU runner.
For the AVR setup see [the board guide](../../plat/atmega328p/README.md).

```sh
python3 scripts/test-random-c.py --staging .obj/staging --platform linuxarm \
    --first 17 --count 1 --jobs 1 --output .obj/replay-17
```

Each failure in `report.json` includes a shell-quoted `replay` command.
Run it from the repository root to repeat just that generator, seed,
target, optimization level and flags. It writes under `replay/` in the
original output directory, preserving the first run. For manual replay,
add e.g. `--generator calls --levels 3` to the command above.

The default levels are 0 through 4. Use `--levels 2,3` for a narrower replay.
The report groups checks, failures and unusable references by generator and
target. Each failed program keeps its original source, compiler command and
artifacts. Output mismatches include the first differing byte, `expected.out`
and a separate `.actual` file per target and level.

The first mismatch in seed order gets up to 24 deletion attempts. Change the
budget with `--reduce-attempts` or set it to zero to skip reduction. A smaller
`reduced.c` is kept only if the reference output and the wrong ACK output
both survive. Review the candidate for undefined behavior and check it again
on the affected backend. Rerunning the same seed in the same directory
replaces its artifacts.

For a confirmed compiler error, add the smallest standalone input to the
relevant suite. For a cross-target C regression, add the source and exact
stdout to `mach/arm/tests/run.py` alongside `aliases`. Run the case with
`--only` on the affected platform before and after the fix. Record the seed,
flags, target and compiler revision in the change description.
