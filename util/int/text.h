/*
    Accessing the program text
*/

/* $Id$ */

#include "textfetch.h" /* checked big-endian operand decode */

#define text_loc(a) (*(text + (p2i(a))))

/*	The bytes in the text segment are unsigned, and this is what is
    implemented by the macros btol() and btou().  Some operands,
    however, are signed; this is indicated in the table by P or N.
    The operand helpers in textfetch.h assemble the value from unsigned
    bytes and extend the sign from the operand's own top bit, so they do
    not depend on the signedness of char or on a shift of a negative
    value.  Each one also refuses an operand that would cross the end of
    the active procedure fragment or of the text segment.

    The first opcode byte is not refetched through those helpers: the main
    loop calls newPC(PC) first, which is what gives PC a value inside the
    current fragment, and only then reads the byte at PC.  The escape byte
    of a secondary or tertiary opcode is fetched after that point and is
    checked like any other operand.
*/

/*	Reading the opcode.  Only valid immediately after newPC(), which has
	checked that PC is inside the active fragment.
 */
#define nextPCbyte() (PC += 1, btou(text_loc(PC - 1)))

/*	Shortie arguments consist of the high order value, derived from
    the opcode and passed as a parameter, and the following byte.
*/
#define S_arg(h) tf_shortie(h)

/*	Two-byte arguments consist of the following two bytes.
 */

#define L_arg_2() tf_arg_s(2)

#define P_arg_2() tf_arg_s(2)

#define N_arg_2() tf_arg_s(2)

#define U_arg() tf_arg_u(2)

/*	The L-, P-, and N-4-bytes #defines are all equal, because
    we assume our longs to be 4 bytes long.
*/

#define L_arg_4() tf_arg_s(4)

#define P_arg_4() tf_arg_s(4)

#define N_arg_4() tf_arg_s(4)

/*
 * #defines for argument checks.
 */

#define arg_c(n) ((n < i_minsw || n > i_maxsw) ? (wtrap(WARGC, EILLINS), 0) : n)

#define arg_d(n) ((wsize > 2) ? (wtrap(WARGD, EILLINS), 0) : n)

#define arg_l(n) ((n < min_off || n > max_off) ? (wtrap(WARGL, EILLINS), 0) : n)

#define arg_g(p) ((p >= HB) ? (wtrap(WARGG, EILLINS), i2p(0)) : p)

#define arg_f(n) ((n < min_off || n > max_off) ? (wtrap(WARGF, EILLINS), 0) : n)

#define arg_n(u) ((u > i_maxuw) ? (wtrap(WARGL, EILLINS), 0) : u)

#define arg_s(s) ((s <= 0 || s > max_off || (s & wsizem1)) ? (trap(EODDZ), s) : s)

#define arg_z(s) ((s < 0 || s > max_off || (s & wsizem1)) ? (trap(EODDZ), s) : s)

#define arg_o(s) ((s < 0 || s > max_off || ((s & wsizem1) && wsize % s)) ? (trap(EODDZ), s) : s)

#define arg_w(s) ((s <= 0 || s > max_off || (s & wsizem1)) ? (trap(EODDZ), s) : s)

/* A procedure identifier is signed: DoCAI pops a pointer-sized value, so a
 * negative one must be refused before it indexes the table. */
#define arg_p(l) (((l) < 0 || (l) >= NProc) ? (wtrap(WARGP, EILLINS), 0) : l)

#define arg_r(n) ((n < 0 || n > 2) ? (wtrap(WARGR, EILLINS), 0) : n)

/* tests on widths */
#define arg_wn(s) ((s != 1 && s != 2 && s != 4) ? (trap(EODDZ), s) : s)

#define arg_wf(s) ((s != 4 && s != 8) ? (trap(EODDZ), s) : s)

#define arg_wi(s) (((s != 2 && s != 4) || (s & wsizem1)) ? (trap(EODDZ), s) : s)

/* special tests */
#define arg_lae(p) ((p > ML) ? (trap(EBADLAE), p) : p)

#define arg_gto(p) ((p >= HB) ? (wtrap(WGTOSTACK, EBADGTO), p) : p)

#define arg_lin(u) ((NLINE < 0 || (u) > (unsigned long)NLINE) ? (trap(EBADLIN), (u)) : (u))

/* Allocates the "text" variable that will hold the text
 * segment.
 */
void init_text(void);
/* Sets the new value of the PC register to the specified
 * value "p".
 */
void newPC(ptr p);
