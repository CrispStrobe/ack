/*
 * Interface text of em_pc's built-in units: read like the interface part
 * of a unit source when a program says "uses NAME" and no NAME.pas is
 * found.  Their routines are implemented in libpascal (gmprt.c).
 */

#include "progs.h"
#include <stdlib.h>
#include <string.h>
#include "builtinunit.h"

static const char gmp_interface[] =
"type\n"
"  mpz_t = record\n"
"    mp_alloc, mp_size: longint;\n"
"    mp_d: pointer\n"
"  end;\n"
"  mpz_ptr = ^mpz_t;\n"
"  pmpz_t = ^mpz_t;\n"
"procedure mpz_init(var x: mpz_t);\n"
"procedure mpz_init2(var x: mpz_t; bits: longint);\n"
"procedure mpz_clear(var x: mpz_t);\n"
"procedure mpz_set(var rop: mpz_t; var op: mpz_t);\n"
"procedure mpz_set_ui(var rop: mpz_t; op: longint);\n"
"procedure mpz_set_si(var rop: mpz_t; op: longint);\n"
"procedure mpz_set_d(var rop: mpz_t; op: real);\n"
"function mpz_set_str(var rop: mpz_t; str: pchar; base: longint): longint;\n"
"procedure mpz_init_set(var rop: mpz_t; var op: mpz_t);\n"
"procedure mpz_init_set_ui(var rop: mpz_t; op: longint);\n"
"procedure mpz_init_set_si(var rop: mpz_t; op: longint);\n"
"function mpz_init_set_str(var rop: mpz_t; str: pchar; base: longint): longint;\n"
"procedure mpz_swap(var rop1, rop2: mpz_t);\n"
"function mpz_get_ui(var op: mpz_t): longint;\n"
"function mpz_get_si(var op: mpz_t): longint;\n"
"function mpz_get_d(var op: mpz_t): real;\n"
"function mpz_get_str(str: pchar; base: longint; var op: mpz_t): pchar;\n"
"function mpz_sizeinbase(var op: mpz_t; base: longint): longint;\n"
"procedure mpz_add(var rop: mpz_t; var op1, op2: mpz_t);\n"
"procedure mpz_add_ui(var rop: mpz_t; var op1: mpz_t; op2: longint);\n"
"procedure mpz_sub(var rop: mpz_t; var op1, op2: mpz_t);\n"
"procedure mpz_sub_ui(var rop: mpz_t; var op1: mpz_t; op2: longint);\n"
"procedure mpz_ui_sub(var rop: mpz_t; op1: longint; var op2: mpz_t);\n"
"procedure mpz_mul(var rop: mpz_t; var op1, op2: mpz_t);\n"
"procedure mpz_mul_ui(var rop: mpz_t; var op1: mpz_t; op2: longint);\n"
"procedure mpz_mul_si(var rop: mpz_t; var op1: mpz_t; op2: longint);\n"
"procedure mpz_addmul(var rop: mpz_t; var op1, op2: mpz_t);\n"
"procedure mpz_addmul_ui(var rop: mpz_t; var op1: mpz_t; op2: longint);\n"
"procedure mpz_submul(var rop: mpz_t; var op1, op2: mpz_t);\n"
"procedure mpz_neg(var rop: mpz_t; var op: mpz_t);\n"
"procedure mpz_abs(var rop: mpz_t; var op: mpz_t);\n"
"procedure mpz_mul_2exp(var rop: mpz_t; var op1: mpz_t; op2: longint);\n"
"procedure mpz_fdiv_q_2exp(var q: mpz_t; var n: mpz_t; b: longint);\n"
"procedure mpz_tdiv_q_2exp(var q: mpz_t; var n: mpz_t; b: longint);\n"
"procedure mpz_cdiv_q_2exp(var q: mpz_t; var n: mpz_t; b: longint);\n"
"procedure mpz_tdiv_q(var q: mpz_t; var n, d: mpz_t);\n"
"procedure mpz_tdiv_r(var r: mpz_t; var n, d: mpz_t);\n"
"procedure mpz_tdiv_qr(var q, r: mpz_t; var n, d: mpz_t);\n"
"procedure mpz_fdiv_q(var q: mpz_t; var n, d: mpz_t);\n"
"procedure mpz_fdiv_r(var r: mpz_t; var n, d: mpz_t);\n"
"procedure mpz_fdiv_qr(var q, r: mpz_t; var n, d: mpz_t);\n"
"procedure mpz_cdiv_q(var q: mpz_t; var n, d: mpz_t);\n"
"procedure mpz_cdiv_r(var r: mpz_t; var n, d: mpz_t);\n"
"procedure mpz_divexact(var q: mpz_t; var n, d: mpz_t);\n"
"procedure mpz_mod(var r: mpz_t; var n, d: mpz_t);\n"
"function mpz_tdiv_q_ui(var q: mpz_t; var n: mpz_t; d: longint): longint;\n"
"function mpz_tdiv_r_ui(var r: mpz_t; var n: mpz_t; d: longint): longint;\n"
"function mpz_tdiv_qr_ui(var q, r: mpz_t; var n: mpz_t; d: longint): longint;\n"
"function mpz_tdiv_ui(var n: mpz_t; d: longint): longint;\n"
"function mpz_fdiv_q_ui(var q: mpz_t; var n: mpz_t; d: longint): longint;\n"
"function mpz_fdiv_r_ui(var r: mpz_t; var n: mpz_t; d: longint): longint;\n"
"function mpz_fdiv_qr_ui(var q, r: mpz_t; var n: mpz_t; d: longint): longint;\n"
"function mpz_fdiv_ui(var n: mpz_t; d: longint): longint;\n"
"function mpz_cdiv_q_ui(var q: mpz_t; var n: mpz_t; d: longint): longint;\n"
"function mpz_mod_ui(var r: mpz_t; var n: mpz_t; d: longint): longint;\n"
"procedure mpz_divexact_ui(var q: mpz_t; var n: mpz_t; d: longint);\n"
"function mpz_divisible_ui_p(var n: mpz_t; d: longint): longint;\n"
"function mpz_divisible_p(var n, d: mpz_t): longint;\n"
"procedure mpz_pow_ui(var rop: mpz_t; var base: mpz_t; exp: longint);\n"
"procedure mpz_ui_pow_ui(var rop: mpz_t; base, exp: longint);\n"
"procedure mpz_powm(var rop: mpz_t; var base, exp, modulus: mpz_t);\n"
"procedure mpz_powm_ui(var rop: mpz_t; var base: mpz_t; exp: longint; var modulus: mpz_t);\n"
"procedure mpz_sqrt(var rop: mpz_t; var op: mpz_t);\n"
"function mpz_perfect_square_p(var op: mpz_t): longint;\n"
"procedure mpz_gcd(var rop: mpz_t; var op1, op2: mpz_t);\n"
"function mpz_gcd_ui(var rop: mpz_t; var op1: mpz_t; op2: longint): longint;\n"
"procedure mpz_lcm(var rop: mpz_t; var op1, op2: mpz_t);\n"
"procedure mpz_fac_ui(var rop: mpz_t; n: longint);\n"
"function mpz_cmp(var op1, op2: mpz_t): longint;\n"
"function mpz_cmp_ui(var op1: mpz_t; op2: longint): longint;\n"
"function mpz_cmp_si(var op1: mpz_t; op2: longint): longint;\n"
"function mpz_cmpabs(var op1, op2: mpz_t): longint;\n"
"function mpz_sgn(var op: mpz_t): longint;\n"
"function mpz_odd_p(var op: mpz_t): longint;\n"
"function mpz_even_p(var op: mpz_t): longint;\n"
"function mpz_fits_ulong_p(var op: mpz_t): longint;\n"
"function mpz_fits_slong_p(var op: mpz_t): longint;\n"
"function mpz_probab_prime_p(var n: mpz_t; reps: longint): longint;\n"
"procedure mpz_nextprime(var rop: mpz_t; var op: mpz_t);\n"
"function mp_printf(fmt: pchar; arg: pointer): longint;\n"
"function mpz_out_str(stream: pointer; base: longint; var op: mpz_t): longint;\n";

char *BuiltinUnitInterface(const char *name, int *len)
{
	static const char sentinel[] = "\nimplementation\n";
	const char *text = 0;
	char *buf;
	size_t n;

	if (strcmp(name, "gmp") == 0)
	{
		text = gmp_interface;
		/* mp_printf and mpz_out_str write to OUTPUT */
		use_std_files();
	}
	if (!text)
		return 0;
	n = strlen(text);
	buf = malloc(n + sizeof(sentinel));
	if (!buf)
		return 0;
	memcpy(buf, text, n);
	memcpy(buf + n, sentinel, sizeof(sentinel));
	*len = (int)(n + sizeof(sentinel) - 1);
	return buf;
}
