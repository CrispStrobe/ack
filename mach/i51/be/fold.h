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
 * Folded: adi adu sbi sbu mli mlu and ior xor sli slu sri sru dvu rmu (dvi
 * rmi with operands not negative), ngi com cmi cmu cms of 2 and 4 bytes,
 * cii ciu cui cuu between 1, 2 and 4 bytes, beq bne blt ble bgt bge and
 * zeq zne zlt zle zgt zge. Nothing that would trap (a division by zero,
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
			if (sx < 0 || sy <= 0)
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
		/* a conversion to the same size, of words: nothing */
		if (p->em_opcode == op_loc && p->em_argtype == cst_ptyp && p->em_cst == 2 && k >= 0
		    && body[j].em_opcode == op_loc && body[j].em_argtype == cst_ptyp
		    && body[j].em_cst == 2 && (body[k].em_opcode == op_cii || body[k].em_opcode == op_ciu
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

static void fold_all(void)
{
	while (fold_pass() | fold_inline())
		;
	fold_unused();
	fold_frames();
}
