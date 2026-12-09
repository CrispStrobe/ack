#
;
; (c) copyright 1988 by the Vrije Universiteit, Amsterdam, The Netherlands.
; See the copyright notice in the ACK home directory, in the file "Copyright".
;
;
; Module:	Interface to some EM instructions and data
; Author:	Ceriel J.H. Jacobs
; Version:	$Id$
;
 mes 2,EM_WSIZE,EM_PSIZE

; FIF and FEF are in EMfloat.e.

#define TRAP    0

; TRP is called with one parameter:
;       - trap number (TRAP)
; Definition:
; PROCEDURE TRP(trapno: INTEGER);

 exp $TRP
 pro $TRP, 0
 lol TRAP
 trp
 ret 0
 end ?

#define PROC    0

; SIG is called with one parameter:
;       - procedure instance identifier (PROC)
; and returns the old traphandler.

 exa handler
 exp $SIG
 pro $SIG, 0
 lae handler
 loi EM_PSIZE
 lal PROC
 loi EM_PSIZE
 lae handler
 sti EM_PSIZE
 ret EM_PSIZE
 end ?

 exp $LINO
 pro $LINO,0
 loe 0
 ret EM_WSIZE
 end ?

 exp $FILN
 pro $FILN,0
 lae 4
 loi EM_PSIZE
 ret EM_PSIZE
 end ?
