! libem for the AVR (ATmega328P), EM22 model.
!
! The code generator (mach/avr/mcg) calls these with the operands in registers:
!
!	16-bit		left r24:r25, right r22:r23 (a shift count in r22),
!			result r24:r25
!	32-bit		left r16-r19, right r20-r23 (a shift count in r20),
!			result r16-r19
!
! .bls4 alone takes its operands from the EM stack and removes them.
!
! A helper may change r0, r1, r16-r27 and Z.  It must leave the frame pointer
! (r28:r29) and r2-r15 alone.  A return address goes back by push, not by moving
! the stack pointer, so no helper but .enter and .leave turns interrupts off.
!
! The file assembles as a whole.  For libem.a the build cuts it at the lines
! that start with "! member", so that a program gets only the helpers that it
! calls; a label used from another member needs a .define.

! member divu2 ==================================== 16-bit division
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

! Unsigned divide r24:r25 by r22:r23: quotient r24:r25, remainder r26:r27.
! The quotient bits enter inverted, because brlo leaves the carry set when the
! divisor does not fit.  Division by zero gives 0xffff, remainder the dividend.
.define .dvu2
.dvu2:
	sub r26, r26		! also clears the carry
	sub r27, r27
	ldi r30, 17
	rjmp 2f
1:	rol r26
	rol r27
	cp r26, r22
	cpc r27, r23
	brlo 2f
	sub r26, r22
	sbc r27, r23
2:	rol r24
	rol r25
	dec r30
	brne 1b
	com r24
	com r25
	ret

! member rmu2
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

.define .rmu2
.rmu2:
	call .dvu2
	movw r24, r26
	ret

! member dvi2
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

! Signed divide: quotient r24:r25, remainder r26:r27 with the dividend's sign.
.define .dvi2
.dvi2:
	mov r1, r25		! sign of the remainder
	mov r0, r25
	eor r0, r23		! sign of the quotient
	sbrc r25, 7
	rcall .aneg2
	sbrs r23, 7
	rjmp 1f
	com r23
	neg r22
	sbci r23, 0xff
1:	call .dvu2
	sbrs r1, 7
	rjmp 2f
	com r27
	neg r26
	sbci r27, 0xff
2:	sbrs r0, 7
	ret
.aneg2:
	com r25
	neg r24
	sbci r25, 0xff
	ret

! member rmi2
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

.define .rmi2
.rmi2:
	call .dvi2
	movw r24, r26
	ret

! member asl2 ======================================= 16-bit shifts
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

.define .asl2
.asl2:
	rjmp 2f
1:	lsl r24
	rol r25
2:	subi r22, 1
	brsh 1b
	ret

! member lsr2
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

.define .lsr2
.lsr2:
	rjmp 2f
1:	lsr r25
	ror r24
2:	subi r22, 1
	brsh 1b
	ret

! member asr2
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

.define .asr2
.asr2:
	rjmp 2f
1:	asr r25
	ror r24
2:	subi r22, 1
	brsh 1b
	ret

! member mu4 ================================ 32-bit multiplication
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

! The low 32 bits of the product, summed in r24-r27.
.define .mu4
.mu4:
	mul r16, r20
	movw r24, r0
	mul r17, r21
	movw r26, r0
	mul r16, r22
	add r26, r0
	adc r27, r1
	mul r18, r20
	add r26, r0
	adc r27, r1
	mul r16, r23
	add r27, r0
	mul r19, r20
	add r27, r0
	mul r17, r22
	add r27, r0
	mul r18, r21
	add r27, r0
	mul r17, r20
	clr r17
	add r25, r0
	adc r26, r1
	adc r27, r17
	mul r16, r21
	add r25, r0
	adc r26, r1
	adc r27, r17
	movw r16, r24
	movw r18, r26
	ret

! member dvu4 ====================================== 32-bit division
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

! Unsigned divide, as .dvu2: quotient r16-r19, remainder r24-r27.
.define .dvu4
.dvu4:
	sub r24, r24
	sub r25, r25
	movw r26, r24
	ldi r30, 33
	rjmp 2f
1:	rol r24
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
2:	rol r16
	rol r17
	rol r18
	rol r19
	dec r30
	brne 1b
	com r16
	com r17
	com r18
	com r19
	ret

! member rmu4
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

.define .rmu4
.rmu4:
	call .dvu4
	movw r16, r24
	movw r18, r26
	ret

! member dvi4
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

! Divide the magnitudes; r0 and r1 keep the signs of quotient and remainder.
! The remainder stays without its sign in r24-r27, for .rmi4.
.define .dvi4, .aneg4
.dvi4:
	mov r1, r19
	mov r0, r19
	eor r0, r23
	sbrc r19, 7
	rcall .aneg4
	sbrs r23, 7
	rjmp 1f
	com r23
	com r22
	com r21
	neg r20
	sbci r21, 0xff
	sbci r22, 0xff
	sbci r23, 0xff
1:	call .dvu4
	sbrs r0, 7
	ret
.aneg4:
	com r19
	com r18
	com r17
	neg r16
	sbci r17, 0xff
	sbci r18, 0xff
	sbci r19, 0xff
	ret

! member rmi4
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

.define .rmi4
.rmi4:
	call .dvi4
	movw r16, r24
	movw r18, r26
	sbrc r1, 7
	jmp .aneg4
	ret

! member asl4 ======================================= 32-bit shifts
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

.define .asl4
.asl4:
	rjmp 2f
1:	lsl r16
	rol r17
	rol r18
	rol r19
2:	subi r20, 1
	brsh 1b
	ret

! member lsr4
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

.define .lsr4
.lsr4:
	rjmp 2f
1:	lsr r19
	ror r18
	ror r17
	ror r16
2:	subi r20, 1
	brsh 1b
	ret

! member asr4
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

.define .asr4
.asr4:
	rjmp 2f
1:	asr r19
	ror r18
	ror r17
	ror r16
2:	subi r20, 1
	brsh 1b
	ret

! member bls4 ========================================= block move
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

! The EM block move (blm and bls).  The operands are on the EM stack: length
! on top, then destination, then source.  Copies forwards, as the buffers do
! not overlap, and removes the operands.
.define .bls4
.bls4:
	pop r19			! return address
	pop r18
	pop r24			! length
	pop r25
	pop r26			! destination
	pop r27
	pop r30			! source
	pop r31
	push r18
	push r19
	rjmp 2f
1:	ld r0, Z+
	st X+, r0
2:	sbiw r24, 1
	brsh 1b
	ret

! member enter ==================================== procedure entry
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

! Save Y and make a frame of r30 bytes (r31:r30 for .enterw).  Y becomes the
! new stack pointer.  Uses X, which holds nothing at a procedure entry.
.define .enter0, .enter, .enterw
.enter0:
	ldi r30, 0
.enter:
	ldi r31, 0
.enterw:
	pop r27			! return address
	pop r26
	push r29
	push r28
	in r28, 0x3d
	in r29, 0x3e
	sub r28, r30
	sbc r29, r31
	in r0, 0x3f
	cli
	out 0x3e, r29
	out 0x3d, r28
	out 0x3f, r0
	movw r30, r26
	ijmp

! member leave
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

! Jumped to at the end of a procedure: drop the frame of r30 bytes above Y,
! restore the caller's Y and return.  Keeps the result, r24:r25 or r6-r9.
.define .leave, .leavew
.leave:
	ldi r31, 0
.leavew:
	add r28, r30
	adc r29, r31
	in r0, 0x3f
	cli
	out 0x3e, r29
	out 0x3d, r28
	out 0x3f, r0
	pop r28
	pop r29
	ret

! member trp ================================================ traps
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

! The trap number is in r24:r25; the libsys decides what to do with it.
.define .trp
.trp:
	jmp __trap

! member trap_ecase
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text

! Falling out of a switch statement with no default.
.define .trap_ecase
.trap_ecase:
	ldi r24, 9
	ldi r25, 0
	jmp __trap

! The EM set helpers (.and, .ior, .xor, .com, .cms) are not implemented:
! they only arise from Pascal and Modula-2 set operations, which this platform
! does not support (NOTES-AVR.md, M3).

! vim: set sw=4 ts=4 expandtab :
