! Every instruction form the ACK AVR assembler encodes, for comparison with
! GNU avr-as (-mmcu=atmega328p).  tests/mach-avr/run-tests.py assembles this
! file with both and compares the bytes.

	.sect .text
_start:
! two-register forms
	add r0, r0
	add r16, r16
	add r24, r18
	add r31, r31
	adc r0, r1
	adc r25, r23
	sub r5, r6
	sbc r24, r22
	and r16, r17
	or r30, r31
	eor r0, r15
	mov r0, r1
	mov r24, r25
	cp r24, r22
	cpc r25, r23
	mul r18, r22
	cpse r0, r1
! one-register pseudos
	lsl r24
	rol r17
	tst r18
	clr r19
	ser r20
! one-register instructions
	com r24
	neg r24
	swap r18
	inc r19
	asr r24
	lsr r25
	ror r24
	dec r20
	push r28
	pop r29
! the immediate forms
	ldi r16, 0
	ldi r24, 42
	ldi r31, 255
	andi r24, 0xf0
	ori r24, 0x0f
	subi r24, 1
	sbci r25, 0
	cpi r24, 42
	sbr r16, 0x0f
	cbr r16, 0x0f
! adiw and sbiw
	adiw r24, 0
	adiw r28, 8
	adiw r30, 63
	sbiw r24, 1
	sbiw r26, 0x30
! movw
	movw r0, r2
	movw r24, r18
	movw r30, r24
! i/o space
	in r0, 0
	in r24, 0x3d
	in r29, 0x3e
	out 0x3f, r0
	out 0x3d, r28
	sbi 0, 0
	sbi 0x05, 5
	cbi 0x0a, 7
	sbic 0x1f, 3
	sbis 0x05, 5
! bit instructions
	sbrc r24, 0
	sbrs r31, 7
	bst r0, 3
	bld r24, 3
	bset 0
	bset 7
	bclr 3
	sec
	sez
	sen
	sev
	ses
	seh
	set
	sei
	clc
	clz
	cln
	clv
	cls
	clh
	clt
	cli
! memory operands
	ld r0, X
	ld r1, X+
	ld r2, -X
	ld r3, Y
	ld r4, Y+
	ld r5, -Y
	ld r6, Z
	ld r7, Z+
	ld r8, -Z
	st X, r0
	st X+, r1
	st -X, r2
	st Y, r3
	st Y+, r4
	st -Y, r5
	st Z, r6
	st Z+, r7
	st -Z, r8
	ldd r0, Y+0
	ldd r24, Y+63
	ldd r1, Z+3
	ldd r2, Y+32
	ldd r3, Z+31
	std Y+0, r0
	std Y+63, r24
	std Z+5, r19
	lds r24, 0x0100
	sts 0x0100, r24
	lds r0, 0x08ff
	sts 0x08ff, r31
	lpm
	lpm r0, Z
	lpm r24, Z+
! control flow: everything below is within range of its branch
	rjmp next1
next1:
	rcall next2
next2:
	jmp next3
next3:
	call next4
next4:
	breq next5
next5:
	brne next6
next6:
	brcs next7
next7:
	brcc next8
next8:
	brsh next9
next9:
	brlo next10
next10:
	brmi next11
next11:
	brpl next12
next12:
	brlt next13
next13:
	brge next14
next14:
	brhs next15
next15:
	brhc next16
next16:
	brts next17
next17:
	brtc next18
next18:
	brvs next19
next19:
	brvc next20
next20:
	brie next21
next21:
	brid next22
next22:
	brbs 3, next23
next23:
	brbc 5, next24
next24:
	ijmp
	icall
	nop
	sleep
	wdr
	break
	spm
	ret
	reti
! a backward branch of the largest legal size (7-bit word offset)
_far:
	brne next25
! loop back over 100 bytes
	.space 100
next25:
	breq _far
	ret
