! Runtime state and SFR addresses for the i51 runtime (mach/i51/README).
! Internal RAM 0x08..0x2F; register banks 1-3 are not used.

.spl = 0x08	! EM stack pointer (xdata), grows down
.sph = 0x09
.lbl = 0x0a	! local base
.lbh = 0x0b
.hpl = 0x0c	! heap pointer
.hph = 0x0d
.fra = 0x0e	! function return area, 8 bytes
.ignl = 0x16	! ignored-trap mask
.ignh = 0x17
.trpl = 0x18	! trap handler procedure, 0 = none
.trph = 0x19
.t0 = 0x20	! scratch .t0 .. .tf (0x20..0x2f, bit-addressable)
.t1 = 0x21
.t2 = 0x22
.t3 = 0x23
.t4 = 0x24
.t5 = 0x25
.t6 = 0x26
.t7 = 0x27
.t8 = 0x28
.t9 = 0x29
.ta = 0x2a
.tb = 0x2b
.tc = 0x2c
.td = 0x2d
.te = 0x2e
.tf = 0x2f
SIGNA = 0x78	! bit 0x2f.0: sign of the left operand
SIGNB = 0x79	! bit 0x2f.1: sign of the right operand
HIN = 0x7a	! bit 0x2f.2: the top 2-byte stack item is in R6:R7 (M3.9)
HOUT = 0x7b	! bit 0x2f.3: leave the result in R6:R7, do not push it
HIN2 = 0x7c	! bit 0x2f.4: the item below the top is in R4:R5 (with HIN)
LEAF = 0x30	! 0x30..0x3f: locals of leaf procedures (mach/i51/be, M3.9)
POOL = 0x40	! 0x40..0x4f: callee-saved variables (mach/i51/be, I51-REGALLOC R4)
#if defined(__stc15w) || defined(__stc89)
DATA0 = 0x0002	! where the platform descr links .data (-b2): begdata
#else
DATA0 = 0x0010
#endif
IDATA0 = 0x50	! variables in idata (.idata, then .ibss), then the hardware
		! stack: SP at reset is endibss-1 (libend/em_end.s, start.s)
HWMAX = 0xdf	! .pro traps ESTACK when a body's hardware SP is above this

HSP = 0x81	! SFRs
DPL = 0x82
DPH = 0x83
PSW = 0xd0
ACC = 0xe0
BREG = 0xf0
ACC7 = 0xe7	! bits
F0 = 0xd5

EIDIVZ = 6	! EM trap numbers
ESTACK = 16
EHEAP = 17
EILLINS = 18
ECASE = 20
EBADMON = 25

! The STC12 and STC15 have a second data pointer, AUXR1.DPS selects it:
! the copies (.xcopy, .bcopy, .sfarg) keep the source in one and the
! destination in the other, and .isave/.irestore keep the one an
! interrupt handler does not see on entry.
#if defined(__stc12) || defined(__stc15)
#define DUALDPTR
AUXR1 = 0xa2
#endif
