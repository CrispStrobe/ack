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
	lxi h, 2
	dad sp
	mov a, m
	sta .latch
	out 0
	ret

! unsigned char bench_in(void): result in de.
.define _bench_in
_bench_in:
	in 0
	mov e, a
	mvi d, 0
	ret

! unsigned char bench_latch(void)
.define _bench_latch
_bench_latch:
	lda .latch
	mov e, a
	mvi d, 0
	ret

.define _bench_halt
_bench_halt:
	di
1:
	hlt
	jmp 1b
