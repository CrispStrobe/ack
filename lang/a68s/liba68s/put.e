#include "e.h"
 exp $PUT
 exp $PRINT
 exp $WRITE
 exp $PUTT
 exp $NXTBIT
 exp $STANDOUT


 pro $PUT,SZWORD
 mes 11
 loc PASCALSTAMP
 stl -SZWORD		; set up frame stamp
 lxa 0			; load argument base
 lol SZADDR+SZADDR	; load length of data lost, skip static link & space
 loc SZADDR+SZADDR+SZWORD
 adu SZWORD		; add on space for static link & file pointer & count
 ads SZWORD		; add argument base and offset
 loi SZADDR		; load file address, objectp
 SFL SZADDR		; store in space, left for this reason
 ; Copy the complete argument block before the real call. The Pascal entry
 ; must run its prologue; jumping to an instruction in another procedure is
 ; invalid EM and bypasses register and local initialization on native targets.
 lxa 0
 lol SZADDR+SZADDR
 loc SZADDR+SZADDR+SZWORD
 adu SZWORD
 los SZWORD
 cal $PUTT
 lol SZADDR+SZADDR
 loc SZADDR+SZADDR+SZWORD
 adu SZWORD
 ass SZWORD
 ret 0
 end SZWORD

 pro $PRINT,SZWORD
 mes 11
 loc PASCALSTAMP
 stl -SZWORD		; set up frame stamp
 LFE .HTOP-STOUTOFFSET; address of stout in global frame
 SFL SZADDR		; store in first param after static link
 ; Copy the complete argument block before the real call. The Pascal entry
 ; must run its prologue; jumping to an instruction in another procedure is
 ; invalid EM and bypasses register and local initialization on native targets.
 lxa 0
 lol SZADDR+SZADDR
 loc SZADDR+SZADDR+SZWORD
 adu SZWORD
 los SZWORD
 cal $PUTT
 lol SZADDR+SZADDR
 loc SZADDR+SZADDR+SZWORD
 adu SZWORD
 ass SZWORD
 ret 0
 end SZWORD

 pro $WRITE,SZWORD
 mes 11
 loc PASCALSTAMP
 stl -SZWORD		; set up frame stamp
 LFE .HTOP-STOUTOFFSET; address of stout in global frame
 SFL SZADDR		; store in first param after static link
 ; Copy the complete argument block before the real call. The Pascal entry
 ; must run its prologue; jumping to an instruction in another procedure is
 ; invalid EM and bypasses register and local initialization on native targets.
 lxa 0
 lol SZADDR+SZADDR
 loc SZADDR+SZADDR+SZWORD
 adu SZWORD
 los SZWORD
 cal $PUTT
 lol SZADDR+SZADDR
 loc SZADDR+SZADDR+SZWORD
 adu SZWORD
 ass SZWORD
 ret 0
 end SZWORD

 pro $NXTBIT,SZWORD	; FUNCTION(VAR N: INTEGER): INTEGER;
 loc PASCALSTAMP
 stl -SZWORD
 LFL SZADDR		; address of N
 loi SZWORD
 dup SZWORD
 loc 1
 slu SZWORD		; shift left
 LFL SZADDR
 sti SZWORD		; replace shifted N
 tlt			; test original N
 ret SZWORD		; return old top bit of N
 end SZWORD

 pro $STANDOUT,SZWORD			; call to stoutch (run68d)
 loc PASCALSTAMP
 stl -SZWORD
 LFL SZADDR+SZADDR			; param 1, pcov
 LFL SZADDR				; param 2, lfn
 LFL 0					; static link
 cal $STOUTCH
 asp SZADDR+SZADDR+SZADDR
 ret 0
 end SZWORD

