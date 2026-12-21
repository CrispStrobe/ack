! libem for the AVR (ATmega328P), EM22 model.
!
! Conventions of this backend (see mach/avr/mcg/table): the wide helpers take
! their two operands from the EM stack and leave their result there, so a
! caller pushes the right operand, then the left one, calls, and pops the
! result. At helper entry the operands are at SP+3 and SP+3+size. The return
! address must move up by one operand before returning, so the caller can
! pop the result from the former right operand slot.
!
! Registers a helper may clobber: r0, r1, r16-r27, Z (r30:r31) and the
! hardware stack.  It must leave the frame pointer (r28:r29) and the
! non-volatile long quad (r2-r5) alone.

.define __trap

.sect .text; .sect .rom; .sect .data; .sect .bss

.sect .text

! ============================================================ 16-bit

! unsigned divide: dividend r24:r25, divisor r22:r23
! result: quotient r18:r19, remainder r20:r21
.audiv2:
	clr r18
	clr r19
	clr r20
	clr r21
	ldi r26, 16
1:	lsl r24
	rol r25
	rol r20
	rol r21
	cp r20, r22
	cpc r21, r23
	brlo 2f
	sub r20, r22
	sbc r21, r23
	sec
	rjmp 3f
2:	clc
3:	rol r18
	rol r19
	dec r26
	brne 1b
	ret

! the two 16-bit operands: left -> r24:r25, right -> r22:r23
.aget2:
	in r30, 0x3d
	in r31, 0x3e
	adiw r30, 5		! Skip both return addresses and the free stack byte.
	ld r24, Z+
	ld r25, Z+
	ld r22, Z+
	ld r23, Z
	ret

! Replace the right operand with r18:r19 and move the return address up.
.aput2:
	in r30, 0x3d
	in r31, 0x3e
	ldd r26, Z+1
	ldd r27, Z+2
	std Z+3, r26
	std Z+4, r27
	std Z+5, r18
	std Z+6, r19
	adiw r30, 2
	in r0, 0x3f
	cli
	out 0x3e, r31
	out 0x3d, r30
	out 0x3f, r0
	ret

.aput2neg:
	com r19
	neg r18
	sbci r19, 0xff
	rjmp .aput2

.anegDividend2:
	com r25
	neg r24
	sbci r25, 0xff
	ret

.aneg2:
	com r23
	neg r22
	sbci r23, 0xff
	ret

.define .dvu2
.dvu2:
	rcall .aget2
	rcall .audiv2
	rjmp .aput2

.define .rmu2
.rmu2:
	rcall .aget2
	rcall .audiv2
	mov r18, r20
	mov r19, r21
	rjmp .aput2

! signed divide
.define .dvi2
.dvi2:
	rcall .aget2
	clr r0			! bit 0 of r0: the sign of the result
	sbrs r25, 7
	rjmp 1f
	rcall .anegDividend2	! dividend = -dividend
	inc r0
1:	sbrc r23, 7
	rjmp 2f
	rjmp 3f
2:	rcall .aneg2		! divisor = -divisor
	inc r0
3:	rcall .audiv2
	sbrc r0, 0
	rjmp .aput2neg
	rjmp .aput2

! signed modulo: the sign follows the dividend
.define .rmi2
.rmi2:
	rcall .aget2
	clr r0
	sbrs r25, 7
	rjmp 1f
	rcall .anegDividend2
	inc r0
1:	sbrc r23, 7
	rcall .aneg2
	rcall .audiv2
	mov r18, r20
	mov r19, r21
	sbrc r0, 0
	rjmp .aput2neg
	rjmp .aput2

! ============================================================ 16-bit shifts

.asl2core:
	tst r26
	breq 2f
1:	lsl r18
	rol r19
	dec r26
	brne 1b
2:	ret

.lsr2core:
	tst r26
	breq 2f
1:	lsr r19
	ror r18
	dec r26
	brne 1b
2:	ret

.asr2core:
	tst r26
	breq 2f
1:	asr r19
	ror r18
	dec r26
	brne 1b
2:	ret

! value -> r18:r19, count -> r26
.aget2s:
	in r30, 0x3d
	in r31, 0x3e
	adiw r30, 5		! Skip both return addresses and the free stack byte.
	ld r18, Z+
	ld r19, Z+
	ld r26, Z
	ret

.define .asl2
.asl2:
	rcall .aget2s
	rcall .asl2core
	rjmp .aput2

.define .lsr2
.lsr2:
	rcall .aget2s
	rcall .lsr2core
	rjmp .aput2

.define .asr2
.asr2:
	rcall .aget2s
	rcall .asr2core
	rjmp .aput2

! ============================================================ 32-bit

! left -> r16-r19, right -> r20-r23
.aget4:
	in r30, 0x3d
	in r31, 0x3e
	adiw r30, 5		! Skip both return addresses and the free stack byte.
	ld r16, Z+
	ld r17, Z+
	ld r18, Z+
	ld r19, Z+
	ld r20, Z+
	ld r21, Z+
	ld r22, Z+
	ld r23, Z
	ret

! Replace the right operand with r16-r19 and move the return address up.
.aput4:
	in r30, 0x3d
	in r31, 0x3e
	ldd r26, Z+1
	ldd r27, Z+2
	std Z+5, r26
	std Z+6, r27
	std Z+7, r16
	std Z+8, r17
	std Z+9, r18
	std Z+10, r19
	adiw r30, 4
	in r0, 0x3f
	cli
	out 0x3e, r31
	out 0x3d, r30
	out 0x3f, r0
	ret

! 32-bit add/sub/and/or/eor helpers for the long arithmetic patterns.
! Operands: left -> r16-r19, right -> r20-r23; result stays in r16-r19.
.define .add4
.add4:
	rcall .aget4
	add r16, r20
	adc r17, r21
	adc r18, r22
	adc r19, r23
	rjmp .aput4

.define .sub4
.sub4:
	rcall .aget4
	sub r16, r20
	sbc r17, r21
	sbc r18, r22
	sbc r19, r23
	rjmp .aput4

.define .and4
.and4:
	rcall .aget4
	and r16, r20
	and r17, r21
	and r18, r22
	and r19, r23
	rjmp .aput4

.define .or4
.or4:
	rcall .aget4
	or r16, r20
	or r17, r21
	or r18, r22
	or r19, r23
	rjmp .aput4

.define .eor4
.eor4:
	rcall .aget4
	eor r16, r20
	eor r17, r21
	eor r18, r22
	eor r19, r23
	rjmp .aput4

! 32x32 -> 32 multiply, low half.  The accumulator is r20-r23, the multiplicand
! shifts left in r16-r19 and the multiplier shifts right in r24-r27; the loop
! ends when the multiplier is zero (no immediate is needed for a counter).
.define .mu4
.mu4:
	rcall .aget4
	movw r24, r20
	movw r26, r22
	clr r20
	clr r21
	clr r22
	clr r23
1:	mov r0, r24
	or r0, r25
	or r0, r26
	or r0, r27
	breq 3f
	sbrs r24, 0
	rjmp 2f
	add r20, r16
	adc r21, r17
	adc r22, r18
	adc r23, r19
2:	lsl r16
	rol r17
	rol r18
	rol r19
	lsr r27
	ror r26
	ror r25
	ror r24
	rjmp 1b
3:	movw r16, r20
	movw r18, r22
	rjmp .aput4

! Unsigned restoring division. r16-r19 starts with the dividend and
! becomes the quotient as one bit is consumed and written each round.
! r20-r23 holds the divisor, r24-r27 the remainder. The processed prefix
! is at most 32 bits, so shifting it into the remainder cannot overflow.
! As with .audiv2, division by zero sets every quotient bit and leaves the
! dividend in the remainder.
.audiv4:
	clr r24
	clr r25
	clr r26
	clr r27
	ldi r30, 32
1:
	lsl r16
	rol r17
	rol r18
	rol r19
	rol r24
	rol r25
	rol r26
	rol r27
	cp r24, r20
	cpc r25, r21
	cpc r26, r22
	cpc r27, r23
	brlo 2f
	sub r24, r20
	sbc r25, r21
	sbc r26, r22
	sbc r27, r23
	ori r16, 1
2:
	dec r30
	brne 1b
	ret

.anegDividend4:
	com r19
	com r18
	com r17
	neg r16
	sbci r17, 0xff
	sbci r18, 0xff
	sbci r19, 0xff
	ret

! Convert both operands to unsigned magnitudes. r0 records the quotient
! sign in bit 0 and the dividend (remainder) sign in bit 1.
.aabs4:
	clr r0
	sbrs r19, 7
	rjmp 1f
	rcall .anegDividend4
	ldi r24, 3
	mov r0, r24
1:
	sbrs r23, 7
	ret
	com r23
	com r22
	com r21
	neg r20
	sbci r21, 0xff
	sbci r22, 0xff
	sbci r23, 0xff
	ldi r24, 1
	eor r0, r24
	ret

.define .dvu4
.dvu4:
	rcall .aget4
	rcall .audiv4
	rjmp .aput4

.define .rmu4
.rmu4:
	rcall .aget4
	rcall .audiv4
	movw r16, r24
	movw r18, r26
	rjmp .aput4

.define .dvi4
.dvi4:
	rcall .aget4
	rcall .aabs4
	rcall .audiv4
	sbrc r0, 0
	rcall .anegDividend4
	rjmp .aput4

.define .rmi4
.rmi4:
	rcall .aget4
	rcall .aabs4
	rcall .audiv4
	movw r16, r24
	movw r18, r26
	sbrc r0, 1
	rcall .anegDividend4
	rjmp .aput4

! 32-bit shifts: value -> r16-r19, count -> r0
.aget4s:
	in r30, 0x3d
	in r31, 0x3e
	adiw r30, 5		! Skip both return addresses and the free stack byte.
	ld r16, Z+
	ld r17, Z+
	ld r18, Z+
	ld r19, Z+
	ld r0, Z
	ret

.asl4core:
	tst r0
	breq 2f
1:	lsl r16
	rol r17
	rol r18
	rol r19
	dec r0
	brne 1b
2:	ret

.lsr4core:
	tst r0
	breq 2f
1:	lsr r19
	ror r18
	ror r17
	ror r16
	dec r0
	brne 1b
2:	ret

.asr4core:
	tst r0
	breq 2f
1:	asr r19
	ror r18
	ror r17
	ror r16
	dec r0
	brne 1b
2:	ret

.define .asl4
.asl4:
	rcall .aget4s
	rcall .asl4core
	rjmp .aput4

.define .lsr4
.lsr4:
	rcall .aget4s
	rcall .lsr4core
	rjmp .aput4

.define .asr4
.asr4:
	rcall .aget4s
	rcall .asr4core
	rjmp .aput4

! ============================================================ block move

! .bls4: EM block move (the blm/bls instructions).  Operands on the EM
! stack, with the length on top: length at SP+3, destination at SP+5,
! source at SP+7.  Copies len bytes forward (the buffers do not overlap),
! then drops all three words by moving the return address up six bytes.
.define .bls4
.bls4:
	in r30, 0x3d
	in r31, 0x3e		! Z = hardware stack pointer
	ldd r24, Z+3
	ldd r25, Z+4		! length in bytes
	ldd r26, Z+5
	ldd r27, Z+6		! X = destination
	ldd r16, Z+7
	ldd r17, Z+8		! source
	movw r30, r16		! Z = source
	mov r0, r24
	or r0, r25
	breq 2f
1:
	ld r0, Z+
	st X+, r0
	sbiw r24, 1
	brne 1b
2:
	in r30, 0x3d
	in r31, 0x3e
	ldd r16, Z+1
	ldd r17, Z+2		! return address
	std Z+7, r16
	std Z+8, r17
	adiw r30, 6		! pop length, destination and source
	in r0, 0x3f
	cli
	out 0x3e, r31
	out 0x3d, r30
	out 0x3f, r0
	ret

! ============================================================ divergences

! .trp: the trap handler.  The trap number is the EM stack top (see
! treebuilder: helper_function_with_arg(".trp", ...)); the platform's libsys
! decides what to do with it.
.define .trp
.trp:
	in r30, 0x3d
	in r31, 0x3e
	ldd r24, Z+3
	ldd r25, Z+4
	jmp __trap

! .trap_ecase: falling out of a switch statement with no default.
.define .trap_ecase
.trap_ecase:
	ldi r24, 9
	ldi r25, 0
	jmp __trap

! The EM set helpers (.and, .ior, .xor, .com, .cms) are not implemented:
! they only arise from Pascal and Modula-2 set operations, and the first
! version of this platform does not support them (NOTES-AVR.md, M3).

! vim: set sw=4 ts=4 expandtab :
