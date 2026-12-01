.define .rck, .rckv
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! Signed word-size range check.
! Expects on stack: address of range check descriptor
!		    index
! Yields index on stack unchanged
! Causes a trap if index is out of bounds

! Dynamic RCK also supplies the operand size in HL. Other widths do not
! describe this target's word-sized descriptor and must not silently pass.
.rckv:
	mov a,h
	ora a
	jnz 5f
	mov a,l
	cpi 2
	jnz 5f

! Keep the value, caller's frame, and return address on the real stack.
! A resumable trap can itself call EM procedures and runtime helpers, which
! overwrite the shared .retadr/.bcreg scratch locations.
.rck:	pop h			! hl = return address
	pop d			! de = descriptor
	xthl			! hl = index; stack = return address
	push b			! preserve caller's frame
	push h			! preserve the checked value
	xchg			! hl = descriptor; de = index

	mov c,m			! bc = lower bound
	inx h
	mov b,m
	inx h
	mov a,d
	xra b
	jm 1f			! jump if index and l.b. have different signs
	mov a,e
	sub c
	mov a,d
	sbb b
	jmp 2f

1:	xra b			! now a = d again
2:	jm 4f			! trap if index too small

	mov c,m
	inx h
	mov b,m
	mov a,d
	xra b
	jm 1f			! jump if index and u.b. have different signs
	mov a,c
	sub e
	mov a,b
	sbb d
	jmp 2f

1:	xra d			! now a = b
2:	jm 4f			! trap if index is too large

3:	pop h			! restore checked value
	pop b			! restore caller's frame
	xthl			! leave value on stack; hl = return address
	pchl

4:	mvi a,ERANGE
	call .trp
	jmp 3b

5:	mvi a,EILLINS
	jmp .trp
