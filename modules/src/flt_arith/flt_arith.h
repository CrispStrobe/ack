/*
 * (c) copyright 1989 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/** @file
 *  High precision floating point arithmetic module.
 *
 *  Before each operation, the `#flt_status` variable is reset to 0.
 *
 *
 */
#ifndef __FLT_INCLUDED__
#define __FLT_INCLUDED__

#include <stdint.h>

#ifndef arith
#define arith long
#endif

struct flt_mantissa {
	uint32_t flt_h_32;	/**< high order 32 bits of mantissa */
	uint32_t flt_l_32;	/**< low order 32 bits of mantissa */
};

typedef struct flt_arith {
	short	flt_sign;	/**< 0 for positive, 1 for negative */
	short	flt_exp;	/**< finite exponent, or FLT_SPECIAL_EXP */
	struct flt_mantissa flt_mantissa; /**< mantissa normalized, in [1,2). */
} flt_arith;

/** Status of last floating point operation. */
extern int	flt_status;
/** An overflow occurred. */
#define FLT_OVFL	001
/** An underflow occurred. The result is 0. */
#define FLT_UNFL	002
/** Divide by 0. */
#define FLT_DIV0	004
/** String cannot be represented into a real number. */
#define	FLT_NOFLT	010
/** Buffer is too small. */
#define FLT_BTSM	020
/** Decimal conversion could not allocate its exact-integer workspace. */
#define FLT_NOMEM	040
/** Invalid operation (for example 0/0, infinity-infinity or NaN to integer). */
#define FLT_INVALID	0100

/* Preserve the historical structure and aggregate initializers. Finite
 * nonzero values have normalized exponents strictly between -16384 and
 * 16384. This reserved exponent is below every finite arithmetic
 * intermediate; a zero mantissa denotes infinity, a nonzero one a quiet
 * NaN. NaN payloads and signaling NaNs are not represented. */
#define FLT_SPECIAL_EXP (-32767 - 1)
/** flt_cmp result when either operand is a NaN. Never order this value. */
#define FLT_UNORDERED 2

/* Classification and construction do not change flt_status. */
int flt_isfinite(const flt_arith *e);
int flt_isinf(const flt_arith *e);
int flt_isnan(const flt_arith *e);
int flt_iszero(const flt_arith *e);
void flt_setzero(flt_arith *e, int sign);
void flt_setinf(flt_arith *e, int sign);
void flt_setnan(flt_arith *e, int sign);

#define FLT_STRLEN	32	/**< max length of result of flt_flt2str() */

/** Adds the numbers indicated by `e1` and `e2` and stores the result
 *  in `res`. */
void flt_add(flt_arith *e1, flt_arith *e2, flt_arith *res);
/** Subtracts the number indicated by `e2` from the one indicated by
 *   `e1` and stores the result in `res`. */
void flt_sub(flt_arith *e1, flt_arith *e2, flt_arith *res);
/** Multiplies the numbers indicated by `e1` and `e2` and stores the
 *  result in `res`. */
void flt_mul(flt_arith *e1, flt_arith *e2, flt_arith *res);
/** Divides the number indicated by `e1` by the one indicated by `e2`
 *  and stores the result in `res`.
 */
void flt_div(flt_arith *e1, flt_arith *e2, flt_arith *res);
/** Splits the number indicated by `e` in an integer and a fraction
 *  part, and stores the integer part through `ipart` and the fraction part
 *  through `fpart`.  Also, the absolute value of the number indicated by
 *  `ipart` is less than or equal to the absolute value of the number
 *  indicated by `e`. The absolute value of the number indicated by
 *  `fpart` is less than 1.
 */
void flt_modf(flt_arith *e, flt_arith *ipart, flt_arith *fpart);
/** Compares  the numbers indicated by `e1` and `e2` and returns -1 if
 *  `e1` < `e2`, 0 if `e1` = `e2`, and 1 if `e1` > `e2`.
 *  Signed zeros compare equal. A quiet NaN gives FLT_UNORDERED, with
 *  flt_status zero; callers must handle it before ordering the result.
 */
int flt_cmp(flt_arith *e1, flt_arith *e2);

/** Converts the string indicated by `s` to a floating point number,
 *  and stores this  number through `e`.  The string should contain a
 *  floating point constant, which consists of an integer part, a decimal
 *  point, a fraction part, an e or an E, and an optionally signed integer
 *  exponent. The integer and fraction parts both consist of a sequence of
 *  digits.  They may not both be missing. The decimal point, the e and the
 *  exponent may be missing. Leading and trailing whitespace are allowed;
 *  any other trailing characters or an incomplete exponent give FLT_NOFLT.
 *  The exact decimal value is rounded to odd in the 64-bit mantissa, so a
 *  subsequent flt_rnd() to at most 62 bits is correctly rounded. This is
 *  not a nearest-rounded 64-bit conversion. The internal exponent limits
 *  give signed infinity with FLT_OVFL or signed zero with FLT_UNFL.
 *  The exact lowercase tokens inf and nan, with an optional sign and
 *  whitespace, are accepted for EM interchange. Other spellings and
 *  payload syntax are not accepted.
 *  Workspace is proportional to the significant input length, conversion
 *  work is quadratic in that length, and allocation failure gives FLT_NOMEM.
 */
void flt_str2flt(const char *s, flt_arith *e);
/** Converts the number indicated by `e` into a string, in a scientific
 *  notation acceptable for EM. The result is stored in `buf`. At most
 *  `bufsize` characters are  stored.   The  maximum  length  needed  is
 *  available in the constant `#FLT_STRLEN`. Special values use inf/nan
 *  with an optional minus sign; negative zero uses -0.0.
 */
void flt_flt2str(flt_arith *e, char *buf, int bufsize);
/** Converts the number `n` to the floating point format used
 *  in this package and returns the result in `e`. If the `uns`
 *  flag is set, the number n is regarded as an unsigned.
 */
void flt_arith2flt(arith n, flt_arith *e, int uns);
/** Truncates the number indicated by `e` towards zero. It
 *  returns this value. If the uns flag is set, the result is to be
 *  regarded as unsigned. A nonfinite input returns zero with FLT_INVALID
 *  and leaves the input unchanged; there is no integer value for a NaN
 *  or infinity.
 */
arith flt_flt2arith(flt_arith *e, int uns);
/** Negates the number indicated by `e` and stores the result
 *  in `e`. */
void flt_umin(flt_arith *e);
/** Rounds the number indicated by `e` to `bits` bits of mantissa, to
 *  nearest and ties to even. Below 2^`emin` fewer bits are kept, as in a
 *  subnormal number. flt_add(), flt_sub(), flt_mul() and flt_div() keep
 *  the bits that do not fit in the 64-bit mantissa as a sticky lowest
 *  bit: with operands rounded by flt_rnd() (at most 62 bits), the result
 *  rounded by flt_rnd() to the same precision is the correctly rounded
 *  result, as the target computes it. E.g. bits 53, emin -1022 for an
 *  IEEE double, 24 and -126 for a float. Signed zero and quiet NaNs are
 *  preserved. This function does not impose a target maximum exponent;
 *  callers must turn target overflow into an infinity before widening.
 */
void flt_rnd(flt_arith *e, int bits, int emin);
/** Shifts the mantissa m |n| bits left or right, depending on the sign
 *  of n. If n is negative, it is a left-shift; If n is positive,
 *  it is a right shift.
 */
void flt_b64_sft(
	register struct flt_mantissa *e,
	register int n);




#endif /* __FLT_INCLUDED__ */
