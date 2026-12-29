/* C O N S T A N T   E X P R E S S I O N   H A N D L I N G */

#include    <stdio.h>
#include    <stdlib.h>
#include    <string.h>
#include    "parameters.h"
#include	"debug.h"

#include	<ack_string.h>
#include	<alloc.h>
#include	<assert.h>
#include	<em_arith.h>
#include	<em_label.h>

#include	"LLlex.h"
#include	"Lpars.h"
#include	"const.h"
#include	"main.h"
#include	"node.h"
#include	"required.h"
#include	"type.h"
#include	"cstoper.h"
#include	"error.h"

long mach_long_sign;	/* sign bit of the machine long */
long full_mask[MAXSIZE+1];/* full_mask[1] == 0xFF, full_mask[2] == 0xFFFF, .. */
arith max_int;		/* maximum integer on the target machine */
arith min_int;		/* mimimum integer on the target machin */
arith max_long, min_long;	/* the same for long (Turbo Pascal longint) */
char *maxint_str;	/* string representation of maximum integer */
arith wrd_bits;		/* number of bits in a word */
arith max_intset;	/* largest value of set of integer */

void CutSize(struct node *expr);

void overflow(struct node *expp)
{
	node_warning(expp, "overflow in constant expression");
}

void cstunary(struct node *expp)
{
	arith o1 = expp->nd_right->nd_INT;

	switch( expp->nd_symb )	{
		/* Should not get here
		case '+':
		case '(':
			break;
		*/

		case '-':
			o1 = (arith)(-(unsigned arith)o1);
			break;

		case NOT:
			if( expp->nd_type == bool_type )
				o1 = !o1;
			else
				o1 = ~o1;
			break;

		default:
			crash("(cstunary)");
	}

	expp->nd_class = Value;
	expp->nd_token = expp->nd_right->nd_token;
	expp->nd_INT = o1;
	CutSize(expp);
	FreeNode(expp->nd_right);
	expp->nd_right = NULLNODE;
}

void cstbin(struct node *expp)
{
	/*	The binary operation in "expp" is performed on the constant
		expressions below it, and the result restored in expp.
	*/
	arith o1, o2;
	arith mx = max_int, mn = min_int;
	char *s1, *s2;
	int str = expp->nd_left->nd_type->tp_fund & T_STRINGCONST;

	if( str )	{
		o1 = o2 = 0;			/* so LINT won't complain */
		s1 = expp->nd_left->nd_STR;
		s2 = expp->nd_right->nd_STR;
	}
	else	{
		s1 = s2 = (char *) 0;		/* so LINT won't complain */
		o1 = expp->nd_left->nd_INT;
		o2 = expp->nd_right->nd_INT;
	}

	assert(expp->nd_class == Boper);
	assert(expp->nd_left->nd_class == Value);
	assert(expp->nd_right->nd_class == Value);

	/* a long operation folds within the long range; so does an integer
	 * one where longint is wider (Turbo Pascal evaluates constant
	 * expressions as longint: 1000 * 1000 is a longint constant) */
	if (long_type && (expp->nd_type == long_type
	    || (expp->nd_type == int_type && options['d'] && !options['s']
		&& (expp->nd_symb == '+' || expp->nd_symb == '-'
		    || expp->nd_symb == '*')))) {
		mx = max_long;
		mn = min_long;
	}

	switch( expp->nd_symb )	{
		case '+':
			if (o1 > 0 && o2 > 0) {
				if (mx - o1 < o2) overflow(expp);
			}
			else if (o1 < 0 && o2 < 0) {
				if (mn - o1 > o2) overflow(expp);
			}
			o1 = (arith)((unsigned arith)o1 + (unsigned arith)o2);
			break;

		case '-':
			if ( o1 >= 0 && o2 < 0) {
				if (mx + o2 < o1) overflow(expp);
			}
			else if (o1 < 0 && o2 >= 0) {
				if (mn + o2 > o1) overflow(expp);
			}
			o1 = (arith)((unsigned arith)o1 - (unsigned arith)o2);
			break;

		case '*':
			if (o1 > 0 && o2 > 0) {
				if (mx / o1 < o2) overflow(expp);
			}
			else if (o1 < 0 && o2 < 0) {
				if (o1 <= mn || o2 <= mn ||
				    mx / (-o1) < (-o2)) overflow(expp);
			}
			else if (o1 > 0) {
				if (mn / o1 > o2) overflow(expp);
			}
			else if (o2 > 0) {
				if (mn / o2 > o1) overflow(expp);
			}
			o1 = (arith)((unsigned arith)o1 * (unsigned arith)o2);
			break;

		case DIV:
			if( o2 == 0 )	{
				node_error(expp, "division by 0");
				return;
			}
			else if( o1 == mach_long_sign && o2 == -1 ) {
				overflow(expp);
				o1 = mach_long_sign;
			}
			else o1 /= o2;
			break;

		case MOD:
			if( o2 == 0 )	{
				node_error(expp, "modulo by 0");
				return;
			}
			else if( o2 < 0 )
				return;
			else {
				/* ISO 7185 6.7.2.2: i mod j yields 0 <= r < j. */
				o1 %= o2;
				if( o1 < 0 )
					o1 += o2;
			}
			break;

		case OR:
			if( expp->nd_type == bool_type )
				o1 = (o1 || o2);
			else
				o1 = (o1 | o2);
			break;

		case AND:
			if( expp->nd_type == bool_type )
				o1 = (o1 && o2);
			else
				o1 = (o1 & o2);
			break;

		case XOR:
			if( expp->nd_type == bool_type )
				o1 = ((o1 != 0) ^ (o2 != 0));
			else
				o1 = (o1 ^ o2);
			break;

		case SHL:
			if (o2 < 0 || (unsigned arith)o2 >= sizeof(arith) * 8)
				o1 = 0;
			else
				o1 = (arith)((unsigned arith)o1 << (unsigned int)o2);
			break;

		case SHR:
			if (o2 < 0 || (unsigned arith)o2 >= sizeof(arith) * 8)
				o1 = 0;
			else
				o1 = (arith)(((unsigned arith)o1
					& (unsigned arith)full_mask[(int) expp->nd_type->tp_size])
					>> (unsigned int)o2);
			break;

		case POWOP:
		{
			unsigned arith r = 1, b = (unsigned arith)o1;
			arith e = o2;
			if (e < 0)
				r = 0;
			else
			{
				while (e > 0)
				{
					if (e & 1) r *= b;
					b *= b;
					e >>= 1;
				}
			}
			o1 = (arith)r;
			break;
		}

		case '=':
			o1 = str ? !strcmp(s1, s2) : (o1 == o2);
			break;

		case NOTEQUAL:
			o1 = str ? (strcmp(s1, s2) != 0) : (o1 != o2);
			break;

		case LESSEQUAL:
			o1 = str ? (strcmp(s1, s2) <= 0) : (o1 <= o2);
			break;

		case GREATEREQUAL:
			o1 = str ? (strcmp(s1, s2) >= 0) : (o1 >= o2);
			break;

		case '<':
			o1 = str ? (strcmp(s1, s2) < 0) : (o1 < o2);
			break;

		case '>':
			o1 = str ? (strcmp(s1, s2) > 0) : (o1 > o2);
			break;

		/* case '/': */
		default:
			crash("(cstbin)");

	}

	if (mx != max_int && expp->nd_type == int_type
	    && (o1 > max_int || o1 < min_int))
		expp->nd_type = long_type;	/* the constant became a longint */
	expp->nd_class = Value;
	expp->nd_token = expp->nd_right->nd_token;
	/* STRING compare has a bool_type as result */
	if( expp->nd_type == bool_type ) expp->nd_symb = INTEGER;
	expp->nd_INT = o1;
	CutSize(expp);
	FreeNode(expp->nd_left);
	FreeNode(expp->nd_right);
	expp->nd_left = expp->nd_right = NULLNODE;
}

void cstset(struct node *expp)
{
	arith *set1, *set2;
	arith *resultset = (arith *) 0;
	int empty_result = 0;
	int setsize, j;

	assert(expp->nd_right->nd_class == Set);
	assert(expp->nd_symb == IN || expp->nd_left->nd_class == Set);
	set2 = expp->nd_right->nd_set;
	setsize = (unsigned) (expp->nd_right->nd_type->tp_size) / (unsigned) word_size;

	if( expp->nd_symb == IN )	{
		arith i;

		assert(expp->nd_left->nd_class == Value);

		i = expp->nd_left->nd_INT;
		expp->nd_class = Value;
		expp->nd_symb = INTEGER;

		expp->nd_INT = (i >= 0 && set2 && i < (setsize * wrd_bits) &&
				(set2[i/wrd_bits] & (arith)(1UL << (i%wrd_bits))));

		if( set2 ) free((char *) set2);
	}
	else	{
		set1 = expp->nd_left->nd_set;
		resultset = set1;
		expp->nd_left->nd_set = (arith *) 0;
		switch( expp->nd_symb )	{
		case '+':
			/* Set union
			*/
			if( !set1 )	{
				resultset = set2;
				expp->nd_right->nd_set = (arith *) 0;
				break;
			}
			if( set2 )
				for( j = 0; j < setsize; j++ )
					*set1++ |= *set2++;
			break;

		case '-':
			/* Set difference
			*/
			if( !set1 || !set2 )	{
				/* The set from which something is substracted
				   is already empty, or the set that is
				   substracted is empty. In either case, the
				   result set is set1.
				*/
				break;
			}
			empty_result = 1;
			for( j = 0; j < setsize; j++ )
				if( *set1++ &= ~*set2++ ) empty_result = 0;
			break;

		case '*':
			/* Set intersection
			*/
			if( !set1 )	{
				/* set1 is empty, and so is the result set
				*/
				break;
			}
			if( !set2 )	{
				/* set 2 is empty, so the result set must be
				   empty too.
				*/
				resultset = set2;
				expp->nd_right->nd_set = (arith *) 0;
				break;
			}
			empty_result = 1;
			for( j = 0; j < setsize; j++ )
				if( *set1++ &= *set2++ ) empty_result = 0;
			break;

		case SYMDIFF:
			/* Set symmetric difference (A >< B) */
			if( !set1 )	{
				resultset = set2;
				expp->nd_right->nd_set = (arith *) 0;
				break;
			}
			if( !set2 )
				break;
			empty_result = 1;
			for( j = 0; j < setsize; j++ )
				if( *set1++ ^= *set2++ ) empty_result = 0;
			break;

		case '=':
		case NOTEQUAL:
		case LESSEQUAL:
		case GREATEREQUAL:
			/* Constant set comparisons
			*/
			if( !setsize ) setsize++;	/* force comparison */
			expp->nd_left->nd_set = set1;	/* may be disposed of */
			for( j = 0; j < setsize; j++ )	{
				switch( expp->nd_symb )	{
				case '=':
				case NOTEQUAL:
					if( !set1 && !set2 )	{
						j = setsize;
						break;
					}
					if( !set1 || !set2 ) break;
					if( *set1++ != *set2++ ) break;
					continue;
				case LESSEQUAL:
					if( !set1 )	{
						j = setsize;
						break;
					}
					if( !set2 ) break;
					if( (*set2 | *set1++) != *set2 ) break;
					set2++;
					continue;
				case GREATEREQUAL:
					if( !set2 )	{
						j = setsize;
						break;
					}
					if( !set1 ) break;
					if( (*set1 | *set2++) != *set1 ) break;
					set1++;
					continue;
				}
				break;
			}
			if( j < setsize )
				expp->nd_INT = expp->nd_symb == NOTEQUAL;
			else
				expp->nd_INT = expp->nd_symb != NOTEQUAL;
			expp->nd_class = Value;
			expp->nd_symb = INTEGER;
			if( expp->nd_left->nd_set )
				free((char *) expp->nd_left->nd_set);
			if( expp->nd_right->nd_set )
				free((char *) expp->nd_right->nd_set);
			FreeNode(expp->nd_left);
			FreeNode(expp->nd_right);
			expp->nd_left = expp->nd_right = NULLNODE;
			return;
		default:
			crash("(cstset)");
		}
		if( expp->nd_right->nd_set )
			free((char *) expp->nd_right->nd_set);
		if( expp->nd_left->nd_set )
			free((char *) expp->nd_left->nd_set);
		if( empty_result )	{
			free((char *) resultset);
			resultset = (arith *) 0;
		}
		expp->nd_class = Set;
		expp->nd_set = resultset;
	}
	FreeNode(expp->nd_left);
	FreeNode(expp->nd_right);
	expp->nd_left = expp->nd_right = NULLNODE;
}

/* Pure C89 compile-time floating-point folding helpers (no -lm dependency). */
static double cf_val(struct node *nd)
{
	if (nd->nd_symb == REAL)
		return strtod(nd->nd_REL, (char **)0);
	return (double)nd->nd_INT;
}

static void cf_set_real(struct node *nd, double v)
{
	char buf[64], nbuf[64];
	struct real *r = (struct real *)malloc(sizeof(struct real));
	struct real *ri = (struct real *)malloc(sizeof(struct real));

	sprintf(buf, "%.17g", v);
	if (!strchr(buf, '.') && !strchr(buf, 'e') && !strchr(buf, 'E'))
		strcat(buf, ".0");
	sprintf(nbuf, "%.17g", -v);
	if (!strchr(nbuf, '.') && !strchr(nbuf, 'e') && !strchr(nbuf, 'E'))
		strcat(nbuf, ".0");
	r->r_real = strdup(buf);
	r->r_lab = 0;
	r->r_inverse = ri;
	ri->r_real = strdup(nbuf);
	ri->r_lab = 0;
	ri->r_inverse = r;
	nd->nd_class = Value;
	nd->nd_symb = REAL;
	nd->nd_type = real_type;
	nd->nd_token.tk_data.tk_real = r;
}

static double cf_sqrt(double x)
{
	double g;
	int i;
	if (x <= 0.0) return 0.0;
	g = (x >= 1.0) ? x : 1.0;
	for (i = 0; i < 60; i++)
		g = 0.5 * (g + x / g);
	return g;
}

static double cf_exp(double x)
{
	double sum = 1.0, term = 1.0, r = 1.0;
	int k = 0, i;
	double ln2 = 0.693147180559945309417;
	while (x > 0.5) { x -= ln2; k++; }
	while (x < -0.5) { x += ln2; k--; }
	for (i = 1; i <= 25; i++)
	{
		term *= x / (double)i;
		sum += term;
	}
	while (k > 0) { r *= 2.0; k--; }
	while (k < 0) { r *= 0.5; k++; }
	return sum * r;
}

static double cf_ln(double x)
{
	double y, y2, term, sum = 0.0;
	int k = 0, i;
	double ln2 = 0.693147180559945309417;
	if (x <= 0.0) return 0.0;
	while (x > 1.5) { x *= 0.5; k++; }
	while (x < 0.75) { x *= 2.0; k--; }
	y = (x - 1.0) / (x + 1.0);
	y2 = y * y;
	term = y;
	for (i = 1; i <= 45; i += 2)
	{
		sum += term / (double)i;
		term *= y2;
	}
	return 2.0 * sum + (double)k * ln2;
}

static double cf_sin(double x)
{
	double pi = 3.14159265358979323846;
	double twopi = 2.0 * pi;
	double term, sum, x2;
	int i;
	while (x > pi) x -= twopi;
	while (x < -pi) x += twopi;
	x2 = x * x;
	term = x;
	sum = x;
	for (i = 3; i <= 31; i += 2)
	{
		term = -term * x2 / (double)(i * (i - 1));
		sum += term;
	}
	return sum;
}

static double cf_cos(double x)
{
	return cf_sin(x + 1.57079632679489661923);
}

static double cf_atan(double x)
{
	double pi2 = 1.57079632679489661923;
	double x2, term, sum = 0.0;
	int neg = 0, inv = 0, i;
	if (x < 0.0) { neg = 1; x = -x; }
	if (x > 1.0) { inv = 1; x = 1.0 / x; }
	/* Argument reduction via atan(x) = atan(c) + atan((x-c)/(1+x*c)) */
	if (x > 0.2679491924311227)
	{
		double c = 0.57735026918962576451; /* tan(pi/6) */
		double y = (x - c) / (1.0 + x * c);
		double y2 = y * y;
		term = y;
		for (i = 1; i <= 35; i += 2)
		{
			sum += ((i & 2) ? -term : term) / (double)i;
			term *= y2;
		}
		sum += 0.52359877559829887308; /* pi/6 */
	}
	else
	{
		x2 = x * x;
		term = x;
		for (i = 1; i <= 35; i += 2)
		{
			sum += ((i & 2) ? -term : term) / (double)i;
			term *= x2;
		}
	}
	if (inv) sum = pi2 - sum;
	return neg ? -sum : sum;
}

int cstrealbin(struct node *expp)
{
	struct node *l = expp->nd_left;
	struct node *r = expp->nd_right;
	double a, b, res = 0.0;
	int is_rel = 0, bres = 0;

	if (l->nd_class == Cast && l->nd_right && l->nd_right->nd_class == Value)
		l = l->nd_right;
	if (r->nd_class == Cast && r->nd_right && r->nd_right->nd_class == Value)
		r = r->nd_right;
	if (l->nd_class != Value || r->nd_class != Value)
		return 0;

	a = cf_val(l);
	b = cf_val(r);
	switch (expp->nd_symb)
	{
	case '+': res = a + b; break;
	case '-': res = a - b; break;
	case '*': res = a * b; break;
	case '/':
		if (b == 0.0) return 0;
		res = a / b;
		break;
	case POWOP:
		if (b == 0.0) res = 1.0;
		else if (a > 0.0) res = cf_exp(b * cf_ln(a));
		else if (a < 0.0 && (double)(long)b == b)
		{
			res = cf_exp(b * cf_ln(-a));
			if (((long)b) & 1L) res = -res;
		}
		else res = 0.0;
		break;
	case '=': is_rel = 1; bres = (a == b); break;
	case NOTEQUAL: is_rel = 1; bres = (a != b); break;
	case '<': is_rel = 1; bres = (a < b); break;
	case '>': is_rel = 1; bres = (a > b); break;
	case LESSEQUAL: is_rel = 1; bres = (a <= b); break;
	case GREATEREQUAL: is_rel = 1; bres = (a >= b); break;
	default: return 0;
	}
	FreeNode(expp->nd_left);
	FreeNode(expp->nd_right);
	expp->nd_left = expp->nd_right = NULLNODE;
	if (is_rel)
	{
		expp->nd_class = Value;
		expp->nd_symb = INTEGER;
		expp->nd_type = bool_type;
		expp->nd_INT = bres;
	}
	else
		cf_set_real(expp, res);
	return 1;
}

void cstcall(struct node *expp, int req)
{
	/*	a standard procedure call is found that can be evaluated
		compile time, so do so.
	*/
	struct node *expr = NULLNODE;
	struct node *expr2 = NULLNODE;

	assert(expp->nd_class == Call);

	expr = expp->nd_right->nd_left;
	if (expr->nd_class == Cast && expr->nd_right && expr->nd_right->nd_class == Value)
		expr = expr->nd_right;
	if (expp->nd_right->nd_right)
	{
		expr2 = expp->nd_right->nd_right->nd_left;
		if (expr2->nd_class == Cast && expr2->nd_right && expr2->nd_right->nd_class == Value)
			expr2 = expr2->nd_right;
	}

	expp->nd_class = Value;
	expp->nd_symb = INTEGER;
	switch( req )	{
	    case R_ABS:
		if (expp->nd_type == real_type)
		{
			double v = cf_val(expr);
			cf_set_real(expp, v < 0.0 ? -v : v);
			break;
		}
		if( expr->nd_INT < 0 ) {
			if (expr->nd_INT <= min_int) {
				overflow(expr);
			}
			expp->nd_INT = (arith)(-(unsigned arith)expr->nd_INT);
		}
		else expp->nd_INT = expr->nd_INT;
		CutSize(expp);
		break;

	    case R_SQR:
		if (expp->nd_type == real_type)
		{
			double v = cf_val(expr);
			cf_set_real(expp, v * v);
			break;
		}
		if (expr->nd_INT < 0) {
			if ( expr->nd_INT <= min_int ||
			    max_int / expr->nd_INT > expr->nd_INT) {
				overflow(expr);
			}
		}
		else if (expr->nd_INT > 0 && max_int / expr->nd_INT < expr->nd_INT) {
			overflow(expr);
		}
		expp->nd_INT = (arith)((unsigned arith)expr->nd_INT * (unsigned arith)expr->nd_INT);
		CutSize(expp);
		break;

	    case R_SIN: cf_set_real(expp, cf_sin(cf_val(expr))); break;
	    case R_COS: cf_set_real(expp, cf_cos(cf_val(expr))); break;
	    case R_TAN: cf_set_real(expp, cf_sin(cf_val(expr)) / cf_cos(cf_val(expr))); break;
	    case R_ARCSIN:
	    {
		double x = cf_val(expr), pi2 = 1.57079632679489661923;
		double r = (x >= 1.0) ? pi2 : ((x <= -1.0) ? -pi2 : cf_atan(x / cf_sqrt(1.0 - x * x)));
		cf_set_real(expp, r);
		break;
	    }
	    case R_ARCCOS:
	    {
		double x = cf_val(expr), pi2 = 1.57079632679489661923;
		double as = (x >= 1.0) ? pi2 : ((x <= -1.0) ? -pi2 : cf_atan(x / cf_sqrt(1.0 - x * x)));
		cf_set_real(expp, pi2 - as);
		break;
	    }
	    case R_DEGTORAD: cf_set_real(expp, cf_val(expr) * 0.01745329251994329577); break;
	    case R_RADTODEG: cf_set_real(expp, cf_val(expr) * 57.295779513082320877); break;
	    case R_INTPOWER:
	    {
		double b = cf_val(expr), r = 1.0;
		long e = (long)expr2->nd_INT;
		unsigned long ue;
		int neg = 0;
		if (e < 0) { neg = 1; ue = -(unsigned long)e; }
		else { ue = (unsigned long)e; }
		while (ue > 0) { if (ue & 1UL) r *= b; b *= b; ue >>= 1; }
		cf_set_real(expp, neg ? (1.0 / r) : r);
		break;
	    }
	    case R_EXP: cf_set_real(expp, cf_exp(cf_val(expr))); break;
	    case R_LN: cf_set_real(expp, cf_ln(cf_val(expr))); break;
	    case R_SQRT: cf_set_real(expp, cf_sqrt(cf_val(expr))); break;
	    case R_ARCTAN: cf_set_real(expp, cf_atan(cf_val(expr))); break;
	    case R_LOG10: cf_set_real(expp, cf_ln(cf_val(expr)) / 2.30258509299404568402); break;
	    case R_LOG2: cf_set_real(expp, cf_ln(cf_val(expr)) / 0.69314718055994530942); break;
	    case R_FRAC:
	    {
		double v = cf_val(expr);
		double iv = (v >= 2147483647.0 || v <= -2147483647.0) ? v : (double)(long)v;
		cf_set_real(expp, v - iv);
		break;
	    }
	    case R_INT:
	    {
		double v = cf_val(expr);
		double iv = (v >= 2147483647.0 || v <= -2147483647.0) ? v : (double)(long)v;
		cf_set_real(expp, iv);
		break;
	    }
	    case R_TRUNC:
		expp->nd_INT = (arith)(long)cf_val(expr);
		CutSize(expp);
		break;
	    case R_ROUND:
	    {
		double v = cf_val(expr);
		expp->nd_INT = (arith)(long)(v >= 0.0 ? v + 0.5 : v - 0.5);
		CutSize(expp);
		break;
	    }
	    case R_FLOOR:
	    {
		double v = cf_val(expr);
		long i = (long)v;
		if ((double)i > v) i--;
		expp->nd_INT = (arith)i;
		CutSize(expp);
		break;
	    }
	    case R_CEIL:
	    {
		double v = cf_val(expr);
		long i = (long)v;
		if ((double)i < v) i++;
		expp->nd_INT = (arith)i;
		CutSize(expp);
		break;
	    }
	    case R_POWER:
	    {
		double b = cf_val(expr), e = cf_val(expr2), r = 0.0;
		if (e == 0.0) r = 1.0;
		else if (b > 0.0) r = cf_exp(e * cf_ln(b));
		else if (b < 0.0 && (double)(long)e == e)
		{
			r = cf_exp(e * cf_ln(-b));
			if (((long)e) & 1L) r = -r;
		}
		cf_set_real(expp, r);
		break;
	    }
	    case R_ARCTAN2:
	    {
		double y = cf_val(expr), x = cf_val(expr2);
		double pi = 3.14159265358979323846, r = 0.0;
		if (x > 0.0) r = cf_atan(y / x);
		else if (x < 0.0) r = (y >= 0.0) ? cf_atan(y / x) + pi : cf_atan(y / x) - pi;
		else if (y > 0.0) r = pi * 0.5;
		else if (y < 0.0) r = -pi * 0.5;
		cf_set_real(expp, r);
		break;
	    }
	    case R_MIN:
	    case R_MAX:
		if (expp->nd_type == real_type)
		{
			double a = cf_val(expr), b = cf_val(expr2);
			cf_set_real(expp, (req == R_MIN) ? (a < b ? a : b) : (a > b ? a : b));
		}
		else
		{
			arith a = expr->nd_INT, b = expr2->nd_INT;
			expp->nd_INT = (req == R_MIN) ? (a < b ? a : b) : (a > b ? a : b);
			CutSize(expp);
		}
		break;
	    case R_UPCASE:
	    {
		arith c = expr->nd_INT;
		if (c >= 'a' && c <= 'z') c = c - 'a' + 'A';
		expp->nd_symb = STRING;
		expp->nd_INT = c;
		break;
	    }
	    case R_LOWERCASE:
	    {
		arith c = expr->nd_INT;
		if (c >= 'A' && c <= 'Z') c = c - 'A' + 'a';
		expp->nd_symb = STRING;
		expp->nd_INT = c;
		break;
	    }

	    case R_ORD:
	    case R_CHR:
		expp->nd_INT = expr->nd_INT;
		if (req == R_CHR) expp->nd_symb = STRING;
		CutSize(expp);
		break;

	    case R_LENGTH:
		/* Turbo Pascal: the length of a character string */
		expp->nd_INT = expr->nd_type->tp_psize;
		break;

	    case R_ODD:
		expp->nd_INT = (expr->nd_INT & 1);
		break;

	    case R_SIGN:
	    {
		double v = cf_val(expr);
		expp->nd_INT = (v > 0.0) ? (arith)1 : ((v < 0.0) ? (arith)-1 : (arith)0);
		break;
	    }

	    case R_SUCC:
	    {
		arith step = expr2 ? expr2->nd_INT : (arith)1;
		expp->nd_INT = (arith)((unsigned arith)expr->nd_INT + (unsigned arith)step);
		if(	/* Check overflow of subranges or enumerations */
			(expp->nd_type->tp_fund & T_SUBRANGE &&
				expp->nd_INT > expp->nd_type->sub_ub
			)
		   ||
			( expp->nd_type->tp_fund & T_ENUMERATION &&
				expp->nd_INT >= expp->nd_type->enm_ncst
			)
		  )
			node_warning(expp, "\"succ\": no successor");
		else CutSize(expp);
		break;
	    }

	    case R_PRED:
	    {
		arith step = expr2 ? expr2->nd_INT : (arith)1;
		expp->nd_INT = (arith)((unsigned arith)expr->nd_INT - (unsigned arith)step);
		if(	/* Check with lowerbound of subranges or enumerations */
			(expp->nd_type->tp_fund & T_SUBRANGE &&
				expp->nd_INT < expp->nd_type->sub_lb
			)
		   ||
			( expp->nd_type->tp_fund & T_ENUMERATION &&
				expp->nd_INT < expp->nd_type->enm_lb
			)
		  )
			node_warning(expp, "\"pred\": no predecessor");
		else CutSize(expp);
		break;
	    }

	    default:
		crash("(cstcall)");
	}
	FreeNode(expp->nd_left);
	FreeNode(expp->nd_right);
	expp->nd_right = expp->nd_left = NULLNODE;
}

void CutSize(struct node *expr)
{
	/* The constant value of the expression expr is made to conform
	 * to the size of the type of the expression
	 */
	arith o1 = expr->nd_INT;
	struct type *tp = BaseType(expr->nd_type);
	int size = tp->tp_size;
	long remainder = o1 & ~full_mask[size];

	assert(expr->nd_class == Value);

	if( tp->tp_fund & T_CHAR )	{
		if( o1 & (~full_mask[size] >> 1) ) 	{
			node_warning(expr, "overflow in character value");
			o1 &= 0177;
		}
	}
	else if( (remainder != 0 && remainder != ~full_mask[size]) ||
	    		((unsigned long)(o1 & full_mask[size]) == (1UL << (size * 8 - 1))) )	{
		/* integers in [-maxint .. maxint] */
		int nbits = (int) (sizeof(long) - size) * 8;

		/* overflow(expr); */
		/* sign bit of o1 in sign bit of mach_long */
		o1 = (arith)((unsigned long)o1 << nbits);
		/* shift back to get sign extension */
		o1 >>= nbits;
	}
	expr->nd_INT = o1;
}

void InitCst(void)
{
	int i = 0;
	arith bt = (arith)0;

	while( !(bt < 0) )	{
		bt = (arith) (((unsigned long) bt << 8) + 0377);
		i++;
		if( i == MAXSIZE + 1 )
			fatal("array full_mask too small for this machine");
		full_mask[i] = bt;
	}
	mach_long_sign = (long) (1UL << (sizeof(long) * 8 - 1));
	if( (size_t)int_size > sizeof(long) )
		fatal("sizeof (long) insufficient on this machine");

	max_int = full_mask[int_size] & ~(arith)(1UL << (int_size * 8 - 1));
	min_int = - max_int;
	if( (size_t)long_size <= sizeof(long) )	{
		max_long = full_mask[long_size] & ~(arith)(1UL << (long_size * 8 - 1));
		min_long = - max_long;
	}
	else	{
		max_long = max_int;
		min_long = min_int;
	}
	maxint_str = long2str(max_int, 10);
	maxint_str = strdup(maxint_str);
	wrd_bits = 8 * (int) word_size;
	if( !max_intset )
		max_intset = options['s'] ? ((wrd_bits > 128) ? wrd_bits - 1 : 127) : 255;
}
