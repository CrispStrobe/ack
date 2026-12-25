/* ARM constant tracking, magic division, narrow stores, and branch folding. */
#include "fn_internal.h"

/* Division by a constant: Hacker's Delight, chapter 10. An unsigned divisor is
 * less than 2^31. */
static bool magic_unsigned(unsigned long long d, unsigned long long *m, int *shift)
{
	/* the smallest p for which 2^p / d, rounded up, is good enough */
	unsigned long long two = 1ull << 32, q;
	int p;

	for (p = 0;; p++) {
		q = ((two << p) + d - 1) / d;		/* p + 32 bits */
		if (q * d - (two << p) <= (1ull << p))
			break;
	}
	*m = (unsigned long long) (q & 0xFFFFFFFFull);
	*shift = p;
	return q >= two;		/* the multiplier has 33 bits */
}

static long long magic_signed(long long d, int *shift)
{
	unsigned long long two31 = 1ull << 31, ad = d < 0 ? -(long long) d : d;
	unsigned long long t = two31 + (d < 0), anc = t - 1 - t % ad;
	int p = 31;
	unsigned long long delta, q1, r1, q2, r2;
	long long m;

	q1 = two31 / anc;
	r1 = two31 - q1 * anc;
	q2 = two31 / ad;
	r2 = two31 - q2 * ad;
	do {
		p++;
		q1 *= 2;
		r1 *= 2;
		if (r1 >= anc) {
			q1++;
			r1 -= anc;
		}
		q2 *= 2;
		r2 *= 2;
		if (r2 >= ad) {
			q2++;
			r2 -= ad;
		}
		delta = ad - r2;
	} while (q1 < delta || (q1 == delta && r1 == 0));
	m = (long long) (q2 + 1);
	if (m >= (long long) two31)
		m -= 1ll << 32;
	*shift = p - 32;
	return (long long) (d < 0 ? -m : m);
}

/* A load from a name */
bool armfn_symbol(const struct line *l, char *name, long long *offset)
{
	return l->kind == LOAD && armfn_named(l, name, offset);
}

/* Constants of eight bytes in .rom that only this file knows */
static struct constant {
	char name[16];
	unsigned word[2];
} *constant;
static int nconstants, constantsize;

/* Look at each line of the file: a label, and then its eight bytes. */
void armfn_find_constant(const char *s)
{
	static bool rom;
	static char name[16];
	unsigned long long v = 0;
	size_t n = strcspn(s, "\n");
	char *end;
	int i;

	if (strncmp(s, ".sect ", 6) == 0)
		rom = strcmp(s, ".sect .rom\n") == 0;
	if (*name != '\0' && strncmp(s, ".data8\t", 7) == 0) {
		v = strtoull(s + 7, &end, 0);
		if (end == s + 7 || *end != '\n')
			*name = '\0';
	} else if (*name != '\0' && strncmp(s, ".data1\t", 7) == 0) {
		end = (char *) s + 6;
		for (i = 0; i < 8 && *end == (i ? ',' : '\t'); i++)
			v |= (unsigned long long) (strtoul(end + 1, &end, 0) & 0xFF) << 8 * i;
		if (i < 8 || *end != '\n')
			*name = '\0';
	} else
		*name = '\0';
	if (*name != '\0') {
		if (nconstants == constantsize) {
			constantsize = constantsize ? 2 * constantsize : 64;
			constant = realloc(constant, constantsize * sizeof *constant);
			if (constant == 0) {
				fprintf(stderr, "out of memory\n");
				exit(1);
			}
		}
		strcpy(constant[nconstants].name, name);
		constant[nconstants].word[0] = v & 0xFFFFFFFFul;
		constant[nconstants++].word[1] = v >> 32;
	}
	*name = '\0';
	if (rom && strncmp(s, "__II", 4) == 0 && s[n - 1] == ':' && n < sizeof name) {
		memcpy(name, s, n - 1);
		name[n - 1] = '\0';
	}
}

/* Bytes of MOV Rd,#n with its literal */
int armfn_size_of(unsigned long n)
{
	int i;
	unsigned long m = ~n & 0xFFFFFFFFul;

	for (i = 0; i < 16; i++) {
		if (n <= 255 || m <= 255)
			return 4;
		n = (n << 2 | n >> 30) & 0xFFFFFFFFul;
		m = (m << 2 | m >> 30) & 0xFFFFFFFFul;
	}
	return 8;
}

void armfn_constant_loads(void)
{
	char name[MAXTEXT], s[2 * MAXTEXT];
	long long offset;
	int i, k;

	for (i = 0; i < armfn_nlines; i++) {
		if (!armfn_symbol(&armfn_line[i], name, &offset) || (offset != 0 && offset != 4))
			continue;
		for (k = nconstants - 1; k >= 0; k--)
			if (strcmp(constant[k].name, name) == 0)
				break;
		/* ADR, LDMIA and the literal of ADR are 12 bytes. */
		if (k < 0 || armfn_size_of(constant[k].word[0]) + armfn_size_of(constant[k].word[1]) > 12)
			continue;
		sprintf(s, "MOV R%d,#%ld", armfn_line[i].reg[0],
		    (long) (constant[k].word[offset / 4] ^ 0x80000000ul) - 0x7FFFFFFFL - 1);
		armfn_set(&armfn_line[i], s);
	}
	armfn_analyze();
}

int armfn_put(int at, const char *s)
{
	armfn_insert(at, s);
	return at + 1;
}

/* The value of MOV or MVN R,#n, as 32 bits with a sign */
bool armfn_loads_number(const struct line *l, long long *n)
{
	bool not = armfn_is(l, "MVN", 1);

	if ((!not && !armfn_is(l, "MOV", 1)) || !armfn_number(l, n))
		return false;
	if (not)
		*n = ~*n;
	if (*n > 0x7FFFFFFFL)
		*n -= 0x7FFFFFFFL + 1L + 0x7FFFFFFFL + 1L;
	return true;
}

/* n = (2 ** step + 1) * 2 ** scale, or with -step: (2 ** -step - 1) * 2 ** scale,
 * or with step 0: 2 ** scale */
static bool times(long long n, int *step, int *scale)
{
	int k;

	if (n <= 0)
		return false;
	for (*scale = 0; (n & 1) == 0; n >>= 1)
		++*scale;
	*step = 0;
	if (n == 1)
		return true;
	for (k = 1; k < 31; k++) {
		if (n == (1LL << k) + 1) {
			*step = k;
			return true;
		}
		if (n == (1LL << k) - 1) {
			*step = -k;
			return true;
		}
	}
	return false;
}

/* Is a signed number a multiple of 2 ** k? The low bits tell it.
 * MOV Ra,Rx,ASR#31 : ADD Rb,Rx,Ra,LSR#32-k : MOV Rc,Rb,ASR#k :
 * SUB Rd,Rx,Rc,LSL#k : CMP Rd,#0 : BEQ or BNE */
void armfn_multiples(void)
{
	char s[2 * MAXTEXT];
	long long n;
	int i, k, x;

	for (i = 0; i + 5 < armfn_nlines; i++) {
		struct line *l = &armfn_line[i];

		if (!armfn_is(l, "MOV", 2) || strcmp(l->text + 7, ",ASR#31") != 0
		    || !armfn_is(l + 1, "ADD", 3) || !armfn_is(l + 2, "MOV", 2) || !armfn_is(l + 3, "SUB", 3)
		    || !armfn_is(l + 4, "CMP", 1) || !armfn_number(l + 4, &n) || n != 0
		    || l[5].kind != BRANCH || (strncmp(l[5].text, "BEQ ", 4) != 0
			&& strncmp(l[5].text, "BNE ", 4) != 0))
			continue;
		x = l->reg[1];
		if (sscanf(l[2].text + 7, ",ASR#%d", &k) != 1 || k < 1 || k > 8)
			continue;
		sprintf(s, ",LSR#%d", 32 - k);
		if (strcmp(l[1].text + 9, s) != 0)
			continue;
		sprintf(s, ",ASR#%d", k);
		if (strcmp(l[2].text + 7, s) != 0)
			continue;
		sprintf(s, ",LSL#%d", k);
		if (strcmp(l[3].text + 9, s) != 0)
			continue;
		if (l->reg[0] == x || l[1].reg[1] != x || l[1].reg[2] != l->reg[0]
		    || l[2].reg[1] != l[1].reg[0] || l[1].reg[0] == x || l[2].reg[0] == x
		    || l[3].reg[1] != x || l[3].reg[2] != l[2].reg[0]
		    || l[4].reg[0] != l[3].reg[0]
		    || (l[5].live & (FLAGS | BIT(l->reg[0]) | BIT(l[1].reg[0])
			| BIT(l[2].reg[0]) | (l[3].reg[0] == x ? 0 : BIT(l[3].reg[0])))))
			continue;
		if (l[3].reg[0] == x && (l[5].live & BIT(x)))
			continue;
		sprintf(s, "TST R%d,#%d", x, (1 << k) - 1);
		armfn_set(l + 4, s);
		for (k = 3; k >= 0; k--)
			armfn_erase(i + k);
		armfn_analyze();
	}
}

void armfn_list(char *s, unsigned regs)
{
	int r;

	for (r = 0; r < 16; r++)
		if (regs & BIT(r))
			s += sprintf(s, "%sR%d", s[-1] == '{' ? "" : ",", r);
	strcpy(s, "}");
}

/* A register for the quotient of line q until the lines at .. end, which
 * divide the same number again: its own, or a free one, or -1 */
static int kept_quotient(int q, int at, int end, int x, int reg)
{
	static const int others[] = { 1, 11, 2, 0, 8, -1 };
	unsigned defs = 0, all = armfn_line[q].live;
	int k;

	for (k = q + 1; k < at; k++) {
		if (armfn_ends_block(&armfn_line[k]))
			return -1;
		defs |= armfn_line[k].defs;
		all |= armfn_line[k].defs | armfn_line[k].uses | armfn_line[k].live;
	}
	if (defs & BIT(x))
		return -1;
	/* the call at the end goes away */
	for (; k < end; k++) {
		defs |= armfn_line[k].defs;
		all |= armfn_line[k].defs | armfn_line[k].uses;
	}
	if (!(defs & BIT(reg)))
		return reg;
	for (k = 0; others[k] >= 0; k++)
		if (others[k] != x && !(all & BIT(others[k])))
			return others[k];
	return -1;
}


void armfn_divisions(void)
{
	enum { MAXKNOWN = 8 };
	struct { int at, x, reg; long long d; bool is_signed; } known[MAXKNOWN];
	int nknown = 0;
	int i, at, x, hi, lo, tmp, shift, step, scale;
	unsigned live;
	long long d, m;
	bool is_signed, add;
	char s[2 * MAXTEXT];

	for (i = 2; i < armfn_nlines; i++) {
		struct line *push;
		unsigned rest;
		int first, k, r, q;

		if (armfn_line[i].kind != CALL || (strcmp(armfn_line[i].target, ".dvu") != 0
		    && strcmp(armfn_line[i].target, ".dvi") != 0) || armfn_line[i - 1].kind != PUSH)
			continue;
		is_signed = armfn_line[i].target[3] == 'i';
		if (!armfn_loads_number(&armfn_line[i - 2], &d))
			continue;
		if (armfn_line[i - 1].reg[1] != armfn_line[i - 2].reg[0])
			continue;
		if (armfn_line[i - 1].nregs > 2) {
			at = i - 2;
			push = &armfn_line[i - 1];
			first = 2;
		} else if (i > 2 && armfn_line[i - 3].kind == PUSH) {
			at = i - 3;
			push = &armfn_line[i - 3];
			first = 1;
		} else
			continue;
		x = push->reg[first];
		/* the others in the list stay on the stack */
		rest = 0;
		for (k = 1; k < push->nregs; k++) {
			if (k > 1 && push->reg[k] <= push->reg[k - 1])
				break;
			if (k > first)
				rest |= BIT(push->reg[k]);
		}
		if (k < push->nregs)
			continue;
		if (x >= SP || (is_signed ? d > -2 && d < 2 : d < 2)
		    || d == -0x7FFFFFFFL - 1)
			continue;
		live = armfn_line[i].live;
		/* the register of the divisor can be used after this */
		if (live & BIT(armfn_line[i - 2].reg[0]) & ~(BIT(2) | BIT(3)))
			continue;
		/* the same division before, with a quotient that is still there */
		r = -1;
		for (q = nknown - 1; q >= 0; q--)
			if (known[q].x == x && known[q].d == d && known[q].is_signed == is_signed)
				break;
		if (q >= 0 && (r = kept_quotient(known[q].at, at, i, x, known[q].reg)) >= 0
		    && r != known[q].reg) {
			sprintf(s, "MOV R%d,R%d", r, known[q].reg);
			armfn_insert(known[q].at + 1, s);
			for (k = 0; k < nknown; k++)
				if (known[k].at > known[q].at)
					known[k].at++;
			i++;
			at++;
		}
		while (i >= at)
			armfn_erase(i--);
		if (rest != 0) {
			strcpy(s, "STMFD R12<,{");
			armfn_list(s + strlen(s), rest);
			at = armfn_put(at, s);
		}

		/* the call changed R0-R3 and R11 */
		hi = x == 3 ? 1 : 3;
		lo = x == 0 ? 11 : 0;
		tmp = x == 2 ? (hi == 1 ? 11 : 1) : 2;
		if (r >= 0) {
			if (r != hi) {
				sprintf(s, "MOV R%d,R%d", hi, r);
				at = armfn_put(at, s);
			}
		} else if (is_signed) {
			m = magic_signed(d, &shift);
			sprintf(s, "MOV R%d,#%lld", lo, m);
			at = armfn_put(at, s);
			sprintf(s, "SMULL R%d,R%d,R%d,R%d", lo, hi, lo, x);
			at = armfn_put(at, s);
			if (d > 0 && m < 0) {
				sprintf(s, "ADD R%d,R%d,R%d", hi, hi, x);
				at = armfn_put(at, s);
			} else if (d < 0 && m > 0) {
				sprintf(s, "SUB R%d,R%d,R%d", hi, hi, x);
				at = armfn_put(at, s);
			}
			if (shift > 0) {
				sprintf(s, "MOV R%d,R%d,ASR#%d", hi, hi, shift);
				at = armfn_put(at, s);
			}
			sprintf(s, "ADD R%d,R%d,R%d,LSR#31", hi, hi, hi);
			at = armfn_put(at, s);
		} else {
			unsigned long long u;

			add = magic_unsigned((unsigned long long) d & 0xFFFFFFFFull, &u, &shift);
			m = u > 0x7FFFFFFFull ? -(long long) (0xFFFFFFFFull - u) - 1 : (long long) u;
			sprintf(s, "MOV R%d,#%lld", lo, m);
			at = armfn_put(at, s);
			sprintf(s, "UMULL R%d,R%d,R%d,R%d", lo, hi, lo, x);
			at = armfn_put(at, s);
			if (add) {
				sprintf(s, "SUB R%d,R%d,R%d", lo, x, hi);
				at = armfn_put(at, s);
				sprintf(s, "ADD R%d,R%d,R%d,LSR#1", hi, hi, lo);
				at = armfn_put(at, s);
				shift--;
			}
			if (shift > 0) {
				sprintf(s, "MOV R%d,R%d,LSR#%d", hi, hi, shift);
				at = armfn_put(at, s);
			}
		}
		if (r < 0) {
			if (nknown == MAXKNOWN)
				memmove(known, known + 1, --nknown * sizeof *known);
			known[nknown].at = at - 1;
			known[nknown].x = x;
			known[nknown].d = d;
			known[nknown].is_signed = is_signed;
			known[nknown++].reg = hi;
		}
		if ((live & BIT(2)) && times(d, &step, &scale)) {
			/* the divisor is (2 ** step +- 1) * 2 ** scale */
			int from = hi;

			if (step != 0) {
				sprintf(s, "%s R%d,R%d,R%d,LSL#%d", step > 0 ? "ADD" : "RSB",
				    tmp, hi, hi, step > 0 ? step : -step);
				at = armfn_put(at, s);
				from = tmp;
			}
			sprintf(s, scale > 0 ? "SUB R2,R%d,R%d,LSL#%d" : "SUB R2,R%d,R%d",
			    x, from, scale);
			at = armfn_put(at, s);
		} else if (live & BIT(2)) {
			sprintf(s, "MOV R%d,#%lld", lo, d);
			at = armfn_put(at, s);
			sprintf(s, "MUL R%d,R%d,R%d", tmp, lo, hi);
			at = armfn_put(at, s);
			sprintf(s, "SUB R2,R%d,R%d", x, tmp);
			at = armfn_put(at, s);
		}
		if (hi != 3 && (live & BIT(3))) {
			sprintf(s, "MOV R3,R%d", hi);
			at = armfn_put(at, s);
		}
		armfn_analyze();
		i = at;
	}
}

/* Only the low bits of a register are stored: do not clear the others. */
void armfn_narrow_stores(void)
{
	int i, k, t, x, bits;
	char zero[16], left[16], right[2][16];
	bool pair;

	for (i = 1; i < armfn_nlines; i++) {
		if (armfn_line[i].kind != STORE || armfn_line[i].conditional)
			continue;
		if (strncmp(armfn_line[i].text, "STR.B ", 6) == 0)
			bits = 24;
		else if (strncmp(armfn_line[i].text, "STRH ", 5) == 0)
			bits = 16;
		else
			continue;
		t = armfn_line[i].reg[0];
		for (k = 1; k < armfn_line[i].nregs; k++)
			if (armfn_line[i].reg[k] == t)
				break;
		if (k < armfn_line[i].nregs)
			continue;
		for (k = i - 1; k >= 0 && !armfn_ends_block(&armfn_line[k])
		    && !((armfn_line[k].defs | armfn_line[k].uses) & BIT(t)); k--)
			;
		if (k < 0 || !armfn_is(&armfn_line[k], bits == 24 && strncmp(armfn_line[k].text, "AND", 3) == 0
		    ? "AND" : "MOV", 2) || armfn_line[k].reg[0] != t || armfn_last_use(k, t) != i)
			continue;
		sprintf(zero, ",#255");
		sprintf(left, ",LSL#%d", bits);
		sprintf(right[0], ",ASR#%d", bits);
		sprintf(right[1], ",LSR#%d", bits);
		x = armfn_line[k].reg[1];
		pair = false;
		if (strcmp(armfn_line[k].text + 7, zero) == 0 && armfn_line[k].text[0] == 'A')
			;
		else if ((strcmp(armfn_line[k].text + 7, right[0]) == 0
			|| strcmp(armfn_line[k].text + 7, right[1]) == 0) && k > 0
		    && armfn_is(&armfn_line[k - 1], "MOV", 2) && strcmp(armfn_line[k - 1].text + 7, left) == 0
		    && armfn_line[k - 1].reg[0] == x && (x == t || !(armfn_line[k].live & BIT(x)))) {
			pair = true;
			x = armfn_line[k - 1].reg[1];
		} else
			continue;
		{
			int j;

			for (j = k + 1; j < i; j++)
				if (armfn_line[j].defs & BIT(x))
					break;
			if (x >= SP)
				continue;
			if (j < i) {
				if (pair) {
					char mov[2 * MAXTEXT];

					sprintf(mov, "MOV R%d,R%d", t, x);
					armfn_set(&armfn_line[k], mov);
					armfn_erase(k - 1);
					i--;
					armfn_analyze();
				}
				continue;
			}
		}
		armfn_line[i].reg[0] = x;
		armfn_masks(&armfn_line[i]);
		armfn_erase(k);
		i--;
		if (pair) {
			armfn_erase(k - 1);
			i--;
		}
		armfn_analyze();
	}
}

/* The first test of a loop that counts: MOV R,#n : CMP R,#m : Bcc */
/* Does the branch go, after a comparison of n with m? */
bool armfn_outcome(const struct line *b, long long n, long long m, bool *taken)
{
	static const char *const armfn_list[] = { "BGE", "BGT", "BLE", "BLT", "BEQ", "BNE", 0 };
	char name[4];

	memcpy(name, b->text, 3);
	name[3] = '\0';
	switch (b->text[3] == ' ' ? armfn_find(name, armfn_list) : -1) {
	case 0: *taken = n >= m; break;
	case 1: *taken = n > m; break;
	case 2: *taken = n <= m; break;
	case 3: *taken = n < m; break;
	case 4: *taken = n == m; break;
	case 5: *taken = n != m; break;
	default: return false;
	}
	return true;
}


void armfn_known_tests(void)
{
	int i;
	long long n, m;
	bool taken;
	char s[2 * MAXTEXT];

	for (i = 0; i + 2 < armfn_nlines; i++) {
		struct line *b = &armfn_line[i + 2];

		if (!armfn_loads_number(&armfn_line[i], &n) || !armfn_is(&armfn_line[i + 1], "CMP", 1)
		    || armfn_line[i + 1].reg[0] != armfn_line[i].reg[0] || !armfn_number(&armfn_line[i + 1], &m)
		    || b->kind != BRANCH || !b->conditional || (b->live & FLAGS))
			continue;
		if (!armfn_outcome(b, n, m, &taken))
			continue;
		if (taken) {
			sprintf(s, "BAL %s", b->target);
			armfn_set(b, s);
		} else
			armfn_erase(i + 2);
		armfn_erase(i + 1);
		armfn_analyze();
	}
}

/* Labels that no branch uses would only hide what is next to each other. */
/* Remove what cannot be reached, branches to a branch, and branches to the
 * next line. */
static void straighten(void)
{
	int i, k, n;
	bool changed;

	do {
		changed = false;
		for (i = 0; i < armfn_nlines; i++) {
			struct line *l = &armfn_line[i];

			if (l->kind == RETURN || (l->kind == BRANCH && !l->conditional))
				while (i + 1 < armfn_nlines && armfn_line[i + 1].kind != LABEL) {
					armfn_erase(i + 1);
					changed = true;
				}
		}
		if (!armfn_analyze())
			return;
		for (i = 0; i < armfn_nlines; i++) {
			struct line *l = &armfn_line[i];

			if (l->kind != BRANCH || l->table)
				continue;
			k = l->to;
			for (n = 0; n < 8; n++) {
				while (k + 1 < armfn_nlines && armfn_line[k].kind == LABEL)
					k++;
				if (armfn_line[k].kind != BRANCH || armfn_line[k].conditional || armfn_line[k].table
				    || armfn_line[k].to == l->to)
					break;
				k = armfn_line[k].to;
				strcpy(strchr(l->text, ' ') + 1, armfn_line[k].target);
				strcpy(l->target, armfn_line[k].target);
				changed = true;
			}
			for (k = i + 1; k < armfn_nlines && armfn_line[k].kind == LABEL; k++)
				if (strcmp(armfn_line[k].target, l->target) == 0)
					break;
			if (k < armfn_nlines && armfn_line[k].kind == LABEL) {
				armfn_erase(i--);
				changed = true;
			}
			if (changed && !armfn_analyze())
				return;
		}
	} while (changed);
	armfn_unused_labels();
}

/* The line in the same block that puts a number in register r, which is still
 * there before line at; or -1. */
int armfn_number_from(int at, int r, long long *n)
{
	int i;

	for (i = at - 1; i >= 0 && !armfn_ends_block(&armfn_line[i]); i--)
		if (armfn_line[i].defs & BIT(r))
			return !armfn_line[i].conditional && armfn_loads_number(&armfn_line[i], n) ? i : -1;
	return -1;
}

/* The same if the number is needed after the test, as in a loop that counts */
static bool known_entry(int i, int r, long long m)
{
	int k;
	long long n;
	bool taken, any = false;
	char s[2 * MAXTEXT];

	for (k = 1; k < armfn_nlines; k++) {
		if (armfn_line[k].kind != BRANCH || armfn_line[k].conditional || armfn_line[k].table
		    || armfn_line[k].to != i || armfn_number_from(k, r, &n) < 0
		    || !armfn_outcome(&armfn_line[i + 2], n, m, &taken) || !taken)
			continue;
		sprintf(s, "BAL %s", armfn_line[i + 2].target);
		armfn_set(&armfn_line[k], s);
		armfn_analyze();
		any = true;
	}
	return any;
}

/* A label with a comparison and a branch: if a number is known where the
 * code comes from, it can go straight to the end of the branch. */
void armfn_known_branches(void)
{
	static int names;
	int i, k;
	long long n, m;
	bool taken, any = false;
	char s[2 * MAXTEXT], next[16];

	for (i = 1; i + 3 < armfn_nlines; i++) {
		int r;

		if (armfn_line[i].kind != LABEL || !armfn_is(&armfn_line[i + 1], "CMP", 1)
		    || !armfn_number(&armfn_line[i + 1], &m) || armfn_line[i + 2].kind != BRANCH
		    || !armfn_line[i + 2].conditional || armfn_line[i + 2].table
		    || !armfn_outcome(&armfn_line[i + 2], 0, 0, &taken))
			continue;
		r = armfn_line[i + 1].reg[0];
		if (armfn_line[i + 2].live & FLAGS)
			continue;
		if (armfn_line[i + 2].live & BIT(r)) {
			if (known_entry(i, r, m))
				any = true;
			continue;
		}
		*next = '\0';
		for (k = 1; k < armfn_nlines; k++) {
			bool falls = k == i;

			if (!falls && (armfn_line[k].kind != BRANCH || armfn_line[k].conditional
			    || armfn_line[k].table || armfn_line[k].to != i))
				continue;
			if (!armfn_loads_number(&armfn_line[k - 1], &n) || armfn_line[k - 1].reg[0] != r
			    || armfn_line[k - 1].conditional)
				continue;
			armfn_outcome(&armfn_line[i + 2], n, m, &taken);
			if (!taken && *next == '\0') {
				sprintf(next, "Ir%d", ++names);
				sprintf(s, "%s:", next);
				armfn_insert(i + 3, s);
				if (k > i)
					k++;
			}
			sprintf(s, "BAL %s", taken ? armfn_line[i + 2].target : next);
			if (falls) {
				armfn_set(&armfn_line[k - 1], s);	/* the label is next */
			} else {
				armfn_set(&armfn_line[k], s);
				armfn_erase(k - 1);
				if (k <= i)
					i--;
				k--;
			}
			any = true;
			armfn_analyze();
		}
	}
	if (any)
		straighten();
}

/* A small number that one instruction uses becomes a part of it. */
void armfn_small_numbers(void)
{
	static const char *const ops[] = {
		"ADD", "SUB", "RSB", "AND", "ORR", "EOR", "ADC", "SBC", "RSC", "BIC", 0
	};
	static const char *const swapped[] = {
		"ADD", "RSB", "SUB", "AND", "ORR", "EOR", "ADC", "RSC", "SBC", 0
	};
	char s[2 * MAXTEXT], op[4];
	int i, k, t, use, o;
	long long n;

	for (i = 0; i < armfn_nlines; i++) {
		struct line *u;
		bool flags;

		if (!armfn_loads_number(&armfn_line[i], &n) || armfn_line[i].conditional || n < 0 || n > 255
		    || (armfn_line[i].defs & FLAGS))
			continue;
		t = armfn_line[i].reg[0];
		use = armfn_last_use(i, t);
		if (use <= i || armfn_modified(i, use, t))
			continue;
		for (k = i + 1; k < use; k++)
			if (armfn_line[k].uses & BIT(t))
				break;
		u = &armfn_line[use];
		if (k < use || u->conditional)
			continue;
		if (armfn_is(u, "CMP", 2) && strlen(u->text) == 7) {
			if (u->reg[1] != t || u->reg[0] == t)
				continue;
			sprintf(s, "CMP R%d,#%lld", u->reg[0], n);
		} else {
			memcpy(op, u->text, 3);
			op[3] = '\0';
			o = armfn_find(op, ops);
			flags = u->text[3] == '.';
			if (o < 0 || u->kind != ALU
			    || strcmp(u->text + 3, flags ? ".S \1,\2,\3" : " \1,\2,\3") != 0
			    || u->reg[1] == u->reg[2]
			    /* the assembler leaves out ADD R1,R1,#0 */
			    || (n == 0 && o < 3))
				continue;
			if (u->reg[2] == t)
				k = u->reg[1];
			else if (swapped[o] == 0)
				continue;
			else {
				strcpy(op, swapped[o]);
				k = u->reg[2];
			}
			sprintf(s, "%s%s R%d,R%d,#%lld", op, flags ? ".S" : "", u->reg[0], k, n);
		}
		armfn_set(u, s);
		armfn_erase(i--);
		armfn_analyze();
	}
}

/* Operations with 0, as one half of 64 bits often has them, and values that
 * nothing uses */
void armfn_zeros(void)
{
	static const char *const same[] = { "ADD", "SUB", "ORR", "EOR", "BIC", 0 };
	char s[2 * MAXTEXT], op[4];
	long long n, offset;
	int i;

	for (i = armfn_nlines - 1; i >= 0; i--) {
		struct line *l = &armfn_line[i];
		bool frame = l->kind == LOAD && l->nregs == 2 && l->reg[1] == FP
		    && (armfn_word(l, LOAD, &offset) || armfn_part(l, &offset) != 0);

		if (l->conditional)
			continue;
		if (l->nregs > 0 && l->reg[0] < SP && (l->kind == ALU || frame)
		    && armfn_computes(l) && !(l->live & BIT(l->reg[0]))) {
			armfn_erase(i);
			armfn_analyze();
			continue;
		}
		if (l->kind != ALU || l->nregs != 2 || !armfn_number(l, &n) || n != 0
		    || l->reg[0] >= SP || l->reg[1] >= SP)
			continue;
		memcpy(op, l->text, 3);
		op[3] = '\0';
		if (armfn_is(l, op, 2) && armfn_find(op, same) >= 0)
			sprintf(s, "MOV R%d,R%d", l->reg[0], l->reg[1]);
		else if (armfn_is(l, "AND", 2))
			sprintf(s, "MOV R%d,#0", l->reg[0]);
		else if (i > 0 && strncmp(l->text, "SBC.S ", 6) == 0
		    && !(l->live & BIT(l->reg[0])) && armfn_is(&armfn_line[i - 1], "CMP", 1)
		    && armfn_number(&armfn_line[i - 1], &n) && n == 0) {
			/* no borrow from the low word */
			sprintf(s, "CMP R%d,#0", l->reg[1]);
			armfn_set(l, s);
			armfn_erase(i - 1);
			armfn_analyze();
			continue;
		} else
			continue;
		armfn_set(l, s);
		armfn_analyze();
	}
}

void armfn_unused_labels(void)
{
	int i, k;
	bool *used = calloc(armfn_nlines + 1, sizeof *used);

	if (used == 0)
		return;
	for (i = 0; i < armfn_nlines; i++)
		if (armfn_line[i].kind == BRANCH) {
			/* of several labels, use the last */
			for (k = armfn_line[i].to; k + 1 < armfn_nlines && armfn_line[k + 1].kind == LABEL; k++)
				;
			if (armfn_line[i].table)
				k = armfn_line[i].to;
			if (k != armfn_line[i].to) {
				strcpy(strchr(armfn_line[i].text, ' ') + 1, armfn_line[k].target);
				strcpy(armfn_line[i].target, armfn_line[k].target);
				armfn_line[i].to = k;
			}
			used[k] = true;
		}
	for (i = k = 0; i < armfn_nlines; i++)
		if (armfn_line[i].kind != LABEL || used[i])
			armfn_line[k++] = armfn_line[i];
	armfn_nlines = k;
	free(used);
	armfn_analyze();
}

/* The frame */

