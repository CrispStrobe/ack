! C startup for mach/6500 platforms: __m_a_i_n runs main() with the
! argc/argv/envp that the platform's __start pushed, then exit()s with
! main's result.  (The platform startup itself, in
! plat/<plat>/libsys/head.s, owns the reset vector, the stacks and the
! BSS/data initialisation.)

.define __m_a_i_n

.sect .text
.sect .rom
.sect .data
.sect .bss
.sect .end
.sect .zero
.sect .vectors
.sect .datacopy

.sect .text

__m_a_i_n:
	jsr _main		! argc, argv, envp are on the EM stack
	lda #0			! Asp takes the high byte in A, low byte in X
	ldx #6			! remove argc, argv and envp
	jsr Asp

	lda RETURN+1		! main's result is in the return area
	ldx RETURN
	jsr Push
	jsr _exit		! C exit(): atexit handlers, stdio flush, __exit
1:	jmp 1b
