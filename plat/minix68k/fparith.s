.define .adf8, .sbf8, .mlf8, .dvf8, .ngf8, .cmf8
.extern _soft_adf8, _soft_sbf8, _soft_mlf8, _soft_dvf8, _soft_cmf8
.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .text

! The older operand holds the result. The caller discards the newer operand.
.adf8:
	lea _soft_adf8,a0
	bra 1f
.sbf8:
	lea _soft_sbf8,a0
	bra 1f
.mlf8:
	lea _soft_mlf8,a0
	bra 1f
.dvf8:
	lea _soft_dvf8,a0
	bra 1f
.cmf8:
	lea _soft_cmf8,a0
1:
	pea 4(sp)
	pea 16(sp)
	jsr (a0)
	add.l #8,sp
	rts

.ngf8:
	bchg #7,4(sp)
	rts
