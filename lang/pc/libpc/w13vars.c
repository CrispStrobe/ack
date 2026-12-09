/* $Id$ */
/*
 * Wave 13 demand-linked Crt/Dos/System global variables.
 * Kept in their own translation unit so programs that do not reference
 * them incur zero data/bss overhead (critical for 8051 targets).
 */

int _pdoserr = 0;
int _ptextattr = 7;
int _pwindmin = 0;
int _pwindmax = 0x184F;
void *_pexitproc = (void *)0;
