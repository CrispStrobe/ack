# Check Linux/i386 ELF permissions

Use an [installed or staged SDK](../../doc/WORKFLOWS.md) with the updated
[linux386 descriptor](../../plat/linux386/descr) and [aelflod](../../util/amisc/aelflod.1).
Set `ACKDIR` to its absolute path. From the checkout root, check the
converter and build the [probe](permissions.c).

```sh
python3 scripts/test-aelflod.py --aelflod "$ACKDIR/bin/aelflod"
mkdir -p .obj/linux386
(
    cd .obj/linux386
    "$ACKDIR/bin/ack" -mlinux386 -O1 -ansi -o probe ../../tests/linux386/permissions.c
)
```

The converter test checks the ELF bytes, including load offsets, flags,
alignment, symbol tables and a writable segment containing only BSS.
It also checks that the converter rejects input with too little space
for the headers or with DATA sharing a page with code.

## Check the live mappings

Run the probe on Linux with 32-bit x86 execution support and procfs
mounted. For a separate machine, copy `probe` and [check-maps.awk](check-maps.awk)
into one directory and run the second command there.

```sh
cp tests/linux386/check-maps.awk .obj/linux386/
(cd .obj/linux386 && ./probe >maps && awk -f check-maps.awk maps)
```

Expect `linux386 mappings passed`. The probe checks initialized data and
zero-filled memory across page boundaries. It prints `/proc/self/maps`,
delivers `SIGUSR1` to itself and checks that the handler returned. Always
check the probe's exit status before accepting the map. A signal failure
can occur after the last line of output.

The checker expects adjacent file-backed `r-xp` code and `rw-p` data,
anonymous `rw-p` BSS and an `rw-p` stack. Any mapping with both write
and execute permission fails. The old rc.3 executable should fail this
check even when the probe exits successfully.

## Replay in a virtual machine

Use a system emulator so the guest kernel loads the ELF file and reports
its own mappings. QEMU user mode is useful for checking program output.
Use the [Pascal/C replay](../pascal-c/README.md#release-sdk-replay) to
boot a Debian guest with the probe in the initial RAM disk. Mount procfs
with `mount -t proc proc /proc`, run `/probe` and record its status and
map lines separately. The host can run the awk check on those lines.

The [recorded runs](../../doc/audit/2026-12-27/linux386-elf.json) used
the same binaries on i386 and amd64. The i386 kernel lacked PAE and
could report permissions without enforcing execute-disable in hardware.
The amd64 kernel ran the programs in 32-bit compatibility mode with
execute-disable active. Stack addresses vary from run to run.
