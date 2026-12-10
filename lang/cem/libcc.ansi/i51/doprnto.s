#
! _doprnt_out() of the i51 formatter (i51/doprnt.c), in assembly: it
! puts every character of printf, sprintf and their kin, so its call
! costs on each. The same as the C it replaces:
!
!	void _doprnt_out(int c)
!	{
!		if (_doprnt_nr__idata >= 0)
!			_doprnt_nr__idata = _doprnt_put(c) ? -1
!			    : _doprnt_nr__idata + 1;
!	}
!
! without a frame, the count in idata (MOV direct, mach/i51/README,
! section 2). c at .sp, or in R6:R7 at the register entries
! (mach/i51/README, section 4; i51/fltfmt.s calls .R2__doprnt_out). It
! changes A, DPTR, R6, R7 and .fra besides what *_doprnt_put changes
! (a procedure: not the pool, which fltfmt.s keeps state in).

.spl = 0x08		! mach/i51/libem/i51.h
.sph = 0x09
.fra = 0x0e
DPL = 0x82
DPH = 0x83
ACC7 = 0xe7

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.sect .idata
.sect .ibss
__doprnt_nr__idata:	! characters put; -1 after an output error
	.space 2
.sect .text

.define __doprnt_out, .R2__doprnt_out, .R4__doprnt_out, .R6__doprnt_out
.define __doprnt_nr__idata

__doprnt_out:
	mov DPL,.spl
	mov DPH,.sph
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov r7,a
.R2__doprnt_out:
.R4__doprnt_out:
.R6__doprnt_out:
	mov a,__doprnt_nr__idata+1
	jb ACC7,9f		! after an error: nothing

	mov a,.spl		! _doprnt_put(c), c on the EM stack
	add a,#0xfe
	mov .spl,a
	mov DPL,a
	jc 1f
	dec .sph
1:
	mov DPH,.sph
	mov a,r6
	movx @dptr,a
	inc dptr
	mov a,r7
	movx @dptr,a
	mov dptr,#__doprnt_put
	movx a,@dptr
	mov r6,a
	inc dptr
	movx a,@dptr
	mov DPH,a
	mov DPL,r6
	clr a
	lcall 8f
	mov a,.spl		! drop c
	add a,#2
	mov .spl,a
	jnc 2f
	inc .sph
2:
	mov a,.fra
	orl a,.fra+1
	jnz 3f
	inc __doprnt_nr__idata	! nr + 1
	mov a,__doprnt_nr__idata
	jnz 9f
	inc __doprnt_nr__idata+1
	ret
3:
	mov __doprnt_nr__idata,#0xff	! -1
	mov __doprnt_nr__idata+1,#0xff
9:
	ret
8:
	jmp @a+dptr
