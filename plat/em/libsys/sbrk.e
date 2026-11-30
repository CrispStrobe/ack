#
#include <em_abs.h>

 mes 2,EM_WSIZE,EM_PSIZE

.1
 bss EM_PSIZE,0,0
.2
 bss EM_WSIZE,0,0

 pro $ctch,0
 lol 0
 loc EHEAP
 beq *1
 lae .1
 loi EM_PSIZE
 sig
 asp EM_PSIZE
 lol 0
 trp
 rtt
1
 loc 1
 ste .2
 rtt
 end


 exp $sbrk
 pro $sbrk,0
 lor 2            ; old heap pointer, returned on success
 lpi $ctch
 sig
 lae .1
 sti EM_PSIZE     ; save the previous trap handler
 loc 0
 ste .2
 lor 2
 lol 0
 ads EM_WSIZE     ; new heap pointer
 dup EM_PSIZE
 lor 2
 cmp              ; sign of (new - old)
 lol 0
 zlt *2
 zlt *1           ; growing: new below old means it wrapped
 bra *3
2
 zgt *1           ; shrinking: new above old means it wrapped
3
 str 2            ; a heap trap here is caught by $ctch
 bra *4
1
 asp EM_PSIZE     ; drop the new heap pointer
 loc 1
 ste .2
4
 lae .1
 loi EM_PSIZE
 sig              ; restore the previous trap handler
 asp EM_PSIZE
 loe .2
 zgt *5
 ret EM_PSIZE
5
 loc 12           ; ENOMEM
 ste errno
 asp EM_PSIZE
 loc -1
 loc EM_WSIZE
 loc EM_PSIZE
 cii
 ret EM_PSIZE
 end
