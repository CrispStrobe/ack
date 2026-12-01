#include "e.h"
 exp $SETSTAMP
 exp $GETLINEN
 exp $ME
 exp $STATIC
 exp $DYNAMIC
 exp $ARGBASE
 exp $SETMYSTA
 exp $SETNSTAT
 exp $ISA68
 exp $ISPUT
 exp $ISGET
 exp $GETCALLE

 ; Set the stamp on the actual caller frame, after its normal Pascal entry.
 ; Transput uses the stamp when unwinding objects after an Algol runtime error.
 pro $SETSTAMP,0
 lol SZADDR
 lor 0
 dch
 stf -SZWORD
 ret 0
 end 0

 ; function getlineno :integer;
 pro $GETLINEN,0	; return line no from hol0
 loe 0
 ret SZWORD
 end 

 pro $ME,0
 lor 0			; lb -> stack
 dch			; caller's lb -> stack
 ret SZADDR   		; clb -> function result area
 end 0

 pro $STATIC,0
 LFL SZADDR 		; param (lb of caller) (after static link)
 lpb			; ab of param
 loi SZADDR		; static link of param
 ret SZADDR
 end 0

 pro $DYNAMIC,0
 LFL SZADDR		; param (lb of caller) (after static link)
 dch			; follow dynamic chain, using lb of caller
 ret SZADDR
 end 0

 pro $ARGBASE,0
 LFL SZADDR		; param (somebody's lb)
 lpb			; convert to somebody's ab
 ret SZADDR
 end 0

 pro $SETMYSTA,0
 LFL SZADDR		; place param on stack
 lor 0			; lb -> stack , for dch
 dch			; caller's lb -> stack
 lpb			; caller's ab
 sti SZADDR		; store param in caller's static link
 ret 0
 end 0

 pro $SETNSTAT,0	; called from RNSTART of insert n extra levels in
			; the static chain of A68 (i.e. RNSTART's caller);
			; this version does not assume that the space between
			; LB and AB is a constant. It calls itself recursively
			; to create n activation records, whose static chains
			; are linked as required. The last activation then 
			; copies the return status block of RNSTART over itself,
			; so exiting from RNSTART but leaving the extra chains
			; still within the stack.
 lor 0			; SLB
 dch			; RLB
 dup SZADDR		; RLB | RLB
 dch			; RLB | ALB
 lpb			; RLB | AAB
 dup SZADDR		; RLB | AAB | AAB
 loi SZADDR		; RLB | AAB | (AAB)
 lor 0			; RLB | AAB | (AAB) | SLB
 dch			; RLB | AAB | (AAB) | RLB
 lpb			; RLB | AAB | (AAB) | RAB
 sti SZADDR		; RLB | AAB   (RAB) := (AAB)
 sti SZADDR		; (AAB) := RLB
			; now my caller (RNSTART the first time) has been linked
			; into the static chain of HIS caller.
 lol SZADDR		; n
 loc 1
 sbi SZWORD		; n-1
 dup SZWORD
 zeq *4
 lxl 1
 cal $SETNSTAT
 asp SZWORD+SZADDR	; but it should never return here
 nop
4
 ; The last activation retains the real intermediate static-chain frames.
 ; Copy RNSTART's opaque return block to the top of this activation, ending
 ; exactly at its argument base. Keep the size in the argument slot: stack
 ; pushes after STR 1 must not overwrite a local temporary.
 LFL 0
 dup SZADDR
 lpb
 exg SZADDR
 sbs SZWORD
 stl SZADDR
 lxa 0
 lol SZADDR
 ngi SZWORD
 ads SZWORD
 str 1
 lor 1
 dup SZADDR
 LFL 0
 exg SZADDR
 lol SZADDR
 bls SZWORD
 str 0
 ret 0
 end 0


 pro $GETCALLE,0	; returns LB of nearest A68 frame on stack, A68 caller
 LFL SZADDR		; param (lb of callee, routine) (after static link)
1
 dch			; follow dynamic chain
 dup SZADDR		; duplicate either to return or follow next time
 lof -SZWORD		; lb - SZWORD is addres of frame stamp
 loc A68STAMP
 bne *1			; do again if not A68 frame
 ret SZADDR		; return lb of frame
 end 0

 pro $ISA68,0
 LFL SZADDR		; get param, lb of frame to test
 adp -SZWORD
 loi SZWORD		; load frame stamp
 loc A68STAMP
 cmi SZWORD		; compare it with 'a68stamp'
 teq			; is it the same
 ret SZWORD		; return answer, true=1 false=0
 end 0

 pro $ISPUT,0
 LFL SZADDR		; get param, lb of frame to test
 adp -SZWORD
 loi SZWORD		; load  frame stamp
 loc PUTSTAMP
 cmi SZWORD             ; compare it with 'putstamp'
 teq
 ret SZWORD		; return answer, true=1 false=0
 end 0

 pro $ISGET,0
 LFL SZADDR		; get param, lb of frame to test
 adp -SZWORD
 loi SZWORD		; load  frame stamp
 loc GETSTAMP
 cmi SZWORD             ; compare it with 'getstamp'
 teq
 ret SZWORD		; return answer, true=1 false=0
 end 0
