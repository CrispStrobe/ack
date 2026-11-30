#include "e.h"

 exp $GET
 exp $READ
 exp $GETT
 exp $STANDINC


 pro $GET,SZWORD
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
 cal $GETT
 lol SZADDR+SZADDR
 loc SZADDR+SZADDR+SZWORD
 adu SZWORD
 ass SZWORD
 ret 0
 end SZWORD

 pro $READ,SZWORD
 mes 11
 loc PASCALSTAMP
 stl -SZWORD		; set up frame stamp
 LFE .HTOP-STINOFFSET	; address of stout in global frame
 SFL SZADDR		; store in first param after static link
 ; Copy the complete argument block before the real call. The Pascal entry
 ; must run its prologue; jumping to an instruction in another procedure is
 ; invalid EM and bypasses register and local initialization on native targets.
 lxa 0
 lol SZADDR+SZADDR
 loc SZADDR+SZADDR+SZWORD
 adu SZWORD
 los SZWORD
 cal $GETT
 lol SZADDR+SZADDR
 loc SZADDR+SZADDR+SZWORD
 adu SZWORD
 ass SZWORD
 ret 0
 end SZWORD

 pro $STANDINC,SZWORD			; call to stinch (run68d)
 loc PASCALSTAMP
 stl -SZWORD
 LFL SZADDR+SZADDR			; param 1, pcov
 LFL SZADDR				; param 2, lfn
 LFL 0					; static link
 cal $STINCH
 asp SZADDR+SZADDR+SZADDR
 ret 0
 end SZWORD

