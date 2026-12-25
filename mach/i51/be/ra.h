/*
 * i51 back end, second code path (doc/I51-REGALLOC.md): a procedure is
 * translated as a unit with a compile-time model of the EM evaluation
 * stack, so that expression temporaries live in registers and the 8051
 * code for 16-bit moves, arithmetic, logic, compares and branches, loads
 * and stores is emitted inline. Included by be.c (a header only so that
 * the build compiles it as part of be.c).
 *
 * The model (the "virtual stack") holds the top items of the EM stack;
 * everything below it is on the real EM stack in xdata. An item is
 *
 *   VC  a constant;
 *   VS  an address constant (a data label + offset);
 *   VR  a value in a register pair: R2:R3, R4:R5, R0:R1 or R6:R7;
 *   VL  a variable that is read lazily: a 2-byte local in idata, or
 *       a variable of the file in idata (s, a byte with byte set;
 *       read before anything but a load or arithmetic, ra_vl_read);
 *   VF  a frame address: LB + a constant (lal, adp).
 *
 * An operation takes its operands from the model and leaves its result
 * there; when the model is short, items are popped from the real stack.
 * At labels, branches and calls the model is flushed (pushed onto the
 * real stack), so control flow merges with everything in memory, as in
 * the first path. An instruction this path does not translate flushes
 * the model and is emitted by the first path (mnem1), which keeps the
 * whole of EM working; see ra_mnem.
 *
 * Variables (I51-REGALLOC R3): a local or argument of a procedure that
 * calls nothing lives at a fixed idata address (LEAF block, as in the
 * first path, or the variable pool); others live in the EM frame.
 *
 * Registers: the runtime routines this path calls, and what they change,
 * are listed in mach/i51/libem/CLOBBERS. Before a call into the runtime
 * the model is flushed except for the operands, which are placed where
 * the routine wants them, so no live value is lost.
 */

#define VC 0
#define VS 1
#define VR 2
#define VL 3
#define VF 4

/* A register's last use (see fold_dead_move) */
#define DEADMARK "\t!d"
/* An SFR store whose source register pair dies with it (fold_sfr_rmw). */
#define SFRMARK "\t!s"

#define NPAIR 4
static const int pairlo[NPAIR] = { 2, 4, 0, 6 }; /* R2:R3 R4:R5 R0:R1 R6:R7 */
#define P23 0
#define P45 1
#define P01 2
#define P67 3

struct ve {
	int k;
	long v;      /* VC: value; VS: offset; VL: idata address; VF: LB offset */
	int r;       /* VR: pair */
	long hi;     /* VR, VL: the value is below hi (unsigned), 0: unknown */
	char s[120]; /* VS: the label */
	int rom;     /* VS: the label is in .rom: its EM address is s + 0x8000 */
	int byte;    /* VL with s: one byte, the high byte is 0 */
};

#define MAXV 64
static struct ve vs[MAXV];
static int nv;
static int ralab;        /* local labels .R<n> */
static int ra_skip_asp;  /* drop the asp after a register-argument call */
static int ra_result67;  /* and the lfr 2 after it finds R6:R7 */
static arith ra_asp_rest; /* ... except these bytes, left on the EM stack */
static int ra_dead;      /* after an unconditional transfer */
static int ra_after_call; /* the asp after a call drops memory only */
static int light;        /* the procedure being emitted is light (R4) */
static int bare;         /* ... has no frame at all (bare_ok) */
static int ovl_cur;      /* ... is a static variant (ovl.h) */
static void light_epilogue(void);

static char* rn(int pair, int byte)
{
	static char buf[16][8]; /* up to 16 in one printf */
	static int i;
	i = (i + 1) & 15;
	sprintf(buf[i], "r%d", pairlo[pair] + byte);
	return buf[i];
}

/* Source operand of byte i, as A's operand (mov a,X; add a,X ...). */
static char* bsrc(struct ve* e, int i)
{
	static char buf[4][140];
	static int j;
	j = (j + 1) & 3;
	switch (e->k)
	{
		case VC: sprintf(buf[j], "#%d", (int)((e->v >> (8 * i)) & 0xff)); break;
		case VR: sprintf(buf[j], "r%d", pairlo[e->r] + i); break;
		case VL:
			if (e->byte && i)
				strcpy(buf[j], "#0");
			else if (e->s[0])
				sprintf(buf[j], "%.120s+%ld", e->s, e->v + i);
			else
				sprintf(buf[j], "0x%02x", (int)e->v + i);
			break;
		default: fatal("ra: bad operand", NULL);
	}
	return buf[j];
}

/* The same as a direct address where a register is meant (cjne a,dir). */
static char* dsrc(struct ve* e, int i)
{
	static char buf[2][16];
	static int j;
	if (e->k != VR)
		return bsrc(e, i);
	j = (j + 1) & 1;
	sprintf(buf[j], "0x%02x", pairlo[e->r] + i);
	return buf[j];
}

static int pair_busy(int r)
{
	int i;
	for (i = 0; i < nv; i++)
		if (vs[i].k == VR && vs[i].r == r)
			return 1;
	return 0;
}

static void push_entry(struct ve* e);
static int quad_in(int i);
static const char* const qsuf[2];

/* Push the model's items 0 .. n-1 onto the real stack. */
static void flush_n(int n)
{
	int i;
	if (n <= 0)
		return;
	for (i = 0; i < n; i++)
	{
		int q = i + 1 < n ? quad_in(i) : -1;
		if (q >= 0)
		{
			/* a 4-byte value in R4..R7 or R0..R3 (quad_in) */
			emitf("\tlcall .push32%s\n", qsuf[q]);
			vs[i++].k = -1;
		}
		else
			push_entry(&vs[i]);
		vs[i].k = -1; /* gone, so its pair counts as free */
	}
	memmove(&vs[0], &vs[n], (nv - n) * sizeof(vs[0]));
	nv -= n;
}

/* Everything except the top k items. */
static void flush_below(int k)
{
	flush_n(nv - k);
}

static void ra_flush(void)
{
	flush_n(nv);
}

static int alloc_pair(void)
{
	int r, i;
	for (;;)
	{
		for (r = 0; r < NPAIR; r++)
			if (!pair_busy(r))
				return r;
		/* all taken: spill the lowest register item (and those below) */
		for (i = 0; i < nv; i++)
			if (vs[i].k == VR)
				break;
		flush_n(i + 1);
	}
}

/* DPTR := the symbol's EM address; code: its code address (.rom) */
static void dptr_sym_as(struct ve* e, int code)
{
	const char* bias = e->rom && !code ? "+32768" : "";
	if (e->v > 0)
		emitf("\tmov dptr,#%s%s+%ld\n", e->s, bias, e->v);
	else if (e->v < 0)
		emitf("\tmov dptr,#%s%s-%ld\n", e->s, bias, -e->v);
	else
		emitf("\tmov dptr,#%s%s\n", e->s, bias);
}

static void dptr_sym(struct ve* e)
{
	dptr_sym_as(e, 0);
}

static void push_entry(struct ve* e)
{
	switch (e->k)
	{
		case VC:
		case VS:
			if (!pair_busy(P67))
			{
				if (e->k == VC)
					emitf("\tmov dptr,#%ld\n", e->v & 0xffff);
				else
					dptr_sym(e);
				emitf("\tlcall .pushd\n");
			}
			else if (e->k == VC)
				emitf("\tmov a,#%d\n\tmov 0xf0,#%d\n\tlcall .pushab\n",
				    (int)(e->v & 0xff), (int)((e->v >> 8) & 0xff));
			else
			{
				dptr_sym(e);
				emitf("\tmov a,0x82\n\tmov 0xf0,0x83\n\tlcall .pushab\n");
			}
			break;
		case VR:
			if (e->r == P67)
				emitf("\tlcall .push16\n");
			else
				emitf("\tmov a,%s\n\tmov 0xf0,%s\n\tlcall .pushab\n", rn(e->r, 0), rn(e->r, 1));
			break;
		case VL:
			emitf("\tmov a,%s\n\tmov 0xf0,%s\n\tlcall .pushab\n", bsrc(e, 0), bsrc(e, 1));
			break;
		case VF:
			emitf("\tmov dptr,#%d\n\tlcall .lbadd\n", (int)(e->v & 0xffff));
			if (!pair_busy(P67))
				emitf("\tlcall .pushd\n");
			else
				emitf("\tmov a,0x82\n\tmov 0xf0,0x83\n\tlcall .pushab\n");
			break;
	}
}

/* Make sure the model holds at least n items, popping from memory. */
static void need(int n)
{
	while (nv < n)
	{
		int r = pair_busy(P67) ? alloc_pair() : P67;
		if (r == P67)
			emitf("\tlcall .pop16\n");
		else
			emitf("\tlcall .popab\n\tmov %s,a\n\tmov %s,0xf0\n", rn(r, 0), rn(r, 1));
		memmove(&vs[1], &vs[0], nv * sizeof(vs[0]));
		nv++;
		vs[0].k = VR;
		vs[0].r = r;
		vs[0].hi = 0;
	}
}

static void push_vc(long v)
{
	if (nv == MAXV)
		flush_n(1);
	vs[nv].k = VC;
	vs[nv].v = v & 0xffff;
	nv++;
}

static void push_vr(int r)
{
	if (nv == MAXV)
		flush_n(1);
	vs[nv].k = VR;
	vs[nv].r = r;
	vs[nv].hi = 0;
	nv++;
}

static void push_vl(int addr)
{
	if (nv == MAXV)
		flush_n(1);
	vs[nv].k = VL;
	vs[nv].v = addr;
	vs[nv].hi = 0;
	vs[nv].s[0] = 0;
	vs[nv].byte = 0;
	nv++;
}

/* The same, emitting the load (kept apart for clarity). */
static void load_into(struct ve* src, int r)
{
	switch (src->k)
	{
		case VC:
			emitf("\tmov %s,#%d\n\tmov %s,#%d\n", rn(r, 0), (int)(src->v & 0xff),
			    rn(r, 1), (int)((src->v >> 8) & 0xff));
			break;
		case VS:
			dptr_sym(src);
			emitf("\tmov %s,0x82\n\tmov %s,0x83\n", rn(r, 0), rn(r, 1));
			break;
		case VL:
			emitf("\tmov %s,%s\n\tmov %s,%s\n", rn(r, 0), bsrc(src, 0), rn(r, 1), bsrc(src, 1));
			break;
		case VF:
			emitf("\tmov dptr,#%d\n\tlcall .lbadd\n\tmov %s,0x82\n\tmov %s,0x83\n",
			    (int)(src->v & 0xffff), rn(r, 0), rn(r, 1));
			break;
		case VR:
			if (src->r != r)
				emitf("\tmov a,%s\n\tmov %s,a\n\tmov a,%s\n\tmov %s,a\n",
				    rn(src->r, 0), rn(r, 0), rn(src->r, 1), rn(r, 1));
			break;
	}
}

/*
 * Bounds, for the SFR window check (README, section 7): an item's value is
 * known to lie below hi (unsigned, 0: unknown). EM data and the EM stack
 * lie below 0x8000 on every i51 platform; data labels are at or above 0,
 * a frame address at or above the frame's lowest local is above the EM
 * stack pointer. Only sums of such addresses and small non-negative
 * values are tracked, so a pointer below 0xFF80 needs no check.
 */
#define DATA_TOP 0x8000L
/* With the code window (-c) the window starts at 0x8000, so a pointer
 * needs no check only if it is known to lie below that; EM data and the
 * EM stack then lie below 0x0800 (the platforms with the window have at
 * most 1792 bytes of xdata). A label in .rom has no bound. */
#define DATA_TOP_CW 0x0800L
#define data_top (codewin ? DATA_TOP_CW : DATA_TOP)
static arith ra_nlocals; /* of the procedure being emitted */

static long item_hi(struct ve* e)
{
	switch (e->k)
	{
		case VC: return (e->v & 0xffff) + 1;
		case VS: return !e->rom && e->v >= 0 && e->v < 0x4000 ? data_top + e->v : 0;
		case VF: return e->v >= -ra_nlocals && e->v < 0x4000 ? data_top + (e->v > 0 ? e->v : 0) : 0;
		default: return e->hi;
	}
}

/* Item i into a register pair; returns its index (a spill moves it), or
 * -1 if there was no pair and the item went to memory with those below. */
static int materialize(int i)
{
	int r, low;
	if (vs[i].k == VR)
		return i;
	for (r = 0; r < NPAIR; r++)
		if (!pair_busy(r))
			break;
	if (r == NPAIR)
	{
		for (low = 0; low < nv; low++)
			if (vs[low].k == VR)
				break;
		if (low > i)
		{
			flush_n(i + 1);
			return -1;
		}
		flush_n(low + 1);
		i -= low + 1;
		r = alloc_pair();
	}
	vs[i].hi = item_hi(&vs[i]);
	load_into(&vs[i], r);
	vs[i].k = VR;
	vs[i].r = r;
	return i;
}

static int must_reg(int i)
{
	i = materialize(i);
	if (i < 0)
		fatal("ra: operand spilled", NULL);
	return i;
}

/* A VS operand cannot be used byte-wise: into a register. */
static void simple(int i)
{
	if (vs[i].k == VS || vs[i].k == VF)
		must_reg(i);
}

/* Lazy reads of the idata variable at addr must be done before it changes. */
static void before_write_var(int addr)
{
	int i;
	for (i = 0; i < nv; i++)
		if (vs[i].k == VL && !vs[i].s[0] && vs[i].v > addr - 2 && vs[i].v < addr + 2)
		{
			if (materialize(i) < 0)
				i = -1; /* went to memory: look again from the bottom */
		}
}

/* Move item i into pair r (freeing r first if another item has it). */
static void ra_place(int i, int r)
{
	int j;
	if (vs[i].k == VR && vs[i].r == r)
		return;
	for (j = 0; j < nv; j++)
		if (j != i && vs[j].k == VR && vs[j].r == r)
			break;
	if (j < nv)
	{
		if (vs[i].k == VR)
		{
			/* swap the two pairs */
			int q = vs[i].r;
			emitf("\tmov a,%s\n\txch a,%s\n\tmov %s,a\n", rn(r, 0), rn(q, 0), rn(r, 0));
			emitf("\tmov a,%s\n\txch a,%s\n\tmov %s,a\n", rn(r, 1), rn(q, 1), rn(r, 1));
			vs[j].r = q;
			vs[i].r = r;
			return;
		}
		else
		{
			int q;
			for (q = 0; q < NPAIR; q++)
				if (q != r && !pair_busy(q))
					break;
			if (q == NPAIR)
				fatal("ra: no pair to move to", NULL);
			load_into(&vs[j], q);
			vs[j].r = q;
		}
	}
	vs[i].hi = item_hi(&vs[i]);
	load_into(&vs[i], r);
	vs[i].k = VR;
	vs[i].r = r;
}

static void pop_n(int n)
{
	nv -= n;
}

/* A destination pair for a result computed from item i (reused when it
 * is a register), not clobbering item keep (-1 for none). */
static int dest_for(int i)
{
	if (vs[i].k == VR)
		return vs[i].r;
	return -1;
}

/* ------------------------------------------------------------------ */

#define LEAFADDR(n) (LEAF + (int)((n) + leafn))

/*
 * The variable pool (I51-REGALLOC R4): a procedure with a frame keeps up
 * to POOLN 2-byte locals and arguments (the front end's register
 * candidates, mes 3, whose every access is a 2-byte lol/stl/inl/del/zrl
 * at their offset) in idata POOL.., callee-saved: the prologue saves the
 * slots it uses into extra frame words and every return restores them.
 * A procedure with a non-local goto target (mes 11: setjmp, Pascal goto)
 * may be returned to after callees were abandoned without restoring, so
 * it saves and restores the whole pool and keeps no variable there; so
 * does a caller of topsave/topload (coroutines), which can return into
 * another chain of procedures.
 */
#define POOL 0x40
#define POOLN 8
/* Uses that earn a slot: an argument costs a load in the prologue too.
 * (Measured on the sweep: 3 and 3 are as small as 2 and 2, and the
 * save and restore are a call each, .prop and .poolld.) */
static const int pool_amin = 3, pool_lmin = 3;
static int pool_n;              /* variables in the pool */
static arith pool_off[POOLN];   /* their EM offsets, slot j at POOL+2j */
static int pool_save;           /* slots saved by the prologue */
static arith pool_base;         /* EM offset of the save area */

static int pool_addr = POOL; /* the pool; a static variant's block (ovl.h) */

static int var_home(arith n)
{
	int j;
	if (leaf)
		return LEAFADDR(n);
	for (j = 0; j < pool_n; j++)
		if (pool_off[j] == n)
			return pool_addr + 2 * j;
	return -1;
}

/* Choose the pool variables of procs[k] (not a leaf). */
static void pool_plan(struct proc* f)
{
	size_t i;
	int gto = 0, mes11 = 0, sj = 0, banned = 0, nc = 0, j, m;
	struct { arith off; long count; } cand[64];

	pool_n = pool_save = 0;
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_STARTMES && p->em_cst == 11)
			mes11 = 1;
		/* C's setjmp: __setjmp keeps the whole pool in the jmp_buf and
		 * longjmp puts it back (lang/cem/libcc.ansi/i51/setjmp.s), so
		 * the target's pool is as it was at the setjmp: the target
		 * saves only its own slots and may keep variables there (C
		 * leaves those changed after the setjmp indeterminate). */
		if (p->em_type == EM_MNEM && p->em_opcode == op_cal && !strcmp(p->em_pnam, "__setjmp"))
			sj = 1;
		if (p->em_type == EM_STARTMES && p->em_cst == 3)
		{
			arith a[5];
			int na = 0;
			while (i + 1 < f->to && body[i + 1].em_type == EM_MESARG)
			{
				i++;
				if (na < 5)
					a[na] = body[i].em_argtype == cst_ptyp ? body[i].em_cst : -99999;
				na++;
			}
			if (na >= 2 && a[1] == 2 && a[0] != -99999 && nc < 64)
			{
				cand[nc].off = a[0];
				cand[nc].count = na >= 4 ? (long)a[3] : 1; /* mes 3,off,size,type,count */
				nc++;
			}
			continue;
		}
		if (p->em_type != EM_MNEM)
			continue;
		/* coroutine switches (Modula-2's SYSTEM) resume another chain of
		 * procedures: like a non-local goto */
		if (p->em_opcode == op_cal && (!strcmp(p->em_pnam, "topsave")
		    || !strcmp(p->em_pnam, "topload") || !strcmp(p->em_pnam, "top_save")
		    || !strcmp(p->em_pnam, "top_load")))
			gto = 1;
		switch (p->em_opcode)
		{
			case op_lxl: case op_lxa: case op_lor: case op_str: case op_gto:
			case op_lpb: case op_dch: case op_rtt:
				banned = 1;
				break;
		}
	}
	if (gto || (mes11 && !sj))
	{
		pool_save = POOLN;
		return;
	}
	if (banned)
		return;
	/* The C front end gives no register messages to a procedure that
	 * calls setjmp. Its word arguments and locals are candidates still
	 * if no argument's address is taken: each counts its word accesses
	 * (the checks below drop one accessed otherwise). Not a volatile
	 * one: the front end marks each volatile read or store with a nop
	 * after it, and such a variable keeps its last value through
	 * longjmp, while the pool returns to what it was at the setjmp. A
	 * nop that follows no access of a local or argument (a volatile
	 * object through a pointer, ...) leaves everything in the frame. */
	if (sj && !nc)
	{
		arith vol[16];
		int nvol = 0, noargs = 0;
		for (i = f->from; i < f->to; i++)
		{
			struct e_instr* p = &body[i];
			if (p->em_type != EM_MNEM)
				continue;
			/* #150: with a volatile access (a front-end nop) in the
			 * procedure, its arguments stay in their frame. Locals
			 * still go by the access each nop follows. */
			if (p->em_opcode == op_nop && p->em_argtype == VOLNOP)
				noargs = 1;
			if (p->em_argtype == cst_ptyp && p->em_cst >= 0
			    && (p->em_opcode == op_lal || p->em_opcode == op_ldl
			        || p->em_opcode == op_sdl))
				return;
			if (p->em_type != EM_MNEM || p->em_opcode != op_nop || p->em_argtype != VOLNOP
			    || p->em_cst == VOL_NOLOCAL)
				continue;
			if (p->em_cst == VOL_UNKNOWN || nvol == 16)
				return;
			vol[nvol++] = p->em_cst;
		}
		for (i = f->from; i < f->to; i++)
		{
			struct e_instr* p = &body[i];
			if (p->em_type != EM_MNEM || p->em_argtype != cst_ptyp
			    || (p->em_cst & 1) || !ovl_word(p->em_opcode))
				continue;
			if (noargs && p->em_cst >= 0)
				continue;
			for (j = 0; j < nvol && (vol[j] < p->em_cst - 3 || vol[j] > p->em_cst + 1); j++)
				; /* (a volatile long or byte overlapping it too) */
			if (j < nvol)
				continue;
			for (j = 0; j < nc && cand[j].off != p->em_cst; j++)
				;
			if (j == nc)
			{
				if (nc == 64)
					continue;
				cand[nc].off = p->em_cst;
				cand[nc++].count = 0;
			}
			cand[j].count++;
		}
		/* A local's address: used at once by one load or store (a byte
		 * local), it covers that many bytes; otherwise the object may
		 * extend up to the arguments, and no word above it is taken. */
		for (i = f->from; i < f->to; i++)
		{
			struct e_instr* p = &body[i];
			struct e_instr* q = i + 1 < f->to ? &body[i + 1] : 0;
			arith o, n;
			if (p->em_type != EM_MNEM || p->em_opcode != op_lal
			    || p->em_argtype != cst_ptyp || p->em_cst >= 0)
				continue;
			o = p->em_cst;
			if (q && q->em_type == EM_MNEM && (q->em_opcode == op_loi || q->em_opcode == op_sti)
			    && q->em_argtype == cst_ptyp)
				n = q->em_cst;
			else
				n = -o;
			for (j = 0; j < nc; j++)
				if (cand[j].off < 0 && cand[j].off + 2 > o && cand[j].off < o + n)
					cand[j].off = -99999;
		}
	}
	/* every frame access must be a 2-byte one at the candidate's offset */
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* p = &body[i];
		arith o, sz;
		if (p->em_type != EM_MNEM || p->em_argtype != cst_ptyp)
			continue;
		switch (p->em_opcode)
		{
			case op_lol: case op_stl: case op_inl: case op_del: case op_zrl:
			case op_lil: case op_sil:
				sz = 0; break; /* exact 2-byte access (lil, sil: of the pointer) */
			case op_lal:
				/* used at once by one load or store: that many bytes */
				sz = 2;
				if (i + 1 < f->to && body[i + 1].em_type == EM_MNEM
				    && (body[i + 1].em_opcode == op_loi || body[i + 1].em_opcode == op_sti)
				    && body[i + 1].em_argtype == cst_ptyp && body[i + 1].em_cst > 0)
					sz = body[i + 1].em_cst;
				break;
			case op_ldl: case op_sdl: sz = 4; break;
			default: continue;
		}
		o = p->em_cst;
		for (j = 0; j < nc; j++)
		{
			if (sz == 0)
			{
				if (o != cand[j].off && o > cand[j].off - 2 && o < cand[j].off + 2)
					cand[j].off = -99999; /* overlapping, not the same */
			}
			else if (o > cand[j].off - sz && o < cand[j].off + 2)
				cand[j].off = -99999;
			else if (p->em_opcode == op_lal)
			{
				/* another object's address */
			}
		}
	}
	/* the most used first; a slot costs a save and a restore per call
	 * (and a load for an argument), so rarely used variables stay */
	for (m = 0; m < POOLN; m++)
	{
		int best = -1;
		for (j = 0; j < nc; j++)
			if (cand[j].off != -99999 && cand[j].count >= (cand[j].off >= 0 ? pool_amin : pool_lmin)
			    && (best < 0 || cand[j].count > cand[best].count))
				best = j;
		if (best < 0)
			break;
		pool_off[pool_n++] = cand[best].off;
		cand[best].off = -99999;
	}
	pool_save = pool_n;
}

static void pool_prologue(struct proc* f, struct e_instr* p)
{
	int j;
	arith nl = f->nlocals;
	procno++;
	section(0);
	if (!ovl_second) /* (after a static variant: at its .OF_ marker) */
	{
		isr_stub(p->em_pnam);
		proc_entry(p->em_pnam);
	}
	hasnloc = 1;
	pool_base = -(nl + 2 * pool_save);
	if (pool_save)
		emitf("\tmov r1,#%d\n", 2 * pool_save); /* .prop saves them */
	dptr_cst(nl + 2 * pool_save);
	call(pool_save ? ".prop" : ".pro");
	for (j = 0; j < pool_n; j++)
		if (pool_off[j] >= 0) /* an argument: into its home */
			emitf("\tmov dptr,#%d\n\tlcall .lbadd\n\tmovx a,@dptr\n\tmov 0x%02x,a\n"
			       "\tinc dptr\n\tmovx a,@dptr\n\tmov 0x%02x,a\n",
			    frame(pool_off[j]) & 0xffff, POOL + 2 * j, POOL + 2 * j + 1);
}

/* Restore the pool slots saved by the prologue; with unwind, also the
 * frame (and the caller's code follows with RET). */
static void pool_restore_and(int unwind)
{
	if (!pool_save)
	{
		if (unwind)
			emitf("\tlcall .unwind\n");
		return;
	}
	emitf("\tmov r1,#%d\n\tmov dptr,#%d\n\tlcall %s\n", 2 * pool_save,
	    frame(pool_base) & 0xffff, unwind ? ".unwp" : ".poolld");
}

static void pool_restore(void)
{
	pool_restore_and(0);
}

static int frame_offset(arith n)
{
	return frame(n);
}

/* DPTR := LB + frame offset of EM local n. */
static void dptr_local(arith n)
{
	emitf("\tmov dptr,#%d\n\tlcall .lbadd\n", frame_offset(n) & 0xffff);
}

static void emit_sym_text(struct e_instr* p, char* buf, size_t sz, long* off)
{
	*off = 0;
	switch (p->em_argtype)
	{
		case nof_ptyp:
			snprintf(buf, sz, ".D%ld", (long)p->em_dlb);
			*off = (long)p->em_off;
			break; /* the caller sets rom (is_rom_dlb) */
		case sof_ptyp:
			snprintf(buf, sz, "%s%s", dpfx(p->em_dnam), p->em_dnam);
			*off = (long)p->em_off;
			break;
		case pro_ptyp:
			snprintf(buf, sz, "_%s", p->em_pnam);
			break;
		case ilb_ptyp:
			snprintf(buf, sz, ".I%d_%ld", procno, (long)p->em_ilb);
			break;
		default:
			fatal("ra: unexpected operand", NULL);
	}
}

/* Point DPTR at the address in item i (consumed by the caller). */
static void set_dptr(int i)
{
	struct ve* e = &vs[i];
	switch (e->k)
	{
		case VC: emitf("\tmov dptr,#%ld\n", e->v & 0xffff); break;
		case VS: dptr_sym(e); break;
		case VR: /* the item is used up: its pair is dead after this */
			emitf("\tmov 0x82,%s" DEADMARK "\n\tmov 0x83,%s" DEADMARK "\n", rn(e->r, 0), rn(e->r, 1));
			break;
		case VL: emitf("\tmov 0x82,%s\n\tmov 0x83,%s\n", bsrc(e, 0), bsrc(e, 1)); break;
		case VF: emitf("\tmov dptr,#%d\n\tlcall .lbadd\n", (int)(e->v & 0xffff)); break;
	}
}

/* A pointer (not a constant) in the SFR window traps (README, section 7).
 * With the code window (-c), DPTR set from item i: before a load, a
 * pointer that may lie in the window goes through .cwin, which leaves
 * DPTR at a copy of the code bytes (in the library, -l, through .cwchk,
 * which tests DPH itself); before a store, the window traps (.dptrwin). */
static void window_check(int i, int load)
{
	long hi = item_hi(&vs[i]);
	if (codewin)
	{
		if (vs[i].k == VC || (vs[i].k == VS && !vs[i].rom) || (hi > 0 && hi <= CODEWIN))
			return;
		if (no_window_checks)
		{
			if (load)
				emitf("\tlcall .cwchk\n");
			else if (vs[i].k == VS)
				emitf("\tlcall .dptrwin\n"); /* a store into .rom */
			return;
		}
		ralab++;
		emitf("\tmov a,0x83\n\tjnb 0xe7,.R%d\n\tlcall %s\n.R%d:\n", ralab,
		    load ? ".cwin" : ".dptrwin", ralab);
		return;
	}
	if (no_window_checks || vs[i].k == VC || vs[i].k == VS || (hi > 0 && hi <= SFR_WINDOW))
		return;
	emitf("\tlcall .dpwin\n"); /* tests DPH itself: 3 bytes, not 8 */
}

/* Binary operation on the top two items, result replacing them. */
enum { B_ADD, B_SUB, B_AND, B_OR, B_XOR };

static int byte_only(struct ve* e);
static int low_byte_next(void);

static void ra_binop(int op)
{
	struct ve *a, *b, src;
	int d, i, fresh, low;
	long hi;

	need(2);
	a = &vs[nv - 2];
	b = &vs[nv - 1];
	if (a->k == VC && b->k == VC)
	{
		long x = a->v, y = b->v, z = 0;
		switch (op)
		{
			case B_ADD: z = x + y; break;
			case B_SUB: z = x - y; break;
			case B_AND: z = x & y; break;
			case B_OR: z = x | y; break;
			case B_XOR: z = x ^ y; break;
		}
		pop_n(2);
		push_vc(z);
		return;
	}
	if (op == B_ADD && (b->k == VS || b->k == VF) && a->k == VC)
	{
		struct ve t = *a;
		*a = *b;
		*b = t;
	}
	if ((op == B_ADD || op == B_SUB) && (a->k == VS || a->k == VF) && b->k == VC)
	{
		/* 16-bit arithmetic; small negative offsets stay readable */
		a->v = (short)((a->v + (op == B_ADD ? b->v : -b->v)) & 0xffff);
		pop_n(1);
		return;
	}
	if (op == B_SUB && a->k == VF && b->k == VF)
	{
		long z = a->v - b->v;
		pop_n(2);
		push_vc(z);
		return;
	}
	if (op == B_ADD && b->k == VC && b->v == 0)
	{
		pop_n(1);
		return;
	}
	/* commutative: the register operand on the left, a constant on the
	 * right */
	if (op != B_SUB && ((b->k == VR && a->k != VR) || (a->k == VC && b->k == VL)))
	{
		struct ve t = *a;
		*a = *b;
		*b = t;
	}
	if (op == B_ADD && (a->k == VS) != (b->k == VS) && (a->k == VR || a->k == VL
	    || b->k == VR || b->k == VL))
	{
		/* a label plus a value: the label's bytes from DPTR, not
		 * through a pair (M3.19) */
		struct ve sym = a->k == VS ? *a : *b;
		int x = a->k == VS ? nv - 1 : nv - 2, one;
		src = vs[x];
		one = byte_only(&src);
		d = dest_for(x);
		if (d < 0)
			d = alloc_pair(); /* a spill only takes items below */
		dptr_sym(&sym);
		emitf("\tmov a,%s\n\tadd a,0x82\n\tmov %s,a\n", bsrc(&src, 0), rn(d, 0));
		if (low_byte_next())
			;
		else if (one)
			emitf("\tclr a\n");
		else
			emitf("\tmov a,%s\n", bsrc(&src, 1));
		if (!low_byte_next())
			emitf("\taddc a,0x83\n\tmov %s,a\n", rn(d, 1));
		hi = item_hi(&sym) && item_hi(&src) ? item_hi(&sym) + item_hi(&src) - 1 : 0;
		pop_n(2);
		push_vr(d);
		vs[nv - 1].hi = hi <= 0x10000L ? hi : 0;
		return;
	}
	simple(nv - 1);
	simple(nv - 2);
	a = &vs[nv - 2];
	b = &vs[nv - 1];
	{
		long ha = item_hi(a), hb = item_hi(b);
		hi = 0;
		if (op == B_ADD && ha && hb && ha + hb - 1 <= 0x10000L)
			hi = ha + hb - 1;
		else if (op == B_AND && (ha || hb))
			hi = !ha ? hb : !hb ? ha : ha < hb ? ha : hb;
	}
	d = dest_for(nv - 2);
	fresh = d < 0;
	if (fresh)
	{
		/* a fresh pair for the result, computed from a where it is */
		src = *a;
		d = alloc_pair(); /* a spill only takes items below a */
		a = &vs[nv - 2];
		b = &vs[nv - 1];
	}
	else
		src = *a;
	if (op == B_SUB)
		emitf("\tclr c\n");
	low = low_byte_next();
	for (i = 0; i < 2 - low; i++)
	{
		const char* ins;
		/* constant byte shortcuts */
		if (b->k == VC)
		{
			int c = (int)((b->v >> (8 * i)) & 0xff);
			if (((op == B_OR || op == B_XOR) && c == 0) || (op == B_AND && c == 0xff))
			{
				if (fresh)
					emitf("\tmov %s,%s\n", rn(d, i), bsrc(&src, i));
				continue;
			}
			if (op == B_AND && c == 0)
			{
				emitf("\tmov %s,#0\n", rn(d, i));
				continue;
			}
		}
		switch (op)
		{
			case B_ADD: ins = i ? "addc" : "add"; break;
			case B_SUB: ins = "subb"; break;
			case B_AND: ins = "anl"; break;
			case B_OR: ins = "orl"; break;
			default: ins = "xrl"; break;
		}
		emitf("\tmov a,%s\n\t%s a,%s\n\tmov %s,a\n", bsrc(&src, i), ins, bsrc(b, i), rn(d, i));
	}
	pop_n(2);
	push_vr(d);
	vs[nv - 1].hi = hi;
}

/* Unary in place: the top item into a register of its own. */
static int top_reg(void)
{
	int i;
	need(1);
	i = must_reg(nv - 1);
	vs[i].hi = 0; /* the caller changes it: no bound (unless it sets one) */
	return vs[i].r;
}

static void ra_cmp_c(int sign, struct ve* a, struct ve* b)
{
	/* C := a < b */
	if (!sign)
	{
		emitf("\tclr c\n\tmov a,%s\n\tsubb a,%s\n\tmov a,%s\n\tsubb a,%s\n",
		    bsrc(a, 0), bsrc(b, 0), bsrc(a, 1), bsrc(b, 1));
		return;
	}
	if (b->k == VC)
		emitf("\tclr c\n\tmov a,%s\n\tsubb a,%s\n\tmov a,%s\n\txrl a,#0x80\n\tsubb a,#%d\n",
		    bsrc(a, 0), bsrc(b, 0), bsrc(a, 1), (int)(((b->v >> 8) & 0xff) ^ 0x80));
	else
		emitf("\tmov a,%s\n\txrl a,#0x80\n\tmov 0xf0,a\n"
		       "\tclr c\n\tmov a,%s\n\tsubb a,%s\n\tmov a,%s\n\txrl a,#0x80\n\tsubb a,0xf0\n",
		    bsrc(b, 1), bsrc(a, 0), bsrc(b, 0), bsrc(a, 1));
}

enum { C_EQ, C_NE, C_LT, C_LE, C_GT, C_GE };

static void jump_to(const char* ins, struct e_instr* p)
{
	emitf("\t%s ", ins);
	put_ilb(p);
	emitf("\n");
}

/* Branch if A differs from operand x: cjne, or jnz against #0 (one byte
 * less; cjne would also clear C, which no branch target reads). The
 * caller emits the label. */
static void jump_ne(const char* x)
{
	if (!strcmp(x, "#0"))
		emitf("\tjnz ");
	else
		emitf("\tcjne a,%s,", x);
}

/* Item e is known to be below 0x100: its high byte is 0. */
static int byte_only(struct ve* e)
{
	long h = item_hi(e);
	return h > 0 && h <= 0x100;
}

/* Compare the top two items (a below b) and branch to p's label. */
static void ra_cmpbr(int cond, int sign, struct e_instr* p)
{
	struct ve *a, *b;

	need(2);
	flush_below(2);
	simple(nv - 1);
	simple(nv - 2);
	a = &vs[nv - 2];
	b = &vs[nv - 1];
	if (cond == C_GT || cond == C_LE)
	{
		struct ve* t = a;
		a = b;
		b = t;
		cond = cond == C_GT ? C_LT : C_GE;
	}
	if (cond == C_EQ || cond == C_NE)
	{
		if (a->k == VC)
		{
			struct ve* t = a;
			a = b;
			b = t;
		}
		if (b->k == VC && (a->k == VC || (byte_only(a) && (b->v & 0xff00))))
		{
			/* known: two constants, or a byte against a larger one */
			int eq = a->k == VC && ((a->v ^ b->v) & 0xffff) == 0;
			if (eq == (cond == C_EQ))
				jump_to("sjmp", p);
		}
		else if (byte_only(a) && byte_only(b))
		{
			/* the high bytes are both 0 */
			emitf("\tmov a,%s\n", bsrc(a, 0));
			if (cond == C_NE)
			{
				jump_ne(dsrc(b, 0));
				put_ilb(p);
				emitf("\n");
			}
			else
			{
				if (strcmp(dsrc(b, 0), "#0"))
					emitf("\txrl a,%s\n", dsrc(b, 0));
				jump_to("jz", p);
			}
		}
		else if (b->k == VC && (b->v & 0xffff) == 0)
		{
			emitf("\tmov a,%s\n\torl a,%s\n", bsrc(a, 0), bsrc(a, 1));
			jump_to(cond == C_EQ ? "jz" : "jnz", p);
		}
		else if (cond == C_NE)
		{
			emitf("\tmov a,%s\n", bsrc(a, 0));
			jump_ne(dsrc(b, 0));
			put_ilb(p);
			emitf("\n\tmov a,%s\n", bsrc(a, 1));
			jump_ne(dsrc(b, 1));
			put_ilb(p);
			emitf("\n");
		}
		else
		{
			/* equal: the high bytes XOR to zero (A and C are dead
			 * at the label either way) */
			ralab++;
			emitf("\tmov a,%s\n", bsrc(a, 0));
			jump_ne(dsrc(b, 0));
			emitf(".R%d\n\tmov a,%s\n", ralab, bsrc(a, 1));
			if (strcmp(dsrc(b, 1), "#0"))
				emitf("\txrl a,%s\n", dsrc(b, 1));
			jump_to("jz", p);
			emitf(".R%d:\n", ralab);
		}
	}
	else if (sign && b->k == VC && b->v == 0)
	{
		/* a < 0: the sign bit */
		emitf("\tmov a,%s\n", bsrc(a, 1));
		jump_to(cond == C_LT ? "jb 0xe7," : "jnb 0xe7,", p);
	}
	else
	{
		ra_cmp_c(sign, a, b);
		jump_to(cond == C_LT ? "jc" : "jnc", p);
	}
	pop_n(2);
}

/* Branch on the top item against zero. */
static void ra_zbr(int cond, struct e_instr* p)
{
	struct ve* t;
	need(1);
	flush_below(1);
	simple(nv - 1);
	t = &vs[nv - 1];
	if (t->k == VC)
	{
		int v = (int)(short)(t->v & 0xffff), go = 0;
		switch (cond)
		{
			case C_EQ: go = v == 0; break;
			case C_NE: go = v != 0; break;
			case C_LT: go = v < 0; break;
			case C_LE: go = v <= 0; break;
			case C_GT: go = v > 0; break;
			case C_GE: go = v >= 0; break;
		}
		pop_n(1);
		if (go)
			jump_to("sjmp", p);
		return;
	}
	switch (cond)
	{
		case C_EQ:
		case C_NE:
			emitf("\tmov a,%s\n", bsrc(t, 0));
			if (!byte_only(t))
				emitf("\torl a,%s\n", bsrc(t, 1));
			jump_to(cond == C_EQ ? "jz" : "jnz", p);
			break;
		case C_LT:
		case C_GE:
			emitf("\tmov a,%s\n", bsrc(t, 1));
			jump_to(cond == C_LT ? "jb 0xe7," : "jnb 0xe7,", p);
			break;
		case C_LE:
			emitf("\tmov a,%s\n", bsrc(t, 1));
			jump_to("jb 0xe7,", p);
			emitf("\torl a,%s\n", bsrc(t, 0));
			jump_to("jz", p);
			break;
		case C_GT:
			ralab++;
			emitf("\tmov a,%s\n\tjb 0xe7,.R%d\n\torl a,%s\n", bsrc(t, 1), ralab, bsrc(t, 0));
			jump_to("jnz", p);
			emitf(".R%d:\n", ralab);
			break;
	}
	pop_n(1);
}

/* Set: the top two items compared, 1 or 0 in their place. */
static void ra_cmpset(int cond, int sign)
{
	struct ve *a, *b;
	int d;

	need(2);
	simple(nv - 1);
	simple(nv - 2);
	if (vs[nv - 2].k == VR)
		d = vs[nv - 2].r;
	else if (vs[nv - 1].k == VR)
		d = vs[nv - 1].r;
	else
		d = alloc_pair(); /* a spill only takes items below the operands */
	a = &vs[nv - 2];
	b = &vs[nv - 1];
	if (cond == C_EQ || cond == C_NE)
	{
		ralab++;
		emitf("\tmov a,%s\n\txrl a,%s\n\tjnz .R%d\n\tmov a,%s\n\txrl a,%s\n.R%d:\n"
		       "\tadd a,#0xff\n",
		    bsrc(a, 0), bsrc(b, 0), ralab, bsrc(a, 1), bsrc(b, 1), ralab);
		if (cond == C_EQ)
			emitf("\tcpl c\n");
	}
	else
	{
		if (cond == C_GT || cond == C_LE)
		{
			struct ve* t = a;
			a = b;
			b = t;
			cond = cond == C_GT ? C_LT : C_GE;
		}
		ra_cmp_c(sign, a, b);
		if (cond == C_GE)
			emitf("\tcpl c\n");
	}
	emitf("\tclr a\n\trlc a\n\tmov %s,a\n\tmov %s,#0\n", rn(d, 0), rn(d, 1));
	pop_n(2);
	push_vr(d);
	vs[nv - 1].hi = 2; /* 0 or 1 */
}

/* A runtime routine taking a in R4:R5 and b in R6:R7, leaving the result
 * in R6:R7 (the HIN/HIN2/HOUT convention of the first path). */
static void ra_helper2(const char* name)
{
	need(2);
	flush_below(2);
	simple(nv - 1);
	simple(nv - 2);
	ra_place(nv - 1, P67);
	ra_place(nv - 2, P45);
	set_hbits(1, 1, 1);
	emitf("\tlcall %s\n", name);
	pop_n(2);
	push_vr(P67);
}

static void ra_mul(void)
{
	int j;
	need(2);
	if (vs[nv - 1].k == VC && vs[nv - 2].k == VC)
	{
		long z = vs[nv - 2].v * vs[nv - 1].v;
		pop_n(2);
		push_vc(z);
		return;
	}
	if (vs[nv - 2].k == VC && !(vs[nv - 1].k == VC))
	{
		struct ve t = vs[nv - 1];
		vs[nv - 1] = vs[nv - 2];
		vs[nv - 2] = t;
	}
	for (j = 0; j < nv - 2 && vs[j].k != VR; j++)
		;
	if (j < nv - 2 && vs[nv - 1].k == VC && (vs[nv - 1].v & 0xffff) >= 2
	    && (vs[nv - 1].v & 0xffff) <= 255)
	{
		/* by a byte constant with values in registers below (.mul16
		 * would push them): two MUL AB, nothing else clobbered */
		int c = (int)(vs[nv - 1].v & 0xff), d;
		pop_n(1);
		d = top_reg();
		emitf("\tmov a,%s\n\tmov 0xf0,#%d\n\tmul ab\n\txch a,%s\n\tmov 0xf0,#%d\n\tmul ab\n"
		       "\txch a,%s\n\tadd a,0xf0\n\tmov %s,a\n",
		    rn(d, 1), c, rn(d, 0), c, rn(d, 0), rn(d, 1));
		return;
	}
	flush_below(2);
	simple(nv - 1);
	simple(nv - 2);
	ra_place(nv - 1, P23);
	ra_place(nv - 2, P67);
	emitf("\tlcall .mul16\n");
	pop_n(2);
	push_vr(P67);
}

/* Shift of the item below by the constant on top; 0 if not done here. */
static int ra_shift_const(int op)
{
	long c;
	int d, k;

	need(2);
	if (vs[nv - 1].k != VC)
		return 0;
	c = vs[nv - 1].v;
	if (c < 0 || c > 15)
		return 0;
	pop_n(1);
	if (c == 0)
		return 1;
	d = top_reg();
	if (c >= 8)
	{
		if (op == op_sli)
			emitf("\tmov %s,0x%02x\n\tmov %s,#0\n", rn(d, 1), pairlo[d], rn(d, 0));
		else if (op == op_sru)
			emitf("\tmov %s,0x%02x\n\tmov %s,#0\n", rn(d, 0), pairlo[d] + 1, rn(d, 1));
		else
			emitf("\tmov a,%s\n\tmov %s,a\n\trlc a\n\tsubb a,0xe0\n\tmov %s,a\n",
			    rn(d, 1), rn(d, 0), rn(d, 1));
		k = 8;
		if (c >= 12)
		{
			/* four more in one byte with SWAP */
			int b = op == op_sli ? 1 : 0;
			emitf("\tmov a,%s\n\tswap a\n\tanl a,#0x%s\n", rn(d, b),
			    op == op_sli ? "f0" : "0f");
			if (op == op_sri)
			{
				ralab++;
				emitf("\tjnb 0xe3,.R%d\n\torl a,#0xf0\n.R%d:\n", ralab, ralab);
			}
			emitf("\tmov %s,a\n", rn(d, b));
			k = 12;
		}
		for (; k < c; k++)
		{
			if (op == op_sli)
				emitf("\tmov a,%s\n\tadd a,0xe0\n\tmov %s,a\n", rn(d, 1), rn(d, 1));
			else if (op == op_sru)
				emitf("\tclr c\n\tmov a,%s\n\trrc a\n\tmov %s,a\n", rn(d, 0), rn(d, 0));
			else
				emitf("\tmov a,%s\n\tmov c,0xe7\n\trrc a\n\tmov %s,a\n", rn(d, 0), rn(d, 0));
		}
		return 1;
	}
	if (c == 7)
	{
		/* by 7: one bit the other way, then a byte move */
		if (op == op_sli)
			emitf("\tmov a,%s\n\trrc a\n\tmov a,%s\n\trrc a\n\tmov %s,a\n"
			       "\tclr a\n\trrc a\n\tmov %s,a\n", rn(d, 1), rn(d, 0), rn(d, 1), rn(d, 0));
		else
			emitf("\tmov a,%s\n\trlc a\n\tmov a,%s\n\trlc a\n\tmov %s,a\n"
			       "\tclr a\n\t%s\n\tmov %s,a\n", rn(d, 0), rn(d, 1), rn(d, 0),
			    op == op_sru ? "rlc a" : "subb a,#0", rn(d, 1));
		return 1;
	}
	if (c >= 4)
	{
		/* by 4 with SWAP, then single steps */
		if (op == op_sli)
			emitf("\tmov a,%s\n\tswap a\n\tanl a,#0xf0\n\tmov %s,a\n"
			       "\tmov a,%s\n\tswap a\n\tmov %s,a\n\tanl a,#0x0f\n\torl a,%s\n\tmov %s,a\n"
			       "\tmov a,%s\n\tanl a,#0xf0\n\tmov %s,a\n",
			    rn(d, 1), rn(d, 1), rn(d, 0), rn(d, 0), rn(d, 1), rn(d, 1), rn(d, 0), rn(d, 0));
		else
		{
			emitf("\tmov a,%s\n\tswap a\n\tanl a,#0x0f\n\tmov %s,a\n"
			       "\tmov a,%s\n\tswap a\n\tmov %s,a\n\tanl a,#0xf0\n\torl a,%s\n\tmov %s,a\n"
			       "\tmov a,%s\n\tanl a,#0x0f\n",
			    rn(d, 0), rn(d, 0), rn(d, 1), rn(d, 1), rn(d, 0), rn(d, 0), rn(d, 1));
			if (op == op_sri)
			{
				ralab++;
				emitf("\tjnb 0xe3,.R%d\n\torl a,#0xf0\n.R%d:\n", ralab, ralab);
			}
			emitf("\tmov %s,a\n", rn(d, 1));
		}
		c -= 4;
	}
	for (k = 0; k < c; k++)
	{
		if (op == op_sli)
			emitf("\tmov a,%s\n\tadd a,0xe0\n\tmov %s,a\n\tmov a,%s\n\trlc a\n\tmov %s,a\n",
			    rn(d, 0), rn(d, 0), rn(d, 1), rn(d, 1));
		else
			emitf("\tmov a,%s\n\t%s\n\trrc a\n\tmov %s,a\n\tmov a,%s\n\trrc a\n\tmov %s,a\n",
			    rn(d, 1), op == op_sru ? "clr c" : "mov c,0xe7", rn(d, 1),
			    rn(d, 0), rn(d, 0));
	}
	return 1;
}

/* ------------------------------------------------------------------ */

/*
 * Items below a call's arguments survive the call outside the EM stack:
 * a register item on the hardware stack, a constant or a pool variable
 * as it is (callees preserve the pool). keep_below takes them out of the
 * model (into kept[]); restore_below puts them back after the call, the
 * register items popped into pairs other than R6:R7 when the result
 * comes there. Too many register items: the old way, all pushed.
 */
static struct ve kept[MAXV];
static int nkept;

static int keep_below(int k, int result67)
{
	int below = nv - k, i, regs = 0;
	if (below <= 0)
		return 0;
	for (i = 0; i < below; i++)
	{
		if (vs[i].k == VR)
			regs++;
		else if (vs[i].k == VL && (leaf || vs[i].s[0]))
			regs = 99; /* leaf block: not preserved (no calls in leaves anyway) */
	}
	if (regs > 3)
	{
		flush_n(below); /* the items below onto the EM stack, in order */
		return 0;
	}
	for (i = 0; i < below; i++)
		if (vs[i].k == VR)
			emitf("\tpush 0x%02x\n\tpush 0x%02x\n", pairlo[vs[i].r], pairlo[vs[i].r] + 1);
	memcpy(kept, vs, below * sizeof(vs[0]));
	nkept = below;
	memmove(&vs[0], &vs[below], k * sizeof(vs[0]));
	nv = k;
	return below;
}

static void restore_below(int n, int result67)
{
	int i, j, used = 0;
	if (!n)
		return;
	/* pairs: the original ones, except R6:R7 under a result */
	for (i = 0; i < n; i++)
		if (kept[i].k == VR && !(result67 && kept[i].r == P67))
			used |= 1 << kept[i].r;
	for (i = 0; i < n; i++)
		if (kept[i].k == VR && result67 && kept[i].r == P67)
		{
			for (j = 0; j < NPAIR; j++)
				if (j != P67 && !(used & (1 << j)))
					break;
			kept[i].r = j;
			used |= 1 << j;
		}
	for (i = n - 1; i >= 0; i--)
		if (kept[i].k == VR)
			emitf("\tpop 0x%02x\n\tpop 0x%02x\n", pairlo[kept[i].r] + 1, pairlo[kept[i].r]);
	/* back under whatever the model holds now (nothing, or the result) */
	memmove(&vs[n], &vs[0], nv * sizeof(vs[0]));
	memcpy(vs, kept, n * sizeof(vs[0]));
	nv += n;
}


/*
 * Merge labels: a label where the EM stack holds exactly one word, and
 * which only bra and falling through reach (the value of c ? a : b, or
 * of && and || as a value), takes that word in R6:R7 instead of memory.
 * The stack depth at each label comes from simulating the procedure;
 * an instruction whose stack effect is not known here leaves the
 * procedure without merge labels.
 */
#define MAXMERGE 256
static long merge_lab[MAXMERGE];
static int nmerge;

static int is_merge(long ilb)
{
	int i;
	for (i = 0; i < nmerge; i++)
		if (merge_lab[i] == ilb)
			return 1;
	return 0;
}

/* Stack effect in bytes of p; 0x7fff if unknown. lc1, lc2: the operands
 * of the last two loc (for the conversions). */
static int stack_effect(struct e_instr* p, long lc1, long lc2)
{
	int n = p->em_argtype == cst_ptyp ? (int)p->em_cst : -1;
	switch (p->em_opcode)
	{
		case op_lin: case op_lni: case op_nop: case op_fil: case op_cal: case op_bra:
		case op_adp: case op_inc: case op_dec: case op_inl: case op_del: case op_ine:
		case op_dee: case op_zrl: case op_zre: case op_lof:
		case op_teq: case op_tne: case op_tlt: case op_tle: case op_tgt: case op_tge:
		case op_ret: case op_rtt: case op_gto: case op_sig:
			return 0; /* (ret and the like end the block anyway) */
		case op_csa: case op_csb:
			return -4;
		case op_lim:
			return 2;
		case op_trp: case op_sim: case op_rck:
			return -2;
		case op_loc: case op_lol: case op_loe: case op_lae: case op_lal: case op_lpi:
		case op_lxl: case op_lxa: case op_lor: case op_lil:
			return 2;
		case op_ldc: case op_ldl: case op_lde:
			return 4;
		case op_ldf: return 2;
		case op_lfr: case op_zer: case op_dup:
			return n < 0 || (n & 1) ? 0x7fff : n;
		case op_loi: /* a byte takes a word; other odd sizes: not here */
			return n < 0 || (n > 1 && (n & 1)) ? 0x7fff : (n == 1 ? 2 : n) - 2;
		case op_stl: case op_ste: case op_sil:
		case op_zeq: case op_zne: case op_zlt: case op_zle: case op_zgt: case op_zge:
		case op_cai: case op_sli: case op_slu: case op_sri: case op_sru: case op_rol: case op_ror:
			return -2;
		case op_sdl: case op_sde: case op_stf:
		case op_beq: case op_bne: case op_blt: case op_ble: case op_bgt: case op_bge:
			return -4;
		case op_sdf: return -6;
		case op_sti: return n < 0 || (n > 1 && (n & 1)) ? 0x7fff : -2 - (n == 1 ? 2 : n);
		case op_asp: return n < 0 ? 0x7fff : -n;
		case op_adi: case op_adu: case op_sbi: case op_sbu: case op_mli: case op_mlu:
		case op_dvi: case op_dvu: case op_rmi: case op_rmu: case op_and: case op_ior:
		case op_xor: case op_ads:
			return n < 0 ? 0x7fff : -n;
		case op_sbs: return n < 0 ? 0x7fff : n - 4;
		case op_ngi: case op_com: case op_exg:
			return n < 0 ? 0x7fff : 0;
		case op_cmi: case op_cmu: return n < 0 ? 0x7fff : 2 - 2 * n;
		case op_cmp: return -2;
		case op_cii: case op_ciu: case op_cui: case op_cuu:
			return -4 - (int)lc1 + (int)lc2; /* loc from; loc to */
	}
	return 0x7fff;
}

static void merge_plan(struct proc* f)
{
	size_t i;
	int pass, depth, changed;
	long lc1 = 0, lc2 = 0;
	struct { long ilb; int depth; int bad; } lab[MAXMERGE];
	int nl = 0, k;

	nmerge = 0;
	/* the labels; any use other than bra makes one unsuitable */
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_DEFILB && nl < MAXMERGE)
		{
			lab[nl].ilb = p->em_ilb;
			lab[nl].depth = -1;
			lab[nl].bad = 0;
			nl++;
		}
	}
	if (nl == MAXMERGE)
		return;
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* p = &body[i];
		long ref = -1;
		/* (a mes argument: a label an asm block jumps to, em_pc) */
		if ((p->em_type == EM_MNEM || p->em_type == EM_PSEU || p->em_type == EM_MESARG)
		    && p->em_argtype == ilb_ptyp)
			ref = p->em_ilb;
		if (p->em_type == EM_MNEM && p->em_argtype == cst_ptyp
		    && (em_flag[p->em_opcode - sp_fmnem] & EM_PAR) == PAR_B)
			ref = p->em_cst;
		if (ref < 0)
			continue;
		if (p->em_type == EM_MNEM && p->em_opcode == op_bra)
			continue;
		for (k = 0; k < nl; k++)
			if (lab[k].ilb == ref)
				lab[k].bad = 1;
	}
	/* targets of inlined case jumps (case.h) */
	for (k = 0; k < nl; k++)
		if (!lab[k].bad && case_target(f->from, f->to, lab[k].ilb))
			lab[k].bad = 1;
	/* depths: forward simulation, again until nothing changes */
	for (pass = 0; pass < 4; pass++)
	{
		changed = 0;
		depth = 0;
		for (i = f->from; i < f->to; i++)
		{
			struct e_instr* p = &body[i];
			int e;
			long ref = -1;
			if (p->em_type == EM_DEFILB)
			{
				for (k = 0; k < nl; k++)
					if (lab[k].ilb == p->em_ilb)
						break;
				if (depth >= 0 && lab[k].depth < 0)
				{
					lab[k].depth = depth;
					changed = 1;
				}
				else if (depth >= 0 && lab[k].depth != depth)
					return; /* inconsistent: give up */
				depth = lab[k].depth;
				continue;
			}
			if (p->em_type != EM_MNEM)
				continue;
			if (depth < 0)
				continue; /* unreachable so far */
			e = stack_effect(p, lc1, lc2);
			if (e == 0x7fff)
			{
				if (getenv("I51_RA_DEBUG"))
					fprintf(stderr, "%s: unknown effect of %s\n", f->name, em_mnem[p->em_opcode - sp_fmnem]);
				return;
			}
			if (p->em_opcode == op_loc && p->em_argtype == cst_ptyp)
			{
				lc1 = lc2;
				lc2 = p->em_cst;
			}
			depth += e;
			if (depth < 0)
				return; /* the simulation is wrong somewhere: no merges */
			if (p->em_argtype == ilb_ptyp)
				ref = p->em_ilb;
			else if (p->em_argtype == cst_ptyp
			    && (em_flag[p->em_opcode - sp_fmnem] & EM_PAR) == PAR_B)
				ref = p->em_cst;
			if (ref >= 0)
				for (k = 0; k < nl; k++)
					if (lab[k].ilb == ref && lab[k].depth < 0)
					{
						lab[k].depth = depth;
						changed = 1;
					}
			if (p->em_opcode == op_csa || p->em_opcode == op_csb)
			{
				/* an inlined one's targets: the depth after it */
				struct casetab* t = case_at(i, f->from);
				for (k = 0; t && k < nl; k++)
					if (lab[k].depth < 0 && case_has(t, lab[k].ilb))
					{
						lab[k].depth = depth;
						changed = 1;
					}
			}
			switch (p->em_opcode)
			{
				case op_bra: case op_ret: case op_rtt: case op_csa: case op_csb: case op_gto:
					depth = -1; /* no fall-through */
			}
		}
		if (!changed)
			break;
	}
	if (getenv("I51_RA_DEBUG"))
		for (k = 0; k < nl; k++)
			fprintf(stderr, "%s: label %ld depth %d bad %d\n", f->name, lab[k].ilb, lab[k].depth, lab[k].bad);
	for (k = 0; k < nl; k++)
		if (!lab[k].bad && lab[k].depth == 2 && nmerge < MAXMERGE)
			merge_lab[nmerge++] = lab[k].ilb;
}

/* Into a merge label: the one word in R6:R7, nothing else in the model. */
static void to_merge(void)
{
	need(1);
	flush_below(1);
	simple(nv - 1);
	ra_place(nv - 1, P67);
	nv = 0;
}

static void ra_ret(arith n)
{
	if (n == 2)
	{
		need(1);
		simple(nv - 1);
		if (leaf || light)
		{
			/* the value in R6:R7 and .fra (register-argument callers
			 * take R6:R7, others lfr) */
			ra_place(nv - 1, P67);
			emitf("\tmov 0x%02x,r6\n\tmov 0x%02x,r7\n", FRA, FRA + 1);
		}
		else
		{
			const char* m = vs[nv - 1].k == VR ? DEADMARK : "";
			emitf("\tmov 0x%02x,%s%s\n\tmov 0x%02x,%s%s\n", FRA, bsrc(&vs[nv - 1], 0), m,
			    FRA + 1, bsrc(&vs[nv - 1], 1), m);
		}
	}
	nv = 0;
	if (light)
		light_epilogue();
	else if (leaf)
		leaf_ret();
	else if (bare || ovl_cur)
		emitf("\tret\n");
	else
	{
		pool_restore_and(1);
		emitf("\tret\n");
	}
	ra_dead = 1;
}

/* ------------------------------------------------------------------ */

/*
 * 4-byte values (long, float): two items, the high word below the low
 * one, as on the EM stack. In registers such a value is one of two
 * sets, R4..R7 (Q47: R4:R5 the low word) or R0..R3 (Q03), which the
 * runtime's register forms take: .ldlr/.ldlb, .sdlr/.sdlb, .ld32/.ld32b,
 * .st32/.st32b, .push32/.push32b, .pop32/.pop32b, and the arithmetic,
 * compare and float routines ending in r (a in R4..R7, b in R0..R3) and
 * s (a in R0..R3, b in R4..R7).
 */
#define Q47 0
#define Q03 1
static const int qlo[2] = { P45, P01 }, qhi[2] = { P67, P23 };
static const char* const qsuf[2] = { "", "b" };

/* The set holding the value whose high word is item i, or -1. */
static int quad_in(int i)
{
	int q;
	if (i < 0 || i + 1 >= nv || vs[i].k != VR || vs[i + 1].k != VR)
		return -1;
	for (q = 0; q < 2; q++)
		if (vs[i].r == qhi[q] && vs[i + 1].r == qlo[q])
			return q;
	return -1;
}

static int quad_free(int q)
{
	return !pair_busy(qlo[q]) && !pair_busy(qhi[q]);
}

/* A free set for a new value, spilling register items below the top
 * keep items; -1 if none can be freed. */
static int alloc_quad(int keep)
{
	int i;
	for (;;)
	{
		if (quad_free(Q47))
			return Q47;
		if (quad_free(Q03))
			return Q03;
		for (i = 0; i < nv - keep; i++)
			if (vs[i].k == VR)
				break;
		if (i >= nv - keep)
			return -1;
		flush_n(i + 1);
	}
}

/* The value whose high word is item i into set q. */
static void place_quad(int i, int q)
{
	ra_place(i + 1, qlo[q]);
	ra_place(i, qhi[q]);
}

static void push_quad(int q)
{
	push_vr(qhi[q]);
	push_vr(qlo[q]);
}

/* The set to keep the value with high word i in for a store: where it
 * is, or Q47. */
static int store_quad(int i)
{
	int q = quad_in(i);
	return q < 0 ? Q47 : q;
}

/*
 * A routine on the top two 4-byte values, a below b: name"r" with
 * a in R4..R7 and b in R0..R3, name"s" the other way. b must be in the
 * model; a may be on the EM stack (then popped into the set left free).
 * The result in R4..R7 (2 bytes in R6:R7: res2). 0 if not done here.
 */
static int ra_quad2(const char* name, int res2)
{
	int qa, qb;
	if (nv < 2)
		return 0;
	if (nv >= 4)
	{
		flush_below(4);
		qa = quad_in(0);
		qb = quad_in(2);
		qa = qa == Q03 || qb == Q47 ? Q03 : Q47;
		place_quad(2, !qa);
		place_quad(0, qa);
	}
	else
	{
		flush_below(2);
		qb = quad_in(0);
		qa = qb == Q03 ? Q47 : Q03;
		place_quad(0, !qa);
		emitf("\tlcall .pop32%s\n", qsuf[qa]);
	}
	nv = 0;
	emitf("\tlcall %s%s\n", name, qa == Q47 ? "r" : "s");
	if (res2)
		push_vr(P67);
	else
		push_quad(Q47);
	return 1;
}


static struct e_instr* ra_next;
static int ra_used_next;

/* The instruction with code after q in its block, or 0. */
static struct e_instr* code_after(struct e_instr* q)
{
	if (!q)
		return NULL;
	for (q++; q < body + nbody && q->em_type == EM_MNEM; q++)
		if (q->em_opcode != op_lin && q->em_opcode != op_lni && q->em_opcode != op_nop)
			return q;
	return NULL;
}

static int is4(struct e_instr* q)
{
	return q && q->em_argtype == cst_ptyp && q->em_cst == 4;
}

static int quad_store(struct e_instr* q);

/* q shifts a 4-byte value (its count on top) */
static int shift4(struct e_instr* q)
{
	return q && (q->em_opcode == op_sli || q->em_opcode == op_slu || q->em_opcode == op_sri
	    || q->em_opcode == op_sru) && is4(q);
}

/*
 * Whether a 4-byte value loaded now is better in registers: q, the next
 * instruction, takes it there (a store, a float operation, a return, a
 * conversion), or loads the other operand of one. Otherwise the load
 * stays on the first path, where it pushes the value in the same call.
 */
static int quad_use(struct e_instr* q, int second)
{
	struct e_instr* r = code_after(q);
	if (!q)
		return 0;
	switch (q->em_opcode)
	{
		case op_sde:
			if (q->em_argtype == nof_ptyp && is_rom_dlb(q->em_dlb))
				return 0;
			return 1;
		case op_sdl:
			return q->em_argtype == cst_ptyp;
		case op_adf: case op_sbf: case op_mlf: case op_dvf: case op_cmf:
		case op_adi: case op_adu: case op_sbi: case op_sbu: case op_mli: case op_mlu:
		case op_dvi: case op_dvu: case op_rmi: case op_rmu: case op_cmi: case op_cmu:
		case op_cms: case op_and: case op_ior: case op_xor:
			return is4(q);
		case op_ngf: case op_ngi: case op_ret:
			return is4(q) && !second;
		case op_ldl: case op_lde: case op_ldc:
			return !second && quad_use(r, 1);
		case op_dup:
			/* dup 4; sdl/sde: stored from the registers */
			return is4(q) && !second && r && quad_store(r);
		case op_loc:
			if (shift4(r))
				return !second; /* the count */
			/* loc 4; loc <to>; cfi (cfu, cff, cii...) */
			if (q->em_argtype != cst_ptyp || q->em_cst != 4)
				return 0;
			r = r && r->em_opcode == op_loc ? code_after(r) : NULL;
			return !second && r && (r->em_opcode == op_cfi || r->em_opcode == op_cfu
			    || r->em_opcode == op_cff || r->em_opcode == op_cii || r->em_opcode == op_ciu
			    || r->em_opcode == op_cui || r->em_opcode == op_cuu);
		case op_lae: case op_lal: case op_lol: case op_loe:
			if ((q->em_opcode == op_lol || q->em_opcode == op_loe) && shift4(r))
				return !second; /* the count */
			/* an address, then sti 4 */
			return !second && r && r->em_opcode == op_sti && is4(r);
	}
	return 0;
}

/*
 * and, ior, xor 4 inline: a into R4..R7 (popped there if the model does
 * not hold it), b a constant (byte by byte, the identities skipped) or
 * in R0..R3. The result in R4..R7.
 */
static int ra_logic4(int op)
{
	static const char* const ins[] = { "anl", "orl", "xrl" };
	int i, k = op == op_and ? 0 : op == op_ior ? 1 : 2;
	int bc;
	long b;

	if (nv >= 4 && vs[nv - 3].k == VC && vs[nv - 4].k == VC
	    && !(vs[nv - 1].k == VC && vs[nv - 2].k == VC))
	{
		/* commutative: the constant on top */
		struct ve t[2];
		memcpy(t, &vs[nv - 4], sizeof t);
		memcpy(&vs[nv - 4], &vs[nv - 2], sizeof t);
		memcpy(&vs[nv - 2], t, sizeof t);
	}
	bc = vs[nv - 1].k == VC && vs[nv - 2].k == VC;
	b = bc ? (vs[nv - 1].v & 0xffff) | (vs[nv - 2].v & 0xffff) << 16 : 0;

	if (nv >= 4)
	{
		flush_below(4);
		if (!bc)
			place_quad(2, Q03);
		place_quad(0, Q47);
	}
	else
	{
		flush_below(2);
		if (!bc)
			place_quad(0, Q03);
		emitf("\tlcall .pop32\n");
	}
	nv = 0;
	for (i = 0; i < 4; i++)
	{
		int c = (int)(b >> (8 * i)) & 0xff;
		if (!bc)
			emitf("\tmov a,r%d\n\t%s a,r%d\n\tmov r%d,a\n", 4 + i, ins[k], i, 4 + i);
		else if ((k == 0 && c == 0xff) || (k != 0 && c == 0))
			continue;
		else if ((k == 0 && c == 0) || (k == 1 && c == 0xff))
			emitf("\tmov r%d,#%d\n", 4 + i, c);
		else
			emitf("\tmov a,r%d\n\t%s a,#%d\n\tmov r%d,a\n", 4 + i, ins[k], c, 4 + i);
	}
	push_quad(Q47);
	return 1;
}

/* p and q name the same idata variable. */
static int same_idata(struct e_instr* p, struct e_instr* q)
{
	if (p->em_argtype != q->em_argtype || (p->em_off & 0xffff) != (q->em_off & 0xffff))
		return 0;
	if (p->em_argtype == nof_ptyp)
		return p->em_dlb == q->em_dlb;
	return p->em_argtype == sof_ptyp && !strcmp(p->em_dnam, q->em_dnam);
}

/*
 * lde x (a long in idata), an operation with a constant or a negation,
 * sde x: the operation on x in place, without R4..R7 (anl/orl/xrl
 * direct,#c, or A through the bytes for a sum). The constant is on the
 * model already (ldc before the lde) or follows (ldc; op): then a
 * difference too. A logic operation followed by dup 4 leaves the result
 * on the model, read back from x. 1 if done (ra_next: the sde).
 */
static int ra_inplace4(struct e_instr* p)
{
	struct e_instr *q = ra_next, *st, *dup = NULL;
	unsigned long c = 0;
	int before = 0, op, i, k, dq = Q47;
	char name[160];

	if (!q || !is_idata(p) || (p->em_argtype == sof_ptyp && !strncmp(p->em_dnam, ".Oi_", 4)))
		return 0;
	snprintf(name, sizeof name, "%s", idata_addr(p, 0));
	if (volatile_label(name))
		return 0;
	if (nv >= 2 && vs[nv - 1].k == VC && vs[nv - 2].k == VC)
	{
		before = 1;
		c = ((unsigned long)vs[nv - 1].v & 0xffff) | ((unsigned long)vs[nv - 2].v & 0xffff) << 16;
	}
	else if (q->em_opcode == op_ldc && q->em_argtype == cst_ptyp)
	{
		c = (unsigned long)q->em_cst & 0xffffffffUL;
		q = code_after(q);
	}
	else if (!(q->em_opcode == op_ngi && is4(q)))
		return 0;
	if (!q || !is4(q))
		return 0;
	op = q->em_opcode;
	switch (op)
	{
		case op_and: case op_ior: case op_xor: case op_adi: case op_adu:
			break;
		case op_sbi: case op_sbu:
			if (before)
				return 0;
			c = (0 - c) & 0xffffffffUL;
			op = op_adi;
			break;
		case op_ngi:
			if (before)
				return 0;
			break;
		default:
			return 0;
	}
	st = code_after(q);
	if (st && st->em_opcode == op_dup && is4(st) && (op == op_and || op == op_ior || op == op_xor))
	{
		dup = st;
		st = code_after(st);
	}
	if (!st || st->em_opcode != op_sde || !same_idata(p, st))
		return 0;
	if (dup && (dq = alloc_quad(before ? 2 : 0)) < 0)
		return 0;
	if (before)
		pop_n(2);
	k = op == op_and ? 0 : op == op_ior ? 1 : 2;
	switch (op)
	{
		case op_and: case op_ior: case op_xor:
			for (i = 0; i < 4; i++)
			{
				static const char* const ins[] = { "anl", "orl", "xrl" };
				int b = (int)(c >> (8 * i)) & 0xff;
				if ((k == 0 && b == 0xff) || (k != 0 && b == 0))
					continue;
				if ((k == 0 && b == 0) || (k == 1 && b == 0xff))
					emitf("\tmov %s,#%d\n", idata_addr(p, i), b);
				else
					emitf("\t%s %s,#%d\n", ins[k], idata_addr(p, i), b);
			}
			break;
		case op_adi: case op_adu:
			for (i = 0; i < 4 && !((c >> (8 * i)) & 0xff); i++)
				; /* low bytes plus 0 */
			{
				int last = 3;
				while (last > i && !((c >> (8 * last)) & 0xff))
					last--; /* above it a carry only: INC */
				int one = i < 3 && last == i && ((c >> (8 * i)) & 0xff) == 1;
				ralab++;
				if (one) /* plus 1 at byte i: INC up to the first that is not 0 */
					emitf("\tinc %s\n\tmov a,%s\n\tjnz .R%d\n", idata_addr(p, i),
					    idata_addr(p, i), ralab);
				for (k = i; k <= last && i < 4 && !one; k++)
					emitf("\tmov a,%s\n\t%s a,#%d\n\tmov %s,a\n", idata_addr(p, k),
					    k == i ? "add" : "addc", (int)(c >> (8 * k)) & 0xff, idata_addr(p, k));
				if (i < 4 && last < 3)
				{
					if (!one)
						emitf("\tjnc .R%d\n", ralab);
					for (k = last + 1; k < 4; k++)
					{
						emitf("\tinc %s\n", idata_addr(p, k));
						if (k < 3)
							emitf("\tmov a,%s\n\tjnz .R%d\n", idata_addr(p, k), ralab);
					}
					emitf(".R%d:\n", ralab);
				}
			}
			break;
		case op_ngi:
			emitf("\tclr c\n");
			for (i = 0; i < 4; i++)
				emitf("\tclr a\n\tsubb a,%s\n\tmov %s,a\n", idata_addr(p, i), idata_addr(p, i));
			break;
	}
	if (dup)
	{
		for (k = 0; k < 4; k++)
			emitf("\tmov r%d,%s\n", (dq == Q47 ? 4 : 0) + k, idata_addr(p, k));
		push_quad(dq);
	}
	ra_next = st;
	ra_used_next = 1;
	return 1;
}

/* q stores 4 bytes that this path can store from registers. */
static int quad_store(struct e_instr* q)
{
	if (q->em_opcode == op_sdl)
		return q->em_argtype == cst_ptyp;
	return q->em_opcode == op_sde
	    && !(q->em_argtype == nof_ptyp && is_rom_dlb(q->em_dlb));
}

/* l loads the 4 bytes that s stores (sdl n; ldl n, sde x; lde x). */
static int reload(struct e_instr* s, struct e_instr* l)
{
	if (!l || l->em_argtype != s->em_argtype)
		return 0;
	if (s->em_opcode == op_sdl)
		return l->em_opcode == op_ldl && l->em_cst == s->em_cst;
	if (l->em_opcode != op_lde || l->em_off != s->em_off)
		return 0;
	if (s->em_argtype == nof_ptyp)
		return l->em_dlb == s->em_dlb;
	return s->em_argtype == sof_ptyp && !strcmp(l->em_dnam, s->em_dnam);
}

static const char* const qldl[2] = { ".ldlr", ".ldlb" };
static const char* const qsdl[2] = { ".sdlr", ".sdlb" };

/* 4-byte loads, stores, returns, float arithmetic and conversions; 0 if
 * this path leaves p to the first path. */
static int ra_quad(struct e_instr* p)
{
	int op = p->em_opcode, q;
	arith n = p->em_cst;
	int four = p->em_argtype == cst_ptyp && n == 4;
	long from, to;

	switch (op)
	{
		case op_ldc:
			if (!quad_use(ra_next, 0))
				return 0;
			push_vc((long)(n >> 16));
			push_vc((long)n);
			return 1;
		case op_zer: case op_zrf:
			if (!four || !quad_use(ra_next, 0))
				return 0;
			push_vc(0);
			push_vc(0);
			return 1;

		case op_ldl:
		case op_lde:
			if (p->em_argtype != cst_ptyp && op == op_ldl)
				return 0;
			if (op == op_lde && p->em_argtype == nof_ptyp && is_rom_dlb(p->em_dlb))
				return 0;
			if (op == op_lde && ra_inplace4(p))
				return 1;
			if (!quad_use(ra_next, 0) || (q = alloc_quad(0)) < 0)
				return 0;
			if (op == op_lde && is_rodata(p))
				emitf("\tmov dptr,#%s\n\tlcall .cld32%s\n", idata_addr(p, 0), qsuf[q]);
			else if (op == op_lde && is_idata(p))
			{
				int i; /* in idata: MOV direct */
				for (i = 0; i < 4; i++)
					emitf("\tmov r%d,%s\n", (q == Q47 ? 4 : 0) + i, idata_addr(p, i));
			}
			else if (op == op_ldl)
			{
				dptr_cst(frame(n));
				emitf("\tlcall %s\n", qldl[q]);
			}
			else
			{
				dptr_arg(p);
				emitf("\tlcall .ld32%s\n", qsuf[q]);
			}
			push_quad(q);
			return 1;
		case op_dup:
			/* dup 4; sdl/sde: store the value and keep it (the
			 * stores leave the registers alone) */
			if (!four || nv < 2 || !ra_next || !quad_store(ra_next))
				return 0;
			p = ra_next;
			op = p->em_opcode;
			n = p->em_cst;
			/* fall through */
		case op_sdl:
		case op_sde:
			if (nv < 2 || !quad_store(p))
				return 0;
			if (quad_in(nv - 2) < 0)
				flush_below(2);
			q = store_quad(nv - 2);
			place_quad(nv - 2, q);
			if (op == op_sdl)
			{
				dptr_cst(frame(n));
				emitf("\tlcall %s\n", qsdl[q]);
			}
			else if (is_idata(p))
			{
				int i; /* in idata: MOV direct */
				if (ovl_cur && p->em_argtype == sof_ptyp && !strncmp(p->em_dnam, ".Oi_", 4))
				{
					/* two words of the block (ovl_build): lazy reads first */
					before_write_var(OVL_FAKE + (int)(p->em_off & 0xffff));
					before_write_var(OVL_FAKE + (int)(p->em_off & 0xffff) + 2);
				}
				for (i = 0; i < 4; i++)
					emitf("\tmov %s,r%d\n", idata_addr(p, i), (q == Q47 ? 4 : 0) + i);
			}
			else
			{
				dptr_arg(p);
				emitf("\tlcall .st32%s\n", qsuf[q]);
			}
			if (p == ra_next || reload(p, ra_next))
				ra_used_next = 1; /* the value stays: dup 4, or a load of it */
			else
				pop_n(2);
			return 1;

		case op_loi:
			/* the code window holds no 4-byte loads here (.cwin copies 2) */
			if (!four || codewin || nv < 1 || !quad_use(ra_next, 0)
			    || (vs[nv - 1].k == VC && (vs[nv - 1].v & 0xffff) >= SFR_WINDOW))
				return 0;
			if ((q = alloc_quad(1)) < 0)
				return 0;
			set_dptr(nv - 1); /* no window check, as .loi4 */
			pop_n(1);
			emitf("\tlcall .ld32%s\n", qsuf[q]);
			push_quad(q);
			return 1;
		case op_sti:
			if (!four || codewin || nv < 3
			    || (vs[nv - 1].k == VC && (vs[nv - 1].v & 0xffff) >= SFR_WINDOW))
				return 0;
			if (quad_in(nv - 3) < 0)
				flush_below(3);
			q = store_quad(nv - 3);
			place_quad(nv - 3, q);
			set_dptr(nv - 1); /* stores of 2 bytes and more: no check (sti 2) */
			pop_n(1);
			emitf("\tlcall .st32%s\n", qsuf[q]);
			pop_n(2);
			return 1;

		case op_lfr:
			if (!four || !quad_use(ra_next, 0))
				return 0;
			if (!quad_free(Q47))
				ra_flush();
			emitf("\tlcall .lfrr\n");
			push_quad(Q47);
			return 1;
		case op_ret:
			if (!four || nv < 2 || leaf || light || bare)
				return 0;
			flush_below(2);
			place_quad(0, Q47);
			emitf("\tlcall .frar\n");
			ra_ret(0);
			return 1;

		case op_adf: return four && ra_quad2(".adf4", 0);
		case op_sbf: return four && ra_quad2(".sbf4", 0);
		case op_mlf: return four && ra_quad2(".mlf4", 0);
		case op_dvf: return four && ra_quad2(".dvf4", 0);
		case op_cmf:
			if (four && nv >= 4 && vs[nv - 1].k == VC && vs[nv - 2].k == VC
			    && !(vs[nv - 1].v & 0xffff) && !(vs[nv - 2].v & 0xffff) && ra_next
			    && (ra_next->em_opcode == op_zeq || ra_next->em_opcode == op_zne))
			{
				/* against 0 (be.c analyse), then a branch: +0 and -0
				 * are 0, every other value has a bit besides the sign */
				if (ra_next->em_argtype == cst_ptyp)
				{
					ra_next->em_ilb = ra_next->em_cst;
					ra_next->em_argtype = ilb_ptyp;
				}
				pop_n(2);
				flush_below(2);
				if ((q = quad_in(nv - 2)) < 0)
					place_quad(nv - 2, q = Q47);
				emitf("\tmov a,%s\n\tanl a,#0x7f\n\torl a,%s\n\torl a,%s\n\torl a,%s\n",
				    rn(qhi[q], 1), rn(qhi[q], 0), rn(qlo[q], 1), rn(qlo[q], 0));
				jump_to(ra_next->em_opcode == op_zeq ? "jz" : "jnz", ra_next);
				pop_n(2);
				ra_used_next = 1;
				return 1;
			}
			return four && ra_quad2(".cmf4", 1);
		case op_adi: case op_adu: return four && ra_quad2(".adi4", 0);
		case op_sbi: case op_sbu:
			if (four && nv >= 2 && vs[nv - 1].k == VC && vs[nv - 2].k == VC)
			{
				/* minus a constant: plus its negative (one routine
				 * less to link where .adi4 is) */
				unsigned long c = ((unsigned long)(vs[nv - 2].v & 0xffff) << 16)
				    | (unsigned long)(vs[nv - 1].v & 0xffff);
				c = (0 - c) & 0xffffffffUL;
				vs[nv - 2].v = (long)(c >> 16);
				vs[nv - 1].v = (long)(c & 0xffff);
				return ra_quad2(".adi4", 0);
			}
			return four && ra_quad2(".sbi4", 0);
		case op_mli: case op_mlu: return four && ra_quad2(".mli4", 0);
		case op_dvi: return four && ra_quad2(".dvi4", 0);
		case op_dvu: return four && ra_quad2(".dvu4", 0);
		case op_rmi: return four && ra_quad2(".rmi4", 0);
		case op_rmu: return four && ra_quad2(".rmu4", 0);
		case op_cmi: return four && ra_quad2(".cmi4", 1);
		case op_cms:
			if (four && nv >= 4 && vs[nv - 1].k == VC && vs[nv - 2].k == VC
			    && !(vs[nv - 1].v & 0xffff) && !(vs[nv - 2].v & 0xffff))
			{
				/* against 0: the OR of the bytes, nothing linked */
				pop_n(2);
				flush_below(2);
				if ((q = quad_in(nv - 2)) < 0)
					place_quad(nv - 2, q = Q47);
				emitf("\tmov a,%s\n\torl a,%s\n\torl a,%s\n\torl a,%s\n"
				       "\tmov %s,a\n\tmov %s,#0\n",
				    rn(qlo[q], 0), rn(qlo[q], 1), rn(qhi[q], 0), rn(qhi[q], 1),
				    rn(qlo[q], 0), rn(qlo[q], 1));
				pop_n(2);
				push_vr(qlo[q]);
				vs[nv - 1].hi = 0x100;
				return 1;
			}
			if (four && nv >= 4 && vs[nv - 1].k == VC && vs[nv - 2].k == VC && ra_next
			    && (ra_next->em_opcode == op_zeq || ra_next->em_opcode == op_zne)
			    && cms4_sites <= CMS4_INLINE)
			{
				/* against another constant, then a branch: the bytes
				 * compared here, nothing linked */
				unsigned long c = ((unsigned long)(vs[nv - 2].v & 0xffff) << 16)
				    | (unsigned long)(vs[nv - 1].v & 0xffff);
				int eq = ra_next->em_opcode == op_zeq, b;
				char k[8];
				const char* r[4];
				if (ra_next->em_argtype == cst_ptyp)
				{
					ra_next->em_ilb = ra_next->em_cst;
					ra_next->em_argtype = ilb_ptyp;
				}
				pop_n(2);
				flush_below(2);
				if ((q = quad_in(nv - 2)) < 0)
					place_quad(nv - 2, q = Q47);
				r[0] = rn(qlo[q], 0);
				r[1] = rn(qlo[q], 1);
				r[2] = rn(qhi[q], 0);
				r[3] = rn(qhi[q], 1);
				if (eq)
					ralab++;
				for (b = 0; b < 4; b++)
				{
					snprintf(k, sizeof k, "#%lu", (c >> (8 * b)) & 0xff);
					emitf("\tmov a,%s\n", r[b]);
					if (eq && b == 3)
					{
						if (strcmp(k, "#0"))
							emitf("\txrl a,%s\n", k);
						jump_to("jz", ra_next);
						emitf(".R%d:\n", ralab);
					}
					else
					{
						jump_ne(k);
						if (eq)
							emitf(".R%d\n", ralab);
						else
						{
							put_ilb(ra_next);
							emitf("\n");
						}
					}
				}
				pop_n(2);
				ra_used_next = 1;
				return 1;
			}
			if (!four || !ra_quad2(".cms4", 1))
				return 0;
			vs[nv - 1].hi = 2; /* 0 or 1 */
			return 1;
		case op_cmu: return four && ra_quad2(".cmu4", 1);
		case op_and: case op_ior: case op_xor:
			return four && nv >= 2 && ra_logic4(op);
		case op_sli: case op_slu: case op_sri: case op_sru:
			/* the value into R4..R7 (from the EM stack if not here),
			 * the count into R2:R3 */
			if (!four || nv < 1)
				return 0;
			if (vs[nv - 1].k == VC && vs[nv - 1].v >= 8 && vs[nv - 1].v < 32)
			{
				/* a constant count of 8 or more: whole bytes here,
				 * the bits left by the runtime's loop */
				int c = (int)vs[nv - 1].v, k = c / 8, i;
				if (nv >= 3)
				{
					flush_below(3);
					place_quad(0, Q47);
				}
				else
				{
					flush_below(1);
					emitf("\tlcall .pop32\n");
				}
				nv = 0;
				if (op == op_sli || op == op_slu)
				{
					for (i = 7; i >= 4 + k; i--)
						emitf("\tmov a,r%d\n\tmov r%d,a\n", i - k, i);
					emitf("\tclr a\n");
					for (; i >= 4; i--)
						emitf("\tmov r%d,a\n", i);
				}
				else
				{
					for (i = 4; i + k <= 7; i++)
						emitf("\tmov a,r%d\n\tmov r%d,a\n", i + k, i);
					/* (A holds the old R7) */
					emitf(op == op_sri ? "\trlc a\n\tsubb a,0xe0\n" : "\tclr a\n");
					for (; i <= 7; i++)
						emitf("\tmov r%d,a\n", i);
				}
				if (c % 8)
					emitf("\tmov r2,#%d\n\tlcall .s%s\n", c % 8,
					    op == op_sri ? "r4i" : op == op_sru ? "r4u" : "l4");
				push_quad(Q47);
				return 1;
			}
			if (nv >= 3)
			{
				flush_below(3);
				place_quad(0, Q47);
				ra_place(2, P23);
			}
			else
			{
				flush_below(1);
				ra_place(0, P23);
				emitf("\tlcall .pop32\n");
			}
			nv = 0;
			emitf("\tlcall .s%s4r\n", op == op_sri ? "ri" : op == op_sru ? "ru" : "li");
			push_quad(Q47);
			return 1;
		case op_ngi:
			if (!four || nv < 2)
				return 0;
			flush_below(2);
			place_quad(0, Q47);
			nv = 0;
			emitf("\tlcall .neg4567\n");
			push_quad(Q47);
			return 1;
		case op_ngf:
			if (!four || nv < 2)
				return 0;
			if (vs[nv - 2].k == VC)
				vs[nv - 2].v ^= 0x8000;
			else if (vs[nv - 2].k == VR)
			{
				emitf("\tmov a,%s\n\txrl a,#0x80\n\tmov %s,a\n", rn(vs[nv - 2].r, 1),
				    rn(vs[nv - 2].r, 1));
				vs[nv - 2].hi = 0;
			}
			else
				return 0;
			return 1;

		case op_cif: case op_cuf: case op_cfi: case op_cfu: case op_cff:
			/* the sizes: the source's below the destination's */
			if (nv < 3 || vs[nv - 1].k != VC || vs[nv - 2].k != VC)
				return 0;
			to = vs[nv - 1].v;
			from = vs[nv - 2].v;
			if (op == op_cff)
			{
				if (from != 4 || to != 4)
					return 0;
				pop_n(2);
				return 1;
			}
			if (op == op_cif || op == op_cuf)
			{
				if (to != 4 || (from != 2 && from != 4) || (from == 4 && nv < 4))
					return 0;
				pop_n(2);
				if (from == 2)
				{
					flush_below(1);
					simple(0);
					ra_place(0, P45);
				}
				else
				{
					flush_below(2);
					place_quad(0, Q47);
				}
				nv = 0;
				emitf("\tlcall .c%sf%dr\n", op == op_cif ? "i" : "u", (int)from);
				push_quad(Q47);
				return 1;
			}
			if (from != 4 || (to != 2 && to != 4) || nv < 4)
				return 0;
			pop_n(2);
			flush_below(2);
			place_quad(0, Q47);
			nv = 0;
			emitf("\tlcall .cfi%dr\n", (int)to); /* cfu too */
			if (to == 2)
				push_vr(P67);
			else
				push_quad(Q47);
			return 1;
	}
	return 0;
}

static struct e_instr* ra_next; /* the next instruction with code, or 0 */

/* Whether the value the current instruction leaves is only stored as a
 * byte: no-op conversions (loc 2; loc 2; ciu and the like), then a byte
 * store -- ste of a byte in idata, or an address and sti 1. Its high
 * byte need not be computed (M3.19). */
static int ra_cur_op; /* the EM instruction ra_mnem translates */

static int low_byte_next(void)
{
	struct e_instr* q = ra_next;
	struct e_instr* end = body + nbody;
	int k = 0;
#define LB_NEXT() \
	do { \
		q++; \
		while (q < end && q->em_type == EM_MNEM && (q->em_opcode == op_lin \
		    || q->em_opcode == op_lni || q->em_opcode == op_nop)) \
			q++; \
		if (q >= end || q->em_type != EM_MNEM) \
			return 0; \
	} while (0)
	if (!q || q < body || q >= end)
		return 0;
	switch (ra_cur_op)
	{
		case op_adi: case op_adu: case op_sbi: case op_sbu: case op_and: case op_ior:
		case op_xor: case op_inc: case op_dec:
			break;
		default:
			return 0; /* (lof, stf: an address) */
	}
	for (;;)
	{
		struct e_instr* q2;
		if (q->em_opcode != op_loc || q->em_argtype != cst_ptyp || q->em_cst != 2)
			break;
		q2 = q;
		LB_NEXT();
		if (q->em_opcode != op_loc || q->em_argtype != cst_ptyp || q->em_cst != 2)
		{
			q = q2;
			break;
		}
		LB_NEXT();
		if (q->em_opcode != op_ciu && q->em_opcode != op_cii && q->em_opcode != op_cuu
		    && q->em_opcode != op_cui)
			return 0;
		LB_NEXT();
		if (++k > 4)
			return 0;
	}
	if (q->em_opcode == op_ste && is_idata(q) && idata_byte(q))
		return 1;
	if (q->em_opcode == op_lae || q->em_opcode == op_lal || q->em_opcode == op_lol
	    || q->em_opcode == op_loe)
	{
		LB_NEXT();
		return q->em_opcode == op_sti && q->em_argtype == cst_ptyp && q->em_cst == 1;
	}
#undef LB_NEXT
	return 0;
}
static int ra_used_next;        /* ra_mnem (or ra_quad) consumed it */

/* A rom of one code label, loaded (case.h): the label's address. */
static void ra_lab_const(struct casetab* t)
{
	long l;
	int lab;
	case_item(t, 0, &l, &lab);
	if (nv == MAXV)
		flush_n(1);
	vs[nv].k = VS;
	snprintf(vs[nv].s, sizeof(vs[nv].s), ".I%d_%ld", procno, l);
	vs[nv].v = 0;
	vs[nv].rom = 0;
	nv++;
}

/*
 * A case jump inline (case.h): the index, the top item, against each
 * value whose target is not the default. Values with the same high byte
 * form a group: the high byte is compared once, then the low byte by
 * XOR with the difference to the value before, "jz" to the target.
 */
static void ra_case(struct casetab* t)
{
	long cnt = case_count(t), j, dflt, v, target;
	long val[256], tgt[256];
	int lab, n = 0, i, k, only, done = 0;
	struct e_instr d, to;
	struct ve* x;

	case_item(t, 0, &dflt, &lab);
	for (j = 0; j < cnt; j++)
	{
		case_entry(t, (int)j, &v, &target);
		if (target < 0 || target == dflt)
			continue;
		for (i = 0; i < n && val[i] != v; i++)
			;
		if (i < n)
			continue; /* csb: the first pair wins, as in .csb */
		/* sorted by value: the groups in turn */
		for (i = n; i > 0 && val[i - 1] > v; i--)
		{
			val[i] = val[i - 1];
			tgt[i] = tgt[i - 1];
		}
		val[i] = v;
		tgt[i] = target;
		n++;
	}
	need(1);
	flush_below(1);
	simple(nv - 1);
	x = &vs[nv - 1];
	d.em_ilb = dflt;
	if (x->k == VC)
	{
		/* a constant index: one jump */
		for (i = 0; i < n && val[i] != (x->v & 0xffff); i++)
			;
		d.em_ilb = i < n ? tgt[i] : dflt;
		pop_n(1);
		jump_to("sjmp", &d);
		ra_dead = 1;
		return;
	}
	only = byte_only(x); /* the high byte is 0 */
	if (!only && n)
		emitf("\tmov a,%s\n", bsrc(x, 1));
	for (i = 0; i < n; i = k)
	{
		int hi = (int)(val[i] >> 8), prev = 0, last;
		for (k = i; k < n && (val[k] >> 8) == hi; k++)
			;
		last = k == n;
		if (only && hi)
			break; /* not reached */
		if (!only)
		{
			ralab++;
			if (hi == 0)
				emitf("\tjnz ");
			else
				emitf("\tcjne a,#%d,", hi);
			if (last)
				put_ilb(&d);
			else
				emitf(".R%d", ralab);
			emitf("\n");
		}
		emitf("\tmov a,%s\n", bsrc(x, 0));
		for (j = i; j < k; j++)
		{
			int lo = (int)(val[j] & 0xff);
			if (lo != prev)
				emitf("\txrl a,#%d\n", lo ^ prev);
			prev = lo;
			to.em_ilb = tgt[j];
			jump_to("jz", &to);
		}
		jump_to("sjmp", &d);
		done = !only ? last : 1;
		if (!only && !last)
			emitf(".R%d:\n", ralab);
		if (only)
			break;
	}
	if (!done)
		jump_to("sjmp", &d);
	pop_n(1);
	ra_dead = 1;
}

/* A case jump through a descriptor in code memory (case.h): the index
 * in A:B, the descriptor's code address in DPTR. */
static void ra_case_code(struct e_instr* p, int csb)
{
	struct ve* x;
	need(1);
	flush_below(1);
	simple(nv - 1);
	x = &vs[nv - 1];
	if (x->k == VC)
		emitf("\tmov a,#%d\n\tmov 0xf0,#%d\n", (int)(x->v & 0xff), (int)((x->v >> 8) & 0xff));
	else if (x->k == VR)
		emitf("\tmov a,%s\n\tmov 0xf0,%s\n", rn(x->r, 0), rn(x->r, 1));
	else if (x->k == VL)
		emitf("\tmov a,%s\n\tmov 0xf0,%s\n", bsrc(x, 0), bsrc(x, 1));
	else
	{
		flush_n(1);
		emitf("\tlcall .pop16\n\tmov a,r6\n\tmov 0xf0,r7\n");
	}
	if (nv)
		pop_n(1);
	emitf("\tmov dptr,#.D%lu\n\tljmp .cs%cc\n", (unsigned long)p->em_dlb, csb ? 'b' : 'a');
	ra_dead = 1;
}

/* The file's idata variables the model reads lazily (VL with s) are read
 * before any instruction but a load, arithmetic, a compare or a branch:
 * one that may store, call, or leave the model to the first path. */
static void ra_vl_read(int op)
{
	int i;
	switch (op)
	{
		case op_loc: case op_lol: case op_loe: case op_lae: case op_lal: case op_ldc:
		case op_adi: case op_sbi: case op_adu: case op_sbu: case op_and: case op_ior:
		case op_xor: case op_com: case op_ngi: case op_cmi: case op_cmu: case op_cms:
		case op_zeq: case op_zne: case op_zlt: case op_zle: case op_zgt: case op_zge:
		case op_beq: case op_bne: case op_blt: case op_ble: case op_bgt: case op_bge:
		case op_teq: case op_tne: case op_tlt: case op_tle: case op_tgt: case op_tge:
		case op_cii: case op_ciu: case op_cui: case op_cuu: case op_exg:
		case op_lin: case op_lni: case op_nop: case op_bra:
			return;
	}
	for (i = 0; i < nv; i++)
		if (vs[i].k == VL && vs[i].s[0] && materialize(i) < 0)
			i = -1; /* went to memory: look again from the bottom */
}

/* Translate p; 0 if this path does not (then the first path does). */
static int ra_mnem(struct e_instr* p)
{
	int op = p->em_opcode;
	int two = p->em_argtype == cst_ptyp && p->em_cst == 2;
	arith n = p->em_cst;

	if ((em_flag[op - sp_fmnem] & EM_PAR) == PAR_B && p->em_argtype == cst_ptyp)
	{
		p->em_ilb = p->em_cst;
		p->em_argtype = ilb_ptyp;
	}

	if (op == op_lin || op == op_lni || op == op_nop || op == op_fil)
	{
		if (debug_lines)
			line_info(p); /* -Gline (M5.2): labels on this path too */
		return 1; /* no code, and no effect on the call state below */
	}
	ra_vl_read(op);
	ra_cur_op = op;
	if (op != op_asp && op != op_lfr)
		ra_skip_asp = ra_result67 = 0, ra_asp_rest = 0;
	if (op != op_asp)
		ra_after_call = 0;
	if (ra_quad(p))
		return 1;

	switch (op)
	{
		case op_lin: case op_lni: case op_fil: case op_nop:
			return 1;

		case op_loc:
			push_vc(n);
			return 1;
		case op_zer:
			if (!two)
				return 0;
			push_vc(0);
			return 1;

		case op_lol:
			if (p->em_argtype != cst_ptyp)
				return 0;
			if (var_home(n) >= 0)
				push_vl(var_home(n));
			else
			{
				int r = alloc_pair();
				dptr_local(n);
				emitf("\tmovx a,@dptr\n\tmov %s,a\n\tinc dptr\n\tmovx a,@dptr\n\tmov %s,a\n",
				    rn(r, 0), rn(r, 1));
				push_vr(r);
			}
			return 1;

		case op_stl:
			if (p->em_argtype != cst_ptyp)
				return 0;
			need(1);
			if (var_home(n) >= 0)
			{
				int a = var_home(n);
				before_write_var(a);
				if (vs[nv - 1].k == VS || vs[nv - 1].k == VF)
				{
					set_dptr(nv - 1);
					emitf("\tmov 0x%02x,0x82\n\tmov 0x%02x,0x83\n", a, a + 1);
				}
				else if (!(vs[nv - 1].k == VL && !vs[nv - 1].s[0] && vs[nv - 1].v == a))
				{
					const char* m = vs[nv - 1].k == VR ? DEADMARK : "";
					emitf("\tmov 0x%02x,%s%s\n\tmov 0x%02x,%s%s\n", a, bsrc(&vs[nv - 1], 0), m,
					    a + 1, bsrc(&vs[nv - 1], 1), m);
				}
			}
			else
			{
				simple(nv - 1);
				dptr_local(n);
				emitf("\tmov a,%s\n\tmovx @dptr,a\n\tinc dptr\n\tmov a,%s\n\tmovx @dptr,a\n",
				    bsrc(&vs[nv - 1], 0), bsrc(&vs[nv - 1], 1));
			}
			pop_n(1);
			return 1;

		case op_inl: case op_del: case op_zrl:
			if (p->em_argtype != cst_ptyp)
				return 0;
			if (var_home(n) >= 0)
			{
				int a = var_home(n);
				before_write_var(a);
				if (op == op_zrl)
					emitf("\tmov 0x%02x,#0\n\tmov 0x%02x,#0\n", a, a + 1);
				else
					emitf("\tmov a,0x%02x\n\tadd a,#%d\n\tmov 0x%02x,a\n"
					       "\tmov a,0x%02x\n\taddc a,#%d\n\tmov 0x%02x,a\n",
					    a, op == op_inl ? 1 : 0xff, a, a + 1, op == op_inl ? 0 : 0xff, a + 1);
				return 1;
			}
			dptr_local(n);
			goto memop;

		case op_ine: case op_dee: case op_zre:
			if (is_idata(p))
			{
				idata_rmw(p);
				return 1;
			}
			dptr_arg(p);
		memop:
			if (op == op_zrl || op == op_zre)
				emitf("\tclr a\n\tmovx @dptr,a\n\tinc dptr\n\tmovx @dptr,a\n");
			else
			{
				int up = op == op_inl || op == op_ine;
				emitf("\tmovx a,@dptr\n\tadd a,#%d\n\tmovx @dptr,a\n\tinc dptr\n"
				       "\tmovx a,@dptr\n\taddc a,#%d\n\tmovx @dptr,a\n",
				    up ? 1 : 0xff, up ? 0 : 0xff);
			}
			return 1;

		case op_loe:
		{
			int r;
			if (case_inline(p))
			{
				ra_lab_const(case_inline(p)); /* (case.h) */
				return 1;
			}
			if (is_rodata(p))
			{
				/* read-only data in code memory (rodata_scan): MOVC */
				r = alloc_pair();
				ro_load16(p, rn(r, 0), rn(r, 1));
				push_vr(r);
				if (idata_byte(p))
					vs[nv - 1].hi = 0x100;
				return 1;
			}
			if (is_idata(p))
			{
				/* a variable in idata (idata_scan): read lazily */
				if (nv == MAXV)
					flush_n(1);
				vs[nv].v = (long)(p->em_off & 0xffff);
				if (p->em_argtype == nof_ptyp)
					snprintf(vs[nv].s, sizeof(vs[nv].s), ".D%ld", (long)p->em_dlb);
				else if (!strncmp(p->em_dnam, ".Oi_", 4))
				{
					/* a static variant's byte local: its placeholder */
					snprintf(vs[nv].s, sizeof(vs[nv].s), "0x%03lx", OVL_FAKE + vs[nv].v);
					vs[nv].v = 0;
				}
				else
					snprintf(vs[nv].s, sizeof(vs[nv].s), "%s%s", dpfx(p->em_dnam), p->em_dnam);
				vs[nv].k = VL;
				vs[nv].byte = idata_byte(p);
				vs[nv].hi = vs[nv].byte ? 0x100 : 0;
				nv++;
				return 1;
			}
			if (shift4(ra_next) && nv >= 4 && quad_in(nv - 4) >= 0
			    && !(p->em_argtype == nof_ptyp && is_rom_dlb(p->em_dlb)))
			{
				/* the count of a 4-byte shift with another 4-byte
				 * value in registers below: read by the runtime at
				 * DPTR (.sli4x ...), the other value staying in R0..R3 */
				int s = ra_next->em_opcode;
				flush_below(4);
				place_quad(0, Q03);
				place_quad(2, Q47);
				dptr_arg(p);
				emitf("\tlcall .s%s4x\n", s == op_sri ? "ri" : s == op_sru ? "ru" : "li");
				nv = 2;
				push_quad(Q47);
				ra_used_next = 1;
				return 1;
			}
			r = alloc_pair();
			if (is_idata(p))
			{
				emitf("\tmov %s,%s\n\tmov %s,%s\n", rn(r, 0), idata_addr(p, 0), rn(r, 1),
				    idata_byte(p) ? "#0" : idata_addr(p, 1));
				push_vr(r);
				if (idata_byte(p))
					vs[nv - 1].hi = 0x100;
				return 1;
			}
			if (p->em_argtype == nof_ptyp && is_rom_dlb(p->em_dlb))
			{
				/* in the code window: MOVC at the code address */
				emitf("\tmov dptr,#.D%ld+%ld\n\tclr a\n\tmovc a,@a+dptr\n\tmov %s,a\n"
				       "\tmov a,#1\n\tmovc a,@a+dptr\n\tmov %s,a\n",
				    (long)p->em_dlb, (long)p->em_off, rn(r, 0), rn(r, 1));
				push_vr(r);
				return 1;
			}
			dptr_arg(p);
			emitf("\tmovx a,@dptr\n\tmov %s,a\n\tinc dptr\n\tmovx a,@dptr\n\tmov %s,a\n",
			    rn(r, 0), rn(r, 1));
			push_vr(r);
			return 1;
		}
		case op_ste:
			need(1);
			simple(nv - 1);
			if (is_idata(p))
			{
				/* a register pair dies here: fold_idata_rmw may fold
				 * a read-modify-write into the variable */
				const char* m = vs[nv - 1].k == VR ? SFRMARK : "";
				emitf("\tmov %s,%s%s\n", idata_addr(p, 0), bsrc(&vs[nv - 1], 0), m);
				if (!idata_byte(p))
					emitf("\tmov %s,%s%s\n", idata_addr(p, 1), bsrc(&vs[nv - 1], 1), m);
				pop_n(1);
				return 1;
			}
			dptr_arg(p);
			emitf("\tmov a,%s\n\tmovx @dptr,a\n\tinc dptr\n\tmov a,%s\n\tmovx @dptr,a\n",
			    bsrc(&vs[nv - 1], 0), bsrc(&vs[nv - 1], 1));
			pop_n(1);
			return 1;

		case op_lae: case op_lpi:
			if (p->em_argtype == cst_ptyp)
			{
				push_vc(n);
				return 1;
			}
			if (op == op_lae && ra_next && case_inline(p) && case_inline(p)->csb == CASE_LAB)
			{
				ra_used_next = 1; /* the loi */
				ra_lab_const(case_inline(p));
				return 1;
			}
			if (op == op_lae && ra_next && case_code(p))
			{
				ra_case_code(p, ra_next->em_opcode == op_csb);
				ra_used_next = 1; /* the csa or csb */
				return 1;
			}
			if (op == op_lae && ra_next && case_inline(p))
			{
				ra_case(case_inline(p));
				ra_used_next = 1; /* the csa or csb */
				return 1;
			}
			if (nv == MAXV)
				flush_n(1);
			emit_sym_text(p, vs[nv].s, sizeof(vs[nv].s), &vs[nv].v);
			vs[nv].k = VS;
			vs[nv].rom = p->em_argtype == nof_ptyp && is_rom_dlb(p->em_dlb);
			nv++;
			return 1;

		case op_blm:
			/* a short forward copy from a data label (to a local or
			 * another label): DPTR the source, R2:R3 the destination,
			 * R1 the count (.bcopy, not .blmf with its pops) */
			if (p->em_argtype == cst_ptyp && (n & BLMCODE) && (n & ~BLMCODE) <= 255 && nv >= 2
			    && vs[nv - 2].k == VS && !vs[nv - 2].rom
			    && (vs[nv - 1].k == VS || vs[nv - 1].k == VF) && !vs[nv - 1].rom)
			{
				/* from read-only data in code memory (rodata_scan) */
				flush_below(2);
				set_dptr(nv - 1);
				emitf("\tmov r2,0x82\n\tmov r3,0x83\n");
				set_dptr(nv - 2);
				emitf("\tmov r1,#%d\n\tlcall .bcopyc\n", (int)(n & ~BLMCODE));
				pop_n(2);
				return 1;
			}
			if (p->em_argtype != cst_ptyp || n < 1 || n > 255 || nv < 2
			    || vs[nv - 2].k != VS || vs[nv - 2].rom
			    || (vs[nv - 1].k != VS && vs[nv - 1].k != VF) || vs[nv - 1].rom
			    || !blm_forward(p))
				return 0;
			flush_below(2);
			set_dptr(nv - 1);
			emitf("\tmov r2,0x82\n\tmov r3,0x83\n");
			set_dptr(nv - 2);
			emitf("\tmov r1,#%d\n\tlcall .bcopy\n", (int)n);
			pop_n(2);
			return 1;

		case op_lal:
			if (leaf || p->em_argtype != cst_ptyp)
				return 0;
			if (nv == MAXV)
				flush_n(1);
			vs[nv].k = VF;
			vs[nv].v = frame_offset(n);
			nv++;
			return 1;

		case op_adp:
			push_vc(n);
			ra_binop(B_ADD);
			return 1;
		case op_adi: case op_adu: case op_ads:
			if (!two)
				return 0;
			ra_binop(B_ADD);
			return 1;
		case op_sbi: case op_sbu: case op_sbs:
			if (!two)
				return 0;
			ra_binop(B_SUB);
			return 1;
		case op_and:
			if (!two)
				return 0;
			ra_binop(B_AND);
			return 1;
		case op_ior:
			if (!two)
				return 0;
			ra_binop(B_OR);
			return 1;
		case op_xor:
			if (!two)
				return 0;
			ra_binop(B_XOR);
			return 1;
		case op_com:
		case op_ngi:
			if (!two)
				return 0;
			need(1);
			if (vs[nv - 1].k == VC)
			{
				vs[nv - 1].v = (op == op_com ? ~vs[nv - 1].v : -vs[nv - 1].v) & 0xffff;
				return 1;
			}
			{
				int d = top_reg();
				if (op == op_com)
					emitf("\tmov a,%s\n\tcpl a\n\tmov %s,a\n\tmov a,%s\n\tcpl a\n\tmov %s,a\n",
					    rn(d, 0), rn(d, 0), rn(d, 1), rn(d, 1));
				else
					emitf("\tclr c\n\tclr a\n\tsubb a,%s\n\tmov %s,a\n\tclr a\n\tsubb a,%s\n\tmov %s,a\n",
					    rn(d, 0), rn(d, 0), rn(d, 1), rn(d, 1));
			}
			return 1;
		case op_inc:
		case op_dec:
			push_vc(op == op_inc ? 1 : -1);
			ra_binop(B_ADD);
			return 1;
		case op_mli: case op_mlu:
			if (!two)
				return 0;
			ra_mul();
			return 1;
		case op_dvi: case op_dvu: case op_rmi: case op_rmu:
			if (!two)
				return 0;
			ra_helper2(op == op_dvi ? ".dvi2" : op == op_dvu ? ".dvu2"
			    : op == op_rmi ? ".rmi2" : ".rmu2");
			return 1;
		case op_sli: case op_slu: case op_sri: case op_sru:
			if (!two)
				return 0;
			if (op == op_slu)
				op = op_sli;
			if (ra_shift_const(op))
				return 1;
			ra_helper2(op == op_sli ? ".sli2" : op == op_sri ? ".sri2" : ".sru2");
			return 1;

		case op_cii: case op_ciu: case op_cui: case op_cuu:
		{
			long from, to;
			if (nv < 2 || vs[nv - 1].k != VC || vs[nv - 2].k != VC)
				return 0;
			to = vs[nv - 1].v;
			from = vs[nv - 2].v;
			if (from == to && (from == 2 || from == 1 || from == 4))
			{
				if (from != 1)
				{
					pop_n(2);
					return 1;
				}
				return 0;
			}
			if (from == 2 && (to == 1))
				return 0;
			if (from == 4 && to == 2 && nv >= 4)
			{
				/* the low word: drop the high one below it */
				pop_n(2);
				vs[nv - 2] = vs[nv - 1];
				nv--;
				return 1;
			}
			if (from == 2 && to == 4 && nv >= 3)
			{
				struct ve h;
				pop_n(2);
				simple(nv - 1);
				if (op == op_cui || op == op_cuu
				    || (item_hi(&vs[nv - 1]) > 0 && item_hi(&vs[nv - 1]) <= 0x8000))
				{
					/* unsigned, or known not negative */
					h.k = VC;
					h.v = 0;
				}
				else if (vs[nv - 1].k == VC)
				{
					h.k = VC;
					h.v = vs[nv - 1].v & 0x8000 ? 0xffff : 0;
				}
				else
				{
					/* the sign in a pair of its own */
					int r;
					for (r = 0; r < NPAIR && pair_busy(r); r++)
						;
					if (r == NPAIR)
					{
						flush_below(1);
						r = alloc_pair();
					}
					emitf("\tmov a,%s\n\trlc a\n\tsubb a,0xe0\n\tmov %s,a\n\tmov %s,a\n",
					    bsrc(&vs[nv - 1], 1), rn(r, 0), rn(r, 1));
					h.k = VR;
					h.r = r;
				}
				h.hi = 0;
				if (nv == MAXV)
					flush_n(1);
				vs[nv] = vs[nv - 1];
				vs[nv - 1] = h;
				nv++;
				return 1;
			}
			if (from != 1 || to != 2)
				return 0;
			pop_n(2);
			{
				int d;
				need(1);
				if (vs[nv - 1].k == VC)
				{
					long v = vs[nv - 1].v & 0xff;
					if (op == op_cii && (v & 0x80))
						v |= 0xff00;
					vs[nv - 1].v = v;
					return 1;
				}
				d = top_reg();
				if (op == op_cii)
					emitf("\tmov a,%s\n\trlc a\n\tsubb a,0xe0\n\tmov %s,a\n", rn(d, 0), rn(d, 1));
				else
				{
					emitf("\tmov %s,#0\n", rn(d, 1));
					vs[nv - 1].hi = 0x100;
				}
			}
			return 1;
		}

		case op_cmi: case op_cmu: case op_cmp:
		{
			int sign = op == op_cmi;
			if (op != op_cmp && !two)
				return 0;
			if (!ra_next)
				return 0;
			switch (ra_next ? ra_next->em_opcode : -1)
			{
				case op_zeq: case op_zne: case op_zlt: case op_zle: case op_zgt: case op_zge:
				{
					static const int map[] = { C_EQ, C_NE, C_LT, C_LE, C_GT, C_GE };
					int c = ra_next->em_opcode == op_zeq ? 0 : ra_next->em_opcode == op_zne ? 1
					    : ra_next->em_opcode == op_zlt ? 2 : ra_next->em_opcode == op_zle ? 3
					    : ra_next->em_opcode == op_zgt ? 4 : 5;
					if ((em_flag[ra_next->em_opcode - sp_fmnem] & EM_PAR) == PAR_B
					    && ra_next->em_argtype == cst_ptyp)
					{
						ra_next->em_ilb = ra_next->em_cst;
						ra_next->em_argtype = ilb_ptyp;
					}
					ra_cmpbr(map[c], sign, ra_next);
					ra_used_next = 1;
					return 1;
				}
				case op_teq: case op_tne: case op_tlt: case op_tle: case op_tgt: case op_tge:
				{
					int o = ra_next->em_opcode;
					int c = o == op_teq ? C_EQ : o == op_tne ? C_NE : o == op_tlt ? C_LT
					    : o == op_tle ? C_LE : o == op_tgt ? C_GT : C_GE;
					ra_cmpset(c, sign);
					ra_used_next = 1;
					return 1;
				}
			}
			return 0;
		}

		case op_tlt: case op_tge: case op_teq: case op_tne:
			/* a word (a cmf result, a variable: !x) against zero */
			need(1);
			if (vs[nv - 1].k == VC)
			{
				int v = (int)(short)(vs[nv - 1].v & 0xffff);
				vs[nv - 1].v = op == op_tlt ? v < 0 : op == op_tge ? v >= 0
				    : op == op_teq ? v == 0 : v != 0;
				return 1;
			}
			if (vs[nv - 1].k != VR && vs[nv - 1].k != VL)
				return 0;
			{
				int r = top_reg();
				if (op == op_tlt || op == op_tge)
					emitf("\tmov a,%s\n\trlc a\n", rn(r, 1));
				else
					emitf("\tmov a,%s\n\torl a,%s\n\tadd a,#0xff\n", rn(r, 0), rn(r, 1));
				if (op == op_tge || op == op_teq)
					emitf("\tcpl c\n");
				emitf("\tclr a\n\trlc a\n\tmov %s,a\n\tmov %s,#0\n", rn(r, 0), rn(r, 1));
				vs[nv - 1].hi = 2;
			}
			return 1;

		case op_beq: ra_cmpbr(C_EQ, 1, p); return 1;
		case op_bne: ra_cmpbr(C_NE, 1, p); return 1;
		case op_blt: ra_cmpbr(C_LT, 1, p); return 1;
		case op_ble: ra_cmpbr(C_LE, 1, p); return 1;
		case op_bgt: ra_cmpbr(C_GT, 1, p); return 1;
		case op_bge: ra_cmpbr(C_GE, 1, p); return 1;
		case op_zeq: ra_zbr(C_EQ, p); return 1;
		case op_zne: ra_zbr(C_NE, p); return 1;
		case op_zlt: ra_zbr(C_LT, p); return 1;
		case op_zle: ra_zbr(C_LE, p); return 1;
		case op_zgt: ra_zbr(C_GT, p); return 1;
		case op_zge: ra_zbr(C_GE, p); return 1;

		case op_bra:
			if (is_merge(p->em_ilb))
				to_merge();
			else
				ra_flush();
			jump_to("sjmp", p);
			ra_dead = 1;
			return 1;

		case op_dup:
			if (!two)
				return 0;
			need(1);
			if (ra_next && ra_next->em_opcode == op_ste && is_idata(ra_next))
			{
				/* dup 2; ste X (the value of an assignment): store the
				 * top, keep it */
				simple(nv - 1);
				emitf("\tmov %s,%s\n", idata_addr(ra_next, 0), bsrc(&vs[nv - 1], 0));
				if (!idata_byte(ra_next))
					emitf("\tmov %s,%s\n", idata_addr(ra_next, 1), bsrc(&vs[nv - 1], 1));
				ra_used_next = 1;
				return 1;
			}
			if (vs[nv - 1].k == VR)
			{
				int r;
				flush_below(1); /* so that a pair is free */
				r = alloc_pair();
				load_into(&vs[nv - 1], r);
				push_vr(r);
			}
			else
			{
				vs[nv] = vs[nv - 1];
				nv++;
			}
			return 1;
		case op_exg:
			if (!two)
				return 0;
			need(2);
			{
				struct ve t = vs[nv - 1];
				vs[nv - 1] = vs[nv - 2];
				vs[nv - 2] = t;
			}
			return 1;

		case op_loi:
		case op_sti:
		{
			int bytes;
			if (p->em_argtype != cst_ptyp || (n != 1 && n != 2))
				return 0;
			bytes = (int)n;
			need(op == op_sti ? 2 : 1);
			if (vs[nv - 1].k == VC && (vs[nv - 1].v & 0xffff) >= SFR_WINDOW)
			{
				int sfr = (int)(vs[nv - 1].v & 0xff);
				if (bytes != 1)
					return 0; /* the first path decides */
				pop_n(1);
				if (op == op_loi)
				{
					int r = alloc_pair();
					emitf("\tmov %s,0x%02x\n\tmov %s,#0\n", rn(r, 0), sfr, rn(r, 1));
					push_vr(r);
				}
				else
				{
					simple(nv - 1);
					emitf("\tmov 0x%02x,%s%s\n", sfr, bsrc(&vs[nv - 1], 0),
					    vs[nv - 1].k == VR ? SFRMARK : "");
					pop_n(1);
				}
				return 1;
			}
			{
				int r = -1;
				if (op == op_sti)
					simple(nv - 2); /* the value, before DPTR is set */
				else
				{
					/* the result's pair before DPTR is set: a spill
					 * would change DPTR */
					r = vs[nv - 1].k == VR ? vs[nv - 1].r : alloc_pair();
				}
			if (op == op_loi && codewin
			    && ((vs[nv - 1].k == VS && vs[nv - 1].rom)
			        || (vs[nv - 1].k == VC && (vs[nv - 1].v & 0xffff) >= CODEWIN)))
			{
				/* a known address in the code window: MOVC */
				if (vs[nv - 1].k == VS)
					dptr_sym_as(&vs[nv - 1], 1);
				else
					emitf("\tmov dptr,#%ld\n", vs[nv - 1].v & 0x7fff);
				pop_n(1);
				emitf("\tclr a\n\tmovc a,@a+dptr\n\tmov %s,a\n", rn(r, 0));
				if (bytes == 1)
					emitf("\tmov %s,#0\n", rn(r, 1));
				else
					emitf("\tmov a,#1\n\tmovc a,@a+dptr\n\tmov %s,a\n", rn(r, 1));
				push_vr(r);
				if (bytes == 1)
					vs[nv - 1].hi = 0x100;
				return 1;
			}
			if (ro_loi(p))
			{
				/* indexed rodata (rodata_scan): MOVC, no window */
				set_dptr(nv - 1);
				pop_n(1);
				emitf("\tclr a\n\tmovc a,@a+dptr\n\tmov %s,a\n", rn(r, 0));
				if (bytes == 1)
					emitf("\tmov %s,#0\n", rn(r, 1));
				else
					emitf("\tmov a,#1\n\tmovc a,@a+dptr\n\tmov %s,a\n", rn(r, 1));
				push_vr(r);
				if (bytes == 1)
					vs[nv - 1].hi = 0x100;
				return 1;
			}
			set_dptr(nv - 1);
			if (op == op_sti ? bytes == 1 || (vs[nv - 1].k == VS && vs[nv - 1].rom) : 1)
				window_check(nv - 1, op == op_loi);
			pop_n(1);
			if (op == op_loi)
			{
				if (bytes == 1)
					emitf("\tmovx a,@dptr\n\tmov %s,a\n\tmov %s,#0\n", rn(r, 0), rn(r, 1));
				else
					emitf("\tmovx a,@dptr\n\tmov %s,a\n\tinc dptr\n\tmovx a,@dptr\n\tmov %s,a\n",
					    rn(r, 0), rn(r, 1));
				push_vr(r);
				if (bytes == 1)
					vs[nv - 1].hi = 0x100;
			}
			else
			{
				emitf("\tmov a,%s\n\tmovx @dptr,a\n", bsrc(&vs[nv - 1], 0));
				if (bytes == 2)
					emitf("\tinc dptr\n\tmov a,%s\n\tmovx @dptr,a\n", bsrc(&vs[nv - 1], 1));
				pop_n(1);
			}
			}
			return 1;
		}
		case op_lil:
		case op_sil:
		{
			/* through a pointer in the pool: lol n; loi 2 (sti 2) */
			struct e_instr q = *p;
			if (p->em_argtype != cst_ptyp || var_home(n) < 0)
				return 0;
			push_vl(var_home(n));
			q.em_opcode = op == op_lil ? op_loi : op_sti;
			q.em_cst = 2;
			return ra_mnem(&q) || (fatal("ra: lil", NULL), 0);
		}
		case op_lof:
		case op_stf:
		{
			struct e_instr q = *p;
			if (p->em_argtype != cst_ptyp)
				return 0;
			push_vc(n);
			ra_binop(B_ADD);
			q.em_opcode = op == op_lof ? op_loi : op_sti;
			q.em_argtype = cst_ptyp;
			q.em_cst = 2;
			return ra_mnem(&q) || (fatal("ra: lof", NULL), 0);
		}

		case op_cal:
		{
			struct proc* f = find_proc(p->em_pnam);
			int k, saved;
			if (f && f->regarg)
			{
				k = (int)(f->leafa / 2);
				need(k);
				simple(nv - 1);
				if (k == 2)
					simple(nv - 2);
				ra_place(nv - 1, P67);
				if (k == 2)
					ra_place(nv - 2, P45);
				saved = keep_below(k, 1);
				pop_n(k);
				emitf("\tlcall _%s\t! arguments in R6:R7 (R4:R5)\n", p->em_pnam);
				restore_below(saved, 1);
				ra_skip_asp = 1;
				return 1;
			}
			/* <i51code.h>'s readers: MOVC here, the result in R6:R7 as
			 * from a register-argument procedure (asp 2, lfr 2) */
			if (nv && (!strcmp(p->em_pnam, "code_read8") || !strcmp(p->em_pnam, "code_read16")))
			{
				int j, busy = 0;
				for (j = 0; j < nv - 1; j++)
					if (vs[j].k == VR && vs[j].r == P67)
						busy = 1;
				if (busy)
				{
					simple(nv - 1);
					ra_place(nv - 1, P67);
				}
				set_dptr(nv - 1);
				pop_n(1);
				emitf("\tclr a\n\tmovc a,@a+dptr\n\tmov r6,a\n");
				if (p->em_pnam[9] == '8')
					emitf("\tmov r7,#0\n");
				else
					emitf("\tmov a,#1\n\tmovc a,@a+dptr\n\tmov r7,a\n");
				ra_skip_asp = 1;
				return 1;
			}
			/* M3.24: a call that drops 2 or 4 bytes passes them in
			 * registers to the register entry; everything below the
			 * arguments goes to the EM stack, as for any call */
			if (ra_next && ra_next->em_opcode == op_asp && ra_next->em_argtype == cst_ptyp
			    && rcall_ok(p->em_pnam, ra_next->em_cst))
			{
				k = ra_next->em_cst >= 6 ? 3 : (int)(ra_next->em_cst / 2);
				ra_asp_rest = ra_next->em_cst - 2 * k;
				need(k);
				flush_below(k);
				ra_place(nv - 1, P67);
				if (k >= 2)
					ra_place(nv - 2, P45);
				if (k == 3)
					ra_place(nv - 3, P23);
				pop_n(k);
				emitf("\tlcall .R%d_%s\n", 2 * k, p->em_pnam);
				ra_skip_asp = 2; /* the result stays in .fra */
				return 1;
			}
			/* ASP describes cleanup, not the callee's argument count. Occam
			 * retains a channel argument between consecutive I/O calls. Every
			 * live EM stack item must be visible to an ordinary callee; only
			 * the explicitly analysed register-argument ABI above is different. */
			flush_n(nv);
			emitf("\tlcall _%s\n", p->em_pnam);
			ra_after_call = 1; /* the arguments are all in memory */
			return 1;
		}
		case op_asp:
			if (ra_skip_asp)
			{
				ra_result67 = ra_skip_asp == 1;
				ra_skip_asp = 0;
				if (ra_asp_rest > 0) /* beyond the register words */
					asp(ra_asp_rest);
				ra_asp_rest = 0;
				return 1;
			}
			if (p->em_argtype != cst_ptyp || n < 0 || (n & 1))
				return 0;
			while (n > 0 && nv > 0 && !ra_after_call)
			{
				nv--;
				n -= 2;
			}
			if (n > 0)
				asp(n);
			return 1;
		case op_lfr:
			if (!two)
				return 0;
			if (ra_result67)
			{
				ra_result67 = 0;
				if (pair_busy(P67))
					fatal("ra: R6:R7 busy at lfr", NULL);
				push_vr(P67);
				return 1;
			}
			/* .fra, read lazily (ra_vl_read: before the next call) */
			if (nv == MAXV)
				flush_n(1);
			snprintf(vs[nv].s, sizeof(vs[nv].s), "0x%02x", FRA);
			vs[nv].k = VL;
			vs[nv].v = 0;
			vs[nv].byte = 0;
			vs[nv].hi = 0;
			nv++;
			return 1;
		case op_ret:
			if (ovl_cur && p->em_argtype == cst_ptyp && n == 4)
			{
				/* a static variant: the value into .fra, no frame;
				 * from R4..R7 directly (.frar), else off the EM stack */
				flush_below(2);
				if (nv == 2 && quad_in(0) == Q47)
				{
					emitf("\tlcall .frar\n");
					nv = 0;
				}
				else
				{
					ra_flush();
					emitf("\tmov r0,#0x%02x\n\tlcall .sdi4\n", FRA);
				}
				ra_ret(0);
				return 1;
			}
			if (p->em_argtype != cst_ptyp || (n != 0 && n != 2))
				return 0;
			ra_ret(n);
			return 1;

		case op_mon:
			/* a constant call number: its routine directly, so that a
			 * program links only the calls it makes (exit, read, write) */
			if (nv && vs[nv - 1].k == VC)
			{
				const char* r = vs[nv - 1].v == 1 ? ".mexit" : vs[nv - 1].v == 3 ? ".mread"
				    : vs[nv - 1].v == 4 ? ".mwrite" : NULL;
				if (!r)
					return 0;
				pop_n(1);
				ra_flush();
				emitf("\tlcall %s\n", r);
				return 1;
			}
			return 0;
	}
	return 0;
}

/* Whether the procedure procs[k] can take this path. */
static int pool_on = 1; /* I51_RA=1: no pool (R2 only); 2 or more: pool */

/*
 * Light procedures (I51-REGALLOC R4): a procedure that is not a leaf but
 * is reached only by direct calls in this file, each followed by an asp
 * of its 2 or 4 argument bytes, and whose locals and arguments are all
 * plain 2-byte variables (at most LIGHTN of them), gets no EM frame: its
 * arguments come in R6:R7 (R4:R5), its variables live in pool slots it
 * saves on the hardware stack, and it returns in R6:R7 (and .fra). The
 * callers are the register-argument callers of the first path.
 */
#define LIGHTN 4

static int light_ok(struct proc* f, arith* args, int exp)
{
	size_t i, j;
	arith asp = -1;
	arith offs[16];
	int no = 0, k;

	if (f->leaf || f->nlocals < 0)
		return 0;
	if (exp)
	{
		/* exported (M3.24): the arguments its body reads, in registers
		 * at its register entry; any call may use either entry */
		int lal;
		asp = arg_bytes(f, &lal);
		if (lal)
			return 0;
	}
	/* every reference: a call followed by the same asp of 2 or 4 */
	for (i = 0; i < nbody && !exp; i++)
	{
		struct e_instr* p = &body[i];
		if (!((p->em_type == EM_MNEM || p->em_type == EM_PSEU) && p->em_argtype == pro_ptyp
		    && p->em_pnam && !strcmp(p->em_pnam, f->name)))
			continue;
		if (p->em_type == EM_PSEU && (p->em_opcode == ps_inp || p->em_opcode == ps_pro))
			continue;
		if (p->em_type == EM_PSEU && p->em_opcode == ps_exp)
			return 0;
		if (p->em_type != EM_MNEM || p->em_opcode != op_cal)
			return 0;
		for (j = i + 1; j < nbody; j++)
		{
			struct e_instr* q = &body[j];
			if (q->em_type != EM_MNEM)
				return 0;
			if (q->em_opcode == op_lin || q->em_opcode == op_lni || q->em_opcode == op_nop
			    || q->em_opcode == op_fil)
				continue;
			if (q->em_opcode != op_asp || q->em_argtype != cst_ptyp
			    || (asp >= 0 && q->em_cst != asp))
				return 0;
			asp = q->em_cst;
			break;
		}
	}
	/* exported names: a ps_exp anywhere */
	for (i = 0; i < nbody && !exp; i++)
		if (body[i].em_type == EM_PSEU && body[i].em_opcode == ps_exp
		    && body[i].em_argtype == pro_ptyp && !strcmp(body[i].em_pnam, f->name))
			return 0;
	if (asp != 2 && asp != 4 && !(exp && asp == 6 && rargs_on() >= 2))
		return 0;
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_STARTMES && p->em_cst == 11)
			return 0;
		if (p->em_type != EM_MNEM)
			continue;
		switch (p->em_opcode)
		{
			case op_lal: case op_lil: case op_sil: case op_ldl: case op_sdl:
			case op_lxl: case op_lxa: case op_lor: case op_str: case op_gto:
			case op_lpb: case op_dch: case op_rtt:
				return 0;
			case op_cal:
				if (!strcmp(p->em_pnam, "topsave") || !strcmp(p->em_pnam, "topload")
				    || !strcmp(p->em_pnam, "top_save") || !strcmp(p->em_pnam, "top_load"))
					return 0;
				break;
			case op_ret:
				if (p->em_argtype != cst_ptyp || (p->em_cst != 0 && p->em_cst != 2))
					return 0;
				break;
			case op_lol: case op_stl: case op_inl: case op_del: case op_zrl:
				if (p->em_argtype != cst_ptyp)
					return 0;
				if (p->em_cst >= 0 ? p->em_cst + 2 > asp : p->em_cst < -f->nlocals)
					return 0;
				for (k = 0; k < no; k++)
					if (offs[k] == p->em_cst)
						break;
					else if (offs[k] > p->em_cst - 2 && offs[k] < p->em_cst + 2)
						return 0;
				if (k == no)
				{
					if (no == LIGHTN)
						return 0;
					offs[no++] = p->em_cst;
				}
				break;
		}
	}
	*args = asp;
	return 1;
}

/*
 * Bare procedures: a procedure that is neither a leaf nor light, has no
 * locals and never reaches its frame -- no access to an argument or
 * local, no lxl/lxa/lor/str/gto/lpb/dch/rtt, no non-local goto target
 * (mes 11), no coroutine switch, returning 0 or 2 bytes -- builds no EM
 * frame: no .pro, and ret is RET. It runs on its caller's LB, which
 * nothing in it reads. (Like a leaf, it does not check the EM stack
 * against the heap; the procedures it calls do.)
 */
static int bare_ok(struct proc* f)
{
	size_t i;
	if (f->leaf || f->light || f->nlocals != 0)
		return 0;
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_STARTMES && p->em_cst == 11)
		{
			/* the front end marks an asm block so (it turns the
			 * register pool off, which a bare procedure has not
			 * got; em_opt moves the mark to the top). A real goto
			 * target stores LB and SP for its goto (lor, lxa:
			 * refused below), so with an asm block the mark is no
			 * goto: a Turbo51 Assembler procedure is bare, and A
			 * reaches its code intact */
			size_t j;
			for (j = f->from; j < f->to; j++)
				if (body[j].em_type == EM_STARTMES && body[j].em_cst == MS_ASM)
					break;
			if (j < f->to)
				continue;
			return 0;
		}
		if (p->em_type != EM_MNEM)
			continue;
		switch (p->em_opcode)
		{
			case op_lol: case op_stl: case op_inl: case op_del: case op_zrl:
			case op_lal: case op_lil: case op_sil: case op_ldl: case op_sdl:
			case op_lxl: case op_lxa: case op_lor: case op_str: case op_gto:
			case op_lpb: case op_dch: case op_rtt:
				return 0;
			case op_cal:
				if (!strcmp(p->em_pnam, "topsave") || !strcmp(p->em_pnam, "topload")
				    || !strcmp(p->em_pnam, "top_save") || !strcmp(p->em_pnam, "top_load")
				    || !strcmp(p->em_pnam, "setjmp") || !strcmp(p->em_pnam, "_setjmp"))
					return 0;
				break;
			case op_ret:
				if (p->em_argtype != cst_ptyp || (p->em_cst != 0 && p->em_cst != 2))
					return 0;
				break;
		}
	}
	return 1;
}

/* Decide the light procedures, before any is emitted (their callers
 * must know). */
static void ra_analyse(void)
{
	size_t k;
	const char* e = getenv("I51_RA");
	if ((e ? atoi(e) : 2) < 2)
		return;
	for (k = 0; k < nprocs; k++)
	{
		arith a;
		if (light_ok(&procs[k], &a, 0))
		{
			procs[k].light = 1;
			procs[k].regarg = 1;
			procs[k].leafa = a;
		}
		else if (rargs_on() && procs[k].exp && !rcall_excluded(procs[k].name)
		    && light_ok(&procs[k], &a, 1))
		{
			procs[k].light = 1; /* its register entry is native (rkind_plan) */
			procs[k].leafa = a;
		}
		else
			procs[k].bare = bare_ok(&procs[k]);
	}
}


static void light_prologue(struct proc* f, struct e_instr* p)
{
	size_t i;
	int j;
	procno++;
	section(0);
	proc_entry(p->em_pnam);
	hasnloc = 1;
	/* the slots: every variable the body names */
	pool_n = 0;
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* q = &body[i];
		if (q->em_type != EM_MNEM)
			continue;
		switch (q->em_opcode)
		{
			case op_lol: case op_stl: case op_inl: case op_del: case op_zrl:
				for (j = 0; j < pool_n; j++)
					if (pool_off[j] == q->em_cst)
						break;
				if (j == pool_n)
					pool_off[pool_n++] = q->em_cst;
		}
	}
	for (j = 0; j < pool_n; j++)
		emitf("\tpush 0x%02x\n\tpush 0x%02x\n", POOL + 2 * j, POOL + 2 * j + 1);
	for (j = 0; j < pool_n; j++)
		if (pool_off[j] == 0)
			emitf("\tmov 0x%02x,r6\n\tmov 0x%02x,r7\n", POOL + 2 * j, POOL + 2 * j + 1);
		else if (pool_off[j] == 2)
			emitf("\tmov 0x%02x,r4\n\tmov 0x%02x,r5\n", POOL + 2 * j, POOL + 2 * j + 1);
		else if (pool_off[j] == 4)
			emitf("\tmov 0x%02x,r2\n\tmov 0x%02x,r3\n", POOL + 2 * j, POOL + 2 * j + 1);
}

static void light_epilogue(void)
{
	int j;
	for (j = pool_n - 1; j >= 0; j--)
		emitf("\tpop 0x%02x\n\tpop 0x%02x\n", POOL + 2 * j + 1, POOL + 2 * j);
	emitf("\tret\n");
}

static int ra_ok(size_t k)
{
	static int env = -1;
	if (env < 0)
	{
		const char* e = getenv("I51_RA");
		env = e ? atoi(e) : 2;
		pool_on = env >= 2;
	}
	if (!env)
		return 0;
	if (procs[k].nlocals < 0)
		return 0;
	return 1;
}


/*
 * R5: a peephole pass over a procedure's 8051 text, line by line. Each
 * rule only drops or shortens instructions whose effect is provably
 * repeated or unused by the next line; labels end every window.
 */
static int is_label(const char* l)
{
	return l[0] != '\t' && l[0] != 0 && strchr(l, ':') != NULL;
}

/*
 * A move of a register into a direct address that the code generator
 * marks "!d" (DEADMARK) is the register's last use. The peephole then
 * stores A straight into the address where the register was loaded
 * from A ("mov r2,a ... mov 0x40,r2 !d" -> "mov 0x40,a ..."), when the
 * lines between are plain moves and arithmetic that do not touch the
 * register or the address.
 */
static int names_reg(const char* l, int r)
{
	const char* q;
	for (q = l; (q = strchr(q, 'r')) != NULL; q++)
		if (q[1] == '0' + r && (q == l || !isalnum((unsigned char)q[-1]))
		    && !isalnum((unsigned char)q[2]))
			return 1;
	return 0;
}

static int fold_dead_move(char** ln, size_t i)
{
	int r, dir = -1;
	size_t k;
	char want[16], ds[100];
	if (sscanf(ln[i], "\tmov 0x%x,r%d", &dir, &r) == 2 && strstr(ln[i], DEADMARK))
		snprintf(ds, sizeof ds, "0x%02x", dir);
	else if (sscanf(ln[i], "\tmov %95[^,],r%d", ds, &r) == 2 && (ds[0] == '_'
	    || (ds[0] == '.' && ds[1] == 'D')) && strstr(ln[i], SFRMARK))
		dir = -1; /* a variable in idata, stored as the pair dies (M3.19) */
	else
		return 0;
	snprintf(want, sizeof want, "\tmov r%d,a", r);
	for (k = i; k-- > 0 && i - k <= 8;)
	{
		const char* l = ln[k];
		if (!l[0])
			continue;
		if (!strcmp(l, want))
		{
			/* longer than the line it replaces: a string of its own
			 * (a few per procedure; not freed) */
			char* t = malloc(strlen(ds) + 16);
			if (!t)
				fatal("out of memory", NULL);
			sprintf(t, "\tmov %s,a", ds);
			ln[k] = t;
			ln[i][0] = 0;
			return 1;
		}
		if (l[0] != '\t' || names_reg(l, r) || strstr(l, ds) || strchr(l, '@')
		    || !(strncmp(l, "\tmov ", 5) == 0 || !strncmp(l, "\tadd", 4)
		        || !strncmp(l, "\tsubb ", 6) || !strncmp(l, "\tanl ", 5) || !strncmp(l, "\torl ", 5)
		        || !strncmp(l, "\txrl ", 5) || !strncmp(l, "\tclr ", 5) || !strncmp(l, "\tcpl ", 5)
		        || !strncmp(l, "\tswap ", 6) || !strncmp(l, "\trlc ", 5) || !strncmp(l, "\trrc ", 5))
		    || ((dir == 0x82 || dir == 0x83) && strstr(l, "dptr")))
			return 0;
	}
	return 0;
}

/*
 * Read-modify-write of an SFR with a constant, as the code generator
 * emits it for "P1 |= 1" when the value's register pair dies at the
 * store (SFRMARK):
 *	mov rX,0xD; [mov rY,#0]; mov a,rX; OP a,#K; mov rX,a; [mov rY,#0]...;
 *	mov 0xD,rX !s
 * becomes "OP 0xD,#K" (orl/anl/xrl direct: one instruction, and a port
 * operation then reads the output latch, not the pins). On a
 * bit-addressable SFR (address a multiple of 8) a single bit becomes
 * setb/clr/cpl. A is left changed, as before; the carry is untouched,
 * as before.
 */
static int fold_sfr_rmw(char** ln, size_t i)
{
	int dir, x, y, d2, x2, r3;
	size_t k, at[4];
	int found = 0;
	char op[8], kbuf[24], want[24];
	long kv;
	if (sscanf(ln[i], "\tmov 0x%x,r%d", &dir, &x) != 2 || !strstr(ln[i], SFRMARK)
	    || dir < 0x80 || dir > 0xff || x % 2)
		return 0;
	y = x + 1;
	/* backwards: mov rX,a; OP a,#K; mov a,rX; mov rX,0xD -- skipping blank
	 * lines and "mov rY,#0" */
	for (k = i; k-- > 0 && found < 4;)
	{
		const char* l = ln[k];
		char z[24];
		if (!l[0])
			continue;
		snprintf(z, sizeof z, "\tmov r%d,#0", y);
		if (!strncmp(l, z, strlen(z)) && (l[strlen(z)] == 0 || l[strlen(z)] == '\t'))
			continue;
		switch (found)
		{
			case 0:
				snprintf(want, sizeof want, "\tmov r%d,a", x);
				if (strcmp(l, want))
					return 0;
				break;
			case 1:
				if (sscanf(l, "\t%7s a,#%23s", op, kbuf) != 2
				    || (strcmp(op, "orl") && strcmp(op, "anl") && strcmp(op, "xrl")))
					return 0;
				break;
			case 2:
				snprintf(want, sizeof want, "\tmov a,r%d", x);
				if (strcmp(l, want))
					return 0;
				break;
			case 3:
				if (sscanf(l, "\tmov r%d,0x%x", &x2, &d2) != 2 || x2 != x || d2 != dir
				    || strchr(l, '!'))
					return 0;
				break;
		}
		at[found++] = k;
	}
	if (found < 4)
		return 0;
	kv = strtol(kbuf, NULL, 0) & 0xff;
	{
		char* t = malloc(24); /* a few per program; not freed */
		int bit = -1;
		if (!t)
			fatal("out of memory", NULL);
		if (dir % 8 == 0)
		{
			long m = strcmp(op, "anl") ? kv : (~kv & 0xff);
			for (r3 = 0; r3 < 8; r3++)
				if (m == 1L << r3)
					bit = r3;
		}
		if (bit >= 0)
			snprintf(t, 24, "\t%s 0x%02x", !strcmp(op, "orl") ? "setb"
			    : !strcmp(op, "anl") ? "clr" : "cpl", dir + bit);
		else
			snprintf(t, 24, "\t%s 0x%02x,#%ld", op, dir, kv);
		/* everything from the load to the store goes; rX, rY and A are dead */
		for (k = at[3]; k <= i; k++)
			ln[k][0] = 0;
		ln[at[3]] = t;
	}
	return 1;
}

/*
 * Read-modify-write of a variable in idata (idata_scan) with a constant,
 * as the code generator emits it for "x += K", "c++", "c |= M" when the
 * value's register pair dies at the store (SFRMARK):
 *	mov rX,S; mov rY,S+1 (or #0); mov a,rX; OP a,#K0; mov rX,a;
 *	mov a,rY; OP2 a,#K1; mov rY,a; mov S,rX !s; [mov S+1,rY !s]
 * becomes the operation on S itself: inc/dec for 1 and -1, orl/anl/xrl
 * direct for logic on a byte, else through A. A and C are left changed,
 * as before; rX and rY are dead.
 */
static char* idf_text(const char* fmt, ...)
{
	char* t = malloc(256); /* a few per program; not freed */
	va_list ap;
	if (!t)
		fatal("out of memory", NULL);
	va_start(ap, fmt);
	vsnprintf(t, 256, fmt, ap);
	va_end(ap);
	return t;
}

/* The previous non-blank line before k, or (size_t)-1. */
static size_t idf_prev(char** ln, size_t k)
{
	while (k-- > 0)
		if (ln[k][0])
			return k;
	return (size_t)-1;
}

static int idf_sym(const char* s)
{
	return s[0] == '_' || (s[0] == '.' && s[1] == 'D');
}

static int fold_idata_rmw(char** ln, size_t i, size_t n)
{
	char s1[96], s0[96], op1[8], op0[8], z[16], want[112];
	int x, y, word = 0, k0, k1 = 0, sub;
	size_t k, at[12], nat = 0, j;
	char* t;

	if (sscanf(ln[i], "\tmov %95[^,],r%d", s1, &y) != 2 || !idf_sym(s1)
	    || !strstr(ln[i], SFRMARK))
		return 0;
	if (y % 2)
	{
		/* the high byte of a word: the low byte's store before */
		k = idf_prev(ln, i);
		snprintf(want, sizeof want, "\tmov %%95[^,],r%d", y - 1);
		if (k == (size_t)-1 || sscanf(ln[k], want, s0) != 1 || !strstr(ln[k], SFRMARK))
			return 0;
		{
			char* p0 = strrchr(s0, '+');
			char* p1 = strrchr(s1, '+');
			if (!p0 || !p1 || p0 - s0 != p1 - s1 || strncmp(s0, s1, p0 - s0)
			    || atol(p1 + 1) != atol(p0 + 1) + 1)
				return 0;
		}
		word = 1;
		x = y - 1;
		at[nat++] = k;
	}
	else
	{
		/* a byte: not the low half of a word store */
		x = y;
		y = x + 1;
		strcpy(s0, s1);
		for (j = i + 1; j < n && !ln[j][0]; j++)
			;
		snprintf(want, sizeof want, "\tmov %%95[^,],r%d", y);
		if (j < n && sscanf(ln[j], want, s1) == 1 && strstr(ln[j], SFRMARK))
			return 0;
	}
	at[nat++] = i;
	/* backwards from the first store */
	k = at[0];
	snprintf(z, sizeof z, "\tmov r%d,#0", y);
#define IDF_NEXT() \
	do { \
		k = idf_prev(ln, k); \
		while (!word && k != (size_t)-1 && !strcmp(ln[k], z)) \
		{ \
			at[nat++] = k; \
			k = idf_prev(ln, k); \
		} \
		if (k == (size_t)-1 || nat >= 11) \
			return 0; \
	} while (0)
#define IDF_IS(fmt, r) (snprintf(want, sizeof want, fmt, r), !strcmp(ln[k], want))
	IDF_NEXT();
	if (IDF_IS("\tmov r%d,a", x))
	{
		/* a byte, logic: OP a,#K; mov a,rX; mov rX,S */
		if (word)
			return 0;
		at[nat++] = k;
		IDF_NEXT();
		if (sscanf(ln[k], "\t%7s a,#%i", op0, &k0) != 2
		    || (strcmp(op0, "orl") && strcmp(op0, "anl") && strcmp(op0, "xrl")))
			return 0;
		at[nat++] = k;
		IDF_NEXT();
		if (!IDF_IS("\tmov a,r%d", x))
			return 0;
		at[nat++] = k;
		IDF_NEXT();
		snprintf(want, sizeof want, "\tmov r%d,%s", x, s0);
		if (strcmp(ln[k], want))
			return 0;
		t = idf_text("\t%s %s,#%d", op0, s0, k0 & 0xff);
	}
	else
	{
		/* mov rY,a; OP2 a,#K1; mov a,rY; mov rX,a; OP a,#K0; mov a,rX;
		 * [clr c]; [mov rY,S+1]; mov rX,S */
		if (!IDF_IS("\tmov r%d,a", y))
			return 0;
		at[nat++] = k;
		IDF_NEXT();
		if (sscanf(ln[k], "\t%7s a,#%i", op1, &k1) != 2)
			return 0;
		at[nat++] = k;
		IDF_NEXT();
		if (!IDF_IS("\tmov a,r%d", y))
			return 0;
		at[nat++] = k;
		IDF_NEXT();
		if (!IDF_IS("\tmov r%d,a", x))
			return 0;
		at[nat++] = k;
		IDF_NEXT();
		if (sscanf(ln[k], "\t%7s a,#%i", op0, &k0) != 2)
			return 0;
		at[nat++] = k;
		IDF_NEXT();
		if (!IDF_IS("\tmov a,r%d", x))
			return 0;
		at[nat++] = k;
		sub = !strcmp(op0, "subb") && !strcmp(op1, "subb");
		if (!sub && (strcmp(op0, "add") || strcmp(op1, "addc")))
			return 0;
		IDF_NEXT();
		if (sub)
		{
			if (strcmp(ln[k], "\tclr c"))
				return 0;
			at[nat++] = k;
			IDF_NEXT();
		}
		if (word)
		{
			snprintf(want, sizeof want, "\tmov r%d,%s", y, s1);
			if (strcmp(ln[k], want))
				return 0;
			at[nat++] = k;
			IDF_NEXT();
		}
		snprintf(want, sizeof want, "\tmov r%d,%s", x, s0);
		if (strcmp(ln[k], want))
			return 0;
		k0 &= 0xff;
		k1 &= 0xff;
		if (!word && !sub && k0 == 1)
			t = idf_text("\tinc %s", s0);
		else if (!word && !sub && k0 == 0xff)
			t = idf_text("\tdec %s", s0);
		else if (!word)
			t = idf_text("%s\tmov a,%s\n\t%s a,#%d\n\tmov %s,a", sub ? "\tclr c\n" : "",
			    s0, op0, k0, s0);
		else if (!sub && k0 == 1 && k1 == 0)
		{
			skiplab++;
			t = idf_text("\tinc %s\n\tmov a,%s\n\tjnz .S%d\n\tinc %s\n.S%d:", s0, s0,
			    skiplab, s1, skiplab);
		}
		else if (!sub && k0 == 0xff && k1 == 0xff)
		{
			skiplab++;
			t = idf_text("\tmov a,%s\n\tjnz .S%d\n\tdec %s\n.S%d:\n\tdec %s", s0, skiplab,
			    s1, skiplab, s0);
		}
		else
			t = idf_text("%s\tmov a,%s\n\t%s a,#%d\n\tmov %s,a\n\tmov a,%s\n\t%s a,#%d\n"
			    "\tmov %s,a", sub ? "\tclr c\n" : "", s0, op0, k0, s0, s1, op1, k1, s1);
	}
#undef IDF_NEXT
#undef IDF_IS
	for (j = 0; j < nat; j++)
		ln[at[j]][0] = 0;
	ln[k] = t;
	return 1;
}

/*
 * A test of SFR bits against zero, as the code generator emits it for
 * "if (GETB(TI))" (the pair is the tested value, which the branch
 * consumes):
 *	mov rX,0xD; [mov rY,#0]; mov a,rX; anl a,#M; mov rX,a; [mov rY,#0];
 *	mov a,rX; orl a,rY; jz L (or jnz L)
 * becomes "jnb bit,L" (jb) for one bit of a bit-addressable SFR, and
 * otherwise "mov a,0xD; anl a,#M; jz L". The pair is dead after the
 * branch on both paths; A is not relied on (no code tracks it).
 */
static int fold_sfr_test(char** ln, size_t i)
{
	char lab[64], kbuf[24], want[24], z[16];
	size_t at[6], k;
	int found = 0, x = -1, y, dir = -1, x2, jnz;
	long m;
	if (sscanf(ln[i], "\tjz %63s", lab) == 1)
		jnz = 0;
	else if (sscanf(ln[i], "\tjnz %63s", lab) == 1)
		jnz = 1;
	else
		return 0;
	for (k = i; k-- > 0 && found < 6;)
	{
		const char* l = ln[k];
		if (!l[0])
			continue;
		if (x >= 0)
		{
			snprintf(z, sizeof z, "\tmov r%d,#0", y);
			if (!strcmp(l, z) && (found == 2 || found == 5))
				continue;
		}
		switch (found)
		{
			case 0: /* orl a,rY */
				if (sscanf(l, "\torl a,r%d", &y) != 1 || strlen(l) != 9 || y % 2 == 0)
					return 0;
				x = y - 1;
				break;
			case 1:
			case 4:
				snprintf(want, sizeof want, "\tmov a,r%d", x);
				if (strcmp(l, want))
					return 0;
				break;
			case 2:
				snprintf(want, sizeof want, "\tmov r%d,a", x);
				if (strcmp(l, want))
					return 0;
				break;
			case 3:
				if (sscanf(l, "\tanl a,#%23s", kbuf) != 1)
					return 0;
				break;
			case 5:
				if (sscanf(l, "\tmov r%d,0x%x", &x2, &dir) != 2 || x2 != x || dir < 0x80
				    || strchr(l, '!'))
					return 0;
				break;
		}
		at[found++] = k;
	}
	if (found < 6)
		return 0;
	m = strtol(kbuf, NULL, 0) & 0xff;
	{
		char* t = malloc(96); /* a few per program; not freed */
		int b, bit = -1;
		if (!t)
			fatal("out of memory", NULL);
		if (dir % 8 == 0)
			for (b = 0; b < 8; b++)
				if (m == 1L << b)
					bit = b;
		if (bit >= 0)
			snprintf(t, 96, "\t%s 0x%02x,%s", jnz ? "jb" : "jnb", dir + bit, lab);
		else
			snprintf(t, 96, "\tmov a,0x%02x\n\tanl a,#%ld\n\t%s %s", dir, m,
			    jnz ? "jnz" : "jz", lab);
		for (k = at[5]; k <= i; k++)
			ln[k][0] = 0;
		ln[at[5]] = t;
	}
	return 1;
}

/*
 * The short form of the test above, where other folds got to it first:
 *	mov a,0xD; anl a,#<one bit>; jz L (or jnz L)
 * for a bit-addressable SFR is "jnb bit,L" (jb): 3 bytes for 6. L must be
 * an EM label (nothing lives in A there) and A dead on the other path.
 */
static int acc_dead_after(char** ln, size_t i, size_t n, int want);
static int fold_sfr_bit(char** ln, size_t i, size_t n)
{
	char lab[64];
	size_t k1, k2;
	int jnz, dir, b, bit = -1;
	long m;
	char* end;
	char* t;

	if (sscanf(ln[i], "\tjz %63s", lab) == 1)
		jnz = 0;
	else if (sscanf(ln[i], "\tjnz %63s", lab) == 1)
		jnz = 1;
	else
		return 0;
	if (strncmp(lab, ".I", 2))
		return 0;
	for (k1 = i; k1-- > 0 && !ln[k1][0];)
		;
	if (k1 == (size_t)-1 || strncmp(ln[k1], "\tanl a,#", 8))
		return 0;
	m = strtol(ln[k1] + 8, &end, 0);
	if (*end || m <= 0 || m > 0x80)
		return 0;
	for (k2 = k1; k2-- > 0 && !ln[k2][0];)
		;
	if (k2 == (size_t)-1 || sscanf(ln[k2], "\tmov a,0x%x", &dir) != 1 || strchr(ln[k2], '!')
	    || dir < 0x80 || dir > 0xff || dir % 8 || dir == 0xe0 || dir == 0xd0)
		return 0;
	for (b = 0; b < 8; b++)
		if (m == 1L << b)
			bit = b;
	if (bit < 0 || !acc_dead_after(ln, i, n, 'a'))
		return 0;
	t = malloc(96); /* a few per program; not freed */
	if (!t)
		fatal("out of memory", NULL);
	snprintf(t, 96, "\t%s 0x%02x,%s", jnz ? "jb" : "jnb", dir + bit, lab);
	ln[k2][0] = ln[k1][0] = 0;
	ln[i] = t;
	return 1;
}

/*
 * The high bytes of a compare that are the same constant (a byte, or the
 * sign-flipped high byte of a byte, against a byte):
 *	mov a,#K; subb a,#K; jc/jnc L
 * K - K - C borrows exactly when C is set: the carry is what it was, so
 * the pair goes when A is dead after the jump, on both paths (Turbo51's byte types,
 * lang/pc/comp/lookup.c).
 */
static int fold_hi_cmp(char** ln, size_t i, size_t n)
{
	char lab[64];
	size_t k1, k2;
	long a, b;
	char* end;

	if (sscanf(ln[i], "\tjnc %63s", lab) != 1 && sscanf(ln[i], "\tjc %63s", lab) != 1)
		return 0;
	if (strncmp(lab, ".I", 2))
		return 0; /* (an EM label: nothing lives in A there) */
	for (k1 = i; k1-- > 0 && !ln[k1][0];)
		;
	if (k1 == (size_t)-1 || strncmp(ln[k1], "\tsubb a,#", 9))
		return 0;
	b = strtol(ln[k1] + 9, &end, 0);
	if (*end)
		return 0;
	for (k2 = k1; k2-- > 0 && !ln[k2][0];)
		;
	if (k2 == (size_t)-1 || strncmp(ln[k2], "\tmov a,#", 8))
		return 0;
	a = strtol(ln[k2] + 8, &end, 0);
	if (*end || a != b || !acc_dead_after(ln, i, n, 'a'))
		return 0;
	ln[k2][0] = ln[k1][0] = 0;
	return 1;
}

/*
 * A register R0..R5 set by "mov rN,X" that nothing reads before it is set
 * again or the code reaches an EM label (.I: the model is flushed there,
 * only R6:R7 carry a merge value) or jumps to one: the move goes (M3.19;
 * the byte loads "movx a,@dptr; mov r2,a; mov r3,#0" before a compare
 * of A), or a C procedure is called (R0..R3: arguments are on the EM
 * stack or in R4..R7). Other calls, returns, other labels and jumps
 * elsewhere end the search as reads. A line names the register as rN, @rN or its direct address.
 */
static int reg_named(const char* l, int r)
{
	char d[16];
	if (names_reg(l, r))
		return 1;
	snprintf(d, sizeof d, "0x%02x", r);
	return strstr(l, d) != NULL;
}

/* A local label of the peephole's own making (.R<n>, .S<n>). */
static int local_label(const char* l)
{
	return l[0] == '.' && (l[1] == 'R' || l[1] == 'S') && isdigit((unsigned char)l[2]);
}

/* The line of label lab (of length len), or n. */
static size_t find_label(char** ln, size_t n, const char* lab, size_t len)
{
	size_t j;
	for (j = 0; j < n; j++)
		if (!strncmp(ln[j], lab, len) && ln[j][len] == ':')
			return j;
	return n;
}

/* Whether register r (0..5) is dead at line j: set again or at an EM
 * label (where no register value survives) on every path before any
 * read, following jumps to local labels. *budget bounds the lines. */
static int reg_dead_at(char** ln, size_t n, size_t j, int r, int* budget, int depth)
{
	char d[16];
	for (; j < n; j++)
	{
		const char* l = ln[j];
		if (!l[0])
			continue;
		if (--*budget < 0)
			return 0;
		if (l[0] != '\t')
		{
			if (l[0] == '.' && l[1] == 'I')
				return 1; /* an EM label: dead */
			if (local_label(l))
				continue;
			return 0;
		}
		if (reg_named(l, r))
		{
			snprintf(d, sizeof d, "\tmov r%d,", r);
			if (!strncmp(l, d, strlen(d)) && !reg_named(l + strlen(d), r) && !strchr(l, '!'))
				return 1; /* set again */
			return 0;
		}
		if (r < 4 && (!strncmp(l, "\tlcall _", 8) || !strncmp(l, "\tlcall .R2_", 11)
		    || !strncmp(l, "\tlcall .R4_", 11)))
			return 1; /* a C procedure: arguments on the EM stack or in R4..R7 */
		if (!strcmp(l, "\tlcall .pushd") || !strcmp(l, "\tlcall .asp2")
		    || !strcmp(l, "\tlcall .asp4") || !strcmp(l, "\tlcall .asp6")
		    || !strcmp(l, "\tlcall .dptrwin") || !strcmp(l, "\tlcall .dpwin")
		    || !strcmp(l, "\tlcall .lbadd")
		    || !strcmp(l, "\tlcall .pushab") || !strcmp(l, "\tlcall .push16")
		    || !strcmp(l, "\tlcall .pop16"))
			continue; /* read DPTR, A and B, R6:R7 or nothing */
		if (!strncmp(l, "\tlcall", 6) || !strncmp(l, "\tacall", 6) || !strncmp(l, "\tret", 4)
		    || !strncmp(l, "\tjmp", 4) || !strncmp(l, "\t.data", 6))
			return 0;
		if (l[1] == 'j' || !strncmp(l, "\tsjmp", 5)
		    || !strncmp(l, "\tljmp", 5) || !strncmp(l, "\tcjne", 5) || !strncmp(l, "\tdjnz", 5))
		{
			/* a jump: its target the last operand */
			const char* c = strrchr(l, ',');
			const char* tg = c ? c + 1 : strchr(l + 1, ' ');
			int uncond = !strncmp(l, "\tsjmp", 5) || !strncmp(l, "\tljmp", 5);
			size_t len;
			while (tg && (*tg == ' ' || *tg == '\t'))
				tg++;
			if (!tg || tg[0] != '.')
				return 0;
			len = strcspn(tg, " \t");
			if (tg[1] != 'I')
			{
				size_t t;
				if (!local_label(tg) || depth >= 4)
					return 0;
				t = find_label(ln, n, tg, len);
				if (t >= n || !reg_dead_at(ln, n, t + 1, r, budget, depth + 1))
					return 0;
			}
			if (uncond)
				return 1;
		}
	}
	return 0;
}

static int fold_dead_reg(char** ln, size_t i, size_t n)
{
	int r, budget = 60;
	if (strncmp(ln[i], "\tmov r", 6) || ln[i][6] < '0' || ln[i][6] > '5' || ln[i][7] != ',')
		return 0;
	r = ln[i][6] - '0';
	if (reg_named(ln[i] + 8, r) || strchr(ln[i], '!'))
		return 0;
	if (!reg_dead_at(ln, n, i + 1, r, &budget, 0))
		return 0;
	ln[i][0] = 0;
	return 1;
}

/* Whether line l names the accumulator: "a" or "ab" as an operand, acc
 * or its address, or the PSW (whose parity bit follows A). */
static int names_acc(const char* l)
{
	const char* q = l + 1;
	q += strcspn(q, " \t"); /* past the mnemonic */
	for (; *q && *q != '!'; q++)
	{
		if (*q == 'a' && !isalnum((unsigned char)q[-1]) && q[-1] != '_' && q[-1] != '.'
		    && (!isalnum((unsigned char)q[1]) || (q[1] == 'b' && !isalnum((unsigned char)q[2])))
		    && q[1] != '_')
			return 1;
		if (!strncmp(q, "acc", 3) || !strncmp(q, "0xe", 3) || !strncmp(q, "0xd", 3)
		    || !strncmp(q, "psw", 3))
			return 1;
	}
	return 0;
}

/* Whether line l is control flow or anything the scan must stop at. */
static int stops_scan(const char* l)
{
	return l[0] != '\t' || l[1] == 'j' || !strncmp(l, "\tsjmp", 5) || !strncmp(l, "\tljmp", 5)
	    || !strncmp(l, "\tajmp", 5) || !strncmp(l, "\tcjne", 5) || !strncmp(l, "\tdjnz", 5)
	    || !strncmp(l, "\tlcall", 6) || !strncmp(l, "\tacall", 6) || !strncmp(l, "\tret", 4)
	    || !strncmp(l, "\t.", 2) || !strncmp(l, "\tpush", 5) || !strncmp(l, "\tpop", 4);
}

/* A direct address whose read has no effect: RAM, a placeholder, or
 * SP, DPTR, PSW, ACC, B (not a port or a peripheral's register). */
static int quiet_direct(long v)
{
	return v < 0x80 || v > 0xff || v == 0x81 || v == 0x82 || v == 0x83 || v == 0xd0
	    || v == 0xe0 || v == 0xf0;
}

/* An instruction that writes A from a plain source and reads nothing
 * else of the machine state: mov a,#K / rN / direct (no SFR) / @Ri,
 * clr a, movx a,@dptr / @Ri. */
static int sets_acc(const char* l)
{
	const char* o;
	if (!strcmp(l, "\tclr a") || !strcmp(l, "\tmovx a,@dptr") || !strcmp(l, "\tmovx a,@r0")
	    || !strcmp(l, "\tmovx a,@r1"))
		return 1;
	if (strncmp(l, "\tmov a,", 7))
		return 0;
	o = l + 7;
	if (o[0] == '#' || o[0] == '@' || (o[0] == 'r' && isdigit((unsigned char)o[1]) && !o[2]))
		return !strchr(o, '!');
	if (o[0] == '0' && o[1] == 'x')
	{
		long v = strtol(o, NULL, 16);
		return quiet_direct(v) && !strchr(o, '!');
	}
	return (o[0] == '_' || o[0] == '.') && !strchr(o, '!');
}

/* A or the carry (want 'a' or 'c') is dead after line i: set before it is
 * read, within straight-line code. */
static int acc_dead_after(char** ln, size_t i, size_t n, int want)
{
	size_t j;
	int k = 0;
	const char* fork = NULL; /* want 'c': a jz/jnz to this local label passed */
	for (j = i + 1; j < n && k < 12; j++)
	{
		const char* l = ln[j];
		if (!l[0])
			continue;
		k++;
		if (local_label(l))
		{
			/* (forward liveness passes labels); the jump's path
			 * joins here */
			if (fork && !strncmp(l, fork, strlen(fork)) && l[strlen(fork)] == ':')
				fork = NULL;
			continue;
		}
		if (fork)
		{
			/* between the jump and its label: the carry must
			 * stay untouched, the jump's path only rejoins later */
			if (stops_scan(l) || strstr(l, ",c") || strstr(l, " c") || strstr(l, "0xd")
			    || strstr(l, "psw") || !strncmp(l, "\tadd", 4) || !strncmp(l, "\tsubb", 5)
			    || !strncmp(l, "\trlc", 4) || !strncmp(l, "\trrc", 4) || !strncmp(l, "\tda", 3)
			    || !strncmp(l, "\tmul", 4) || !strncmp(l, "\tdiv", 4))
				return 0;
			continue;
		}
		if (l[0] == '.' && l[1] == 'I')
			return 1; /* an EM label: nothing lives in A or C across it */
		if (!strncmp(l, "\tsjmp .I", 8) || !strncmp(l, "\tljmp .I", 8))
			return 1;
		if (want == 'c' && (!strncmp(l, "\tjnz .S", 7) || !strncmp(l, "\tjz .S", 6)))
		{
			/* inc X; mov a,X; jnz .Sn; inc X+1; .Sn: leaves C */
			fork = strchr(l + 1, ' ') + 1;
			continue;
		}
		if (want == 'c' && !strncmp(l, "\tcjne", 5))
			return 1; /* sets the carry on both paths */
		if (!strcmp(l, "\tlcall .dpwin"))
			return 1; /* sets A and the carry, reads neither */
		if (!strcmp(l, "\tret"))
			return 1; /* a procedure returns nothing in A or the carry */
		if (!strncmp(l, "\tlcall _", 8) || !strncmp(l, "\tlcall .R2_", 11)
		    || !strncmp(l, "\tlcall .R4_", 11))
			return 1; /* a C procedure reads neither (its arguments are
			           * in R4..R7 or on the EM stack) */
		if (want == 'c' && (!strncmp(l, "\tjz .I", 6) || !strncmp(l, "\tjnz .I", 7)))
			continue; /* to an EM label (C dead there), or on */
		if (stops_scan(l))
			return 0;
		if (want == 'a')
		{
			if (sets_acc(l))
				return 1;
			if (names_acc(l))
				return 0;
		}
		else
		{
			if (!strcmp(l, "\tclr c") || !strcmp(l, "\tsetb c") || !strncmp(l, "\tadd a,", 7)
			    || !strncmp(l, "\tmov c,", 7))
				return 1;
			if (!strncmp(l, "\taddc", 5) || !strncmp(l, "\tsubb", 5) || !strncmp(l, "\trlc", 4)
			    || !strncmp(l, "\trrc", 4) || !strncmp(l, "\tcpl c", 6) || strstr(l, ",c")
			    || strstr(l, " c,") || strstr(l, "0xd") || strstr(l, "psw") || !strncmp(l, "\tda", 3))
				return 0;
		}
	}
	return 0;
}

/* An instruction whose only effect is on A (and the flags) whose result
 * nothing reads: dropped. */
static int fold_dead_acc(char** ln, size_t i, size_t n)
{
	const char* l = ln[i];
	int carry = 0;
	if (sets_acc(l) && strncmp(l, "\tmovx", 5))
		;
	else if (!strncmp(l, "\tadd a,", 7) || !strncmp(l, "\taddc a,", 8) || !strncmp(l, "\tsubb a,", 8)
	    || !strcmp(l, "\trlc a") || !strcmp(l, "\trrc a"))
		carry = 1;
	else if (!strncmp(l, "\tanl a,", 7) || !strncmp(l, "\torl a,", 7) || !strncmp(l, "\txrl a,", 7)
	    || !strcmp(l, "\tswap a") || !strcmp(l, "\trl a") || !strcmp(l, "\trr a")
	    || !strcmp(l, "\tcpl a") || !strcmp(l, "\tinc a") || !strcmp(l, "\tdec a"))
		;
	else
		return 0;
	if (strchr(l, '!') || strchr(l, '@'))
		return 0;
	{
		/* the source operand must not be an SFR (a read may act) */
		const char* c = strchr(l, ',');
		if (c && c[1] == '0' && c[2] == 'x')
		{
			if (!quiet_direct(strtol(c + 1, NULL, 16)))
				return 0;
		}
	}
	if (!acc_dead_after(ln, i, n, 'a') || (carry && !acc_dead_after(ln, i, n, 'c')))
		return 0;
	ln[i][0] = 0;
	return 1;
}

/* A store into a procedure's own variables (the static variant's idata
 * block, placeholders 0x700.., or a leaf's block at 0x30..0x3f) that
 * nothing reads before the ret: dropped. */
static int fold_dead_store_ret(char** ln, size_t i, size_t n)
{
	unsigned x;
	size_t j;
	char d[16];
	if ((sscanf(ln[i], "\tmov 0x%x,", &x) != 1 && sscanf(ln[i], "\tinc 0x%x", &x) != 1
	        && sscanf(ln[i], "\tdec 0x%x", &x) != 1)
	    || strchr(ln[i], '!') || strchr(ln[i], '@')
	    || !((x >= OVL_FAKE && x < OVL_FAKE + 0x100) || (x >= 0x30 && x <= 0x3f)))
		return 0;
	snprintf(d, sizeof d, "0x%02x", x);
	for (j = i + 1; j < n; j++)
	{
		const char* l = ln[j];
		if (!l[0])
			continue;
		if (!strcmp(l, "\tret"))
			break;
		if (local_label(l))
			continue;
		if (!strncmp(l, "\tjz ", 4) || !strncmp(l, "\tjnz ", 5) || !strncmp(l, "\tjc ", 4)
		    || !strncmp(l, "\tjnc ", 5))
		{
			/* a jump forward to a local label: its path is a part of this one */
			const char* tg = strchr(l + 1, ' ') + 1;
			size_t t = local_label(tg) ? find_label(ln, n, tg, strlen(tg)) : n;
			if (t < n && t > j)
				continue;
			return 0;
		}
		if (l[0] != '\t' || stops_scan(l) || strchr(l, '@') || strstr(l, d)
		    || !strncmp(l, "\tmov 0x81", 9))
			return 0;
	}
	if (j >= n)
		return 0;
	ln[i][0] = 0;
	return 1;
}

/* Whether direct operand b names the byte after direct operand a
 * ("0x40" "0x41", "S+2" "S+3", "S" "S+1"). */
static int next_direct(const char* a, const char* b)
{
	const char *pa, *pb;
	if (a[0] == '0' && a[1] == 'x')
		return b[0] == '0' && b[1] == 'x' && strtol(b, NULL, 16) == strtol(a, NULL, 16) + 1
		    && (strtol(a, NULL, 16) < 0x7f || strtol(a, NULL, 16) > 0xff);
	if (!(a[0] == '_' || a[0] == '.'))
		return 0;
	pa = strrchr(a, '+');
	pb = strrchr(b, '+');
	if (!pb)
		return 0;
	if (!pa)
		return (size_t)(pb - b) == strlen(a) && !strncmp(a, b, pb - b) && atol(pb + 1) == 1;
	return pa - a == pb - b && !strncmp(a, b, pa - a) && atol(pb + 1) == atol(pa + 1) + 1;
}

/* A direct operand the peephole may read and write freely: RAM below
 * 0x80, a placeholder or a symbol (not an SFR). */
static int plain_direct(const char* a)
{
	if (a[0] == '0' && a[1] == 'x')
		return strtol(a, NULL, 16) < 0x80 || strtol(a, NULL, 16) > 0xff;
	return (a[0] == '_' || a[0] == '.') && !strchr(a, '!') && !strchr(a, '@');
}

/* The next n non-blank lines from i: their indices in at[]. */
static int next_lines(char** ln, size_t i, size_t n, size_t* at, int cnt)
{
	int c = 0;
	for (; i < n && c < cnt; i++)
		if (ln[i][0])
		{
			if (ln[i][0] != '\t')
				return 0;
			at[c++] = i;
		}
	return c == cnt;
}

/* Line e is "sjmp/ljmp L" to a label L at most LOOPLINES lines back:
 * the end of a short loop. A word's inc/dec in place is faster there;
 * at the end of a longer loop the plain add, shared as a thunk, is
 * smaller (and before M3.22 the liveness test did not pass such jumps). */
#define INCLOOP 30
static int short_loop_end(char** ln, size_t e)
{
	char lab[64];
	size_t j;
	if ((strncmp(ln[e], "\tsjmp ", 6) && strncmp(ln[e], "\tljmp ", 6)) || strlen(ln[e] + 6) >= sizeof lab)
		return 0;
	strcpy(lab, ln[e] + 6);
	for (j = e; j-- > 0 && e - j <= INCLOOP;)
		if (!strncmp(ln[j], lab, strlen(lab)) && ln[j][strlen(lab)] == ':')
			return 1;
	return 0;
}

/* The next line with something after line i. */
static size_t next_nonempty(char** ln, size_t i, size_t n)
{
	for (i++; i < n && !ln[i][0]; i++)
		;
	return i;
}

/* A word in RAM plus or minus one, A and the carry dead after:
 *	mov a,X; add a,#1; mov X,a; mov a,X+1; addc a,#0; mov X+1,a
 * -> inc X; mov a,X; jnz L; inc X+1; L:   (and -1: dec, 4 bytes less);
 * other constants with a high byte of 0 or 0xFF: the low byte as
 * before, then jnc/jc L; inc/dec X+1; L: (2 bytes less) */
static int fold_inc16(char** ln, size_t i, size_t n)
{
	size_t at[6], j;
	char x[64], x1[64], w[96];
	int k0, k1;
	if (strncmp(ln[i], "\tmov a,", 7) || !next_lines(ln, i, n, at, 6))
		return 0;
	if (sscanf(ln[i], "\tmov a,%63s", x) != 1 || !plain_direct(x)
	    || sscanf(ln[at[1]], "\tadd a,#%i", &k0) != 1)
		return 0;
	snprintf(w, sizeof w, "\tmov %s,a", x);
	if (strcmp(ln[at[2]], w) || sscanf(ln[at[3]], "\tmov a,%63s", x1) != 1
	    || !next_direct(x, x1) || sscanf(ln[at[4]], "\taddc a,#%i", &k1) != 1)
		return 0;
	snprintf(w, sizeof w, "\tmov %s,a", x1);
	if (strcmp(ln[at[5]], w))
		return 0;
	k0 &= 0xff;
	k1 &= 0xff;
	if (!(k1 == 0 || k1 == 0xff) || (k0 == 0 && k1 == 0))
		return 0;
	if (no_window_checks && !((k0 == 1 && k1 == 0) || (k0 == 0xff && k1 == 0xff)))
		return 0; /* the library: its plain sequences are shared as thunks */
	if (!acc_dead_after(ln, at[5], n, 'a') || !acc_dead_after(ln, at[5], n, 'c'))
		return 0;
	j = next_nonempty(ln, at[5], n);
	if (j < n && (!strncmp(ln[j], "\tsjmp .I", 8) || !strncmp(ln[j], "\tljmp .I", 8))
	    && !short_loop_end(ln, j))
		return 0;
	skiplab++;
	if (!(k0 == 1 && k1 == 0) && !(k0 == 0xff && k1 == 0xff))
	{
		/* plus a byte (the high byte takes the carry), or minus one
		 * (plus 0xFF..; the high byte loses one unless it carries) */
		ln[at[3]] = idf_text("\t%s .S%d\n\t%s %s\n.S%d:", k1 ? "jc" : "jnc", skiplab,
		    k1 ? "dec" : "inc", x1, skiplab);
		ln[at[4]][0] = ln[at[5]][0] = 0;
		return 1;
	}
	if (k0 == 1)
		ln[i] = idf_text("\tinc %s\n\tmov a,%s\n\tjnz .S%d\n\tinc %s\n.S%d:", x, x, skiplab,
		    x1, skiplab);
	else
		ln[i] = idf_text("\tmov a,%s\n\tjnz .S%d\n\tdec %s\n.S%d:\n\tdec %s", x, skiplab, x1,
		    skiplab, x);
	ln[at[1]][0] = ln[at[2]][0] = ln[at[3]][0] = ln[at[4]][0] = ln[at[5]][0] = 0;
	return 1;
}

/* A variable in idata by name (a data label plus an offset) that the
 * file never accesses as volatile: its value is what was stored last. */
static int ram_plain(const char* x)
{
	return (x[0] == '_' || (x[0] == '.' && x[1] == 'D')) && strchr(x, '+')
	    && !strpbrk(x, "!@ \t,") && !volatile_label(x);
}

/* Line l names operand x (not a longer one starting alike). */
static int names_operand(const char* l, const char* x)
{
	size_t len = strlen(x);
	const char* p;
	for (p = strstr(l, x); p; p = strstr(p + 1, x))
		if (!isalnum((unsigned char)p[len]) && p[len] != '_'
		    && (p == l || (!isalnum((unsigned char)p[-1]) && p[-1] != '_' && p[-1] != '.')))
			return 1;
	return 0;
}

/* Plain variables in idata (ram_plain):
 *	mov X,a; mov a,X	-> mov X,a
 *	mov X,#K; mov a,X	-> mov a,#K; mov X,a	(a byte less)
 * and a store that another store to X follows in straight-line code
 * before anything reads X goes. */
static int fold_ram(char** ln, size_t i, size_t n)
{
	char x[64], src[64], w[96];
	size_t j;
	int k = 0;
	if (sscanf(ln[i], "\tmov %63[^,],%63s", x, src) != 2 || !ram_plain(x)
	    || strlen(ln[i]) != 6 + strlen(x) + strlen(src))
		return 0;
	for (j = i + 1; j < n && !ln[j][0]; j++)
		;
	snprintf(w, sizeof w, "\tmov a,%s", x);
	if (j < n && !strcmp(ln[j], w))
	{
		if (!strcmp(src, "a"))
		{
			ln[j][0] = 0;
			return 1;
		}
		if (src[0] == '#')
		{
			ln[i] = idf_text("\tmov a,%s", src);
			ln[j] = idf_text("\tmov %s,a", x);
			return 1;
		}
	}
	/* a store nothing reads before the next */
	if (names_operand(src, x) || (src[0] != '#' && src[0] != 'a' && src[0] != 'r'
	    && !(src[0] == '0' && src[1] == 'x' && quiet_direct(strtol(src, NULL, 16)))
	    && !ram_plain(src)))
		return 0;
	snprintf(w, sizeof w, "\tmov %s,", x);
	for (; j < n && k < 10; j++)
	{
		const char* l = ln[j];
		if (!l[0])
			continue;
		k++;
		if (l[0] != '\t' || stops_scan(l) || strchr(l, '@'))
			return 0;
		if (!strncmp(l, w, strlen(w)) && !names_operand(l + strlen(w), x) && !strchr(l, '!'))
		{
			ln[i][0] = 0;
			return 1;
		}
		if (names_operand(l, x))
			return 0;
	}
	return 0;
}

/* A byte in RAM changed in place, A dead after (and the carry for add):
 *	mov a,X; add a,#1; mov X,a	-> inc X	(and #0xff: dec X)
 *	mov a,X; orl a,#K; mov X,a	-> orl X,#K	(anl, xrl alike)
 * X a plain direct address or idata variable (not an SFR: a port's
 * latch and pins differ). */
static int fold_byte_rmw(char** ln, size_t i, size_t n)
{
	size_t at[3];
	char x[64], op[8], w[96];
	int k;
	if (strncmp(ln[i], "\tmov a,", 8) || !next_lines(ln, i, n, at, 3)
	    || sscanf(ln[i], "\tmov a,%63s", x) != 1 || strlen(ln[i]) != 7 + strlen(x))
		return 0;
	if (x[0] == '0' && x[1] == 'x')
	{
		long v = strtol(x, NULL, 16);
		if (v >= 0x80 && v <= 0xff)
			return 0;
	}
	else if (!ram_plain(x))
		return 0;
	if (sscanf(ln[at[1]], "\t%7s a,#%i", op, &k) != 2 || strchr(ln[at[1]], '!'))
		return 0;
	snprintf(w, sizeof w, "\tmov %s,a", x);
	if (strcmp(ln[at[2]], w) || !acc_dead_after(ln, at[2], n, 'a'))
		return 0;
	k &= 0xff;
	if (!strcmp(op, "add") && (k == 1 || k == 0xff))
	{
		if (!acc_dead_after(ln, at[2], n, 'c'))
			return 0;
		ln[i] = idf_text("\t%s %s", k == 1 ? "inc" : "dec", x);
	}
	else if (!strcmp(op, "orl") || !strcmp(op, "anl") || !strcmp(op, "xrl"))
		ln[i] = idf_text("\t%s %s,#%d", op, x, k);
	else
		return 0;
	ln[at[1]][0] = ln[at[2]][0] = 0;
	return 1;
}

/* RAM that keeps what is stored in it: a plain idata variable, or a
 * direct address below 0x80 (no SFR) that is not a register of bank 0. */
static int ram_keeps(const char* x)
{
	if (x[0] == '0' && x[1] == 'x')
	{
		long v = strtol(x, NULL, 16);
		return v >= 8 && v < 0x80 && !strpbrk(x, "!@");
	}
	return ram_plain(x);
}

/* "mov rN,X" where an earlier "mov X,rN" (or "mov rN,X") in straight
 * code left rN and X alike, nothing between naming either: the second
 * goes. */
static int fold_same_again(char** ln, size_t i)
{
	char d[64], src[64], w1[64], w2[144], rr[4];
	size_t j;
	int k = 0;
	if (sscanf(ln[i], "\tmov %63[^,],%63s", d, src) != 2 || strlen(ln[i]) != 6 + strlen(d) + strlen(src))
		return 0;
	if (d[0] == 'r' && d[1] >= '0' && d[1] <= '7' && !d[2] && ram_keeps(src))
		rr[0] = d[0], rr[1] = d[1], rr[2] = 0, snprintf(w1, sizeof w1, "%s", src);
	else if (src[0] == 'r' && src[1] >= '0' && src[1] <= '7' && !src[2] && ram_keeps(d))
		rr[0] = src[0], rr[1] = src[1], rr[2] = 0, snprintf(w1, sizeof w1, "%s", d);
	else
		return 0;
	/* rr and the RAM operand w1: the same pair before? */
	for (j = i; j-- > 0 && k < 10;)
	{
		const char* l = ln[j];
		if (!l[0])
			continue;
		k++;
		snprintf(w2, sizeof w2, "\tmov %s,%s", rr, w1);
		if (!strcmp(l, w2))
			break;
		snprintf(w2, sizeof w2, "\tmov %s,%s", w1, rr);
		if (!strcmp(l, w2))
			break;
		if (l[0] != '\t' || stops_scan(l) || strchr(l, '@') || names_operand(l, rr)
		    || names_operand(l, w1) || strstr(l, "psw") || strstr(l, "0xd0"))
			return 0;
	}
	if (j == (size_t)-1 || k >= 10)
		return 0;
	ln[i][0] = 0;
	return 1;
}

/* "mov a,#K; add a,#L" (the carry dead after) or orl/anl/xrl a,#L:
 * "mov a,#K op L". */
static int fold_acc_const(char** ln, size_t i, size_t n)
{
	size_t at[2];
	int k, l;
	char op[8];
	if (sscanf(ln[i], "\tmov a,#%i", &k) != 1 || strchr(ln[i], '!') || !next_lines(ln, i, n, at, 2)
	    || sscanf(ln[at[1]], "\t%7s a,#%i", op, &l) != 2 || strchr(ln[at[1]], '!'))
		return 0;
	if (!strcmp(op, "add") && acc_dead_after(ln, at[1], n, 'c'))
		k += l;
	else if (!strcmp(op, "orl"))
		k |= l;
	else if (!strcmp(op, "anl"))
		k &= l;
	else if (!strcmp(op, "xrl"))
		k ^= l;
	else
		return 0;
	ln[i] = idf_text("\tmov a,#%d", k & 0xff);
	ln[at[1]][0] = 0;
	return 1;
}

/* DPTR is dead after line i: set (mov dptr,#) before any read, a ret,
 * or an EM label (nothing lives across one), in straight-line code. */
static int dptr_dead_after(char** ln, size_t i, size_t n)
{
	size_t j;
	int k = 0;
	for (j = i + 1; j < n && k < 12; j++)
	{
		const char* l = ln[j];
		if (!l[0])
			continue;
		k++;
		if (local_label(l))
			continue;
		if ((l[0] == '.' && l[1] == 'I') || !strcmp(l, "\tret") || !strncmp(l, "\tmov dptr,#", 11)
		    || !strncmp(l, "\tsjmp .I", 8) || !strncmp(l, "\tljmp .I", 8))
			return 1;
		if (l[0] != '\t' || strstr(l, "dptr") || strstr(l, "0x82") || strstr(l, "0x83")
		    || strchr(l, '@'))
			return 0;
		if (!strncmp(l, "\tlcall ", 7))
		{
			if (l[7] == '_' || !strcmp(l, "\tlcall .push16") || !strcmp(l, "\tlcall .pushab"))
				return 1; /* (they set DPTR or leave it alone) */
			return 0;
		}
		if (stops_scan(l))
			return 0;
	}
	return 0;
}

/* A word pushed just before a jump to a label that pops it:
 *	mov dptr,#K; lcall .pushd; sjmp L ... L: lcall .pop16
 *	-> mov r6,#lo; mov r7,#hi; sjmp L2 ... L: lcall .pop16; L2:
 * (and "lcall .push16; sjmp L" with the word in R6:R7 already), when
 * A and DPTR are dead after the pop: the EM stack is left alone. */
static int fold_push_jump(char** ln, size_t i, size_t n)
{
	size_t j, t, pp, q, pv = (size_t)-1;
	char lab[64];
	long k = 0;
	int d = !strcmp(ln[i], "\tlcall .pushd");
	if (!d && strcmp(ln[i], "\tlcall .push16"))
		return 0;
	if (d)
	{
		char* e;
		for (pv = i; pv-- > 0 && !ln[pv][0];)
			;
		if (pv == (size_t)-1 || strncmp(ln[pv], "\tmov dptr,#", 11))
			return 0;
		k = strtol(ln[pv] + 11, &e, 0);
		if (*e || e == ln[pv] + 11)
			return 0;
	}
	for (j = i + 1; j < n && !ln[j][0]; j++)
		;
	if (j >= n || (strncmp(ln[j], "\tsjmp ", 6) && strncmp(ln[j], "\tljmp ", 6))
	    || strlen(ln[j] + 6) >= sizeof lab)
		return 0;
	strcpy(lab, ln[j] + 6);
	t = find_label(ln, n, lab, strlen(lab));
	if (t >= n)
		return 0;
	for (pp = t + 1; pp < n && !ln[pp][0]; pp++)
		;
	if (pp >= n || strcmp(ln[pp], "\tlcall .pop16") || !acc_dead_after(ln, pp, n, 'a')
	    || !dptr_dead_after(ln, pp, n))
		return 0;
	/* the label after the pop: one there already, or a new one */
	for (q = pp + 1; q < n && !ln[q][0]; q++)
		;
	if (q < n && local_label(ln[q]) && ln[q][1] == 'S')
	{
		char l2[64];
		if (sscanf(ln[q], "%63[^:]:", l2) != 1)
			return 0;
		ln[j] = idf_text("\tsjmp %s", l2);
	}
	else
	{
		skiplab++;
		ln[pp] = idf_text("\tlcall .pop16\n.S%d:", skiplab);
		ln[j] = idf_text("\tsjmp .S%d", skiplab);
	}
	if (d)
		ln[pv] = idf_text("\tmov r6,#%ld\n\tmov r7,#%ld", k & 0xff, (k >> 8) & 0xff);
	ln[i][0] = 0;
	return 1;
}

/* "mov rN,S; mov a,rN" with rN dead after: "mov a,S" (a byte less). */
static int fold_reg_to_a(char** ln, size_t i, size_t n)
{
	int r, r2, budget = 60;
	size_t j;
	char src[64];
	if (sscanf(ln[i], "\tmov r%d,%63s", &r, src) != 2 || r < 0 || r > 5 || strchr(ln[i], '!')
	    || src[0] == 'a' || src[0] == '@' || src[0] == 'r' || strlen(ln[i]) != 8 + strlen(src))
		return 0;
	for (j = i + 1; j < n && (!ln[j][0] || !strcmp(ln[j], "\tclr c") || !strcmp(ln[j], "\tsetb c")); j++)
		;
	if (j >= n || sscanf(ln[j], "\tmov a,r%d", &r2) != 1 || r2 != r || strlen(ln[j]) != 9
	    || !reg_dead_at(ln, n, j + 1, r, &budget, 0))
		return 0;
	ln[j] = idf_text("\tmov a,%s", src);
	ln[i][0] = 0;
	return 1;
}

/* A word in RAM minus a byte, A and the carry dead after:
 *	clr c; mov a,X; subb a,#K; mov X,a; mov a,X+1; subb a,#0; mov X+1,a
 * -> clr c; mov a,X; subb a,#K; mov X,a; jnc L; dec X+1; L:
 * (2 bytes less) and for K = 1: mov a,X; jnz L; dec X+1; L: dec X */
static int fold_dec16(char** ln, size_t i, size_t n)
{
	size_t at[7], j;
	char x[64], x1[64], w[96];
	int k0, k1;
	if (strcmp(ln[i], "\tclr c") || !next_lines(ln, i, n, at, 7))
		return 0;
	if (sscanf(ln[at[1]], "\tmov a,%63s", x) != 1 || !plain_direct(x)
	    || sscanf(ln[at[2]], "\tsubb a,#%i", &k0) != 1)
		return 0;
	snprintf(w, sizeof w, "\tmov %s,a", x);
	if (strcmp(ln[at[3]], w) || sscanf(ln[at[4]], "\tmov a,%63s", x1) != 1
	    || !next_direct(x, x1) || sscanf(ln[at[5]], "\tsubb a,#%i", &k1) != 1)
		return 0;
	snprintf(w, sizeof w, "\tmov %s,a", x1);
	if (strcmp(ln[at[6]], w) || (k1 & 0xff) || !(k0 & 0xff))
		return 0;
	if (no_window_checks && (k0 & 0xff) != 1)
		return 0; /* the library: its plain sequences are shared as thunks */
	if (!acc_dead_after(ln, at[6], n, 'a') || !acc_dead_after(ln, at[6], n, 'c'))
		return 0;
	j = next_nonempty(ln, at[6], n);
	if (j < n && (!strncmp(ln[j], "\tsjmp .I", 8) || !strncmp(ln[j], "\tljmp .I", 8))
	    && !short_loop_end(ln, j))
		return 0;
	skiplab++;
	if ((k0 & 0xff) == 1)
	{
		ln[i] = idf_text("\tmov a,%s\n\tjnz .S%d\n\tdec %s\n.S%d:\n\tdec %s", x, skiplab, x1,
		    skiplab, x);
		ln[at[1]][0] = ln[at[2]][0] = ln[at[3]][0] = ln[at[4]][0] = 0;
	}
	else
		ln[at[4]] = idf_text("\tjnc .S%d\n\tdec %s\n.S%d:", skiplab, x1, skiplab);
	ln[at[5]][0] = ln[at[6]][0] = 0;
	return 1;
}

/* "mov rN,S; mov D,rN" with rN dead after: "mov D,S" (one byte less;
 * S a direct address, a constant or another register, D direct). */
static int fold_reg_hop(char** ln, size_t i, size_t n)
{
	int r, r2, budget = 60;
	size_t j;
	char src[64], dst[64], want[24];
	if (sscanf(ln[i], "\tmov r%d,%63s", &r, src) != 2 || r < 0 || r > 5 || strchr(ln[i], '!')
	    || src[0] == 'a' || src[0] == '@' || strlen(ln[i]) != 8 + strlen(src))
		return 0;
	for (j = i + 1; j < n && !ln[j][0]; j++)
		;
	if (j >= n || sscanf(ln[j], "\tmov %63[^,],r%d", dst, &r2) != 2 || r2 != r
	    || strstr(ln[j], SFRMARK) || dst[0] == 'a' || dst[0] == '@' || dst[0] == 'r')
		return 0;
	snprintf(want, sizeof want, ",r%d", r);
	if (strstr(ln[j], DEADMARK))
	{
		/* the register's last use */
		snprintf(want, sizeof want, ",r%d%s", r, DEADMARK);
		if (strcmp(ln[j] + strlen(ln[j]) - strlen(want), want))
			return 0;
	}
	else if (strchr(ln[j], '!') || strcmp(ln[j] + strlen(ln[j]) - strlen(want), want)
	    || !reg_dead_at(ln, n, j + 1, r, &budget, 0))
		return 0;
	ln[i] = idf_text("\tmov %s,%s", dst, src);
	ln[j][0] = 0;
	return 1;
}

/* "lcall X" that may become "ljmp X" before a ret (see peephole). */
static int tail_callee(const char* l)
{
	size_t k;
	if (strncmp(l, "\tlcall ", 7))
		return 0;
	l += 7;
	k = strcspn(l, " \t");
	if (l[0] == '_')
		return !(k == 9 && !strncmp(l, "___setjmp", 9));
	return (k == 7 && !strncmp(l, ".unwind", 7)) || (k == 5 && !strncmp(l, ".unwp", 5))
	    || (k == 5 && !strncmp(l, ".frar", 5));
}

/* Line l may name the byte x of the variable base: x itself, base
 * alone, or base with a compound offset (base+i+j). */
static int store_alias(const char* l, const char* base, const char* x)
{
	const char* c;
	size_t bl = strlen(base);
	if (strstr(l, x))
		return 1;
	for (c = strstr(l, base); c; c = strstr(c + 1, base))
	{
		const char* e = c + bl;
		if (c > l && (isalnum((unsigned char)c[-1]) || c[-1] == '_' || c[-1] == '.'))
			continue;
		if (isalnum((unsigned char)*e) || *e == '_' || *e == '.')
			continue; /* a longer name */
		if (*e != '+')
			return 1; /* base alone */
		e += 1 + strspn(e + 1, "0123456789");
		if (*e == '+')
			return 1;
	}
	return 0;
}

/* "mov X,#K" and soon after "mov a,X" or "mov rN,X" (X RAM that keeps
 * its value, nothing between naming X or writing through @Ri): the
 * read becomes "mov a,#K" (clr a for 0) or "mov rN,#K". */
static int fold_store_reload(char** ln, size_t i, size_t n)
{
	char x[64], k[32], base[64], w[96];
	size_t j, bl;
	int m = 0;
	if (sscanf(ln[i], "\tmov %63[^,],#%31s", x, k) != 2
	    || strlen(ln[i]) != 7 + strlen(x) + strlen(k) || !ram_keeps(x))
		return 0;
	if (x[0] == '0' && strtol(x, NULL, 16) >= 0x20 && strtol(x, NULL, 16) < 0x30)
		return 0; /* bit-addressable: bit operations change it */
	bl = strcspn(x, "+");
	memcpy(base, x, bl);
	base[bl] = 0;
	for (j = i + 1; j < n && m < 8; j++)
	{
		const char* l = ln[j];
		char r[8];
		if (!l[0])
			continue;
		m++;
		if (l[0] != '\t' || stops_scan(l) || strchr(l, '@') || strchr(l, '\n'))
			return 0;
		snprintf(w, sizeof w, "\tmov a,%s", x);
		if (!strcmp(l, w))
		{
			ln[j] = !strcmp(k, "0") ? idf_text("\tclr a") : idf_text("\tmov a,#%s", k);
			return 1;
		}
		if (sscanf(l, "\tmov r%1[0-7],", r) == 1)
		{
			snprintf(w, sizeof w, "\tmov r%s,%s", r, x);
			if (!strcmp(l, w))
			{
				ln[j] = idf_text("\tmov r%s,#%s", r, k);
				return 1;
			}
		}
		if (store_alias(l, base, x))
			return 0;
	}
	return 0;
}

/* "mov rN,#K" and soon after "mov a,rN", rN dead after that: the read
 * becomes "mov a,#K" (clr a for 0), and fold_dead_reg drops the load. */
static int fold_const_to_a(char** ln, size_t i, size_t n)
{
	char k[32], w[16];
	size_t j;
	int r, m = 0, budget = 60;
	if (strncmp(ln[i], "\tmov r", 6) || ln[i][6] < '0' || ln[i][6] > '5'
	    || sscanf(ln[i] + 7, ",#%31s", k) != 1 || strlen(ln[i]) != 9 + strlen(k))
		return 0;
	r = ln[i][6] - '0';
	snprintf(w, sizeof w, "\tmov a,r%d", r);
	for (j = i + 1; j < n && m < 4; j++)
	{
		const char* l = ln[j];
		if (!l[0])
			continue;
		m++;
		if (!strcmp(l, w))
		{
			if (!reg_dead_at(ln, n, j + 1, r, &budget, 0))
				return 0;
			ln[j] = !strcmp(k, "0") ? idf_text("\tclr a") : idf_text("\tmov a,#%s", k);
			return 1;
		}
		if (l[0] != '\t' || stops_scan(l) || strchr(l, '\n') || reg_named(l, r))
			return 0;
	}
	return 0;
}

/* A known from "mov a,#K" (or clr a) through stores of it: a logic
 * operation with a constant becomes the load of its result, and jz/jnz
 * on it a sjmp or nothing. */
static int fold_acc_known(char** ln, size_t i, size_t n)
{
	int k, l, m = 0;
	size_t j;
	char op[8], d[64];
	if (!strcmp(ln[i], "\tclr a"))
		k = 0;
	else if (sscanf(ln[i], "\tmov a,#%i", &k) != 1 || strchr(ln[i], '!'))
		return 0;
	k &= 0xff;
	for (j = i + 1; j < n && m < 6; j++)
	{
		const char* q = ln[j];
		if (!q[0])
			continue;
		m++;
		if (strchr(q, '\n') || strchr(q, '!'))
			return 0;
		if (sscanf(q, "\tmov %63[^,],a", d) == 1 && strcmp(d, "a")
		    && strlen(q) == 7 + strlen(d))
			continue; /* a store of A */
		if (sscanf(q, "\t%7s a,#%i", op, &l) == 2
		    && (!strcmp(op, "xrl") || !strcmp(op, "orl") || !strcmp(op, "anl")))
		{
			int r = !strcmp(op, "xrl") ? k ^ l : !strcmp(op, "orl") ? k | l : k & l;
			ln[j] = r & 0xff ? idf_text("\tmov a,#%d", r & 0xff) : idf_text("\tclr a");
			return 1;
		}
		if (sscanf(q, "\tadd a,#%i", &l) == 1 && acc_dead_after(ln, j, n, 'c'))
		{
			ln[j] = (k + l) & 0xff ? idf_text("\tmov a,#%d", (k + l) & 0xff)
			    : idf_text("\tclr a");
			return 1;
		}
		if (sscanf(q, "\tcjne a,#%i,%63s", &l, d) == 2 && d[0] == '.')
		{
			/* the carry it sets dead where it goes: on, or an EM label */
			if ((l & 0xff) == k && acc_dead_after(ln, j, n, 'c'))
				ln[j][0] = 0;
			else if ((l & 0xff) != k && d[1] == 'I')
				ln[j] = idf_text("\tsjmp %s", d);
			else
				return 0;
			return 1;
		}
		if (!strncmp(q, "\tjz ", 4) || !strncmp(q, "\tjnz ", 5))
		{
			int jump = (q[2] == 'z') == (k == 0);
			if (jump)
				ln[j] = idf_text("\tsjmp %s", strchr(q + 1, ' ') + 1);
			else
				ln[j][0] = 0;
			return 1;
		}
		return 0;
	}
	return 0;
}

/* The target label of a jump line (sjmp, jz, jnz, jc, jnc, jb, jnb,
 * jbc, cjne, djnz), its start in *at and length in *len; 0 if l is none. */
static int jump_target(const char* l, size_t* at, size_t* len)
{
	const char* t;
	if (l[0] != '\t' || strchr(l, '\n') || strchr(l, '!'))
		return 0;
	if (strncmp(l, "\tsjmp ", 6) && strncmp(l, "\tjz ", 4) && strncmp(l, "\tjnz ", 5)
	    && strncmp(l, "\tjc ", 4) && strncmp(l, "\tjnc ", 5) && strncmp(l, "\tjb ", 4)
	    && strncmp(l, "\tjnb ", 5) && strncmp(l, "\tjbc ", 5) && strncmp(l, "\tcjne ", 6)
	    && strncmp(l, "\tdjnz ", 6))
		return 0;
	t = strrchr(l, ',');
	t = t ? t + 1 : strchr(l + 1, ' ');
	while (*t == ' ')
		t++;
	if (t[0] != '.' || strchr(t, ' ') || strchr(t, '\t'))
		return 0;
	*at = (size_t)(t - l);
	*len = strlen(t);
	return 1;
}

/* The first line with code at or after line k: labels and gaps are
 * skipped; n if none. */
static size_t code_at(char** ln, size_t n, size_t k)
{
	while (k < n && (!ln[k][0] || is_label(ln[k])))
		k++;
	return k;
}

/* An unconditional transfer: no fall-through past it. */
static int no_fall(const char* l)
{
	return !strncmp(l, "\tsjmp ", 6) || !strncmp(l, "\tljmp ", 6) || !strcmp(l, "\tret")
	    || !strcmp(l, "\treti") || !strncmp(l, "\tjmp ", 5);
}

/*
 * Jumps to jumps. A jump to a label whose first instruction is "sjmp U"
 * jumps to U instead (when U itself starts with something else), and
 * "sjmp L" where L starts with ret is a ret. One change per call.
 */
static int fold_jump_jump(char** ln, size_t i, size_t n)
{
	size_t at, len, t, k;
	char lab[64];
	if (!jump_target(ln[i], &at, &len) || len >= sizeof lab - 1)
		return 0;
	memcpy(lab, ln[i] + at, len);
	lab[len] = 0;
	t = find_label(ln, n, lab, len);
	if (t >= n)
		return 0;
	for (k = i + 1; k < t && (!ln[k][0] || is_label(ln[k])); k++)
		;
	if (k == t)
		return 0; /* to the next line: that jump goes (peephole) */
	k = code_at(ln, n, t + 1);
	if (k >= n)
		return 0;
	if (!strcmp(ln[k], "\tret") && !strncmp(ln[i], "\tsjmp ", 6))
	{
		ln[i] = idf_text("\tret");
		return 1;
	}
	if (!strncmp(ln[k], "\tsjmp .", 7) && !strchr(ln[k], '!') && strcmp(ln[k] + 6, lab))
	{
		const char* u = ln[k] + 6;
		size_t ut = find_label(ln, n, u, strlen(u)), uk;
		if (ut >= n)
			return 0;
		uk = code_at(ln, n, ut + 1);
		if (uk < n && !strncmp(ln[uk], "\tsjmp ", 6))
			return 0; /* that one first */
		ln[i] = idf_text("%.*s%s", (int)at, ln[i], u);
		return 1;
	}
	return 0;
}

/* A local label (.S<n>, .R<n>, .I<p>_<n>) nothing names any more goes. */
static int fold_dead_label(char** ln, size_t i, size_t n)
{
	size_t q, ll;
	char name[32];
	if (ln[i][0] != '.' || !is_label(ln[i]) || strchr(ln[i], '\n'))
		return 0;
	ll = strcspn(ln[i], ":");
	if (ln[i][ll + 1] || ll >= sizeof name || ll < 3)
		return 0;
	if (local_label(ln[i]))
	{
		if (strspn(ln[i] + 2, "0123456789") != ll - 2)
			return 0; /* not .R<n> or .S<n> alone (.R2_name is an entry) */
	}
	else
	{
		/* an EM label .I<p>_<n>: EM names it only in this procedure
		 * (code and its rom data are in this text) */
		size_t d = strspn(ln[i] + 2, "0123456789");
		if (ln[i][1] != 'I' || !d || ln[i][2 + d] != '_'
		    || strspn(ln[i] + 3 + d, "0123456789") != ll - 3 - d || ll - 3 - d == 0)
			return 0;
	}
	memcpy(name, ln[i], ll);
	name[ll] = 0;
	for (q = 0; q < n; q++)
	{
		const char* c;
		const char* t;
		int an;
		if (q == i || !ln[q][0])
			continue;
		t = ln[q];
		/* an asm block (be.c asm_block): its text, a Pascal label's
		 * jump (".Ipl" there) */
		if (sscanf(ln[q], "\t.asm %d", &an) == 1 && an >= 0 && an < nasm)
			t = asm_texts[an];
		for (c = strstr(t, name); c; c = strstr(c + 1, name))
		{
			/* the name as a whole word (the colon not counted) */
			char a = c == t ? ' ' : c[-1], z = c[ll];
			if (!(isalnum((unsigned char)a) || a == '_' || a == '.')
			    && !(isalnum((unsigned char)z) || z == '_'))
				return 0;
		}
	}
	ln[i][0] = 0;
	return 1;
}

/* An instruction that may move behind a label in fold_cross_jump: it
 * does not jump, call, push or pop and is not data (calls and pushes
 * stay where fold_push_jump looks for them). */
static int cross_movable(const char* l)
{
	return l[0] == '\t' && l[1] != '.' && l[1] != 'j' && !strchr(l, '\n')
	    && strncmp(l, "\tsjmp", 5) && strncmp(l, "\tljmp", 5) && strncmp(l, "\tcjne", 5)
	    && strncmp(l, "\tdjnz", 5) && strncmp(l, "\tret", 4) && strncmp(l, "\tacall", 6)
	    && strncmp(l, "\tajmp", 5) && strncmp(l, "\tlcall", 6) && strncmp(l, "\tpush", 5)
	    && strncmp(l, "\tpop", 4);
}

/*
 * Cross jumping. When two or more forward "sjmp L" have the same
 * instruction X before them (or one does, and so does the code that
 * falls into L), X runs once, behind a new label Z just before L, and
 * those jumps go to Z: X is in the text once. The same instructions run
 * on every path, so nothing is slower. Only forward jumps: a loop's
 * back jump is rotate_loop's.
 */
static int fold_cross_jump(char** ln, size_t t, size_t n)
{
	size_t len = strcspn(ln[t], ":"), k, f, x1 = n, cnt = 0, q;
	const char* xt = NULL;
	char lab[64];
	int fall;
	if (!is_label(ln[t]) || strchr(ln[t], '\n') || ln[t][len + 1] || len >= sizeof lab
	    || ln[t][0] != '.')
		return 0;
	memcpy(lab, ln[t], len);
	lab[len] = 0;
	/* the code that falls into L: the last instruction before it */
	for (f = t; f-- > 0;)
		if (ln[f][0] && !is_label(ln[f]))
			break;
	if (f == (size_t)-1 || strchr(ln[f], '\n'))
		return 0;
	fall = !no_fall(ln[f]);
	if (fall && !cross_movable(ln[f]))
		return 0;
	if (fall)
		xt = ln[f];
	for (k = 0; k < t; k++)
	{
		size_t p;
		if (strncmp(ln[k], "\tsjmp ", 6) || strcmp(ln[k] + 6, lab))
			continue;
		for (p = k; p-- > 0;)
			if (ln[p][0])
				break;
		if (p == (size_t)-1 || is_label(ln[p]) || !cross_movable(ln[p]) || p == f)
			continue;
		if (!xt)
		{
			/* no fall-through: the first X with a second alike */
			for (q = k + 1; q < t; q++)
			{
				size_t pq;
				if (strncmp(ln[q], "\tsjmp ", 6) || strcmp(ln[q] + 6, lab))
					continue;
				for (pq = q; pq-- > 0;)
					if (ln[pq][0])
						break;
				if (pq != (size_t)-1 && pq != p && !strcmp(ln[pq], ln[p]))
					break;
			}
			if (q >= t)
				continue;
			xt = ln[p];
		}
		if (strcmp(ln[p], xt))
			continue;
		if (x1 == n)
			x1 = p;
		cnt++;
	}
	if (!cnt)
		return 0;
	skiplab++;
	{
		char* x = dup_bytes(xt, strlen(xt));
		int z = skiplab;
		for (k = 0; k < t; k++)
		{
			size_t p;
			if (strncmp(ln[k], "\tsjmp ", 6) || strcmp(ln[k] + 6, lab))
				continue;
			for (p = k; p-- > 0;)
				if (ln[p][0])
					break;
			if (p == (size_t)-1 || is_label(ln[p]) || p == f || strcmp(ln[p], x))
				continue;
			ln[p][0] = 0;
			ln[k] = idf_text("\tsjmp .S%d", z);
		}
		if (fall)
			ln[f] = idf_text(".S%d:\n%s", z, x);
		else
			ln[f] = idf_text("%s\n.S%d:\n%s", ln[f], z, x);
	}
	return 1;
}

/* Register values known from "mov rN,#K" along straight-line code: a
 * second load of the same value goes, and so do orl/xrl a,rN of 0 and
 * anl a,rN of 0xff (A and the carry are as they were). One pass. */
static int fold_known_regs(char** ln, size_t n)
{
	int known[8], r, k, changed = 0;
	size_t i;
	for (r = 0; r < 8; r++)
		known[r] = -1;
	for (i = 0; i < n; i++)
	{
		const char* l = ln[i];
		char op[8];
		if (!l[0])
			continue;
		if (l[0] != '\t' || !strncmp(l, "\tlcall", 6) || !strncmp(l, "\tacall", 6)
		    || strchr(l, '@') || strstr(l, "psw") || strstr(l, "0xd0") || !strncmp(l, "\t.", 2))
		{
			for (r = 0; r < 8; r++)
				known[r] = -1;
			continue;
		}
		if (sscanf(l, "\tmov r%d,#%i", &r, &k) == 2 && r >= 0 && r < 8 && !strchr(l, '!'))
		{
			k &= 0xff;
			if (known[r] == k)
			{
				ln[i][0] = 0;
				changed = 1;
			}
			else
				known[r] = k;
			continue;
		}
		if (sscanf(l, "\t%7s a,r%d", op, &r) == 2 && r >= 0 && r < 8 && strlen(l) == strlen(op) + 6
		    && (((!strcmp(op, "orl") || !strcmp(op, "xrl")) && known[r] == 0)
		        || (!strcmp(op, "anl") && known[r] == 0xff)))
		{
			ln[i][0] = 0;
			changed = 1;
			continue;
		}
		if (sscanf(l, "\t%7s a,r%d", op, &r) == 2 && r >= 0 && r < 8 && strlen(l) == strlen(op) + 6
		    && known[r] == 0 && (!strcmp(op, "anl") || !strcmp(op, "mov")))
		{
			/* A becomes 0: one byte either way, and the A before may die */
			strcpy(ln[i], "\tclr a");
			changed = 1;
			continue;
		}
		for (r = 0; r < 8; r++)
		{
			char d[8];
			snprintf(d, sizeof d, "0x%02x", r);
			if (strstr(l, d))
				known[r] = -1;
			snprintf(d, sizeof d, "r%d", r);
			{
				/* written: the first operand of these */
				const char* q = strchr(l + 1, ' ');
				if (q && !strncmp(q + 1, d, 2) && !isalnum((unsigned char)q[3])
				    && (!strncmp(l, "\tmov ", 5) || !strncmp(l, "\tinc ", 5)
				        || !strncmp(l, "\tdec ", 5) || !strncmp(l, "\tdjnz ", 6)
				        || !strncmp(l, "\tpop ", 5)))
					known[r] = -1;
				if (!strncmp(l, "\txch", 4) && names_reg(l, r))
					known[r] = -1;
			}
		}
	}
	return changed;
}

/* The line labels of -Gline (.Ll<n>_<line>, be.c) before each line of
 * the peephole: the rules never see them, so -Gline does not change the
 * code. */
static char** peep_lab;

/*
 * A loop with its test at the top,
 *	Lh: test; jnc Lx; body; sjmp Lh; Lx:
 * takes two jumps a pass; with the test at the bottom,
 *	sjmp Lh; Lb: body; Lh: test; jc Lb; Lx:
 * one, in as many bytes. Lh and Lx are EM labels, the test straight
 * code (it may be the target of other jumps to Lh), the body at most
 * ROTBODY lines (the jump back stays short).
 */
#define ROTBODY 40

/* Is the label name l (length ll) a whole word somewhere in text t? */
static int names_label(const char* t, const char* l, size_t ll)
{
	const char* c;
	for (c = strstr(t, l); c; c = strstr(c + 1, l))
	{
		char a = c == t ? ' ' : c[-1], z = c[ll];
		if (!(isalnum((unsigned char)a) || a == '_' || a == '.')
		    && !(isalnum((unsigned char)z) || z == '_' || z == '.'))
			return 1;
	}
	return 0;
}

/* Lines i+1.. (the test) start with the high byte of a signed compare's
 * right operand into B, "mov a,X; xrl a,#0x80; mov 0xf0,a": the indices
 * of those lines in t[], if X (a direct address outside the bit space)
 * and B stay as they are in lines j+1..e-1 (the body), and the loop can
 * only be entered from above: nothing outside lines i..e names Lh or a
 * label of the body (a goto into the body would reach the moved test
 * with B unset; mach/i51/tests/loopentry.c). Then the three can run
 * once, before the loop. */
static int hoist_b(char** ln, size_t i, size_t j, size_t e, size_t n, const char* lh, size_t t[3])
{
	char x[64], w[80];
	size_t k, m = 0, q;
	for (k = i + 1; k < j && m < 3; k++)
		if (ln[k][0])
			t[m++] = k;
	if (m < 3 || sscanf(ln[t[0]], "\tmov a,%63s", x) != 1 || strcmp(ln[t[1]], "\txrl a,#0x80")
	    || strcmp(ln[t[2]], "\tmov 0xf0,a")
	    || !(x[0] == '_' || x[0] == '.' || (x[0] == '0' && x[1] == 'x' && strlen(x) == 4
	                                         && x[2] != '2')))
		return 0;
	for (k = j + 1; k < e; k++)
	{
		const char* l = ln[k];
		const char* a = strchr(l, ' ');
		if (!l[0])
			continue;
		if (strchr(l, '\n'))
			return 0;
		if (is_label(l))
		{
			/* a label of the body: no jump from outside the loop */
			size_t ll = strcspn(l, ":");
			char lb[64];
			if (ll >= sizeof lb || strchr(l, ' '))
				return 0;
			memcpy(lb, l, ll);
			lb[ll] = 0;
			for (q = 0; q < n; q++)
				if ((q <= i || q > e) && ln[q][0] && names_label(ln[q], lb, ll))
					return 0;
			continue;
		}
		if (l[0] != '\t' || strstr(l, "0xf0") || strstr(l, " ab") || strstr(l, "@r")
		    || strstr(l, "call") || !strncmp(l, "\tjmp", 4) || !strncmp(l, "\tpop", 4)
		    || !strncmp(l, "\tret", 4) || strstr(l, "xch"))
			return 0;
		snprintf(w, sizeof w, " %s,", x);
		if (a && !strncmp(a, w, strlen(w)))
			return 0; /* X the destination */
		snprintf(w, sizeof w, " %s", x);
		if (a && !strcmp(a, w))
			return 0; /* inc X, dec X */
		if (strstr(l, "djnz") && a && !strncmp(a + 1, x, strlen(x)) && a[1 + strlen(x)] == ',')
			return 0;
	}
	for (q = 0; q < n; q++)
		if ((q < i || q > e) && ln[q][0] && names_label(ln[q], lh, strlen(lh)))
			return 0; /* another jump to Lh */
	return 1;
}

/* The step of a rotated loop, then its test reading the low byte again:
 *	inc X; mov a,X; jnz L; inc X+1; L: [clr c;] mov a,X
 * A already holds X when the JNZ jumps: it jumps past the load instead
 * (L: mov a,X; S: [clr c]), which the other ways to L still run. */
static int fold_step_test(char** ln, size_t i, size_t n)
{
	char x[64], lab[64], w[96];
	size_t a1, a2, a3, a4, a5, c;
	if (sscanf(ln[i], "\tinc %63s", x) != 1 || !plain_direct(x) || volatile_label(x))
		return 0;
	a1 = next_nonempty(ln, i, n);
	snprintf(w, sizeof w, "\tmov a,%s", x);
	if (a1 >= n || strcmp(ln[a1], w))
		return 0;
	a2 = next_nonempty(ln, a1, n);
	if (a2 >= n || sscanf(ln[a2], "\tjnz %63s", lab) != 1)
		return 0;
	a3 = next_nonempty(ln, a2, n);
	if (a3 >= n || strncmp(ln[a3], "\tinc ", 5) || !strcmp(ln[a3], "\tinc a")
	    || !strcmp(ln[a3] + 5, x))
		return 0;
	a4 = next_nonempty(ln, a3, n);
	if (a4 >= n || !is_label(ln[a4]) || strncmp(ln[a4], lab, strlen(lab))
	    || strcmp(ln[a4] + strlen(lab), ":"))
		return 0;
	c = a5 = next_nonempty(ln, a4, n);
	if (a5 < n && !strcmp(ln[a5], "\tclr c"))
		a5 = next_nonempty(ln, a5, n);
	else
		c = n;
	if (a5 >= n || strcmp(ln[a5], w))
		return 0;
	skiplab++;
	ln[a2] = idf_text("\tjnz .S%d", skiplab);
	if (c < n)
	{
		/* the load first: CLR C leaves A alone */
		ln[c] = idf_text("%s\n.S%d:\n\tclr c", w, skiplab);
		ln[a5][0] = 0;
	}
	else
		ln[a5] = idf_text("%s\n.S%d:", w, skiplab);
	return 1;
}

static int rotate_loop(char** ln, size_t i, size_t n)
{
	char lh[64], lx[64], op[8], bit[72], buf[1024];
	size_t j, k, e, used;
	const char* inv;
	int nc = 0, nb = 0, hb;
	size_t t[3];
	if (ln[i][0] != '.' || ln[i][1] != 'I' || sscanf(ln[i], "%63[^:]:", lh) != 1
	    || strlen(ln[i]) != strlen(lh) + 1)
		return 0;
	for (j = i + 1; j < n && (!ln[j][0] || (ln[j][0] == '\t' && ln[j][1] != 'j' && !stops_scan(ln[j])));
	    j++)
		if (ln[j][0] && ++nc > 12)
			return 0;
	if (j >= n || !nc)
		return 0;
	bit[0] = 0;
	if (sscanf(ln[j], "\t%7s %63s", op, lx) != 2)
		return 0;
	if (!strcmp(op, "jb") || !strcmp(op, "jnb"))
	{
		char* c = strchr(lx, ',');
		if (!c)
			return 0;
		*c = 0;
		snprintf(bit, sizeof bit, "%s,", lx);
		memmove(lx, c + 1, strlen(c + 1) + 1);
	}
	inv = !strcmp(op, "jc") ? "jnc" : !strcmp(op, "jnc") ? "jc" : !strcmp(op, "jz") ? "jnz"
	    : !strcmp(op, "jnz") ? "jz" : !strcmp(op, "jb") ? "jnb" : !strcmp(op, "jnb") ? "jb" : NULL;
	if (!inv || lx[0] != '.' || lx[1] != 'I' || !strcmp(lx, lh))
		return 0;
	/* the body, up to the jump back */
	for (e = j + 1; e < n; e++)
	{
		const char* l = ln[e];
		if (!l[0])
			continue;
		if ((!strncmp(l, "\tsjmp ", 6) || !strncmp(l, "\tljmp ", 6)) && !strcmp(l + 6, lh))
			break;
		if (!strncmp(l, ".sect", 5) || l[0] == '_' || ++nb > ROTBODY)
			return 0;
	}
	if (e >= n || !nb)
		return 0;
	/* Lx follows the jump back */
	for (k = e + 1; k < n && (!ln[k][0] || is_label(ln[k])); k++)
		if (!strncmp(ln[k], lx, strlen(lx)) && ln[k][strlen(lx)] == ':')
			break;
	if (k >= n || !ln[k][0] || !is_label(ln[k]))
		return 0;
	/* the test, moved behind the body */
	hb = hoist_b(ln, i, j, e, n, lh, t);
	skiplab++;
	used = (size_t)snprintf(buf, sizeof buf, "%s:", lh);
	for (k = i + 1; k <= j; k++)
		if (peep_lab[k] && used + strlen(peep_lab[k]) + 2 >= sizeof buf)
			return 0;
	for (k = i + 1; k < j; k++)
	{
		if (peep_lab[k])
			used += (size_t)snprintf(buf + used, sizeof buf - used, "\n%s", peep_lab[k]);
		if (ln[k][0] && !(hb && (k == t[0] || k == t[1] || k == t[2])))
		{
			if (used + strlen(ln[k]) + 2 >= sizeof buf)
				return 0;
			used += (size_t)snprintf(buf + used, sizeof buf - used, "\n%s", ln[k]);
		}
	}
	if (peep_lab[j])
		used += (size_t)snprintf(buf + used, sizeof buf - used, "\n%s", peep_lab[j]);
	if (used + 64 >= sizeof buf)
		return 0;
	snprintf(buf + used, sizeof buf - used, "\n\t%s %s.S%d", inv, bit, skiplab);
	ln[e] = dup_bytes(buf, strlen(buf)); /* (not freed) */
	if (hb)
		ln[i] = idf_text("%s\n%s\n%s\n\tsjmp %s\n.S%d:", ln[t[0]], ln[t[1]], ln[t[2]], lh, skiplab);
	else
		ln[i] = idf_text("\tsjmp %s\n.S%d:", lh, skiplab);
	for (k = i + 1; k <= j; k++)
	{
		ln[k][0] = 0;
		peep_lab[k] = NULL;
	}
	return 1;
}

/* Two runs of line labels as one ("a\nb"), either may be NULL. */
static char* lab_join(char* a, char* b)
{
	char* t;
	if (!a)
		return b;
	if (!b)
		return a;
	t = malloc(strlen(a) + strlen(b) + 2); /* (not freed) */
	if (!t)
		fatal("out of memory", NULL);
	sprintf(t, "%s\n%s", a, b);
	return t;
}

static void peephole(char* text)
{
	char** ln = NULL;
	char* pend = NULL; /* line labels waiting for the next line */
	char* tail;
	size_t n = 0, cap = 0, i;
	char* p = text;
	int changed;

	while (*p)
	{
		char* e = strchr(p, '\n');
		if (n == cap)
		{
			cap = cap ? 2 * cap : 1024;
			ln = realloc(ln, cap * sizeof(*ln));
			peep_lab = realloc(peep_lab, cap * sizeof(*peep_lab));
			if (!ln || !peep_lab)
				fatal("out of memory", NULL);
		}
		if (e)
			*e = 0;
		if (!strncmp(p, ".Ll", 3))
			pend = lab_join(pend, p);
		else
		{
			peep_lab[n] = pend;
			pend = NULL;
			ln[n++] = p;
		}
		if (!e)
			break;
		p = e + 1;
	}
	tail = pend;
	do
	{
		changed = 0;
		for (i = 0; i < n; i++)
		{
			char a[64], b[64];
			size_t j = i + 1;
			if (!ln[i][0] && 0)
				continue;
			if (fold_sfr_test(ln, i) || fold_sfr_bit(ln, i, n) || fold_hi_cmp(ln, i, n)
			    || fold_sfr_rmw(ln, i) || fold_idata_rmw(ln, i, n))
			{
				changed = 1;
				continue;
			}
			if (fold_dead_move(ln, i) || fold_dead_reg(ln, i, n) || fold_dead_acc(ln, i, n)
			    || fold_inc16(ln, i, n) || fold_dec16(ln, i, n) || fold_ram(ln, i, n)
			    || fold_byte_rmw(ln, i, n) || fold_reg_to_a(ln, i, n) || fold_same_again(ln, i)
			    || fold_acc_const(ln, i, n) || fold_push_jump(ln, i, n)
			    || fold_dead_store_ret(ln, i, n) || fold_step_test(ln, i, n)
			    || fold_reg_hop(ln, i, n))
			{
				changed = 1;
				continue;
			}
			/* mov a,#0 -> clr a (one byte less, no flags either way) */
			if (!strcmp(ln[i], "\tmov a,#0"))
			{
				strcpy(ln[i], "\tclr a");
				changed = 1;
			}
			if (j >= n)
				continue;
			/* mov rN,a; mov a,rN: the second is a no-op, also with
			 * constant loads of other registers or DPTR between */
			if (!strncmp(ln[i], "\tmov r", 6) && strlen(ln[i]) == 9 && !strcmp(ln[i] + 7, ",a"))
			{
				size_t k = j;
				while (k < n && (!ln[k][0] || !strncmp(ln[k], "\tmov dptr,#", 11)
				    || (!strncmp(ln[k], "\tmov r", 6) && ln[k][6] != ln[i][6]
				    && !strncmp(ln[k] + 7, ",#", 2))))
					k++;
				if (k < n && !strncmp(ln[k], "\tmov a,r", 8) && strlen(ln[k]) == 9
				    && ln[k][8] == ln[i][6])
				{
					ln[k][0] = 0;
					changed = 1;
					continue;
				}
			}
			/* mov X,0x82; mov Y,0x83; mov 0x82,X; mov 0x83,Y: DPTR is unchanged */
			if (j + 2 < n && sscanf(ln[i], "\tmov %63[^,],", a) == 1
			    && sscanf(ln[j], "\tmov %63[^,],", b) == 1)
			{
				char c1[80], c2[80], d1[80], d2[80];
				snprintf(d1, sizeof d1, "\tmov %s,0x82", a);
				snprintf(d2, sizeof d2, "\tmov %s,0x83", b);
				if (strcmp(ln[i], d1) || strcmp(ln[j], d2))
					goto next;
				snprintf(c1, sizeof c1, "\tmov 0x82,%s", a);
				snprintf(c2, sizeof c2, "\tmov 0x83,%s", b);
				if (!strcmp(ln[j + 1], c1) && !strcmp(ln[j + 2], c2))
				{
					ln[j + 1][0] = ln[j + 2][0] = 0;
					changed = 1;
					continue;
				}
			}
		next:
			/* after an unconditional jump or a return, up to the next
			 * label: unreachable (a branch folded at compile time) */
			if ((!strncmp(ln[i], "\tsjmp ", 6) || !strncmp(ln[i], "\tljmp ", 6)
			    || !strcmp(ln[i], "\tret") || !strcmp(ln[i], "\treti"))
			    && ln[j][0] == '\t' && ln[j][1] != '.')
			{
				ln[j][0] = 0;
				changed = 1;
				continue;
			}
			/* jz/jnz/jc/jnc L; L: (nothing else is done) */
			if (!strncmp(ln[i], "\tjz ", 4) || !strncmp(ln[i], "\tjnz ", 5)
			    || !strncmp(ln[i], "\tjc ", 4) || !strncmp(ln[i], "\tjnc ", 5))
			{
				const char* tg = strchr(ln[i] + 1, ' ') + 1;
				size_t k = j;
				while (k < n && !ln[k][0])
					k++;
				if (k < n && is_label(ln[k]) && !strncmp(ln[k], tg, strlen(tg))
				    && ln[k][strlen(tg)] == ':')
				{
					ln[i][0] = 0;
					changed = 1;
					continue;
				}
			}
			/* sjmp L; L: */
			if (sscanf(ln[i], "\tsjmp %63s", a) == 1)
			{
				size_t k = j;
				while (k < n && !ln[k][0])
					k++;
				if (k < n && is_label(ln[k]) && !strncmp(ln[k], a, strlen(a))
				    && ln[k][strlen(a)] == ':')
				{
					ln[i][0] = 0;
					changed = 1;
					continue;
				}
			}
			/* lcall .push32 [labels]; mov r0,#.fra; lcall .sdi4; ret
			 * (a static variant returning a long or float that is in
			 * R4..R7 on this path): .frar stores it and returns. Only
			 * this line changes, so labels in between do not matter */
			if (!strcmp(ln[i], "\tlcall .push32"))
			{
				static const char* const want[3] = { NULL, "\tlcall .sdi4", "\tret" };
				char fr[24];
				size_t k = j;
				int w;
				snprintf(fr, sizeof fr, "\tmov r0,#0x%02x", FRA);
				for (w = 0; w < 3; w++, k++)
				{
					while (k < n && (!ln[k][0] || is_label(ln[k])))
						k++;
					if (k >= n || strcmp(ln[k], w ? want[w] : fr))
						break;
				}
				if (w == 3)
				{
					strcpy(ln[i], "\tljmp .frar");
					changed = 1;
					continue;
				}
			}
			/* lcall X; ret: a tail jump, X returning for us. X is
			 * .unwind or .unwp (they leave the hardware stack alone
			 * and end in ret), .frar, or a C procedure -- not
			 * __setjmp, which records the hardware SP of its caller */
			if (tail_callee(ln[i]) && !strcmp(ln[j], "\tret"))
			{
				memmove(ln[i] + 2, ln[i] + 3, strlen(ln[i] + 3) + 1);
				memcpy(ln[i] + 1, "ljmp", 4);
				ln[j][0] = 0;
				changed = 1;
				continue;
			}
			if (fold_jump_jump(ln, i, n) || fold_dead_label(ln, i, n)
			    || fold_cross_jump(ln, i, n) || fold_store_reload(ln, i, n)
			    || fold_const_to_a(ln, i, n) || fold_acc_known(ln, i, n))
				changed = 1;
		}
		if (fold_known_regs(ln, n))
			changed = 1;
		if (!changed)
			for (i = 0; i < n; i++)
				if (rotate_loop(ln, i, n))
					changed = 1;
		/* close the gaps; lines a rule made of several become lines;
		 * the line labels of a line that went go to the next */
		{
			size_t extra = 0, m = 0;
			char** nl;
			char** nlab;
			char* carry = NULL;
			for (i = 0; i < n; i++)
				for (p = ln[i]; (p = strchr(p, '\n')) != NULL; p++)
					extra++;
			nl = malloc((n + extra + 1) * sizeof(*nl));
			nlab = malloc((n + extra + 1) * sizeof(*nlab));
			if (!nl || !nlab)
				fatal("out of memory", NULL);
			for (i = 0; i < n; i++)
			{
				char* q = ln[i];
				char* e;
				char* lb = lab_join(carry, peep_lab[i]);
				carry = NULL;
				if (!q[0] && i + 1 < n)
				{
					carry = lb;
					continue;
				}
				if (!strchr(q, '\n'))
				{
					nlab[m] = lb;
					nl[m++] = q;
					continue;
				}
				q = dup_bytes(q, strlen(q)); /* (not freed) */
				while ((e = strchr(q, '\n')) != NULL)
				{
					*e = 0;
					nlab[m] = lb;
					lb = NULL;
					nl[m++] = q;
					q = e + 1;
				}
				nlab[m] = lb;
				nl[m++] = q;
			}
			free(ln);
			free(peep_lab);
			ln = nl;
			peep_lab = nlab;
			n = m;
			cap = n + extra + 1;
			if (extra)
				changed = 1;
		}
	} while (changed);
	for (i = 0; i < n; i++)
	{
		if (peep_lab[i])
			emitf("%s\n", peep_lab[i]);
		if (ln[i][0])
		{
			char* m = strstr(ln[i], DEADMARK);
			if (m)
				*m = 0;
			if ((m = strstr(ln[i], SFRMARK)) != NULL)
				*m = 0;
			emitf("%s\n", ln[i]);
		}
	}
	if (tail)
		emitf("%s\n", tail);
	free(ln);
	free(peep_lab);
	peep_lab = NULL;
}

static void ra_emit_body(size_t k);

static void ra_emit(size_t k)
{
	static int peep_env = -1;
	struct output_buffer buffer = { NULL, 0, 0 }, text = { NULL, 0, 0 };
	struct output_buffer* save = capture_output;
	int fix = ovl_static(k); /* its idata block: placeholders until ovl_fix */

	if (peep_env < 0)
	{
		const char* e = getenv("I51_PEEP");
		peep_env = e ? atoi(e) : 1;
	}
	if (fix)
		capture_output = &text;
	if (!peep_env)
		ra_emit_body(k);
	else
	{
		struct output_buffer* out = capture_output;
		capture_output = &buffer;
		ra_emit_body(k);
		capture_output = out;
		if (buffer.data)
			peephole(buffer.data);
		free(buffer.data);
	}
	capture_output = save;
	if (fix && text.data)
		ovl_fix(text.data, procs[k].name);
	free(text.data);
}

static void ra_emit_body(size_t k)
{
	size_t i, j;
	struct proc* f = &procs[k];

	nv = 0;
	ra_skip_asp = ra_result67 = 0;
	pool_n = pool_save = 0;
	light = f->light;
	bare = f->bare;
	ovl_cur = ovl_static(k);
	ra_nlocals = f->nlocals;
	merge_plan(f);
	if (ovl_cur)
	{
		/* the idata block is the pool, at its placeholder, unsaved */
		int j;
		pool_n = ovls[k].nvar;
		for (j = 0; j < pool_n; j++)
			pool_off[j] = ovls[k].var[j];
		pool_addr = OVL_FAKE;
	}
	else if (!leaf && !light && !bare && pool_on && f->nlocals >= 0)
		pool_plan(f);
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* p = &body[i];
		EM_holsize = bodyhol[i];
		switch (p->em_type)
		{
			case EM_MNEM:
				section(0);
				ra_next = NULL;
				for (j = i + 1; j < f->to; j++)
				{
					struct e_instr* q = &body[j];
					if (q->em_type == EM_MNEM && (q->em_opcode == op_lin
					    || q->em_opcode == op_lni || q->em_opcode == op_nop))
						continue;
					/* "cal __setjmp; <resume label>; asp 6": the asp
					 * (README section 4: setjmp takes R6:R7, R4:R5
					 * and R2:R3 like any call, and longjmp comes back
					 * to the label with nothing to drop) */
					if (q->em_type == EM_DEFILB && p->em_type == EM_MNEM
					    && p->em_opcode == op_cal && !strcmp(p->em_pnam, "__setjmp"))
						continue;
					if (q->em_type == EM_MNEM)
						ra_next = q;
					break;
				}
				ra_used_next = 0;
				if (ra_dead && p->em_opcode != op_lin && p->em_opcode != op_lni)
					ra_dead = 0;
				if (!ra_mnem(p))
				{
					ra_flush();
					if (bare && (p->em_opcode == op_ret || p->em_opcode == op_rtt))
						fatal("ra: ret in a bare procedure", NULL);
					if (!leaf && (p->em_opcode == op_ret || p->em_opcode == op_rtt))
						pool_restore();
					mnem1(p);
					if (p->em_opcode == op_csa || p->em_opcode == op_csb
					    || p->em_opcode == op_rtt || p->em_opcode == op_gto
					    || p->em_opcode == op_ret)
						nv = 0;
				}
				if (ra_used_next)
				{
					/* skip to the instruction consumed */
					while (&body[i] != ra_next)
						i++;
				}
				break;
			case EM_DEFILB:
				if (is_merge(p->em_ilb))
				{
					if (!ra_dead)
						to_merge();
					nv = 0;
					section(0);
					emitf(".I%d_%ld:\n", procno, (long)p->em_ilb);
					push_vr(P67);
					ra_dead = 0;
					break;
				}
				ra_flush();
				section(0);
				emitf(".I%d_%ld:\n", procno, (long)p->em_ilb);
				break;
			case EM_STARTMES:
				if (p->em_cst == MS_ASM)
				{
					/* (code of its own: also where the model
					 * thinks the path dead) */
					if (!ra_dead)
						ra_flush();
					flush_loc();
					asm_block(p, &body[f->to]);
					ra_dead = 0;
				}
				break;
			case EM_PSEU:
				if (p->em_opcode == ps_end)
					ra_flush();
				if (p->em_opcode == ps_pro && ovl_cur)
				{
					flush_loc();
					ovl_prologue(f, p);
					break;
				}
				if (p->em_opcode == ps_pro && bare)
				{
					flush_loc();
					procno++;
					section(0);
					isr_stub(p->em_pnam);
					proc_entry(p->em_pnam);
					hasnloc = 1;
					break;
				}
				if (p->em_opcode == ps_pro && light)
				{
					flush_loc();
					light_prologue(f, p);
					break;
				}
				if (p->em_opcode == ps_pro && !leaf && pool_on && f->nlocals >= 0)
				{
					flush_loc();
					pool_prologue(f, p);
					break;
				}
				dispatch(p);
				break;
			default:
				dispatch(p);
				break;
		}
	}
	nv = 0;
	pool_n = pool_save = 0;
	light = bare = ovl_cur = 0;
	pool_addr = POOL;
}
