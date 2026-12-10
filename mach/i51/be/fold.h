/*
 * i51 back end: constant folding (I51-PLAN M3.15). Included by be.c.
 *
 * With -O2 and up ego propagates constants into expressions (ud, cs: the
 * i51 machine description, util/ego/descr/i51.descr), but leaves the
 * operations on them: "loc 65535; loc 3; mlu 2", "loc 16384; loc 2;
 * loc 1; cii", "loc 1; loc 1; beq *3". be folds them before it emits
 * anything, the way the runtime would compute them: words wrap at 16
 * bits, longs at 32, a conversion to a byte zero- or sign-extends its low
 * byte (libem .cii/.cuu). A branch that becomes unconditional is a bra,
 * one that never jumps goes, and so does the code from a bra up to the
 * label it jumps to when no other label lies between.
 *
 * Folded: adi adu sbi sbu mli mlu and ior xor sli slu sri sru dvu rmu dvi
 * rmi (truncating toward zero, as the runtime does), ngi com cmi cmu cms
 * of 2 and 4 bytes, cii ciu cui cuu between 1, 2 and 4 bytes, beq bne blt
 * ble bgt bge and zeq zne zlt zle zgt zge. Nothing that would trap (a division by zero,
 * a shift out of range) is folded.
 */

/* The next instruction with code after body[i] in a straight line:
 * lin and lni are skipped, anything else (a label, a pseudo) stops. */
static long fold_next(size_t i)
{
	for (i++; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type != EM_MNEM)
			return -1;
		if (p->em_opcode != op_lin && p->em_opcode != op_lni && p->em_opcode != op_nop)
			return (long)i;
	}
	return -1;
}

/* body[i] is a constant: loc (2 bytes) or ldc (4); its value in *v. */
static int fold_const(long i, int size, unsigned long* v)
{
	struct e_instr* p;
	if (i < 0)
		return 0;
	p = &body[i];
	if (p->em_type != EM_MNEM || p->em_argtype != cst_ptyp)
		return 0;
	if (size == 2 && p->em_opcode == op_loc)
	{
		*v = (unsigned long)p->em_cst & 0xffff;
		return 1;
	}
	if (size == 4 && p->em_opcode == op_ldc)
	{
		*v = (unsigned long)p->em_cst & 0xffffffffUL;
		return 1;
	}
	return 0;
}

static void fold_nop(long i)
{
	body[i].em_opcode = op_nop;
	body[i].em_argtype = 0;
}

/* body[i] becomes the constant v of size bytes. */
static void fold_set(long i, int size, unsigned long v)
{
	body[i].em_type = EM_MNEM;
	body[i].em_opcode = size == 4 ? op_ldc : op_loc;
	body[i].em_argtype = cst_ptyp;
	body[i].em_cst = size == 4 ? (arith)(long)(int32_t)(uint32_t)v : (arith)(v & 0xffff);
}

static long fold_signed(unsigned long v, int size)
{
	return size == 4 ? (long)(int32_t)(uint32_t)v : (long)(int16_t)(uint16_t)v;
}

/* x op y in size bytes; 0 if not folded. */
static int fold_binary(int op, int size, unsigned long x, unsigned long y, unsigned long* r)
{
	unsigned long mask = size == 4 ? 0xffffffffUL : 0xffffUL;
	long sx = fold_signed(x, size), sy = fold_signed(y, size);
	switch (op)
	{
		case op_adi: case op_adu: *r = x + y; break;
		case op_sbi: case op_sbu: *r = x - y; break;
		case op_mli: case op_mlu: *r = (x * y) & mask; break;
		case op_and: *r = x & y; break;
		case op_ior: *r = x | y; break;
		case op_xor: *r = x ^ y; break;
		case op_dvu: case op_rmu:
			if (!y)
				return 0;
			*r = op == op_dvu ? x / y : x % y;
			break;
		case op_dvi: case op_rmi:
			/* the runtime truncates toward zero, as C does; not the
			 * one quotient that does not fit */
			if (sy == 0 || (sy == -1 && sx == (size == 4 ? -2147483647L - 1 : -32768L)))
				return 0;
			*r = op == op_dvi ? (unsigned long)(sx / sy) : (unsigned long)(sx % sy);
			break;
		case op_cmi: *r = sx < sy ? 0xffffUL : sx > sy; return 1;
		case op_cmu: case op_cms: *r = x < y ? 0xffffUL : x > y; return 1;
		default: return 0;
	}
	*r &= mask;
	return 1;
}

/* x shifted by n (a word) in size bytes; 0 if not folded. */
static int fold_shift(int op, int size, unsigned long x, unsigned long n, unsigned long* r)
{
	unsigned long mask = size == 4 ? 0xffffffffUL : 0xffffUL;
	if (n >= (unsigned long)size * 8)
		return 0;
	switch (op)
	{
		case op_sli: case op_slu: *r = (x << n) & mask; return 1;
		case op_sru: *r = x >> n; return 1;
		case op_sri: *r = (unsigned long)(fold_signed(x, size) >> n) & mask; return 1;
	}
	return 0;
}

/* A conversion of v from s1 to s2 bytes, as libem .cii (sign) and .cuu
 * (zero) compute it. */
static unsigned long fold_convert(int sign, int s1, int s2, unsigned long v)
{
	if (s1 == 1)
		v = sign && (v & 0x80) ? (v & 0xff) | 0xff00 : v & 0xff;
	if (s1 <= 2)
		v = sign && (v & 0x8000) ? (v & 0xffff) | 0xffff0000UL : v & 0xffff;
	if (s2 == 2)
		v &= 0xffff;
	else if (s2 == 1)
		v = sign && (v & 0x80) ? (v & 0xff) | 0xff00 : v & 0xff;
	return v;
}

/* Whether a branch op on a (beq ...) or a against 0 (zeq ...) jumps. */
static int fold_jumps(int op, long a, long b)
{
	switch (op)
	{
		case op_beq: case op_zeq: return a == b;
		case op_bne: case op_zne: return a != b;
		case op_blt: case op_zlt: return a < b;
		case op_ble: case op_zle: return a <= b;
		case op_bgt: case op_zgt: return a > b;
		case op_bge: case op_zge: return a >= b;
	}
	return -1;
}

/* After a bra at i: the code up to its label goes, and the bra with it,
 * if nothing else (another label, a pseudo) lies between. */
static void fold_dead(long i)
{
	size_t j;
	label l = body[i].em_ilb;
	for (j = i + 1; j < nbody; j++)
	{
		struct e_instr* p = &body[j];
		if (p->em_type == EM_DEFILB && p->em_ilb == l)
			break;
		if (p->em_type != EM_MNEM)
			return;
	}
	if (j == nbody)
		return;
	for (j = i; body[j].em_type != EM_DEFILB; j++)
		if (body[j].em_opcode != op_lin && body[j].em_opcode != op_lni)
			fold_nop(j);
}

/* A store to a local that the procedure never reads goes (asp): ego
 * propagates the value and leaves the store. Not in a procedure that
 * takes a local's address. */
static int fold_stores(void)
{
	size_t i, j, from = 0;
	int changed = 0;
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_PSEU && p->em_opcode == ps_pro)
			from = i;
		if (p->em_type != EM_MNEM || p->em_opcode != op_stl || p->em_argtype != cst_ptyp
		    || p->em_cst >= 0)
			continue;
		for (j = from; j < nbody; j++)
		{
			struct e_instr* q = &body[j];
			arith o;
			int sz;
			if (q->em_type == EM_PSEU && q->em_opcode == ps_end)
				break;
			if (q->em_type != EM_MNEM || j == i)
				continue;
			if (q->em_opcode == op_lal || q->em_opcode == op_lxl || q->em_opcode == op_lxa
			    || q->em_opcode == op_lor || q->em_opcode == op_gto)
				break; /* (another frame may read it) */
			if (q->em_argtype != cst_ptyp)
				continue;
			switch (q->em_opcode)
			{
				case op_lol: case op_inl: case op_del: case op_lil: case op_sil: sz = 2; break;
				case op_ldl: sz = 4; break;
				default: continue;
			}
			o = q->em_cst;
			if (o < p->em_cst + 2 && o + sz > p->em_cst)
				break;
		}
		if (j < nbody && body[j].em_type == EM_PSEU && body[j].em_opcode == ps_end)
		{
			p->em_opcode = op_asp;
			p->em_cst = 2;
			changed = 1;
		}
	}
	return changed;
}

/*
 * A local word or byte stored once from a constant (loc K; stl n, zrl n
 * or loc K; lal n; sti 1) in the procedure's first straight-line code
 * (no label or branch before it), and otherwise only read after (lol n,
 * lal n; loi 1): each read becomes the constant, and the store goes (ego
 * does this at -O2 and up; this is the case "int k = 3;"). Not in a
 * procedure that takes a local's address (lal but for a byte's loi 1 or
 * sti 1) or reaches another frame. Its register message (mes 3) goes
 * too: it is no candidate any more.
 */
static long fold_prev(long i);

/* body[i] is "lal n" and a loi 1 (1) or sti 1 (2) follows, at *at. */
static int fold_bytelal(size_t i, size_t to, size_t* at)
{
	long j;
	if (body[i].em_type != EM_MNEM || body[i].em_opcode != op_lal || body[i].em_argtype != cst_ptyp
	    || (j = fold_next(i)) < 0 || (size_t)j >= to || body[j].em_argtype != cst_ptyp
	    || body[j].em_cst != 1)
		return 0;
	*at = (size_t)j;
	return body[j].em_opcode == op_loi ? 1 : body[j].em_opcode == op_sti ? 2 : 0;
}

static int fold_const_locals(void)
{
	size_t i, j, from, to, at;
	int changed = 0;
	for (from = 0; from < nbody; from = to)
	{
		int ok = 1;
		if (body[from].em_type != EM_PSEU || body[from].em_opcode != ps_pro)
		{
			to = from + 1;
			continue;
		}
		for (to = from + 1; to < nbody && !(body[to].em_type == EM_PSEU && body[to].em_opcode == ps_end);
		    to++)
		{
			struct e_instr* q = &body[to];
			if (q->em_type == EM_MNEM && ((q->em_opcode == op_lal && !fold_bytelal(to, nbody, &at))
			    || q->em_opcode == op_lxl
			    || q->em_opcode == op_lxa || q->em_opcode == op_lor || q->em_opcode == op_gto
			    || q->em_opcode == op_str || q->em_opcode == op_lpb || q->em_opcode == op_dch
			    || q->em_opcode == op_rtt))
				ok = 0;
		}
		if (!ok)
			continue;
		/* the stores of the entry code */
		for (i = from + 1; i < to; i++)
		{
			struct e_instr* p = &body[i];
			long k;
			size_t st = i; /* the store: stl, zrl or the sti after lal */
			arith n, kv;
			int reads = 0, bad = 0, w; /* w: bytes of the local, 2 or 1 */
			if (p->em_type == EM_DEFILB)
				break;
			if (p->em_type != EM_MNEM)
				continue;
			if ((em_flag[p->em_opcode - sp_fmnem] & EM_PAR) == PAR_B || p->em_opcode == op_csa
			    || p->em_opcode == op_csb || p->em_opcode == op_ret)
				break;
			if (p->em_argtype != cst_ptyp || p->em_cst >= 0)
				continue;
			if (p->em_opcode == op_zrl)
			{
				k = -1;
				kv = 0;
				w = 2;
			}
			else if ((p->em_opcode == op_stl || (fold_bytelal(i, to, &st) == 2))
			    && (k = fold_prev((long)i)) >= 0 && body[k].em_opcode == op_loc
			    && body[k].em_argtype == cst_ptyp)
			{
				kv = body[k].em_cst;
				w = p->em_opcode == op_stl ? 2 : 1;
				if (w == 1)
					kv &= 0xff;
			}
			else
				continue;
			n = p->em_cst;
			for (j = from + 1; j < to && !bad; j++)
			{
				struct e_instr* q = &body[j];
				arith o;
				int sz, b;
				if (j == i || q->em_type != EM_MNEM || q->em_argtype != cst_ptyp)
					continue;
				if ((b = fold_bytelal(j, to, &at)) != 0)
				{
					if (q->em_cst == n && w == 1 && b == 1)
					{
						if (j < i)
							bad = 1;
						reads++;
						continue;
					}
					sz = 1;
				}
				else switch (q->em_opcode)
				{
					case op_lol:
						if (q->em_cst == n && w == 2)
						{
							if (j < i)
								bad = 1;
							reads++;
							continue;
						}
						sz = 2;
						break;
					case op_stl: case op_inl: case op_del: case op_zrl: case op_lil:
					case op_sil:
						sz = 2;
						break;
					case op_ldl: case op_sdl:
						sz = 4;
						break;
					default:
						continue;
				}
				o = q->em_cst;
				if (o < n + w && o + sz > n)
					bad = 1;
			}
			if (bad || !reads)
				continue;
			for (j = from + 1; j < to; j++)
			{
				struct e_instr* q = &body[j];
				if (j != i && q->em_type == EM_MNEM && q->em_argtype == cst_ptyp && q->em_cst == n
				    && ((w == 2 && q->em_opcode == op_lol) || (w == 1 && fold_bytelal(j, to, &at) == 1)))
				{
					q->em_opcode = op_loc;
					q->em_cst = kv;
					if (w == 1)
						fold_nop((long)at);
				}
				if (q->em_type == EM_STARTMES && q->em_cst == 3 && j + 2 < to
				    && body[j + 1].em_type == EM_MESARG && body[j + 1].em_argtype == cst_ptyp
				    && body[j + 1].em_cst == n && body[j + 2].em_type == EM_MESARG
				    && body[j + 2].em_argtype == cst_ptyp)
					body[j + 2].em_cst = 0; /* size 0: no candidate */
			}
			if (k >= 0)
				fold_nop(k);
			fold_nop((long)i);
			if (st != i)
				fold_nop((long)st);
			changed = 1;
		}
	}
	return changed;
}

/* One pass; whether it folded anything. */
static int fold_pass(void)
{
	size_t i;
	int changed = fold_stores();
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		long j = fold_next(i), k = j >= 0 ? fold_next(j) : -1, m = k >= 0 ? fold_next(k) : -1;
		unsigned long x, y, r;
		int size;
		if (p->em_type != EM_MNEM)
			continue;
		/* cms 2 tested for zero only: xor 2 (zero if equal, as cms) */
		if (p->em_opcode == op_cms && p->em_argtype == cst_ptyp && p->em_cst == 2 && j >= 0
		    && (body[j].em_opcode == op_teq || body[j].em_opcode == op_tne
		        || body[j].em_opcode == op_zeq || body[j].em_opcode == op_zne))
		{
			p->em_opcode = op_xor;
			changed = 1;
			continue;
		}
		/* a conversion to the same size, of words or longs: nothing */
		if (p->em_opcode == op_loc && p->em_argtype == cst_ptyp
		    && (p->em_cst == 2 || p->em_cst == 4) && k >= 0
		    && body[j].em_opcode == op_loc && body[j].em_argtype == cst_ptyp
		    && body[j].em_cst == p->em_cst && (body[k].em_opcode == op_cii || body[k].em_opcode == op_ciu
		        || body[k].em_opcode == op_cui || body[k].em_opcode == op_cuu))
		{
			fold_nop(i);
			fold_nop(j);
			fold_nop(k);
			changed = 1;
			continue;
		}
		size = p->em_opcode == op_ldc ? 4 : 2;
		if (!fold_const(i, size, &x) || j < 0)
			continue;
		/* a word dropped (asp 2) or copied (dup 2) */
		if (size == 2 && body[j].em_argtype == cst_ptyp && body[j].em_cst == 2
		    && (body[j].em_opcode == op_asp || body[j].em_opcode == op_dup))
		{
			if (body[j].em_opcode == op_asp)
			{
				fold_nop(i);
				fold_nop(j);
			}
			else
				body[j] = *p;
			changed = 1;
			continue;
		}
		/* a constant below the store of another goes after it, next to
		 * what uses it */
		if (size == 2 && k >= 0 && fold_const(j, 2, &y) && (body[k].em_opcode == op_stl
		    || body[k].em_opcode == op_ste))
		{
			struct e_instr c = *p;
			*p = body[j];
			body[j] = body[k];
			body[k] = c;
			changed = 1;
			continue;
		}
		/* a unary operation */
		if (body[j].em_argtype == cst_ptyp && body[j].em_cst == size
		    && (body[j].em_opcode == op_ngi || body[j].em_opcode == op_com))
		{
			fold_set(i, size, body[j].em_opcode == op_ngi ? -x : ~x);
			fold_nop(j);
			changed = 1;
			continue;
		}
		/* a branch against zero */
		if (size == 2 && body[j].em_argtype == ilb_ptyp
		    && fold_jumps(body[j].em_opcode, fold_signed(x, 2), 0) >= 0
		    && body[j].em_opcode >= op_zeq && body[j].em_opcode <= op_zne)
		{
			fold_nop(i);
			if (fold_jumps(body[j].em_opcode, fold_signed(x, 2), 0))
			{
				body[j].em_opcode = op_bra;
				fold_dead(j);
			}
			else
				fold_nop(j);
			changed = 1;
			continue;
		}
		/* a conversion: loc s1; loc s2; cii */
		if (k >= 0 && m >= 0 && body[j].em_opcode == op_loc && body[k].em_opcode == op_loc
		    && body[j].em_argtype == cst_ptyp && body[k].em_argtype == cst_ptyp
		    && (body[m].em_opcode == op_cii || body[m].em_opcode == op_ciu
		        || body[m].em_opcode == op_cui || body[m].em_opcode == op_cuu))
		{
			int s1 = (int)body[j].em_cst, s2 = (int)body[k].em_cst;
			if ((s1 == 1 || s1 == 2 || s1 == 4) && (s2 == 1 || s2 == 2 || s2 == 4)
			    && (s1 == 4) == (size == 4))
			{
				int sign = body[m].em_opcode == op_cii || body[m].em_opcode == op_ciu;
				fold_set(i, s2 == 4 ? 4 : 2, fold_convert(sign, s1, s2, x));
				fold_nop(j);
				fold_nop(k);
				fold_nop(m);
				changed = 1;
			}
			continue;
		}
		if (k < 0)
			continue;
		/* a shift: the count is a word */
		if (fold_const(j, 2, &y) && body[k].em_argtype == cst_ptyp && body[k].em_cst == size
		    && fold_shift(body[k].em_opcode, size, x, y, &r))
		{
			fold_set(i, size, r);
			fold_nop(j);
			fold_nop(k);
			changed = 1;
			continue;
		}
		if (!fold_const(j, size, &y))
			continue;
		/* a comparison and branch of words */
		if (size == 2 && body[k].em_argtype == ilb_ptyp && body[k].em_opcode >= op_beq
		    && body[k].em_opcode <= op_bne && fold_jumps(body[k].em_opcode, 0, 0) >= 0)
		{
			fold_nop(i);
			fold_nop(j);
			if (fold_jumps(body[k].em_opcode, fold_signed(x, 2), fold_signed(y, 2)))
			{
				body[k].em_opcode = op_bra;
				fold_dead(k);
			}
			else
				fold_nop(k);
			changed = 1;
			continue;
		}
		/* a binary operation */
		if (body[k].em_argtype == cst_ptyp && body[k].em_cst == size
		    && fold_binary(body[k].em_opcode, size, x, y, &r))
		{
			int cmp = body[k].em_opcode == op_cmi || body[k].em_opcode == op_cmu
			    || body[k].em_opcode == op_cms;
			fold_set(i, cmp ? 2 : size, r);
			fold_nop(j);
			fold_nop(k);
			changed = 1;
		}
	}
	return changed;
}

/*
 * Narrowing. (uint8_t)((int32_t)x | (int32_t)y) converts to longs and
 * back: only the low word of the long operation is used, and the low
 * word of a sum, difference, product or logical operation depends only
 * on the low words of its operands. A conversion of 4 bytes to 2 or 1
 * makes the long expression under it a word expression where every
 * part of it allows: a widening of a word (loc 2; loc 4; cxx) goes, a
 * long constant or load becomes a word one (the low word is first, at
 * the lower address), adi ... xor of 4 become ones of 2. The pieces are
 * found by their stack effects, walking back; anything else (a label, a
 * call, an operation whose low word depends on the high words) stops it.
 */

/* The instruction with code before body[i], or -1 (as fold_next). */
static long fold_prev(long i)
{
	for (i--; i >= 0; i--)
	{
		struct e_instr* p = &body[i];
		if (p->em_type != EM_MNEM)
			return -1;
		if (p->em_opcode != op_lin && p->em_opcode != op_lni && p->em_opcode != op_nop)
			return i;
	}
	return -1;
}

/* The stack effect of body[i] in bytes; 0 if not known. */
static int fold_effect(long i, int* pop, int* push)
{
	struct e_instr* p = &body[i];
	int cst = p->em_argtype == cst_ptyp;
	arith n = p->em_cst;
	long a, b;
	unsigned long s1, s2;
	*pop = 0;
	switch (p->em_opcode)
	{
		case op_loc: case op_lol: case op_loe: case op_lal: case op_lae: case op_lil:
			*push = 2;
			return 1;
		case op_ldc: case op_ldl: case op_lde:
			*push = 4;
			return 1;
		case op_loi:
			if (!cst || n < 1 || n > 4)
				return 0;
			*pop = 2;
			*push = n;
			return 1;
		case op_lof: case op_adp:
			*pop = *push = 2;
			return 1;
		case op_ldf:
			*pop = 2;
			*push = 4;
			return 1;
		case op_ngi: case op_com:
			if (!cst || (n != 2 && n != 4))
				return 0;
			*pop = *push = n;
			return 1;
		case op_adi: case op_adu: case op_sbi: case op_sbu: case op_mli: case op_mlu:
		case op_and: case op_ior: case op_xor: case op_dvi: case op_dvu: case op_rmi:
		case op_rmu:
			if (!cst || (n != 2 && n != 4))
				return 0;
			*pop = 2 * n;
			*push = n;
			return 1;
		case op_sli: case op_slu: case op_sri: case op_sru:
			if (!cst || (n != 2 && n != 4))
				return 0;
			*pop = n + 2;
			*push = n;
			return 1;
		case op_ads:
			if (!cst || n != 2)
				return 0;
			*pop = 4;
			*push = 2;
			return 1;
		case op_cii: case op_ciu: case op_cui: case op_cuu:
			b = fold_prev(i);
			a = b >= 0 ? fold_prev(b) : -1;
			if (!fold_const(a, 2, &s1) || !fold_const(b, 2, &s2) || (s1 != 1 && s1 != 2
			    && s1 != 4) || (s2 != 1 && s2 != 2 && s2 != 4))
				return 0;
			*pop = 4 + (s1 == 4 ? 4 : 2);
			*push = s2 == 4 ? 4 : 2;
			return 1;
	}
	return 0;
}

/* The first instruction of the expression ending at body[e] that pushes
 * size bytes; -1 if not found. */
static long fold_start(long e, int size)
{
	int need = size, pop, push;
	for (; e >= 0; e = fold_prev(e))
	{
		if (!fold_effect(e, &pop, &push) || push > need)
			return -1;
		need += pop - push;
		if (!need)
			return e;
	}
	return -1;
}

/* Makes the long expression ending at body[e] a word expression of its
 * low word (only checks when !apply); its first instruction, or -1. */
static long fold_low(long e, int apply)
{
	struct e_instr* p;
	long a, b, r;
	unsigned long s1, s2;
	if (e < 0)
		return -1;
	p = &body[e];
	switch (p->em_opcode)
	{
		case op_ldc:
			if (apply)
				fold_set(e, 2, (unsigned long)p->em_cst);
			return e;
		case op_ldl: case op_lde:
			if (apply)
				p->em_opcode = p->em_opcode == op_ldl ? op_lol : op_loe;
			return e;
		case op_loi:
			if (p->em_argtype != cst_ptyp || p->em_cst != 4)
				return -1;
			r = fold_start(fold_prev(e), 2);
			if (r >= 0 && apply)
				p->em_cst = 2;
			return r;
		case op_ngi: case op_com:
			if (p->em_argtype != cst_ptyp || p->em_cst != 4)
				return -1;
			r = fold_low(fold_prev(e), apply);
			if (r >= 0 && apply)
				p->em_cst = 2;
			return r;
		case op_adi: case op_adu: case op_sbi: case op_sbu: case op_mli: case op_mlu:
		case op_and: case op_ior: case op_xor:
			if (p->em_argtype != cst_ptyp || p->em_cst != 4)
				return -1;
			r = fold_low(fold_prev(e), apply);
			r = r >= 0 ? fold_low(fold_prev(r), apply) : -1;
			if (r >= 0 && apply)
				p->em_cst = 2;
			return r;
		case op_cii: case op_ciu: case op_cui: case op_cuu:
			b = fold_prev(e);
			a = b >= 0 ? fold_prev(b) : -1;
			if (!fold_const(a, 2, &s1) || !fold_const(b, 2, &s2) || s2 != 4)
				return -1;
			if (s1 == 2)
			{
				r = fold_start(fold_prev(a), 2);
				if (r >= 0 && apply)
				{
					fold_nop(a);
					fold_nop(b);
					fold_nop(e);
				}
				return r;
			}
			if (s1 == 1)
			{
				/* (a byte widened to a long: to a word) */
				r = fold_start(fold_prev(a), 2);
				if (r >= 0 && apply)
					body[b].em_cst = 2;
				return r;
			}
			return -1;
	}
	return -1;
}

/* Instruction labels that nothing jumps to any more (their branches
 * folded) go, so the folds see straight code across them. Not in a
 * procedure with a case table (csa, csb: its table names labels). */
static int fold_labels(void)
{
	size_t i, j, from = 0;
	int changed = 0;
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_PSEU && p->em_opcode == ps_pro)
			from = i;
		if (p->em_type != EM_DEFILB)
			continue;
		for (j = from + 1; j < nbody; j++)
		{
			struct e_instr* q = &body[j];
			if (q->em_type == EM_PSEU && q->em_opcode == ps_end)
				break;
			if (q->em_type == EM_MNEM && (q->em_opcode == op_csa || q->em_opcode == op_csb))
				break;
			if (q->em_type != EM_DEFILB && q->em_argtype == ilb_ptyp && q->em_ilb == p->em_ilb)
				break;
		}
		if (j == nbody || body[j].em_type != EM_PSEU || body[j].em_opcode != ps_end)
			continue;
		p->em_type = EM_MNEM;
		fold_nop((long)i);
		changed = 1;
	}
	return changed;
}

static int fold_narrow(void)
{
	size_t i;
	int changed = 0;
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		long b, a;
		unsigned long s1, s2;
		if (p->em_type != EM_MNEM || (p->em_opcode != op_cii && p->em_opcode != op_ciu
		    && p->em_opcode != op_cui && p->em_opcode != op_cuu))
			continue;
		b = fold_prev((long)i);
		a = b >= 0 ? fold_prev(b) : -1;
		if (!fold_const(a, 2, &s1) || !fold_const(b, 2, &s2) || s1 != 4
		    || (s2 != 1 && s2 != 2))
			continue;
		if (fold_low(fold_prev(a), 0) < 0)
			continue;
		fold_low(fold_prev(a), 1);
		if (s2 == 2)
		{
			fold_nop(a);
			fold_nop(b);
			fold_nop((long)i);
		}
		else
			body[a].em_cst = 2;
		changed = 1;
	}
	return changed;
}

/* A procedure that no longer reaches its locals or arguments needs no
 * room for them: it can be bare (ra.h). */
static void fold_frames(void)
{
	size_t i, j;
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type != EM_PSEU || p->em_opcode != ps_pro)
			continue;
		for (j = i + 1; j < nbody; j++)
		{
			struct e_instr* q = &body[j];
			if (q->em_type == EM_PSEU && q->em_opcode == ps_end)
				break;
			if (q->em_type != EM_MNEM)
				continue;
			switch (q->em_opcode)
			{
				case op_lol: case op_stl: case op_inl: case op_del: case op_zrl: case op_lal:
				case op_ldl: case op_sdl: case op_lil: case op_sil: case op_lxl: case op_lxa:
				case op_lor: case op_str: case op_gto: case op_lpb: case op_dch: case op_rtt:
					goto used;
			}
		}
		if (j == nbody)
			continue;
		if (p->em_nlocals != -1)
			p->em_nlocals = 0;
		body[j].em_cst = 0;
	used:;
	}
}

/*
 * Calls of trivial procedures. A procedure of this file whose body,
 * after folding, only loads constants or variables and returns them
 * (no arguments, no locals, no stores, no calls) is put in place of
 * "cal $f; lfr n": the call costs more than the loads. A procedure that
 * then no one names, and that is not exported, goes.
 */
static size_t fold_body(const char* name, size_t* from, size_t* to)
{
	size_t i;
	for (i = 0; i < nbody; i++)
		if (body[i].em_type == EM_PSEU && body[i].em_opcode == ps_pro
		    && !strcmp(body[i].em_pnam, name))
		{
			*from = i;
			for (*to = i; *to < nbody; (*to)++)
				if (body[*to].em_type == EM_PSEU && body[*to].em_opcode == ps_end)
					return 1;
			return 0;
		}
	return 0;
}

/* The loads of a trivial procedure body[from..to], and its result size;
 * 0 if it is not one. */
static int fold_trivial(size_t from, size_t to, size_t* first, size_t* last, arith* n)
{
	size_t i;
	int loads = 0;
	*first = 0;
	for (i = from + 1; i < to; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_STARTMES || p->em_type == EM_MESARG || p->em_type == EM_ENDMES)
		{
			if (p->em_type == EM_STARTMES && p->em_cst == 11)
				return 0;
			continue;
		}
		if (p->em_type == EM_DEFILB)
			continue; /* (labels left by folding: nothing jumps any more) */
		if (p->em_type != EM_MNEM)
			return 0;
		switch (p->em_opcode)
		{
			case op_lin: case op_lni: case op_nop:
				continue;
			case op_loc: case op_ldc: case op_loe: case op_lde: case op_lae:
				if (!*first)
					*first = i;
				*last = i;
				if (++loads > 2)
					return 0;
				continue;
			case op_ret:
				if (p->em_argtype != cst_ptyp || p->em_cst < 2 || !*first)
					return 0;
				*n = p->em_cst;
				for (i++; i < to; i++)
					if (body[i].em_type == EM_MNEM && body[i].em_opcode != op_nop
					    && body[i].em_opcode != op_lin && body[i].em_opcode != op_lni)
						return 0;
				return 1;
			default:
				return 0;
		}
	}
	return 0;
}

/* Whether the instruction labels of body[from..to] are all unused. */
static int fold_unjumped(size_t from, size_t to)
{
	size_t i;
	for (i = from; i < to; i++)
		if (body[i].em_type == EM_MNEM && (body[i].em_argtype == ilb_ptyp
		    || body[i].em_opcode == op_csa || body[i].em_opcode == op_csb))
			return 0;
	return 1;
}

static int fold_inline(void)
{
	size_t i, j, from, to, first, last = 0;
	int changed = 0;
	arith n;
	for (i = 0; i + 1 < nbody; i++)
	{
		struct e_instr* p = &body[i];
		long k;
		if (p->em_type != EM_MNEM || p->em_opcode != op_cal || p->em_argtype != pro_ptyp
		    || (k = fold_next(i)) < 0 || body[k].em_opcode != op_lfr
		    || body[k].em_argtype != cst_ptyp)
			continue;
		if (!fold_body(p->em_pnam, &from, &to) || !fold_unjumped(from, to)
		    || !fold_trivial(from, to, &first, &last, &n) || n != body[k].em_cst)
			continue;
		/* the (at most two) loads in the place of the call and lfr */
		{
			size_t at = i;
			for (j = first; j <= last; j++)
			{
				struct e_instr* q = &body[j];
				if (q->em_type != EM_MNEM || q->em_opcode == op_nop || q->em_opcode == op_lin
				    || q->em_opcode == op_lni)
					continue;
				body[at] = *q;
				at = at == i ? (size_t)k : at + 1;
			}
			if (at == i)
				continue;
			if (at == (size_t)k)
				fold_nop(k);
		}
		changed = 1;
	}
	return changed;
}

/* Procedures that are not exported and that nothing names any more
 * (their calls inlined) go: their instructions, not their data. */
static void fold_unused(void)
{
	size_t i, j, k;
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		const char* name;
		if (p->em_type != EM_PSEU || p->em_opcode != ps_pro)
			continue;
		name = p->em_pnam;
		for (j = 0; isr_names[j]; j++)
			if (!strcmp(name, isr_names[j]))
				break;
		if (isr_names[j])
			continue; /* (its vector names it) */
		for (j = 0; j < nbody; j++)
		{
			struct e_instr* q = &body[j];
			if ((q->em_type == EM_MNEM || q->em_type == EM_PSEU) && q->em_argtype == pro_ptyp
			    && q->em_pnam && !strcmp(q->em_pnam, name) && j != i
			    && !(q->em_type == EM_PSEU && q->em_opcode == ps_inp))
				break;
		}
		if (j < nbody)
			continue;
		for (k = i; k < nbody; k++)
			if ((body[k].em_type == EM_PSEU && body[k].em_opcode == ps_end)
			    || (body[k].em_type == EM_PSEU && body[k].em_argtype == ilb_ptyp))
				break;
		if (k == nbody || body[k].em_opcode != ps_end)
			continue; /* (a case table names its labels) */
		for (k = i; k < nbody; k++)
		{
			struct e_instr* q = &body[k];
			int end = q->em_type == EM_PSEU && q->em_opcode == ps_end;
			if (q->em_type == EM_MNEM || q->em_type == EM_DEFILB || k == i || end)
			{
				q->em_type = EM_MNEM;
				fold_nop((long)k);
			}
			if (end)
				break;
		}
	}
}

/*
 * A word of data that nothing writes: a file's object of one con item
 * (a constant word or an address), not exported, whose only references
 * are loe of it (no store, no address taken, no other data naming it):
 * each loe becomes the item (loc K or lae of the address). The case of
 * "static int* const p = &x;" or "static const int n = 5;".
 */
static int fold_same_label(struct e_instr* q, struct e_instr* d)
{
	if (d->em_type == EM_DEFDNAM)
		return q->em_argtype == sof_ptyp && !strcmp(q->em_dnam, d->em_dnam);
	return q->em_argtype == nof_ptyp && q->em_dlb == d->em_dlb;
}

static void fold_const_data(void)
{
	size_t i, j, ci, ei;
	for (i = 0; i + 2 < nbody; i++)
	{
		struct e_instr *d = &body[i], *c, *e;
		int ok = 1, uses = 0;
#define FOLD_DECL(k) (body[k].em_type == EM_PSEU && (body[k].em_opcode == ps_ina \
    || body[k].em_opcode == ps_inp || body[k].em_opcode == ps_exa || body[k].em_opcode == ps_exp))
		for (ci = i + 1; ci < nbody && FOLD_DECL(ci); ci++)
			;
		for (ei = ci + 1; ei < nbody && FOLD_DECL(ei); ei++)
			;
#undef FOLD_DECL
		if (ei >= nbody)
			break;
		c = &body[ci];
		e = &body[ei];
		if ((d->em_type != EM_DEFDNAM && d->em_type != EM_DEFDLB) || c->em_type != EM_PSEU
		    || c->em_opcode != ps_con
		    || (c->em_argtype != cst_ptyp && c->em_argtype != sof_ptyp && c->em_argtype != nof_ptyp)
		    || (e->em_type == EM_PSEU && (e->em_opcode == ps_con || e->em_opcode == ps_rom
		        || e->em_opcode == ps_bss || e->em_opcode == ps_hol))
		    || (i > 0 && (body[i - 1].em_type == EM_DEFDNAM || body[i - 1].em_type == EM_DEFDLB)))
			continue; /* (one label, one item) */
		if (d->em_type == EM_DEFDNAM && (idata_suffix(d->em_dnam) || strstr(d->em_dnam, "__code")))
			continue;
		for (j = 0; j < nbody && ok; j++)
		{
			struct e_instr* q = &body[j];
			if (q->em_type == EM_PSEU && (q->em_opcode == ps_exa || q->em_opcode == ps_ina))
			{
				if (q->em_opcode == ps_exa && fold_same_label(q, d))
					ok = 0;
				continue;
			}
			if ((q->em_type != EM_MNEM && q->em_type != EM_PSEU) || !fold_same_label(q, d))
				continue;
			if (q->em_type == EM_MNEM && q->em_opcode == op_loe && q->em_off == 0)
				uses++;
			else
				ok = 0;
		}
		if (!ok || !uses)
			continue;
		for (j = 0; j < nbody; j++)
		{
			struct e_instr* q = &body[j];
			if (q->em_type != EM_MNEM || q->em_opcode != op_loe || !fold_same_label(q, d))
				continue;
			q->em_opcode = c->em_argtype == cst_ptyp ? op_loc : op_lae;
			q->em_argtype = c->em_argtype;
			if (c->em_argtype == cst_ptyp)
				q->em_cst = c->em_cst;
			else
			{
				q->em_dnam = c->em_dnam;
				q->em_dlb = c->em_dlb;
				q->em_off = c->em_off;
			}
		}
	}
}

static void fold_all(void)
{
	size_t i;
	/* A branch's label arrives as a constant (mnem1 and ra_mnem turn it
	 * into one when they emit it); the folds below look for labels. */
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_MNEM && p->em_argtype == cst_ptyp
		    && (em_flag[p->em_opcode - sp_fmnem] & EM_PAR) == PAR_B)
		{
			p->em_ilb = p->em_cst;
			p->em_argtype = ilb_ptyp;
		}
	}
	fold_const_data();
	while (fold_pass() | fold_labels() | fold_narrow() | fold_inline() | fold_const_locals())
		;
	fold_unused();
	fold_frames();
}
