#
 mes 2,EM_WSIZE,EM_PSIZE
; Occam startup for i51: misc.e's init and trap catcher, with the console
; file channels as initialised data and the TRAP report written here, so
; an empty program links no C frame code. block_move is adapters/i51bmove.e.

; chan file[OCM_FILE_COUNT]: type C_T_FILE, index i, flgs C_F_INUSE, preread,
; then the rest of a sizeof(int) + sizeof(long) channel.
 exa file
file
 con 1I1,0I1,1I1,0I1,0I1,0I1
 con 1I1,1I1,1I1,0I1,0I1,0I1
 con 1I1,2I1,1I1,0I1,0I1,0I1

oldtrp
 bss EM_PSIZE, 0, 0
trapmsg
 rom 'TRAP\012'

 exp $init
 pro $init, 0
 loc -323-1           ; enable array/range, divide-by-zero and undefined traps
 sim
 lpi $catch1
 sig
 lae oldtrp
 sti EM_PSIZE
 ret 0
 end 0

; Array bound (0, 1), integer overflow (6) and divide (8) traps end the
; program with TRAP and status 0xe0 + trap; any other is passed on.
 pro $catch1, 0
 lae oldtrp
 loi EM_PSIZE
 sig
 asp EM_PSIZE
 lol 0
 loc 1
 ble *1
 lol 0
 loc 6
 beq *1
 lol 0
 loc 8
 beq *1
 lol 0
 trp
 rtt
1
 loc 5
 lae trapmsg
 loc 2
 cal $write
 asp 2*EM_WSIZE+EM_PSIZE
 lol 0
 loc 224
 adi EM_WSIZE
 cal $_exit
 asp EM_WSIZE
 rtt
 end 0
