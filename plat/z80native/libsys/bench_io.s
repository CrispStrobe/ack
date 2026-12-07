#
! Port 0 access for the Z80 bench. See <z80bench.h>.

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .bss
.define .latch
.comm .latch, 1

.sect .text

! void bench_out(unsigned char value): value at sp+2.
.define _bench_out
_bench_out:
	ld hl, 2
	add hl, sp
	ld a, (hl)
	ld (.latch), a
	out 0, a
	ret

! unsigned char bench_in(void): result in de.
.define _bench_in
_bench_in:
	in a, 0
	ld e, a
	ld d, 0
	ret

! unsigned char bench_latch(void)
.define _bench_latch
_bench_latch:
	ld a, (.latch)
	ld e, a
	ld d, 0
	ret

.define _bench_halt
_bench_halt:
	di
1:
	halt
	jp 1b
